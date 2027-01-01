"""Count what a whole group's goals do and do not cover. Every figure here comes from the data."""

from typing import Any, Dict, List

from .evidence import CRITERIA
from .rubric import PERSPECTIVE_NAMES, plural
from .strategy_items import StrategyItem

SHORT = {'financial': 'financial', 'customer': 'customer', 'internalProcess': 'process', 'learningGrowth': 'learning'}


def portfolio_facts(items: List[StrategyItem], analyses: List[Dict[str, Any]]) -> Dict[str, Any]:
    valid = [a for a in analyses if 'error' not in a]
    goals = [g for a in valid for g in a['goals'] if g['assessed']]
    people_on = {i.id: sum(1 for a in valid if any(i.id in g['alignedObjectives'] for g in a['goals'])) for i in items}
    average = lambda key: round(sum(a[key] for a in valid) / len(valid), 1) if valid else 0
    return {
        'employees': len(valid),
        'goals': len(goals),
        'goalsDirectlyLinked': sum(g['linkStrength'] == 'direct' for g in goals),
        'goalsPartlyLinked': sum(g['linkStrength'] == 'partial' for g in goals),
        'goalsWithNoLink': sum(g['linkStrength'] == 'none' for g in goals),
        'goalsMissing': {c: sum(not g['criteria'][c]['met'] for g in goals) for c in CRITERIA},
        'goalsByPerspective': {
            name: sum(any(l['perspective'] == key for l in g['links']) for g in goals)
            for key, name in PERSPECTIVE_NAMES.items()
        },
        'strategyItems': [
            {'id': i.id, 'text': i.text, 'perspective': PERSPECTIVE_NAMES[i.perspective],
             'employeesWithALinkedGoal': people_on[i.id]} for i in items
        ],
        'averageAlignmentScore': average('overallAlignmentScore'),
        'averageQualityScore': average('overallQualityScore'),
    }


def describe_facts(facts: Dict[str, Any]) -> Dict[str, Any]:
    """A plain summary of the figures, written without AI."""
    total = facts['goals']
    if not total:
        return {'overallHealth': 'No goals could be assessed', 'narrative': 'Upload goals and run the analysis first.',
                'keyThemes': [], 'strategicGaps': [], 'systemicRecommendations': [], 'priorityActions': []}

    share = lambda n: f'{n} of {total} goals'
    direct, partly, none = facts['goalsDirectlyLinked'], facts['goalsPartlyLinked'], facts['goalsWithNoLink']
    missing = facts['goalsMissing']
    orphans = [i for i in facts['strategyItems'] if not i['employeesWithALinkedGoal']]
    busiest = max(facts['goalsByPerspective'], key=facts['goalsByPerspective'].get)
    short = {PERSPECTIVE_NAMES[k]: v for k, v in SHORT.items()}

    health = (
        'Most goals would move a named KPI or priority' if direct > total / 2
        else 'Most goals have no clear link to the strategy' if none > total / 2
        else 'Many goals touch the strategy without saying how they move it'
    )
    narrative = [
        f"We read {plural(total, 'goal')} from {plural(facts['employees'], 'employee')}. {direct} would move a named KPI "
        f"or priority, {plural(partly, 'sits', 'sit')} in the same area without saying how, and {plural(none, 'has', 'have')} no link in the wording.",
        f"On wording, {plural(missing['outcome'], 'does', 'do')} not state a result, {plural(missing['measurable'], 'has', 'have')} no "
        f"target number and {plural(missing['timeBound'], 'has', 'have')} no date.",
        (f"{len(orphans)} of {len(facts['strategyItems'])} KPIs and priorities are in nobody's goals. Some may belong to "
         "people outside this group, so check before assigning them." if orphans
         else "Every KPI and priority appears in at least one person's goals."),
    ]

    themes = []
    if missing['outcome']:
        themes.append(('Activities instead of results', 'These goals say what someone will do, not what should change because of it.',
                       share(missing['outcome']), 'negative', []))
    if none:
        themes.append(('Goals with no link to the strategy', 'They may support something real that is not written in the strategy, or may not be needed.',
                       share(none), 'negative', []))
    if direct:
        themes.append(('Goals that move the scorecard', 'These can serve as worked examples for others.', share(direct), 'positive', []))
    if facts['goalsByPerspective'][busiest]:
        themes.append((f'Most attention goes to {busiest}', 'Check that this balance is intended.',
                       share(facts['goalsByPerspective'][busiest]), 'neutral', [short[busiest]]))

    by_perspective: Dict[str, List[Dict[str, Any]]] = {}
    for item in orphans:
        by_perspective.setdefault(item['perspective'], []).append(item)
    gaps = [{
        'title': f'{name}: {plural(len(found), "item")} in nobody\'s goals',
        'description': '; '.join(i['text'] for i in found[:5]) + ('; and more' if len(found) > 5 else ''),
        'affectedObjectives': [i['id'] for i in found],
        'severity': 'critical' if not facts['goalsByPerspective'][name] else 'moderate',
        'businessRisk': 'If these belong to this group, they depend on work nobody has agreed to deliver.',
    } for name, found in by_perspective.items()]

    advice, actions = [], []
    if orphans:
        advice.append(('Give every KPI an owner, or say it is not ours', 'Go through the unowned items and name a lead for each, or record that it sits elsewhere.',
                       f'{plural(len(orphans), "item")} currently appear in no goal.', 'Leadership team', 'No item is left unowned by accident.'))
        actions.append(('Review the unowned KPIs and priorities', 'Leadership team', 'Before goals are finalised', 'Clear ownership'))
    if missing['outcome']:
        advice.append(('Ask for the result behind each activity', 'In goal conversations, ask what should change because of this work and how it will be measured.',
                       f'{share(missing["outcome"]).capitalize()} do not state a result.', 'Managers', 'Goals that can be checked at year end.'))
        actions.append(('Rework goals that describe activities', 'Managers with employees', 'In the next one-to-one', 'Results that can be checked'))
    if none:
        actions.append(('Decide whether goals with no link should stay', 'Managers', 'In the next one-to-one', 'Effort goes where the strategy needs it'))

    return {
        'overallHealth': health,
        'narrative': '\n\n'.join(narrative),
        'keyThemes': [dict(zip(('title', 'description', 'frequency', 'impact', 'affectedPerspectives'), t)) for t in themes],
        'strategicGaps': gaps,
        'systemicRecommendations': [dict(zip(('title', 'description', 'rationale', 'targetAudience', 'expectedOutcome'), a)) for a in advice],
        'priorityActions': [dict(zip(('action', 'owner', 'timeframe', 'expectedImpact'), a)) for a in actions],
    }
