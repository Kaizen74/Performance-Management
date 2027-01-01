"""
Test Suite for Recommendation Engine (Milestone 5)
Tests coaching questions, checking someone's own wording, and the summary for a whole group.
"""

import os
import sys
import pytest
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))

from analyzers.recommendation_engine import (
    ALWAYS_ASK, BuiltInAdviser, GoalRecommendationEngine, check_wording,
)
from analyzers import AlignmentAnalyzer
from scoring import BuiltInChecker


# Mock framework (simplified)
MOCK_FRAMEWORK = {
    "organizationalPurpose": {
        "vision": "Leading sustainable furniture retailer",
        "mission": "Excellence through innovation",
        "values": ["Innovation", "Sustainability", "Excellence"]
    },
    "strategicPerspectives": {
        "financial": {
            "objectives": [
                {"id": "F1", "objective": "Revenue growth", "keyMeasures": ["Revenue"]},
                {"id": "F2", "objective": "Cost reduction", "keyMeasures": ["Cost"]}
            ]
        },
        "customer": {
            "objectives": [
                {"id": "C1", "objective": "NPS > 70", "keyMeasures": ["NPS"]},
                {"id": "C2", "objective": "On-time delivery", "keyMeasures": ["Delivery"]}
            ]
        },
        "internalProcess": {
            "objectives": [
                {"id": "P1", "objective": "AI optimization", "keyMeasures": ["Efficiency"]},
                {"id": "P2", "objective": "Carbon neutrality", "keyMeasures": ["Emissions"]},
                {"id": "P3", "objective": "Process efficiency", "keyMeasures": ["Cost per unit"]}
            ]
        },
        "learningGrowth": {
            "objectives": [
                {"id": "L1", "objective": "Digital capabilities", "keyMeasures": ["Skills"]},
                {"id": "L2", "objective": "Employee engagement", "keyMeasures": ["Engagement"]}
            ]
        }
    },
    "keyPerformanceRequirements": [
        {"id": "KPR1", "requirement": "Drive digital", "perspective": "process", "priority": "critical", "linkedObjectiveIds": ["P1", "L1"]},
        {"id": "KPR2", "requirement": "Sustainability", "perspective": "process", "priority": "critical", "linkedObjectiveIds": ["P2"]}
    ]
}

WEAK_GOALS = {
    "fileName": "employee_goals.docx",
    "extractedText": """
    FY2025 Goals:
    1. Complete assigned tasks on time
    2. Attend all team meetings
    3. Improve employee engagement
    """,
}


def analyse(document):
    return AlignmentAnalyzer(MOCK_FRAMEWORK, claude_client=BuiltInChecker()).analyze(document)


class FakeAdviser(BuiltInAdviser):
    """Stands in for Claude, and misbehaves in the ways an AI can."""

    def ask_questions(self, items, goals, role):
        return [{'goalId': g['goalId'], 'questions': [
            'What would be different for the team?',
            'Raise engagement to a higher level by the end of the year.',
            'Could you raise engagement from 61% to 80%?',
        ]} for g in goals] + [{'goalId': 'G99', 'questions': ['Why?']}]


class TestCoaching:
    """The app asks. The person who does the work writes."""

    @pytest.fixture(autouse=True)
    def setup(self):
        self.engine = GoalRecommendationEngine(claude_client=BuiltInAdviser())
        self.analysis = analyse(WEAK_GOALS)

    def test_questions_for_each_weak_goal(self):
        result = self.engine.generate_coaching(MOCK_FRAMEWORK, self.analysis)
        assert sorted(g['goalId'] for g in result['goals']) == ['G1', 'G2', 'G3']
        assert result['documentId'] == self.analysis['documentId']
        for goal in result['goals']:
            assert goal['gaps'] and 2 <= len(goal['questions']) <= 4
            assert all(q.endswith('?') for q in goal['questions']) and goal['questions'][-1] == ALWAYS_ASK

    def test_no_goal_is_written_for_anyone(self):
        """People act less on goals that were written for them."""
        result = self.engine.generate_coaching(MOCK_FRAMEWORK, self.analysis)
        allowed = {'goalId', 'goalText', 'strengths', 'gaps', 'questions', 'links'}
        for goal in result['goals']:
            assert set(goal) == allowed
            assert not any('[' in text for text in [*goal['questions'], *goal['gaps']])

    def test_ai_answers_dressed_as_questions_are_dropped(self):
        result = GoalRecommendationEngine(claude_client=FakeAdviser()).generate_coaching(MOCK_FRAMEWORK, self.analysis)
        assert len(result['goals']) == 3  # the made-up goal G99 is ignored
        for goal in result['goals']:
            assert goal['questions'] == ['What would be different for the team?', ALWAYS_ASK]

    def test_built_in_questions_step_in_when_an_ai_asks_none(self):
        class Silent(BuiltInAdviser):
            def ask_questions(self, items, goals, role):
                return []

        result = GoalRecommendationEngine(claude_client=Silent()).generate_coaching(MOCK_FRAMEWORK, self.analysis)
        assert all(len(g['questions']) >= 2 for g in result['goals'])

    def test_strengths_come_first_and_are_true(self):
        part = analyse({'fileName': 'a', 'extractedText': '1. Raise NPS from 62 to 72'})
        goal = self.engine.generate_coaching(MOCK_FRAMEWORK, part)['goals'][0]
        assert 'It has a target number.' in goal['strengths'] and 'It has a date.' not in goal['strengths']
        assert 'By when?' in goal['questions'] and not any('number will tell you' in q for q in goal['questions'])

    def test_good_goals_need_no_coaching(self):
        good = analyse({'fileName': 'a', 'extractedText': '1. Raise NPS from 62 to 72 by December 2027'})
        assert self.engine.generate_coaching(MOCK_FRAMEWORK, good)['goals'] == []

    def test_own_wording_is_judged_by_the_same_rules(self):
        goal = next(g for g in self.analysis['goals'] if 'engagement' in g['goalText'])
        better = 'Raise employee engagement from 61% to 70% by December 2027'
        checked = check_wording(BuiltInChecker(), MOCK_FRAMEWORK, goal, f'  {better}  ')
        in_a_file = analyse({'fileName': 'a', 'extractedText': f'1. {better}'})['goals'][0]
        assert checked['gaps'] == [] and checked['linkStrength'] == 'direct'
        for field in ('goalText', 'linkStrength', 'criteria', 'gaps', 'alignedObjectives', 'qualityScore'):
            assert checked[field] == in_a_file[field], field


class TestPortfolioSummary:
    """The summary for a whole group has to come from the data."""

    @pytest.fixture(autouse=True)
    def setup(self):
        self.engine = GoalRecommendationEngine(claude_client=BuiltInAdviser())

    def test_figures_match_the_analyses(self):
        strong = analyse({'fileName': 'a', 'extractedText': '1. Raise NPS from 62 to 72 by December 2027'})
        weak = analyse(WEAK_GOALS)
        result = self.engine.generate_portfolio_recommendations(MOCK_FRAMEWORK, [strong, weak])
        assert result['metadata']['employeesAnalyzed'] == 2
        assert result['metadata']['goalsAnalyzed'] == 4
        expected = (strong['overallAlignmentScore'] + weak['overallAlignmentScore']) / 2
        assert result['metadata']['averageAlignmentScore'] == pytest.approx(expected, abs=0.1)
        assert result['executiveSummary']['narrative'].startswith('We read 4 goals from 2 employees.')

    def test_different_goals_give_a_different_summary(self):
        """The old version returned the same invented statistics whatever was uploaded."""
        strong = analyse({'fileName': 'a', 'extractedText': '1. Raise NPS from 62 to 72 by December 2027'})
        weak = analyse(WEAK_GOALS)
        summaries = [self.engine.generate_portfolio_recommendations(MOCK_FRAMEWORK, [a])['executiveSummary']
                     for a in (strong, weak)]
        assert summaries[0] != summaries[1]

    def test_gaps_name_only_kpis_nobody_has(self):
        weak = analyse(WEAK_GOALS)
        result = self.engine.generate_portfolio_recommendations(MOCK_FRAMEWORK, [weak])
        uncovered = {i for gap in result['strategicGaps'] for i in gap['affectedObjectives']}
        linked = {i for g in weak['goals'] for i in g['alignedObjectives']}
        assert uncovered and not uncovered & linked
