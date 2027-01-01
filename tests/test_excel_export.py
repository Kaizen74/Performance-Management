"""
Test Suite for Excel Export Engine (Milestone 6)
Tests Excel workbook generation from analysis results.
"""

import os
import sys
import pytest
import tempfile
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))

from analyzers import AlignmentAnalyzer, BuiltInAdviser, GoalRecommendationEngine
from scoring import BuiltInChecker
from exports.excel_export_engine import ExcelExportEngine, generate_excel_export
from exports.pdf_export_engine import PDFExportEngine, generate_pdf_export


# Mock strategic framework
MOCK_FRAMEWORK = {
    "organizationalPurpose": {
        "vision": "To be the leading sustainable logistics provider in Asia-Pacific by 2030",
        "mission": "We deliver excellence through innovation",
        "values": ["Innovation", "Sustainability", "Excellence"]
    },
    "strategicPerspectives": {
        "financial": {
            "objectives": [
                {"id": "F1", "objective": "Revenue growth 12%", "keyMeasures": ["Revenue"]},
                {"id": "F2", "objective": "Cost reduction 15%", "keyMeasures": ["Cost"]}
            ]
        },
        "customer": {
            "objectives": [
                {"id": "C1", "objective": "NPS > 70", "keyMeasures": ["NPS"]},
                {"id": "C2", "objective": "On-time delivery 95%", "keyMeasures": ["Delivery"]}
            ]
        },
        "internalProcess": {
            "objectives": [
                {"id": "P1", "objective": "AI route optimization", "keyMeasures": ["Efficiency"]},
                {"id": "P2", "objective": "Carbon neutrality 2028", "keyMeasures": ["Emissions"]},
                {"id": "P3", "objective": "Operational efficiency", "keyMeasures": ["Cost per unit"]}
            ]
        },
        "learningGrowth": {
            "objectives": [
                {"id": "L1", "objective": "Digital capabilities", "keyMeasures": ["Skills"]},
                {"id": "L2", "objective": "Employee engagement 80%", "keyMeasures": ["Engagement"]}
            ]
        }
    },
    "keyPerformanceRequirements": [
        {"id": "KPR1", "requirement": "Drive digital transformation", "priority": "critical", "linkedObjectiveIds": ["P1", "L1"]}
    ],
    "metadata": {
        "frameworkId": "test-framework-001"
    }
}


GOALS = [
    "Reduce cost per unit by 15% by Q4 2027",
    "Attend 5 customer meetings",
    "Raise NPS from 62 to 70 by December 2027",
    "Repaint 2 office doors",
]


def generate_mock_analysis_results(count: int = 5):
    """Real analyses of made-up goals, so these tests break if the exports and the scoring drift apart.

    Seniority values match the canonical set emitted by
    GoalsTableProcessor._infer_seniority, plus one blank to exercise the
    'seniority not stated' bucket.
    """
    seniority_levels = [
        'senior management',
        'team leader',
        'individual contributor',
        '',  # no seniority recorded in the source upload
        'team leader',
    ]
    documents = [{
        'fileName': f'employee_{i + 1}_goals.docx',
        'extractedText': 'goals',
        'employeeMetadata': {
            'employeeName': f'Employee {i + 1}', 'jobTitle': f'Manager Level {i + 1}',
            'department': 'Operations', 'seniorityLevel': seniority_levels[i % len(seniority_levels)],
            'goalsWithWeights': [{'goalText': GOALS[(i + j) % 4]} for j in range(3)],
        },
    } for i in range(count)]
    return AlignmentAnalyzer(MOCK_FRAMEWORK, claude_client=BuiltInChecker()).analyze_batch(documents)


def generate_mock_recommendations(results):
    """Suggestions for those analyses, keyed by document."""
    engine = GoalRecommendationEngine(claude_client=BuiltInAdviser())
    return {r['documentId']: engine.generate_recommendations(MOCK_FRAMEWORK, r) for r in results}


class TestExcelExportEngine:
    """Test cases for the ExcelExportEngine class."""

    def test_engine_initialization(self):
        """Test engine initializes correctly."""
        results = generate_mock_analysis_results(3)
        engine = ExcelExportEngine(MOCK_FRAMEWORK, results)

        assert engine.framework == MOCK_FRAMEWORK
        assert len(engine.results) == 3
        assert engine.wb is not None

    def test_generate_workbook_creates_file(self):
        """Test workbook generation creates file."""
        results = generate_mock_analysis_results(5)
        engine = ExcelExportEngine(MOCK_FRAMEWORK, results)

        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp:
            output_path = tmp.name

        try:
            result_path = engine.generate_workbook(output_path)
            assert os.path.exists(result_path)
            assert result_path == output_path
            # Check file size is reasonable (not empty)
            assert os.path.getsize(result_path) > 1000
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_workbook_has_required_sheets(self):
        """Test workbook contains all required sheets."""
        from openpyxl import load_workbook

        results = generate_mock_analysis_results(5)
        engine = ExcelExportEngine(MOCK_FRAMEWORK, results)

        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp:
            output_path = tmp.name

        try:
            engine.generate_workbook(output_path)
            wb = load_workbook(output_path)

            expected_sheets = [
                "Executive Summary",
                "Employee Details",
                "Alignment Matrix",
                "Recommendations",
                "Gap Analysis",
                "Goal Evidence"
            ]

            for sheet_name in expected_sheets:
                assert sheet_name in wb.sheetnames, f"Missing sheet: {sheet_name}"
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_employee_details_has_correct_columns(self):
        """Test Employee Details sheet has correct structure."""
        from openpyxl import load_workbook

        results = generate_mock_analysis_results(5)
        engine = ExcelExportEngine(MOCK_FRAMEWORK, results)

        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp:
            output_path = tmp.name

        try:
            engine.generate_workbook(output_path)
            wb = load_workbook(output_path)
            ws = wb["Employee Details"]

            # Check header row
            assert ws['A1'].value == "Employee Name"
            assert ws['E1'].value == "Alignment Score"
            assert ws['J1'].value == "Tier"
            assert ws['O1'].value == "Proposed Adjustment 1"
            assert ws['F1'].value == "Goal Quality Score"
            # Predicted scores were invented, so the column is gone
            assert not any('Projected' in str(c.value) for c in ws[1])
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_employee_details_row_count(self):
        """Test Employee Details has correct number of rows."""
        from openpyxl import load_workbook

        num_employees = 10
        results = generate_mock_analysis_results(num_employees)
        engine = ExcelExportEngine(MOCK_FRAMEWORK, results)

        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp:
            output_path = tmp.name

        try:
            engine.generate_workbook(output_path)
            wb = load_workbook(output_path)
            ws = wb["Employee Details"]

            # Should have header + num_employees rows
            assert ws.max_row == num_employees + 1
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_alignment_matrix_structure(self):
        """Test Alignment Matrix has correct structure."""
        from openpyxl import load_workbook

        results = generate_mock_analysis_results(3)
        engine = ExcelExportEngine(MOCK_FRAMEWORK, results)

        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp:
            output_path = tmp.name

        try:
            engine.generate_workbook(output_path)
            wb = load_workbook(output_path)
            ws = wb["Alignment Matrix"]

            # Check title exists
            assert "Alignment Matrix" in str(ws['A1'].value)

            # Check headers exist
            assert ws['A3'].value == "Perspective"
            assert ws['B3'].value == "Strategic Objective"
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_gap_analysis_content(self):
        """Test Gap Analysis sheet content."""
        from openpyxl import load_workbook

        results = generate_mock_analysis_results(5)
        engine = ExcelExportEngine(MOCK_FRAMEWORK, results)

        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp:
            output_path = tmp.name

        try:
            engine.generate_workbook(output_path)
            wb = load_workbook(output_path)
            ws = wb["Gap Analysis"]

            # Check title
            assert "Gap Analysis" in str(ws['A1'].value)

            # Check headers
            assert ws['A3'].value == "Objective ID"
            assert ws['F3'].value == "Gap Status"
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_recommendations_with_data(self):
        """Test Recommendations sheet with recommendation data."""
        from openpyxl import load_workbook

        results = generate_mock_analysis_results(3)
        recommendations = generate_mock_recommendations(results)
        engine = ExcelExportEngine(MOCK_FRAMEWORK, results, recommendations)

        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp:
            output_path = tmp.name

        try:
            engine.generate_workbook(output_path)
            wb = load_workbook(output_path)
            ws = wb["Recommendations"]

            # Check headers
            assert ws['A1'].value == "Employee Name"
            assert ws['D1'].value == "Original Goal"
            assert ws['F1'].value.startswith("Suggested Wording")

            expected = sum(len(r['recommendations']) for r in recommendations.values())
            assert expected > 0
            assert ws.max_row == expected + 1
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_executive_summary_formulas(self):
        """Test Executive Summary uses formulas not hardcoded values."""
        from openpyxl import load_workbook

        results = generate_mock_analysis_results(5)
        engine = ExcelExportEngine(MOCK_FRAMEWORK, results)

        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp:
            output_path = tmp.name

        try:
            engine.generate_workbook(output_path)
            wb = load_workbook(output_path)
            ws = wb["Executive Summary"]

            # Check that average scores use formulas
            avg_alignment_cell = ws['B5']
            assert avg_alignment_cell.value is not None
            if isinstance(avg_alignment_cell.value, str):
                assert "AVERAGE" in avg_alignment_cell.value
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_score_color_formatting(self):
        """Test score cells have color formatting."""
        from openpyxl import load_workbook

        results = generate_mock_analysis_results(5)
        # Set varied scores to test color logic
        results[0]['overallAlignmentScore'] = 85  # High - green
        results[1]['overallAlignmentScore'] = 65  # Moderate - yellow
        results[2]['overallAlignmentScore'] = 35  # Low - red

        engine = ExcelExportEngine(MOCK_FRAMEWORK, results)

        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp:
            output_path = tmp.name

        try:
            engine.generate_workbook(output_path)
            wb = load_workbook(output_path)
            ws = wb["Employee Details"]

            # Check that cells have fills applied (not checking specific colors)
            high_score_cell = ws['E2']  # First employee alignment score
            assert high_score_cell.fill is not None
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_convenience_function(self):
        """Test generate_excel_export convenience function."""
        results = generate_mock_analysis_results(3)

        output_path = generate_excel_export(MOCK_FRAMEWORK, results)

        try:
            assert os.path.exists(output_path)
            assert output_path.endswith('.xlsx')
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_empty_results(self):
        """Test export with empty results."""
        engine = ExcelExportEngine(MOCK_FRAMEWORK, [])

        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp:
            output_path = tmp.name

        try:
            result_path = engine.generate_workbook(output_path)
            assert os.path.exists(result_path)
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_error_results_handling(self):
        """Test export handles error results gracefully."""
        results = generate_mock_analysis_results(3)
        results.append({
            "documentId": "error-doc",
            "fileName": "failed_doc.docx",
            "error": "Processing failed"
        })

        engine = ExcelExportEngine(MOCK_FRAMEWORK, results)

        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp:
            output_path = tmp.name

        try:
            result_path = engine.generate_workbook(output_path)
            assert os.path.exists(result_path)
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)


class TestExportContent:
    """What the reports say has to match what was scored."""

    def _workbook(self, results):
        from openpyxl import load_workbook
        path = generate_excel_export(MOCK_FRAMEWORK, results, generate_mock_recommendations(results))
        try:
            return load_workbook(path)
        finally:
            os.unlink(path)

    def _pdf_text(self, results, recommendations=None):
        import pdfplumber
        path = generate_pdf_export(MOCK_FRAMEWORK, results, recommendations)
        try:
            with pdfplumber.open(path) as pdf:
                return '\n'.join(page.extract_text() or '' for page in pdf.pages)
        finally:
            os.unlink(path)

    def test_evidence_sheet_lists_every_goal_with_its_quotes(self):
        results = generate_mock_analysis_results(4)
        rows = list(self._workbook(results)['Goal Evidence'].iter_rows(min_row=2, values_only=True))
        goals = [g for r in results for g in r['goals']]
        assert [r[1] for r in rows] == [g['goalText'] for g in goals]
        for row, goal in zip(rows, goals):
            if goal['links']:
                assert row[3] in ('Direct', 'Partial')
                assert row[5] == goal['links'][0]['goalQuote']
                assert row[6] == goal['links'][0]['strategyQuote']
            else:
                assert row[3] == 'No link found'

    def test_text_starting_with_equals_is_not_a_formula(self):
        results = generate_mock_analysis_results(1)
        results[0]['goals'][0]['goalText'] = '=1+1'
        cell = self._workbook(results)['Goal Evidence']['B2']
        assert cell.value == '=1+1' and cell.data_type == 's'

    def test_coverage_counts_each_kpi_once(self):
        """Five people on one KPI is still one KPI covered."""
        results = generate_mock_analysis_results(5)
        linked = {i for r in results for g in r['goals'] for i in g['alignedObjectives']}
        stats = ExcelExportEngine(MOCK_FRAMEWORK, results)._calculate_perspective_coverage()
        assert sum(covered for covered, _ in stats.values()) == len(linked)
        assert sum(total for _, total in stats.values()) == 9

    def test_both_reports_say_how_scores_were_made_and_what_they_are_not(self):
        results = generate_mock_analysis_results(3)
        summary = self._workbook(results)['Executive Summary']
        sheet_text = ' '.join(str(c.value) for row in summary for c in row if c.value)
        pdf_text = ' '.join(self._pdf_text(results).split())
        for text in (sheet_text, pdf_text):
            assert 'built-in checker' in text
            assert 'should not be used for ratings, pay or promotion' in text

    def test_pdf_prints_special_characters(self):
        """An "&" or "<" in a name or goal used to be read as formatting."""
        results = generate_mock_analysis_results(2)
        results[1]['employeeContext']['employeeName'] = 'A & B <Ops>'
        text = self._pdf_text(results, generate_mock_recommendations(results))
        assert 'A & B <Ops>' in text

    def test_pdf_has_no_predicted_scores(self):
        results = generate_mock_analysis_results(3)
        text = self._pdf_text(results, generate_mock_recommendations(results)).lower()
        assert 'projected' not in text and 'impact' not in text


class TestPDFExportEngine:
    """Test cases for the PDFExportEngine class."""

    def test_engine_initialization(self):
        """Test PDF engine initializes correctly."""
        results = generate_mock_analysis_results(3)
        engine = PDFExportEngine(MOCK_FRAMEWORK, results)

        assert engine.framework == MOCK_FRAMEWORK
        assert len(engine.results) == 3

    def test_generate_report_creates_file(self):
        """Test PDF report generation creates file."""
        results = generate_mock_analysis_results(5)
        engine = PDFExportEngine(MOCK_FRAMEWORK, results)

        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            output_path = tmp.name

        try:
            result_path = engine.generate_report(output_path)
            assert os.path.exists(result_path)
            assert result_path == output_path
            # Check file size is reasonable
            assert os.path.getsize(result_path) > 1000
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_convenience_function(self):
        """Test generate_pdf_export convenience function."""
        results = generate_mock_analysis_results(3)

        output_path = generate_pdf_export(MOCK_FRAMEWORK, results)

        try:
            assert os.path.exists(output_path)
            assert output_path.endswith('.pdf')
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_empty_results(self):
        """Test PDF export with empty results."""
        engine = PDFExportEngine(MOCK_FRAMEWORK, [])

        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            output_path = tmp.name

        try:
            result_path = engine.generate_report(output_path)
            assert os.path.exists(result_path)
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_with_recommendations(self):
        """Test PDF export with recommendations."""
        results = generate_mock_analysis_results(3)
        recommendations = generate_mock_recommendations(results)
        engine = PDFExportEngine(MOCK_FRAMEWORK, results, recommendations)

        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            output_path = tmp.name

        try:
            result_path = engine.generate_report(output_path)
            assert os.path.exists(result_path)
            # File with recommendations should be larger
            assert os.path.getsize(result_path) > 2000
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_portfolio_strategic_analysis_section(self):
        """Test PDF export includes portfolio strategic analysis with coherence data."""
        results = generate_mock_analysis_results(5)
        engine = PDFExportEngine(MOCK_FRAMEWORK, results)

        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            output_path = tmp.name

        try:
            result_path = engine.generate_report(output_path)
            assert os.path.exists(result_path)
            # File with portfolio strategic analysis should be larger than basic PDF
            # (more pages with coherence data)
            assert os.path.getsize(result_path) > 5000
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_portfolio_strategic_analysis_with_varied_quadrants(self):
        """Test portfolio strategic analysis handles various quadrant distributions."""
        results = generate_mock_analysis_results(5)
        # Modify coherence data for varied distribution
        results[0]['coherenceIndex']['quadrantDistribution'] = {
            'Strategic Driver': 3,
            'Busy Work Trap': 1,
            'Rogue Project': 0,
            'Distraction': 0
        }
        results[1]['coherenceIndex']['quadrantDistribution'] = {
            'Strategic Driver': 1,
            'Busy Work Trap': 2,
            'Rogue Project': 1,
            'Distraction': 1
        }
        engine = PDFExportEngine(MOCK_FRAMEWORK, results)

        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            output_path = tmp.name

        try:
            result_path = engine.generate_report(output_path)
            assert os.path.exists(result_path)
            assert os.path.getsize(result_path) > 5000
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_portfolio_strategic_analysis_skipped_without_coherence(self):
        """Test portfolio strategic analysis is skipped when no coherence data exists."""
        results = generate_mock_analysis_results(3)
        # Remove coherence data from all results
        for result in results:
            if 'coherenceIndex' in result:
                del result['coherenceIndex']

        engine = PDFExportEngine(MOCK_FRAMEWORK, results)

        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            output_path = tmp.name

        try:
            result_path = engine.generate_report(output_path)
            assert os.path.exists(result_path)
            # Should still generate successfully, just without the section
            assert os.path.getsize(result_path) > 1000
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)


class TestExportIntegration:
    """Integration tests for export functionality."""

    def test_full_export_workflow(self):
        """Test complete export workflow with both formats."""
        results = generate_mock_analysis_results(5)
        recommendations = generate_mock_recommendations(results)

        # Generate Excel
        excel_path = generate_excel_export(MOCK_FRAMEWORK, results, recommendations)

        # Generate PDF
        pdf_path = generate_pdf_export(MOCK_FRAMEWORK, results, recommendations)

        try:
            assert os.path.exists(excel_path)
            assert os.path.exists(pdf_path)

            # Both files should have content
            assert os.path.getsize(excel_path) > 0
            assert os.path.getsize(pdf_path) > 0
        finally:
            for path in [excel_path, pdf_path]:
                if os.path.exists(path):
                    os.unlink(path)

    def test_large_dataset_export(self):
        """Test export with maximum allowed documents (15)."""
        results = generate_mock_analysis_results(15)

        excel_path = generate_excel_export(MOCK_FRAMEWORK, results)

        try:
            from openpyxl import load_workbook
            wb = load_workbook(excel_path)
            ws = wb["Employee Details"]

            # Should have 15 employees + header
            assert ws.max_row == 16
        finally:
            if os.path.exists(excel_path):
                os.unlink(excel_path)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])


class TestSeniorityReconciliation:
    """Seniority buckets must reconcile with the dashboard filter.

    The frontend (frontend/src/lib/seniority.ts) buckets every analysis into
    exactly one of four groups. This export must do the same, or the same
    upload shows different headcounts in the dashboard and the workbook.
    """

    def setup_method(self):
        self.results = generate_mock_analysis_results(5)
        self.engine = ExcelExportEngine(MOCK_FRAMEWORK, self.results, {})

    def test_canonical_buckets_used(self):
        stats = self.engine._calculate_seniority_stats()
        assert set(stats.keys()) == {
            'senior management',
            'team leader',
            'individual contributor',
            'seniority not stated',
        }

    def test_every_valid_result_counted_exactly_once(self):
        """No employee is dropped and none is double-counted."""
        stats = self.engine._calculate_seniority_stats()
        total_bucketed = sum(s['count'] for s in stats.values())
        valid_results = [r for r in self.results if 'error' not in r]
        assert total_bucketed == len(valid_results)

    def test_blank_seniority_lands_in_not_stated(self):
        """A blank seniority is reported, not silently dropped or counted as IC."""
        stats = self.engine._calculate_seniority_stats()
        # Fixture index 3 has an empty seniority value
        assert stats['seniority not stated']['count'] == 1
        assert stats['individual contributor']['count'] == 1

    def test_error_results_excluded_from_all_buckets(self):
        results = generate_mock_analysis_results(3)
        results.append({'fileName': 'broken.docx', 'error': 'parse failed'})
        engine = ExcelExportEngine(MOCK_FRAMEWORK, results, {})
        stats = engine._calculate_seniority_stats()
        assert sum(s['count'] for s in stats.values()) == 3
