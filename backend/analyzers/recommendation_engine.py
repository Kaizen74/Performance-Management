"""
Coaching for one person's goals, and a summary for a whole group.

The app asks questions and never writes the goal. People act less on goals that
were written for them, so the wording has to come from the person who will do
the work. They can check their own wording against the same rules at any time.

The group summary uses only counted figures.
"""

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from scoring import score_goal, strategy_items, verify_evidence
from scoring.portfolio import describe_facts, portfolio_facts
from .claude_client import ClaudeClient

MAX_GOALS = 5
MAX_QUESTIONS = 3

QUESTIONS = {
    'link': 'Which KPI or priority does this support? If none, is it still worth doing?',
    'partial': 'If you achieve this, how does it move {measure}?',
    'specific': 'What exactly will be different when this is done?',
    'outcome': 'What should change because of this work?',
    'measurable': 'What number will tell you it worked, and where is that number today?',
    'timeBound': 'By when?',
}
ALWAYS_ASK = 'Is this realistic, and within your control?'
STRENGTHS = {
    'outcome': 'It states a result.',
    'measurable': 'It has a target number.',
    'timeBound': 'It has a date.',
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


def linked_ids(goal: Dict[str, Any]) -> List[str]:
    """The KPIs a goal's words link to or, failing that, the one it reaches by the connections recorded."""
    unsaid = goal.get('reachesUnsaid')
    return goal['alignedObjectives'] or ([unsaid] if unsaid else [])


def _because(goal: Dict[str, Any]) -> str:
    return str((goal.get('cascade') or {}).get('because') or '').strip().rstrip('.')


def questions_for(goal: Dict[str, Any], names: Dict[str, str]) -> List[str]:
    """What to settle about one goal, most important first. Empty when nothing is missing."""
    aims = linked_ids(goal)
    asked = []
    if goal.get('reachesUnsaid'):
        measure = names.get(aims[0], aims[0])
        asked.append(f'You say this helps {measure} because "{_because(goal)}". How would you put that in the goal itself?'
                     if _because(goal) else f'How does this help {measure}? How would you put that in the goal itself?')
    elif not aims:
        asked.append(QUESTIONS['link'])
    elif goal['linkStrength'] == 'partial':
        asked.append(QUESTIONS['partial'].format(measure=names.get(aims[0], aims[0])))
    asked += [QUESTIONS[c] for c in ('outcome', 'measurable', 'timeBound', 'specific') if not goal['criteria'][c]['met']]
    return asked[:MAX_QUESTIONS]


def strengths_of(goal: Dict[str, Any]) -> List[str]:
    """What the goal already does well."""
    moves = [f"It would move {goal['links'][0]['itemText']}."] if goal['linkStrength'] == 'direct' else []
    return moves + [said for name, said in STRENGTHS.items() if goal['criteria'][name]['met']]


def short_names(items) -> Dict[str, str]:
    return {i.id: re.split(r'\s+[-–—]\s+', i.text)[0] for i in items}


class BuiltInAdviser:
    """Asks the questions that go with the gaps the scoring found, without AI."""

    def ask_questions(self, items, goals, role) -> List[Dict[str, Any]]:
        names = short_names(items)
        return [{'goalId': g['goalId'], 'questions': questions_for(g, names)} for g in goals]

    def describe_portfolio(self, facts, sample_goals) -> Dict[str, Any]:
        return describe_facts(facts)


class GoalRecommendationEngine:
    """Turns an analysis into coaching. Works with Claude or the built-in adviser."""

    def __init__(self, claude_client: Optional[Any] = None, api_key: Optional[str] = None):
        self.client = claude_client or ClaudeClient(api_key=api_key)

    def generate_coaching(self, framework: Dict[str, Any], analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Questions about the goals with the most to settle."""
        items = strategy_items(framework)
        known, names = {i.id: i for i in items}, short_names(items)
        needing_work = sorted(
            (g for g in analysis.get('goals', []) if g['assessed'] and g['gaps']),
            key=lambda g: (g['alignmentScore'] + g['qualityScore'], g['goalId'])
        )[:MAX_GOALS]

        replies = self.client.ask_questions(items, needing_work, analysis.get('employeeContext') or {}) if needing_work else []
        asked = {r['goalId']: r['questions'] for r in replies}
        goals = []
        for goal in needing_work:
            linked = [known[i] for i in linked_ids(goal) if i in known]
            allowed = ' '.join([goal['goalText'], _because(goal), *(i.full_text for i in linked)])
            questions = real_questions(asked.get(goal['goalId'], []), allowed) or questions_for(goal, names)
            goals.append({
                'goalId': goal['goalId'],
                'goalText': goal['goalText'],
                'strengths': strengths_of(goal),
                'gaps': goal['gaps'],
                'questions': [*questions[:MAX_QUESTIONS], ALWAYS_ASK],
                'links': [{'itemId': i.id, 'itemText': i.text} for i in linked],
            })
        return {'documentId': analysis.get('documentId'), 'goals': goals, 'createdAt': _now()}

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


def real_questions(questions: List[str], allowed: str) -> List[str]:
    """
    Keep only questions that ask.

    An AI told not to write the goal can still slip one in, as a statement or as
    a figure nobody gave. Either is dropped.
    """
    known = set(re.findall(r'\d+(?:[.,]\d+)*', allowed))
    return [q.strip() for q in questions
            if q.strip().endswith('?') and set(re.findall(r'\d+(?:[.,]\d+)*', q)) <= known]


def check_wording(reader: Any, framework: Dict[str, Any], goal: Dict[str, Any], text: str) -> Dict[str, Any]:
    """Judge someone's own wording by the same rules as the goals in the file."""
    items = strategy_items(framework)
    own = {'goalId': goal['goalId'], 'goalText': ' '.join(text.split()), 'weight': goal.get('weight'), 'category': goal.get('category', '')}
    return score_goal(own, verify_evidence(reader.read_goals(items, [own]), items, [own])[0])
