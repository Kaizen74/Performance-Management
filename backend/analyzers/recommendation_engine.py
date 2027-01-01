"""
Advice on improving goals.

For one person: what is missing from each goal, a suggested rewording with blanks
where facts are missing, and questions to settle with the employee. The app never
fills in a target, baseline or date itself. Research on goal ownership finds
people act less on goals that were written for them, so this is a starting point
for a conversation rather than finished text.

For a group: what the goals cover and miss, using only counted figures.
"""

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from scoring import strategy_items
from scoring.portfolio import describe_facts, portfolio_facts
from .claude_client import ClaudeClient

MAX_SUGGESTIONS = 5

QUESTIONS = {
    'link': 'Which KPI or priority does this support? If none, is it still worth doing?',
    'specific': 'What exactly will be different when this is done?',
    'outcome': 'What should change because of this work?',
    'measurable': 'What number will tell you it worked, and where is that number today?',
    'timeBound': 'By when?',
}
ALWAYS_ASK = 'Is this realistic, and within your control?'


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


def linked_ids(goal: Dict[str, Any]) -> List[str]:
    """The KPIs a goal's words link to or, failing that, the one it reaches by the connections recorded."""
    unsaid = goal.get('reachesUnsaid')
    return goal['alignedObjectives'] or ([unsaid] if unsaid else [])


def _because(goal: Dict[str, Any]) -> str:
    return str((goal.get('cascade') or {}).get('because') or '').strip().rstrip('.')


class BuiltInAdviser:
    """Writes suggestions from the gaps the scoring found, without AI."""

    def suggest_wording(self, items, goals, role) -> List[Dict[str, Any]]:
        names = {i.id: re.split(r'\s+[-–—]\s+', i.text)[0] for i in items}
        return [self._suggest(goal, names) for goal in goals]

    def _suggest(self, goal: Dict[str, Any], names: Dict[str, str]) -> Dict[str, Any]:
        met = {name: c['met'] for name, c in goal['criteria'].items()}
        text = goal['goalText'].rstrip(' .')
        aims = linked_ids(goal)
        measure = names.get(aims[0]) if aims else None
        if not met['outcome']:
            text += f', so that {measure or "[the measure this should move]"} goes from [current level] to [target]'
        elif not met['measurable']:
            text += ' from [current level] to [target]'
        if not met['timeBound']:
            text += ' by [date]'
        if goal.get('reachesUnsaid') and met['outcome']:
            # The link is recorded but the goal does not show it, so put it in the sentence
            text += f", because {_because(goal) or f'[how this helps {measure}]'}"
        asked = (['link'] if not aims else []) + [c for c in ('specific', 'outcome', 'measurable', 'timeBound') if not met[c]]
        return {
            'goalId': goal['goalId'], 'suggestedWording': text,
            'questions': [QUESTIONS[a] for a in asked[:3]] + [ALWAYS_ASK],
            'itemIds': aims, 'rationale': '',
        }

    def describe_portfolio(self, facts, sample_goals) -> Dict[str, Any]:
        return describe_facts(facts)


class GoalRecommendationEngine:
    """Turns an analysis into advice. Works with Claude or the built-in adviser."""

    def __init__(self, claude_client: Optional[Any] = None, api_key: Optional[str] = None):
        self.client = claude_client or ClaudeClient(api_key=api_key)

    def generate_recommendations(self, framework: Dict[str, Any], analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Suggest improvements for the goals with the most to fix."""
        items = strategy_items(framework)
        known = {i.id: i for i in items}
        needing_work = sorted(
            (g for g in analysis.get('goals', []) if g['assessed'] and g['gaps']),
            key=lambda g: (g['alignmentScore'] + g['qualityScore'], g['goalId'])
        )[:MAX_SUGGESTIONS]

        suggestions = self.client.suggest_wording(items, needing_work, analysis.get('employeeContext') or {}) if needing_work else []
        by_goal = {s['goalId']: s for s in suggestions}
        recommendations = []
        for goal in needing_work:
            suggestion = by_goal.get(goal['goalId'])
            if not suggestion:
                continue
            linked = [known[i] for i in suggestion['itemIds'] if i in known]
            allowed = ' '.join([goal['goalText'], _because(goal), *(i.full_text for i in linked)])
            recommendations.append({
                'recommendationId': f'R{len(recommendations) + 1}',
                'goalId': goal['goalId'],
                'originalGoal': goal['goalText'],
                'originalClassification': goal['quadrantClassification']['quadrant'],
                'gaps': goal['gaps'],
                'suggestedWording': blank_invented_numbers(suggestion['suggestedWording'], allowed),
                'questions': suggestion['questions'],
                'links': [{'itemId': i.id, 'itemText': i.text} for i in linked],
                'rationale': suggestion['rationale'],
            })
        return {
            'documentId': analysis.get('documentId'),
            'recommendations': recommendations,
            'metadata': {'generationTimestamp': _now(), 'recommendationCount': len(recommendations)},
        }

    def generate_portfolio_recommendations(
        self, framework: Dict[str, Any], analyses: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Summarise a group. Headline figures are counted here, never taken from the AI."""
        items = strategy_items(framework)
        facts = portfolio_facts(items, analyses)
        sample = [g['goalText'] for a in analyses for g in a.get('goals', [])][:60]
        words = self.client.describe_portfolio(facts, sample)
        codes = {i.id for i in items}

        number = lambda rows, key, letter: [{key: f'{letter}{i}', **row} for i, row in enumerate(rows, 1)]
        gaps = number(words['strategicGaps'], 'gapId', 'G')
        for gap in gaps:
            gap['affectedObjectives'] = [c for c in gap['affectedObjectives'] if c in codes]
        return {
            'executiveSummary': {
                'overallHealth': words['overallHealth'],
                'narrative': words['narrative'],
                'portfolioScore': round(facts['averageAlignmentScore']),
            },
            'keyThemes': number(words['keyThemes'], 'themeId', 'T'),
            'strategicGaps': gaps,
            'systemicRecommendations': number(words['systemicRecommendations'], 'recommendationId', 'SR'),
            'priorityActions': number(words['priorityActions'], 'actionId', 'A'),
            'metadata': {
                'employeesAnalyzed': facts['employees'],
                'goalsAnalyzed': facts['goals'],
                'averageAlignmentScore': facts['averageAlignmentScore'],
                'averageQualityScore': facts['averageQualityScore'],
                'generatedAt': _now(),
            },
        }


def blank_invented_numbers(text: str, allowed: str) -> str:
    """Replace any figure that appears in neither the goal nor the strategy with a blank to fill in."""
    known = set(re.findall(r'\d+(?:[.,]\d+)*', allowed))
    return re.sub(
        r'(?:[A-Z]{0,3}[$€£¥]\s?)?\d+(?:[.,]\d+)*\s?%?',
        lambda m: m.group() if re.search(r'\d+(?:[.,]\d+)*', m.group()).group() in known else '[number to agree]' + (' ' if m.group().endswith(' ') else ''),
        text,
    )
