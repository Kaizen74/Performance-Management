"""
Line of sight: how each goal connects upwards, downwards and sideways.

Upwards    Each goal supports a KPI or someone else's goal. Following those steps
           shows whether it reaches the strategy, and where the trail stops.
Downwards  Each KPI should have one owner.
Sideways   A shared goal counts only when both people name each other.

People record this in optional columns of the goals file. Without them, the app
falls back on the KPI links it found in the wording. None of this changes a score.
"""

import re
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional

from .evidence import is_quote_from, verify_evidence
from .rubric import PERSPECTIVE_NAMES, next_steps
from .strategy_items import StrategyItem
from .text import STOPWORDS, concepts_in, stem

ROLES = ('own', 'contribute', 'monitor')
LABELS = ('translated', 'copied', 'drifted', 'unlinked', 'not_checked')
COPY_SIMILARITY = 0.75

# Pushing hard on the first can quietly harm the second, so the two belong together.
GUARDRAILS = {
    'revenue': ('margin or customer satisfaction', ('profit', 'customer satisfaction')),
    'commercial wins': ('margin or customer satisfaction', ('profit', 'customer satisfaction')),
    'pricing': ('customer retention', ('customer satisfaction', 'commercial wins')),
    'cost': ('quality or safety', ('quality', 'safety', 'customer satisfaction')),
    'productivity': ('safety or quality', ('safety', 'quality')),
    'processing time': ('quality or safety', ('quality', 'safety')),
    'punctuality': ('safety or quality', ('safety', 'quality')),
}


def _key(text: Any) -> str:
    return re.sub(r'\s+', ' ', str(text or '')).strip().lower()


def read_role(value: Any) -> Optional[str]:
    """'Own', 'Owner', 'C', 'Contributes', 'Monitoring' and so on."""
    word = _key(value)
    return next((r for r in ROLES if word and (word == r[0] or word.startswith(r[:5]))), None)


def _words(text: str) -> set:
    return {stem(w) for w in re.findall(r'\d+(?:[.,]\d+)*|[^\W\d_]+', text.lower()) if w not in STOPWORDS}


# Dates are not targets: moving "Q3" to "Q2" does not make a goal someone's own
DATES = re.compile(r'\b(?:fy\s*\d{2,4}|[qh][1-4]|(?:19|20)\d{2})\b', re.I)


def _targets(text: str) -> set:
    return {n.replace(',', '') for n in re.findall(r'\d+(?:[.,]\d+)*', DATES.sub(' ', text))}


def is_copy(text: str, source: str) -> bool:
    """Nearly the same words and no target number of its own."""
    if _targets(text) - _targets(source):
        return False
    a, b = _words(text), _words(source)
    return bool(a and b) and len(a & b) / len(a | b) >= COPY_SIMILARITY


def build_cascade(items: List[StrategyItem], analyses: List[Dict[str, Any]], reader: Any) -> Dict[str, Any]:
    """Work out the line of sight for everyone analysed."""
    nodes = _nodes([a for a in analyses if 'error' not in a])
    by_key = {n['key']: n for n in nodes}
    kpis = {i.id: i for i in items}
    issues = _connect(nodes, kpis)
    evidence, problem = _read_stated_links(nodes, by_key, kpis, reader)
    for node in nodes:
        _label(node, by_key, kpis, evidence)
    for node in nodes:
        _trail(node, by_key, kpis)
    _suggest_parents(nodes)
    unread = {_key((a.get('employeeContext') or {}).get('employeeName')) for a in analyses if 'error' in a}
    partnerships = _partnerships(nodes, issues, unread)
    _guardrails(nodes, items, kpis)

    recorded = {
        'parents': any(n['parentStated'] for n in nodes),
        'roles': any(n['role'] for n in nodes),
        'partners': any(n['worksWith'] for n in nodes),
    }
    ownership = _ownership(nodes, items, recorded['roles'])
    checked = [n for n in nodes if n['label'] != 'not_checked']
    return {
        'recorded': recorded,
        'summary': {
            'goals': len(nodes),
            'reachStrategy': sum(n['lineOfSight'] == 'clear' for n in nodes),
            'labels': {label: sum(n['label'] == label for n in nodes) for label in LABELS},
            'checked': len(checked),
            'kpis': len(items),
            'kpisWithOneOwner': sum(k['status'] == 'owned' for k in ownership),
            'kpisUntouched': sum(k['status'] == 'untouched' for k in ownership),
            'confirmedPartnerships': sum(p['status'] == 'confirmed' for p in partnerships),
            'unconfirmedPartnerships': sum(p['status'] == 'one_sided' for p in partnerships),
            'guardrailsMissing': sum(bool(n['guardrailAdvice']) for n in nodes),
        },
        'goals': nodes,
        'kpis': ownership,
        'partnerships': partnerships,
        'issues': issues,
        'problem': problem,
    }


def align_advice(analyses: List[Dict[str, Any]], cascade: Dict[str, Any]) -> None:
    """
    Stop the scorecard telling someone to drop a goal whose line of sight is clear.

    A goal can reach a KPI through the goals above it without naming it. The
    score still rests on the goal's own words; only the advice changes.
    """
    placed = {n['key']: n for n in cascade['goals']}
    for analysis in analyses:
        changed = False
        for goal in analysis.get('goals', []):
            node = placed.get(f"{analysis['documentId']}:{goal['goalId']}")
            if node and goal['assessed'] and not goal['links'] and node['lineOfSight'] == 'clear':
                changed = True
                goal['reachesUnsaid'] = node['kpi']
                goal['gaps'][0] = f"Say in the goal itself how it helps {node['kpi']}. Its own words do not show the link."
        if changed:
            analysis['recommendations'] = next_steps([g for g in analysis['goals'] if g['assessed']])


def _nodes(analyses: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    nodes = []
    for analysis in analyses:
        person = analysis.get('employeeContext') or {}
        for goal in analysis['goals']:
            given = goal.get('cascade') or {}
            nodes.append({
                'key': f"{analysis['documentId']}:{goal['goalId']}",
                'documentId': analysis['documentId'], 'goalId': goal['goalId'],
                'code': str(given.get('code') or '').strip(),
                'owner': person.get('employeeName') or analysis.get('fileName', 'Unknown'),
                'manager': person.get('manager') or '',
                'text': goal['goalText'],
                'role': read_role(given.get('role')),
                'roleGiven': str(given.get('role') or '').strip(),
                'parentStated': str(given.get('parent') or '').strip(),
                'because': str(given.get('because') or '').strip(),
                'guardrail': str(given.get('guardrail') or '').strip(),
                'worksWith': [n.strip() for n in re.split(r'[;,\n]', str(given.get('worksWith') or '')) if n.strip()],
                'assessed': goal['assessed'],
                'statesResult': bool(goal['criteria'].get('outcome', {}).get('met')),
                'found': [{'id': l['itemId'], 'strength': l['strength']} for l in goal['links']],
                'parent': None,
            })
    return nodes


def _connect(nodes, kpis) -> List[Dict[str, str]]:
    """Turn what people typed under "Supports" into a link to a KPI or a goal."""
    issues: List[Dict[str, str]] = []
    note = lambda node, text: issues.append({'goal': node['key'], 'owner': node['owner'], 'text': text})
    kpi_ids = {_key(k): k for k in kpis}
    kpi_names = {_key(i.text): i.id for i in kpis.values()}
    codes: Dict[str, List[Dict[str, Any]]] = {}
    texts: Dict[str, List[Dict[str, Any]]] = {}
    for node in nodes:
        if node['code']:
            codes.setdefault(_key(node['code']), []).append(node)
        texts.setdefault(_key(node['text']), []).append(node)
    for code, same in codes.items():
        if len(same) > 1:
            note(same[0], f'{len(same)} goals share the ID "{same[0]["code"]}". Give each goal its own ID.')
        elif code in kpi_ids:
            note(same[0], f'"{same[0]["code"]}" is both a goal ID and a KPI ID. Change the goal ID.')

    for node in nodes:
        if node['roleGiven'] and not node['role']:
            note(node, f'"{node["roleGiven"]}" is not a role the app knows. Use Own, Contribute or Monitor.')
        wanted = _key(node['parentStated'])
        if not wanted:
            continue
        goals = codes.get(wanted) or [n for n in texts.get(wanted, []) if n is not node]
        kpi = kpi_ids.get(wanted) or kpi_names.get(wanted)
        if len(goals) > 1 or (goals and kpi):
            note(node, f'Supports "{node["parentStated"]}", which matches more than one goal or KPI.')
        elif goals and goals[0] is node:
            note(node, 'Supports itself. Name the goal or KPI above it.')
        elif goals:
            node['parent'] = {'type': 'goal', 'id': goals[0]['code'] or goals[0]['goalId'], 'key': goals[0]['key'],
                              'text': goals[0]['text'], 'owner': goals[0]['owner'], 'stated': True}
        elif kpi:
            node['parent'] = {'type': 'kpi', 'id': kpi, 'key': None, 'text': kpis[kpi].text, 'owner': None, 'stated': True}
        else:
            note(node, f'Supports "{node["parentStated"]}", but no goal or KPI has that ID.')

    # Goals that support each other in a ring never reach the strategy
    by_key = {n['key']: n for n in nodes}
    for node in nodes:
        seen, at = set(), node
        while at and at['key'] not in seen:
            seen.add(at['key'])
            at = by_key.get((at['parent'] or {}).get('key'))
        if at is node:
            node['inRing'] = True
            note(node, 'Supports a goal that, further up, supports this one. Connect one of them to a KPI.')
    return issues


def _as_read(node: Dict[str, Any]) -> str:
    """The goal plus its owner's explanation, if there is one."""
    return f"{node['text'].rstrip('. ')}. {node['because']}" if node['because'] else node['text']


def _read_stated_links(nodes, by_key, kpis, reader):
    """
    Ask the reader whether each goal's words connect to the parent it names.

    The parent goals are put to the reader as if they were KPIs, so a step
    between two goals has to pass the same quote check as a step to a KPI.
    """
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for node in nodes:
        if node['parent'] and node['assessed']:
            above = by_key.get(node['parent']['key'])
            groups.setdefault(above['documentId'] if above else 'kpis', []).append(node)

    def read(children):
        targets = {}
        for child in children:
            parent = child['parent']
            if parent['type'] == 'kpi':
                targets[parent['id']] = kpis[parent['id']]
            else:
                targets[parent['key']] = StrategyItem(id=parent['key'], text=parent['text'], perspective='internalProcess')
        # One parent at a time for the built-in checker, which otherwise keeps only the closest matches
        batches = [[t] for t in targets.values()] if getattr(reader, 'method', '') == 'builtin' else [list(targets.values())]
        found = {}
        for batch in batches:
            ids = {t.id for t in batch}
            asked = [{'goalId': c['key'], 'goalText': _as_read(c), 'claimed': True} for c in children
                     if (c['parent']['id'] if c['parent']['type'] == 'kpi' else c['parent']['key']) in ids]
            for checked in verify_evidence(reader.read_goals(batch, asked), batch, asked):
                found[checked['goalId']] = checked
        return found

    evidence, problem = {}, None
    with ThreadPoolExecutor(max_workers=5) as pool:
        for result in [pool.submit(read, children) for children in groups.values()]:
            try:
                evidence.update(result.result())
            except Exception as e:  # the scores are done; a failure here must not lose them
                problem = f'Some steps between goals could not be checked. {e}'
    return evidence, problem


def _label(node, by_key, kpis, evidence) -> None:
    """Translated, copied down, drifted or unlinked."""
    parent = node['parent']
    node.update(explainedByOwner=False, proof=None)
    if not node['assessed']:
        node.update(label='not_checked', reason='This goal could not be read automatically.')
        return
    if not parent:
        if node['parentStated']:
            node.update(label='unlinked', reason='It names a goal or KPI that the app could not find.')
        elif node['found']:
            top = node['found'][0]
            item = kpis[top['id']]
            node['parent'] = {'type': 'kpi', 'id': item.id, 'key': None, 'text': item.text, 'owner': None, 'stated': False}
            if top['strength'] == 'direct':
                node.update(label='translated', reason=f'Its wording would move {item.id}.')
            else:
                node.update(label='drifted', reason=f'It is in the area of {item.id}, but does not show how it would move it.')
        else:
            node.update(label='unlinked', reason='It names nothing above it, and no KPI matches its wording.')
        return

    above = (f"goal {parent['id']}" if parent['type'] == 'goal' else parent['id']) + (f" ({parent['owner']})" if parent['owner'] else '')
    copied = is_copy(node['text'], parent['text']) if parent['type'] == 'goal' else (
        node['role'] in ('contribute', 'monitor') and is_copy(node['text'], ' '.join((parent['text'], *kpis[parent['id']].measures))))
    if copied:
        node.update(label='copied', reason=f'It repeats {above}. Say what this person will do about it.')
        return
    reading = evidence.get(node['key'])
    if not reading or not reading['readable']:
        node.update(label='not_checked', reason=f'The step up to {above} could not be checked.')
        return
    link = next((l for l in reading['links'] if l['itemId'] in (parent['id'], parent['key'])), None)
    if not link:
        node.update(label='drifted', reason=f'It names {above}, but nothing in its wording connects the two.')
        return
    node['proof'] = {'goalQuote': link['goalQuote'], 'parentQuote': link['strategyQuote'], 'reason': link['reason']}
    in_goal = is_quote_from(link['goalQuote'], node['text'])
    if node['statesResult'] and in_goal:
        node.update(label='translated', reason=f'Its own result would move {above}.')
    elif node['because']:
        node.update(label='translated', explainedByOwner=True, reason=f'Its owner explains how it moves {above}. Check that you agree.')
    else:
        node.update(label='drifted', reason=f'It is in the area of {above}, but does not show how it would move it.')


def _trail(node, by_key, kpis) -> None:
    """Follow the steps up. Clear: every step is shown. Weak: one is not. Broken: it never arrives."""
    steps, at, seen, weak = [], node, set(), False
    while at and at['key'] not in seen:
        seen.add(at['key'])
        weak = weak or at['label'] in ('copied', 'drifted', 'not_checked')
        parent = at['parent']
        if not parent:
            break
        steps.append({'type': parent['type'], 'id': parent['id'], 'text': parent['text'], 'owner': parent['owner']})
        if parent['type'] == 'kpi':
            node.update(trail=steps, kpi=parent['id'], lineOfSight='weak' if weak else 'clear')
            return
        at = by_key.get(parent['key'])
    node.update(trail=steps, kpi=None, lineOfSight='broken')


def _suggest_parents(nodes) -> None:
    """Where nothing is stated, point to a goal of the manager's that serves the same KPI."""
    by_owner: Dict[str, List[Dict[str, Any]]] = {}
    for node in nodes:
        by_owner.setdefault(_key(node['owner']), []).append(node)
    for node in nodes:
        node['suggestion'] = None
        if node['parentStated'] or not node['manager'] or not node['kpi'] or _key(node['manager']) == _key(node['owner']):
            continue
        match = next((m for m in by_owner.get(_key(node['manager']), []) if m['kpi'] == node['kpi']), None)
        if match:
            node['suggestion'] = {'id': match['code'] or match['goalId'], 'text': match['text'], 'owner': match['owner']}


def _ownership(nodes, items, roles_recorded) -> List[Dict[str, Any]]:
    """Who owns, contributes to and watches each KPI."""
    rows = []
    for item in items:
        here = [n for n in nodes if n['kpi'] == item.id]
        direct = lambda n: n['parent']['type'] == 'kpi'
        people = lambda keep: list(dict.fromkeys(n['owner'] for n in here if keep(n)))
        owners = people(lambda n: n['role'] == 'own' and direct(n))
        # Owning a goal further down is a contribution to the KPI at the top
        contributors = [p for p in people(lambda n: n['role'] == 'contribute' or (n['role'] == 'own' and not direct(n))) if p not in owners]
        monitors = [p for p in people(lambda n: n['role'] == 'monitor') if p not in owners + contributors]
        unstated = [p for p in people(lambda n: not n['role']) if p not in owners + contributors + monitors]
        status = ('owned' if len(owners) == 1 else 'several_owners' if owners
                  else 'untouched' if not here else 'no_owner' if roles_recorded else 'role_not_recorded')
        rows.append({
            'id': item.id, 'text': item.text, 'perspective': PERSPECTIVE_NAMES[item.perspective], 'status': status,
            'owners': owners, 'contributors': contributors, 'monitors': monitors, 'roleNotStated': unstated,
            'goals': [n['key'] for n in here],
        })
    return rows


def _partnerships(nodes, issues, unread) -> List[Dict[str, Any]]:
    """Pairs of people who say they depend on each other. One side alone is only a hope."""
    names = {_key(n['owner']): n['owner'] for n in nodes}
    named: Dict[tuple, List[str]] = {}
    for node in nodes:
        me = _key(node['owner'])
        for other in map(_key, node['worksWith']):
            if other == me:
                continue
            if other not in names:
                given = next(w for w in node['worksWith'] if _key(w) == other)
                why = 'whose goals could not be read' if other in unread else 'who is not in this file'
                issues.append({'goal': node['key'], 'owner': node['owner'], 'text': f'Works with "{given}", {why}.'})
                continue
            named.setdefault((me, other), []).append(node['key'])
    pairs = []
    for (me, other), goals in named.items():
        back = named.get((other, me))
        if back and other < me:
            continue  # already listed from the other side
        pairs.append({
            'from': names[me], 'to': names[other], 'status': 'confirmed' if back else 'one_sided',
            'goals': goals + (back or []),
        })
    return sorted(pairs, key=lambda p: p['status'] == 'confirmed')


def _guardrails(nodes, items, kpis) -> None:
    """Suggest a second measure where hitting the target could do harm elsewhere."""
    named = lambda text: {c.name for c in concepts_in(text)}
    concepts = {n['key']: named(n['text']) for n in nodes}
    # A goal also guards what its KPI measures
    guards_of = {n['key']: concepts[n['key']] | (named(kpis[n['kpi']].text) if n['kpi'] else set()) for n in nodes}
    for node in nodes:
        node['guardrailAdvice'] = None
        if node['guardrail'] or not node['statesResult'] or node['role'] == 'monitor' or node['label'] == 'copied':
            continue
        for concept, (harm, guards) in GUARDRAILS.items():
            if concept not in concepts[node['key']] or concepts[node['key']] & set(guards):
                continue
            same_person = [n for n in nodes if n['documentId'] == node['documentId'] and n is not node and n['statesResult']]
            if any(guards_of[n['key']] & set(guards) for n in same_person):
                continue
            kpi = next((i for g in guards for i in items if any(c.name == g for c in concepts_in(i.text))), None)
            node['guardrailAdvice'] = (f'Pushing this target could hurt {harm}. Agree what must not get worse'
                                       + (f', such as {kpi.id} ({kpi.text}).' if kpi else '.'))
            break
