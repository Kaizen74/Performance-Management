"""
The scoring rules. Everything here is arithmetic on checked evidence.

One goal
  Alignment  100  direct:  achieving the goal would itself move a named KPI or priority
              50  partial: same area, but it does not say how it moves the measure
               0  none:    no link found
  Quality    25 points each: specific, has a target number, has a date, states a result
  A direct link needs a stated result. Without one the link counts as partial.

One person
  Average of their goals, weighted by goal weight when every goal has one.

Two SMART tests are left to the manager, because the text alone cannot answer
them: whether a goal is achievable, and whether it is relevant to the role.
Seniority, job title and name play no part in any score.
"""

from typing import Any, Dict, List, Optional

from .evidence import CRITERIA
from .strategy_items import PERSPECTIVES, StrategyItem

RUBRIC_VERSION = '2.0'

LINK_POINTS = {'direct': 100, 'partial': 50, 'none': 0}

CRITERION_GAPS = {
    'specific': 'Say what exactly will change.',
    'measurable': 'Add a target number.',
    'timeBound': 'Add a date.',
    'outcome': 'State the result you want, not the activity.',
}

QUADRANTS = {
    # (linked to strategy, states a result): (name, points, meaning)
    (True, True): ('Strategic Driver', 100, 'Linked to the strategy and states a result.'),
    (True, False): ('Busy Work Trap', 50, 'Linked to the strategy, but describes an activity rather than a result.'),
    (False, True): ('Rogue Project', 25, 'States a result, but no link to the strategy was found.'),
    (False, False): ('Distraction', 0, 'No link to the strategy was found and no result is stated.'),
}

PERSPECTIVE_NAMES = {
    'financial': 'Financial', 'customer': 'Customer',
    'internalProcess': 'Internal Process', 'learningGrowth': 'Learning & Growth',
}


def score_goal(goal: Dict[str, Any], evidence: Dict[str, Any]) -> Dict[str, Any]:
    """Score one goal from its checked evidence."""
    base = {
        'goalId': goal['goalId'], 'goalText': goal['goalText'],
        'weight': goal.get('weight'), 'category': goal.get('category', ''),
        # Carried along for the line-of-sight view. It plays no part in the score.
        'cascade': goal.get('cascade') or {},
        # A KPI this goal reaches by the connections recorded, though its own words do not show it
        'reachesUnsaid': None,
    }
    if not evidence.get('readable', True):
        return {
            **base, 'assessed': False, 'alignmentScore': 0, 'qualityScore': 0, 'linkStrength': 'none',
            'alignedObjectives': [], 'links': [], 'criteria': {},
            'alignmentRationale': 'This goal could not be read automatically. Please review it by hand.',
            'gaps': [], 'quadrantClassification': None,
        }

    criteria = evidence['criteria']
    states_result = criteria['outcome']['met']
    links = [
        {**link, 'strength': 'direct' if link['strength'] == 'direct' and states_result else 'partial'}
        for link in evidence['links']
    ]
    links.sort(key=lambda l: l['strength'] != 'direct')
    strength = links[0]['strength'] if links else 'none'
    name, points, meaning = QUADRANTS[(bool(links), states_result)]

    gaps = [CRITERION_GAPS[c] for c in CRITERIA if not criteria[c]['met']]
    if not links:
        gaps.insert(0, 'Name the KPI or priority this goal supports, or question whether it is needed.')

    return {
        **base,
        'assessed': True,
        'alignmentScore': LINK_POINTS[strength],
        'qualityScore': 25 * sum(criteria[c]['met'] for c in CRITERIA),
        'linkStrength': strength,
        'alignedObjectives': [l['itemId'] for l in links],
        'links': links,
        'criteria': criteria,
        'alignmentRationale': _rationale(links, strength),
        'gaps': gaps,
        'quadrantClassification': {
            'quadrant': name, 'points': points, 'description': meaning,
            'isLinked': bool(links), 'statesResult': states_result,
        },
    }


def _rationale(links: List[Dict[str, Any]], strength: str) -> str:
    if not links:
        return 'No link found between this goal and any KPI or priority in the strategy.'
    top = links[0]
    lead = (f'Achieving this would move {top["itemId"]}' if strength == 'direct'
            else f'In the same area as {top["itemId"]}, but it does not say how it moves the measure')
    return f'{lead} ({top["itemText"]}). {top.get("reason", "")}'.strip()


def _weights(goals: List[Dict[str, Any]]) -> Optional[List[float]]:
    weights = [g.get('weight') for g in goals]
    return weights if weights and all(weights) else None


def _average(values: List[float], weights: Optional[List[float]]) -> int:
    if not values:
        return 0
    weights = weights or [1.0] * len(values)
    return round(sum(v * w for v, w in zip(values, weights)) / sum(weights))


def score_employee(
    goals: List[Dict[str, Any]], evidence: List[Dict[str, Any]], items: List[StrategyItem]
) -> Dict[str, Any]:
    """Score one person's goals as a set."""
    scored = [score_goal(g, e) for g, e in zip(goals, evidence)]
    assessed = [g for g in scored if g['assessed']]
    weights = _weights(assessed)

    alignment = _average([g['alignmentScore'] for g in assessed], weights)
    quality = _average([g['qualityScore'] for g in assessed], weights)
    coherence = _coherence(assessed, weights, items)
    notes = _notes(scored, assessed, weights, evidence)

    return {
        'overallAlignmentScore': alignment,
        'overallQualityScore': quality,
        'coherenceIndex': coherence,
        'goals': scored,
        'strategicCoverage': _coverage(assessed, items),
        'strategicNarrative': _narrative(assessed, coherence),
        'recommendations': next_steps(assessed),
        'weightBasis': 'weighted' if weights else 'equal',
        'unassessedGoals': len(scored) - len(assessed),
        'notes': notes,
    }


def _coherence(goals, weights, items) -> Dict[str, Any]:
    counts = {name: 0 for name, _, _ in QUADRANTS.values()}
    for goal in goals:
        counts[goal['quadrantClassification']['quadrant']] += 1
    score = _average([g['quadrantClassification']['points'] for g in goals], weights)

    available = [p for p in PERSPECTIVES if any(i.perspective == p for i in items)]
    covered = [p for p in available if any(l['perspective'] == p for g in goals for l in g['links'])]
    if not goals:
        verdict = 'Not assessed'
    elif score >= 80:
        verdict = 'Mostly strategy-linked results'
    elif score >= 50:
        verdict = 'Linked, but light on results'
    else:
        verdict = 'Weak link to the strategy'
    return {
        'score': score,
        'verdict': verdict,
        'quadrantDistribution': counts,
        'pillarCoverage': {
            'totalPillars': len(available),
            'coveredPillars': [PERSPECTIVE_NAMES[p] for p in covered],
            'uncoveredPillars': [PERSPECTIVE_NAMES[p] for p in available if p not in covered],
            'coveragePercentage': round(100 * len(covered) / len(available)) if available else 0,
        },
    }


def _coverage(goals, items) -> Dict[str, Dict[str, Any]]:
    keys = {'financial': 'financial', 'customer': 'customer', 'internalProcess': 'process', 'learningGrowth': 'learning'}
    linked = {i for g in goals for i in g['alignedObjectives']}
    coverage = {}
    for perspective, key in keys.items():
        ids = [i.id for i in items if i.perspective == perspective]
        covered = sum(1 for i in ids if i in linked)
        coverage[key] = {
            'covered': covered, 'total': len(ids),
            'percentage': round(100 * covered / len(ids), 1) if ids else 0,
        }
    return coverage


def plural(count: int, one: str, many: Optional[str] = None) -> str:
    return f'{count} {one if count == 1 else many or one + "s"}'


def _narrative(goals, coherence) -> Dict[str, str]:
    if not goals:
        return {'alignmentNarrative': 'No goals could be assessed.', 'rigorNarrative': '', 'orphanCheck': ''}
    total = len(goals)
    by_strength = {s: sum(1 for g in goals if g['linkStrength'] == s) for s in LINK_POINTS}
    missing = {c: sum(1 for g in goals if not g['criteria'][c]['met']) for c in CRITERIA}
    alignment = (
        f"Of {plural(total, 'goal')}, {by_strength['direct']} would move a named KPI or priority, "
        f"{plural(by_strength['partial'], 'sits', 'sit')} in the same area without saying how, "
        f"and {plural(by_strength['none'], 'has', 'have')} no link in the wording."
    )
    gaps = [f"{plural(n, 'goal')} {label}" for c, label in (
        ('outcome', 'without a stated result'), ('measurable', 'without a target number'),
        ('timeBound', 'without a date'), ('specific', 'too vague to check')) if (n := missing[c])]
    rigor = (', '.join(gaps).capitalize() + '.') if gaps else 'Every goal states a result with a target and a date.'
    uncovered = coherence['pillarCoverage']['uncoveredPillars']
    orphan = (f"Not touched by these goals: {', '.join(uncovered)}. That is fine if it is not part of this role."
              if uncovered else 'These goals touch every perspective in the strategy.')
    return {'alignmentNarrative': alignment, 'rigorNarrative': rigor, 'orphanCheck': orphan}


def next_steps(goals) -> List[str]:
    steps = []
    unlinked = [g['goalId'] for g in goals if not g['links'] and not g['reachesUnsaid']]
    unsaid = [g for g in goals if g['reachesUnsaid']]
    activity = [g['goalId'] for g in goals if g['links'] and not g['criteria']['outcome']['met']]
    undated = [g['goalId'] for g in goals if not g['criteria']['timeBound']['met']]
    if unlinked:
        steps.append(f"{', '.join(unlinked)}: agree which KPI or priority this supports, or whether to drop it.")
    steps += [f"{g['goalId']}: say in the goal itself how it helps {g['reachesUnsaid']}." for g in unsaid]
    if activity:
        steps.append(f"{', '.join(activity)}: say what result the activity should produce, with a number.")
    if undated:
        steps.append(f"{', '.join(undated)}: add a date.")
    return steps or ['No gaps found in the wording. Check with the employee that each goal is achievable and right for the role.']


def _notes(scored, assessed, weights, evidence) -> List[str]:
    notes = []
    if len(scored) > len(assessed):
        notes.append(f"{plural(len(scored) - len(assessed), 'goal')} left out of the averages "
                     "because the text could not be read. Please review by hand.")
    if assessed and not weights and any(g.get('weight') for g in assessed):
        notes.append('Some goals have no weight, so all goals count equally.')
    if weights and abs(sum(weights) - 100) > 1 and abs(sum(weights) - 1) > 0.01:
        notes.append(f'Goal weights add up to {sum(weights):g}%, not 100%.')
    rejected = sum(e.get('rejected', 0) for e in evidence)
    if rejected:
        notes.append(f"{plural(rejected, 'claim')} ignored because the quoted words could not be found.")
    return notes
