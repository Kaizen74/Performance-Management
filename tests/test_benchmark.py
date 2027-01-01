"""Tests for the check against two HR raters."""

import io
import sys
from pathlib import Path

import pytest
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))

from fastapi.testclient import TestClient

from analyzers import AlignmentAnalyzer
from main import app
from scoring import BuiltInChecker, strategy_items
from scoring.benchmark import build_rating_sheet, compare, kappa, read_rating_sheet, tool_ratings

FRAMEWORK = {'metadata': {'frameworkId': 'f'}, 'strategicPerspectives': {
    'internalProcess': {'objectives': [{'id': 'P1', 'objective': 'Lost-time injury rate', 'keyMeasures': []}]},
    'financial': {'objectives': [{'id': 'F1', 'objective': 'Revenue growth', 'keyMeasures': []}]},
}}


def analyses():
    """60 different goals: 20 direct, 20 partial, 20 with no link."""
    goals = ([f'Cut lost-time injuries at site {i} from {i + 9} to {i + 2} by 2027' for i in range(20)]
             + [f'Support safety in area {i}' for i in range(20)]
             + [f'Repaint {i + 2} doors' for i in range(20)])
    return [AlignmentAnalyzer(FRAMEWORK, claude_client=BuiltInChecker()).analyze({
        'fileName': 'Private Person_goals', 'extractedText': 'x',
        'employeeMetadata': {'employeeName': 'Private Person', 'goalsWithWeights': [{'goalText': g} for g in goals]},
    })]


@pytest.fixture(scope='module')
def results():
    return analyses()


def rate(results, answer):
    """Fill in a sheet: answer(the app's own rating) -> (link, item, states a result)."""
    book = build_rating_sheet(strategy_items(FRAMEWORK), results)
    tool = tool_ratings(results)
    for row in book['Ratings'].iter_rows(min_row=2):
        for cell, value in zip(row[2:5], answer(tool[row[0].value])):
            cell.value = value
    file = io.BytesIO()
    book.save(file)
    file.seek(0)
    return file


same = lambda t: (t['link'].title(), t['items'][0] if t['items'] else '', 'Yes' if t['result'] else 'No')
opposite = lambda t: ({'direct': 'None', 'partial': 'Partial', 'none': 'Direct'}[t['link']], '', 'No' if t['result'] else 'Yes')


def outcome(results, first, second):
    return compare(read_rating_sheet(rate(results, first)), read_rating_sheet(rate(results, second)), tool_ratings(results))


class TestRatingSheet:
    def test_sheet_is_blind(self, results):
        """Raters must not see names, scores or the app's answers."""
        book = build_rating_sheet(strategy_items(FRAMEWORK), results)
        rows = list(book['Ratings'].iter_rows(min_row=2, values_only=True))
        assert len(rows) == 60
        assert all(not any(row[2:]) for row in rows)
        assert 'Private Person' not in str([list(ws.values) for ws in book])

    def test_order_does_not_give_the_answers_away(self, results):
        tool = tool_ratings(results)
        refs = [r[0] for r in build_rating_sheet(strategy_items(FRAMEWORK), results)['Ratings'].iter_rows(min_row=2, values_only=True)]
        answers = [tool[r]['link'] for r in refs]
        assert answers != sorted(answers) and answers[:3] * 20 != answers

    def test_sheet_covers_all_three_answers_evenly(self, results):
        tool = tool_ratings(results)
        book = build_rating_sheet(strategy_items(FRAMEWORK), results, size=30)
        answers = [tool[r[0]]['link'] for r in book['Ratings'].iter_rows(min_row=2, values_only=True)]
        assert {a: answers.count(a) for a in set(answers)} == {'direct': 10, 'partial': 10, 'none': 10}

    def test_wrong_or_empty_file_is_explained(self, results):
        with pytest.raises(ValueError, match='does not look like a rating sheet'):
            read_rating_sheet(io.BytesIO(b'not a workbook'))
        with pytest.raises(ValueError, match='No ratings were found'):
            read_rating_sheet(rate(results, lambda t: ('', '', '')))


class TestAgreement:
    def test_kappa_against_worked_examples(self):
        assert kappa([0, 1, 2, 0], [0, 1, 2, 0], 3) == 1
        # Cohen's two-answer example: 20 yes/yes, 5 yes/no, 10 no/yes, 15 no/no gives 0.40
        a, b = [1] * 25 + [0] * 25, [1] * 20 + [0] * 5 + [1] * 10 + [0] * 15
        assert kappa(a, b, 2) == 0.4
        # Always giving the same answer says nothing about agreement
        assert kappa([1, 1], [1, 1], 2) is None

    def test_a_near_miss_costs_less_than_a_far_one(self):
        truth = [0, 0, 1, 1, 2, 2]
        assert kappa(truth, [1, 0, 1, 1, 2, 2], 3) > kappa(truth, [2, 0, 1, 1, 2, 2], 3)

    def test_ready_when_everyone_agrees(self, results):
        result = outcome(results, same, same)
        assert result['status'] == 'ready' and result['rated'] == 60 and result['toReview'] == []
        assert result['sameItem'] == {'agreedByRaters': 40, 'appFoundIt': 40}

    def test_not_ready_when_the_app_is_wrong(self, results):
        result = outcome(results, opposite, opposite)
        assert result['status'] == 'not_ready' and result['toReview']

    def test_raters_must_agree_with_each_other_first(self, results):
        assert outcome(results, same, opposite)['status'] == 'raters_disagree'

    def test_too_few_goals_is_never_a_pass(self, results):
        few = dict(list(read_rating_sheet(rate(results, same)).items())[:49])
        assert compare(few, few, tool_ratings(results))['status'] == 'too_few'


class TestThroughTheApp:
    def test_download_rate_upload(self, results, workspace):
        with TestClient(app) as client:
            client.post('/api/reset')
            assert client.get('/api/benchmark/sheet').status_code == 400
            workspace.framework, workspace.analyses = FRAMEWORK, {a['documentId']: a for a in results}
            sheet = client.get('/api/benchmark/sheet')
            assert load_workbook(io.BytesIO(sheet.content)).sheetnames == ['Read first', 'Ratings', 'Strategy']
            files = {'rater_a': ('a.xlsx', rate(results, same)), 'rater_b': ('b.xlsx', rate(results, same))}
            response = client.post('/api/benchmark/compare', files=files)
            assert response.status_code == 200 and response.json()['status'] == 'ready'
            assert client.get('/api/workspace').json()['benchmark']['status'] == 'ready'  # still there after a reload
            wrong = {'rater_a': ('a.xlsx', b'x'), 'rater_b': ('b.xlsx', b'x')}
            assert client.post('/api/benchmark/compare', files=wrong).status_code == 400
            client.post('/api/reset')
