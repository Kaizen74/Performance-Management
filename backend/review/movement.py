"""
Saved checks, and what has moved since one.

Movement is counted in goals and KPIs, never as one person gaining or losing
points. People who joined or left are counted apart, so that a new starter does
not look like progress.
"""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from scoring.cascade import _key, _words

ALIKE = 0.35  # share of words two versions of the same goal have in common


def _reader(workspace: Any) -> Dict[str, Any]:
    scoring = next(iter(workspace.analyses.values()))['scoring']
    return {'method': scoring['method'], 'model': scoring.get('model')}


def _rules(workspace: Any) -> str:
    return next(iter(workspace.analyses.values()))['scoring'].get('rubricVersion', '')


def _goal(node: Dict[str, Any], decisions: Dict[str, Any]) -> Dict[str, Any]:
    return {**{k: node[k] for k in ('owner', 'code', 'text', 'label', 'lineOfSight', 'kpi')}, 'decision': decisions.get(node['key'])}


def snapshot(workspace: Any, name: str, username: str) -> Dict[str, Any]:
    """What is worth comparing with next time."""
    return {
        'id': uuid.uuid4().hex, 'name': name, 'savedBy': username,
        'savedAt': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
        'readBy': _reader(workspace), 'rules': _rules(workspace), 'source': sorted(workspace.analyses),
        'goals': [_goal(n, workspace.decisions) for n in workspace.cascade['goals']],
        'kpis': [{k: kpi[k] for k in ('id', 'text', 'status')} for kpi in workspace.cascade['kpis']],
        'reachStrategy': workspace.cascade['summary']['reachStrategy'],
    }


def same_as_saved(workspace: Any) -> bool:
    """True when the last check already holds these goals and decisions."""
    last = workspace.checks[-1] if workspace.checks else None
    return bool(last) and last['source'] == sorted(workspace.analyses) and \
        last['goals'] == [_goal(n, workspace.decisions) for n in workspace.cascade['goals']]


def latest_earlier(workspace: Any) -> Optional[Dict[str, Any]]:
    """The last check made from a different goals file."""
    return next((c for c in reversed(workspace.checks) if c['source'] != sorted(workspace.analyses)), None)


def _alike(a: str, b: str) -> float:
    x, y = _words(a), _words(b)
    return len(x & y) / len(x | y) if x and y else 0


def _pair(before: List[Dict[str, Any]], after: List[Dict[str, Any]]) -> List[Tuple[Optional[dict], Optional[dict]]]:
    """Match one person's goals: same words, then agreed wording, then same ID, then most alike."""
    before, after, pairs = list(before), list(after), []

    def match(test):
        for old in list(before):
            new = next((n for n in after if test(old, n)), None)
            if new:
                before.remove(old), after.remove(new)
                pairs.append((old, new))

    match(lambda o, n: _key(o['text']) == _key(n['text']))
    match(lambda o, n: bool((o['decision'] or {}).get('wording')) and _key(o['decision']['wording']) == _key(n['text']))
    match(lambda o, n: bool(o['code']) and _key(o['code']) == _key(n['code']))
    for _, i, j in sorted(((-_alike(o['text'], n['text']), i, j) for i, o in enumerate(before) for j, n in enumerate(after))):
        if before[i] and after[j] and _alike(before[i]['text'], after[j]['text']) >= ALIKE:
            pairs.append((before[i], after[j]))
            before[i] = after[j] = None
    return pairs + [(o, None) for o in before if o] + [(None, n) for n in after if n]


def _follow_up(old: Optional[dict], new: Optional[dict], same_words: bool) -> Optional[str]:
    """Something that was agreed last time and has not happened."""
    choice = ((old or {}).get('decision') or {}).get('choice')
    if choice == 'drop' and new:
        return 'It was going to be dropped, and is still here.'
    if choice == 'change' and same_words:
        return 'It was going to change, and reads the same.'
    if choice == 'keep' and not new:
        return 'It was going to be kept, and is no longer here.'
    return None


def movement(workspace: Any, check: Dict[str, Any]) -> Dict[str, Any]:
    """Compare the goals now with a saved check."""
    now = [_goal(n, workspace.decisions) for n in workspace.cascade['goals']]
    group = lambda goals: {k: [g for g in goals if _key(g['owner']) == k] for k in dict.fromkeys(_key(g['owner']) for g in goals)}
    before, after = group(check['goals']), group(now)
    stayed = [p for p in after if p in before]

    goals = []
    for person in stayed:
        for old, new in _pair(before[person], after[person]):
            same_words = bool(old and new) and _key(old['text']) == _key(new['text'])
            goals.append({
                'owner': (new or old)['owner'],
                'change': 'same' if same_words else 'changed' if old and new else 'added' if new else 'dropped',
                'before': old and old['text'], 'after': new and new['text'],
                'labelBefore': old and old['label'], 'labelAfter': new and new['label'],
                'followUp': _follow_up(old, new, same_words),
            })

    kpis_before = {k['id']: k for k in check['kpis']}
    kpis = [{
        'id': k['id'], 'text': k['text'], 'after': k['status'],
        # The same ID on a different KPI is a different KPI
        'before': kpis_before[k['id']]['status'] if k['id'] in kpis_before and _key(kpis_before[k['id']]['text']) == _key(k['text']) else None,
    } for k in workspace.cascade['kpis']]
    known = sum(k['before'] is not None for k in kpis)

    clear = lambda side, goal_sets: sum(g['lineOfSight'] == 'clear' for p in stayed for g in goal_sets[p])
    count = lambda change: sum(g['change'] == change for g in goals)
    notes = []
    if check['readBy'] != _reader(workspace):
        notes.append('The two checks were read by different readers, so part of the movement may come from that.')
    elif check['readBy']['method'] == 'builtin' and check.get('rules', '2.0') != _rules(workspace):
        notes.append('The built-in checker finds more links since the earlier check, so part of the movement may come from that.')
    if known < len(kpis) or known < len(check['kpis']):
        notes.append('The strategy has changed since then, so links to KPIs are not fully comparable.')
    return {
        'check': {k: check[k] for k in ('id', 'name', 'savedAt')},
        'summary': {
            'people': len(stayed), 'joined': len(after) - len(stayed), 'left': len(before) - len(stayed),
            'goalsBefore': sum(len(before[p]) for p in stayed), 'goalsAfter': sum(len(after[p]) for p in stayed),
            'reachBefore': clear('before', before), 'reachAfter': clear('after', after),
            **{c: count(c) for c in ('same', 'changed', 'added', 'dropped')},
            'followUps': sum(bool(g['followUp']) for g in goals),
        },
        'goals': goals, 'kpis': kpis, 'notes': notes,
    }
