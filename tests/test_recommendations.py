"""
Test Suite for Recommendation Engine (Milestone 5)
Tests suggestions for better goal wording, and the summary for a whole group.
"""

import os
import sys
import pytest
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))

from analyzers.recommendation_engine import (
    BuiltInAdviser, GoalRecommendationEngine, blank_invented_numbers,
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

    def suggest_wording(self, items, goals, role):
        return [{
            'goalId': g['goalId'], 'suggestedWording': 'Raise engagement from 61% to 80% and save S$250,000 by 2027',
            'questions': ['What is the level today?'], 'itemIds': ['L2', 'X9'], 'rationale': 'Names a measure.',
        } for g in goals] + [{'goalId': 'G99', 'suggestedWording': 'x', 'questions': [], 'itemIds': [], 'rationale': ''}]


class TestGoalRecommendationEngine:
    """Suggestions for one person."""

    @pytest.fixture(autouse=True)
    def setup(self):
        self.engine = GoalRecommendationEngine(claude_client=BuiltInAdviser())
        self.analysis = analyse(WEAK_GOALS)

    def test_one_recommendation_per_weak_goal(self):
        result = self.engine.generate_recommendations(MOCK_FRAMEWORK, self.analysis)
        assert sorted(r['goalId'] for r in result['recommendations']) == ['G1', 'G2', 'G3']
        assert result['documentId'] == self.analysis['documentId']

    def test_recommendation_structure(self):
        result = self.engine.generate_recommendations(MOCK_FRAMEWORK, self.analysis)
        for rec in result['recommendations']:
            assert rec['recommendationId'] and rec['originalGoal']
            assert rec['suggestedWording'].startswith(rec['originalGoal'])
            assert rec['gaps'] and rec['questions']
        assert result['metadata']['recommendationCount'] == 3
        assert 'generationTimestamp' in result['metadata']

    def test_unknown_numbers_are_left_blank(self):
        """Without AI, missing figures are blanks to fill in, never guesses."""
        result = self.engine.generate_recommendations(MOCK_FRAMEWORK, self.analysis)
        for rec in result['recommendations']:
            assert '[target]' in rec['suggestedWording']
            assert not any(ch.isdigit() for ch in rec['suggestedWording'])

    def test_no_score_is_predicted(self):
        result = self.engine.generate_recommendations(MOCK_FRAMEWORK, self.analysis)
        assert 'projected' not in str(result).lower() and 'predicted' not in str(result).lower()

    def test_ai_invented_numbers_and_ids_are_removed(self):
        engine = GoalRecommendationEngine(claude_client=FakeAdviser())
        result = engine.generate_recommendations(MOCK_FRAMEWORK, self.analysis)
        assert len(result['recommendations']) == 3  # the made-up goal G99 is ignored
        for rec in result['recommendations']:
            assert '61' not in rec['suggestedWording'] and '250,000' not in rec['suggestedWording']
            assert [l['itemId'] for l in rec['links']] == ['L2']  # X9 does not exist

    def test_good_goals_get_no_suggestions(self):
        good = analyse({'fileName': 'a', 'extractedText': '1. Raise NPS from 62 to 72 by December 2027'})
        assert self.engine.generate_recommendations(MOCK_FRAMEWORK, good)['recommendations'] == []

    def test_number_check_keeps_numbers_that_were_given(self):
        text = blank_invented_numbers('Cut cost by 5% and injuries to 8', 'Cut cost by 5%')
        assert '5%' in text and '[number to agree]' in text and ' 8' not in text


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
