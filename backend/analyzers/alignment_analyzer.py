"""
Goal analysis.

Reads each person's goals against the strategic framework. The reading is done
by Claude or by the built-in checker; the checking and scoring of that reading
is always done by the shared rules in the scoring package.
"""

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from scoring import RUBRIC_VERSION, align_advice, build_cascade, score_employee, split_goals, strategy_items, verify_evidence
from .claude_client import ClaudeClient


class AlignmentAnalyzer:
    """Analyses goal documents against a strategic framework."""

    MAX_GOAL_DOCUMENTS = 500
    PERSPECTIVES = ['financial', 'customer', 'process', 'learning']

    def __init__(
        self,
        strategic_framework: Dict[str, Any],
        claude_client: Optional[Any] = None,
        api_key: Optional[str] = None
    ):
        """
        Args:
            strategic_framework: Framework from StrategySynthesizer
            claude_client: Whatever reads the goals: a ClaudeClient or a BuiltInChecker
            api_key: Used to create a ClaudeClient when no reader is given
        """
        self.framework = strategic_framework
        self.items = strategy_items(strategic_framework)
        self.client = claude_client or ClaudeClient(api_key=api_key)

    def analyze(self, goal_document: Dict[str, Any]) -> Dict[str, Any]:
        """Analyse one person's goals."""
        text = goal_document.get('extractedText', '')
        if not text:
            raise ValueError("Goal document must contain extractedText")
        if not self.items:
            raise ValueError(
                "No KPIs or priorities were found in the strategy, so there is nothing to compare goals with. "
                "Upload a document that lists them, or a scorecard table."
            )

        context = self._employee_context(goal_document)
        goals = split_goals(text, context)
        # Only the goals themselves are handed over. Name, job title and
        # seniority are never given to the reader, so they cannot sway it.
        if not goals:
            raise ValueError("No goals were found for this person.")
        evidence = verify_evidence(self.client.read_goals(self.items, goals), self.items, goals)
        # A zero would read as "bad goals" when the truth is "not assessed"
        if not any(e['readable'] for e in evidence):
            raise ValueError("None of these goals could be read automatically. Please review them by hand.")

        analysis = score_employee(goals, evidence, self.items)
        analysis['documentId'] = str(uuid.uuid4())
        analysis['fileName'] = goal_document.get('fileName', 'Unknown')
        analysis['scoring'] = {
            'method': getattr(self.client, 'method', 'claude'),
            'model': getattr(self.client, 'model', None),
            'rubricVersion': RUBRIC_VERSION,
        }
        analysis['metadata'] = {
            'analysisTimestamp': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
            'goalCount': len(goals),
            'frameworkId': self.framework.get('metadata', {}).get('frameworkId', 'unknown'),
        }
        if context:
            analysis['employeeContext'] = context
        return analysis

    def _employee_context(self, document: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Who the goals belong to, for display and filtering."""
        employee = document.get('employeeMetadata') or {}
        metadata = document.get('metadata') or {}
        find = lambda key: employee.get(key) or metadata.get(key)
        context = {
            'employeeName': find('employeeName'), 'jobTitle': find('jobTitle'),
            'department': find('department'), 'seniorityLevel': find('seniorityLevel'),
            'manager': find('manager'),
        }
        goals = employee.get('goalsWithWeights') or [g for g in document.get('goals') or [] if isinstance(g, dict)]
        if not any(context.values()) and not goals:
            return None
        context['employeeName'] = context['employeeName'] or 'Unknown'
        if goals:
            context['goalsWithWeights'] = goals
        return context

    def analyze_batch(self, goal_documents: List[Dict[str, Any]], max_workers: int = 5) -> List[Dict[str, Any]]:
        """Analyse many people at once, keeping their order. One failure does not stop the rest."""
        if len(goal_documents) > self.MAX_GOAL_DOCUMENTS:
            raise ValueError(f"Maximum {self.MAX_GOAL_DOCUMENTS} documents allowed")

        def safely(document):
            try:
                return self.analyze(document)
            except Exception as e:
                return self._create_error_result(document, str(e))

        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            return list(pool.map(safely, goal_documents))

    def _create_error_result(self, doc: Dict[str, Any], error_msg: str) -> Dict[str, Any]:
        """A placeholder for a document that could not be analysed."""
        return {
            'documentId': str(uuid.uuid4()),
            'fileName': doc.get('fileName', 'Unknown'),
            'error': error_msg,
            'employeeContext': self._employee_context(doc),
            'overallAlignmentScore': 0,
            'overallQualityScore': 0,
            'goals': [],
            'strategicCoverage': {},
            'recommendations': [],
        }

    def get_cascade(self, analyses: List[Dict[str, Any]]) -> Dict[str, Any]:
        """How goals connect to each other and up to the strategy."""
        cascade = build_cascade(self.items, analyses, self.client)
        align_advice(analyses, cascade)
        return cascade

    def get_gap_analysis(self, analyses: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Which KPIs and priorities nobody's goals support, and which goals support nothing."""
        linked = {i for a in analyses for g in a.get('goals', []) for i in g.get('alignedObjectives', [])}
        uncovered: Dict[str, List[str]] = {}
        for item in self.items:
            if item.id not in linked:
                uncovered.setdefault(item.perspective, []).append(item.id)
        covered = sum(1 for i in self.items if i.id in linked)
        return {
            'totalObjectives': len(self.items),
            'coveredObjectives': covered,
            'coveragePercentage': round(100 * covered / len(self.items), 1) if self.items else 0,
            'uncoveredByPerspective': uncovered,
            'orphanedGoals': [
                {'document': a.get('fileName'), 'goalId': g['goalId'], 'goalText': g['goalText'][:100]}
                for a in analyses for g in a.get('goals', []) if g['assessed'] and not g['links']
            ],
        }

    def get_portfolio_summary(self, analyses: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Headline numbers across everyone analysed."""
        valid = [a for a in analyses if 'error' not in a]
        average = lambda key: round(sum(a[key] for a in valid) / len(valid), 1) if valid else 0
        return {
            'totalDocuments': len(analyses),
            'validDocuments': len(valid),
            'averageAlignmentScore': average('overallAlignmentScore'),
            'averageQualityScore': average('overallQualityScore'),
        }
