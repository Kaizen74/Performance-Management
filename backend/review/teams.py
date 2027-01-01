"""
What a manager sees: their people's goals, what to ask, and what was agreed.

No scores appear here. The screen is for a conversation, and a number next to a
name turns it into a verdict.
"""

from collections import Counter
from typing import Any, Dict, List

from analyzers.recommendation_engine import questions_for, short_names, strengths_of
from scoring import strategy_items
from scoring.cascade import _key

NO_MANAGER = ''
CARD_GOALS = 3


def same_person(a: Any, b: Any) -> bool:
    return _key(a) == _key(b)


def _by_manager(cascade: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for node in cascade['goals']:
        groups.setdefault(_key(node['manager']), []).append(node)
    return groups


def _questions(node: Dict[str, Any], goal: Dict[str, Any], names: Dict[str, str]) -> List[str]:
    if node['label'] == 'not_checked' or not goal['assessed']:
        return ['The app could not read this goal. What is it meant to achieve?']
    asked = questions_for(goal, names)
    if node['label'] == 'copied':
        asked = ['This repeats the goal above it. What is your own part?', *asked][:3]
    elif node['label'] == 'drifted' and not asked:
        asked = [f"If you achieve this, how does {'goal ' if node['parent']['type'] == 'goal' else ''}{node['parent']['id']} move?"]
    return asked


def team(workspace: Any, manager: str) -> Dict[str, Any]:
    """One manager's people and their goals, in name order."""
    nodes = _by_manager(workspace.cascade).get(_key(manager), [])
    names = short_names(strategy_items(workspace.framework))
    people: Dict[str, Dict[str, Any]] = {}
    for node in nodes:
        analysis = workspace.analyses[node['documentId']]
        goal = next(g for g in analysis['goals'] if g['goalId'] == node['goalId'])
        person = people.setdefault(node['documentId'], {
            'documentId': node['documentId'], 'name': node['owner'],
            'jobTitle': (analysis.get('employeeContext') or {}).get('jobTitle'), 'goals': [],
        })
        questions = _questions(node, goal, names)
        person['goals'].append({
            'goalId': node['goalId'], 'code': node['code'], 'text': node['text'], 'weight': goal.get('weight'),
            'label': node['label'], 'reason': node['reason'], 'trail': node['trail'],
            'strengths': strengths_of(goal) if goal['assessed'] else [],
            'questions': questions, 'guardrailAdvice': node['guardrailAdvice'],
            'toDiscuss': bool(questions or node['guardrailAdvice']),
            'decision': workspace.decisions.get(node['key']),
        })
    own = [{'code': n['code'], 'text': n['text'], 'kpi': n['kpi']} for n in workspace.cascade['goals']
           if _key(manager) and same_person(n['owner'], manager)]
    return {'manager': manager, 'people': sorted(people.values(), key=lambda p: p['name'].lower()), 'managerGoals': own}


def teams(workspace: Any) -> List[Dict[str, Any]]:
    """Every manager named in the file, with how far their conversations have got."""
    found = []
    for nodes in _by_manager(workspace.cascade).values():
        goals = [g for p in team(workspace, nodes[0]['manager'])['people'] for g in p['goals']]
        found.append({
            'manager': nodes[0]['manager'], 'people': len({n['documentId'] for n in nodes}), 'goals': len(goals),
            'toDiscuss': sum(g['toDiscuss'] for g in goals), 'decided': sum(bool(g['decision']) for g in goals),
        })
    return sorted(found, key=lambda t: (not t['manager'], t['manager'].lower()))


def default_card(workspace: Any, manager: str) -> Dict[str, Any]:
    """
    A starting point for the team's card: the supervisor's own goals that reach the strategy.

    The card is about the team, so it names nobody.
    """
    items = {i.id: i for i in strategy_items(workspace.framework)}
    nodes = [n for n in workspace.cascade['goals'] if _key(manager) and same_person(n['owner'], manager)]
    reaching = [n for n in nodes if n['lineOfSight'] == 'clear'] or nodes
    departments = Counter(
        (workspace.analyses[n['documentId']].get('employeeContext') or {}).get('department')
        for n in _by_manager(workspace.cascade).get(_key(manager), []))
    departments.pop(None, None)
    return {
        'title': departments.most_common(1)[0][0] if departments else 'Our team',
        'goals': [{
            'text': n['text'], 'why': items[n['kpi']].text if n['kpi'] in items else '', 'protect': n['guardrail'],
        } for n in reaching[:CARD_GOALS]],
    }


def decided_goals(workspace: Any) -> List[Dict[str, Any]]:
    """Everyone's goals with the decisions carried out: dropped goals gone, agreed wording in place."""
    changed = []
    for analysis in workspace.analyses.values():
        goals = []
        for goal in analysis['goals']:
            decision = workspace.decisions.get(f"{analysis['documentId']}:{goal['goalId']}") or {}
            if decision.get('choice') != 'drop':
                goals.append({**goal, 'goalText': decision.get('wording') or goal['goalText']})
        changed.append({**analysis, 'goals': goals})
    return changed
