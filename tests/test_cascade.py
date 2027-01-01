"""
Line-of-sight control tests: cases where the right answer is known.

As with the scoring controls, do not loosen one to make a build pass.
"""

import io
import sys
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))

from fastapi.testclient import TestClient

from analyzers import AlignmentAnalyzer
from main import app
from scoring import BuiltInChecker
from scoring.cascade import is_copy

STRATEGY = {'strategicPerspectives': {
    'financial': {'objectives': [
        {'id': 'F1', 'objective': 'Sales growth', 'keyMeasures': ['Grow sales by 6%']},
        {'id': 'F2', 'objective': 'Operating cost per order', 'keyMeasures': []}]},
    'customer': {'objectives': [{'id': 'C1', 'objective': 'Customer satisfaction', 'keyMeasures': []}]},
    'internalProcess': {'objectives': [{'id': 'P1', 'objective': 'Workplace accidents', 'keyMeasures': []}]},
}}


def run(*rows, reader=None):
    """Each row: (person, goal text, {cascade fields}). Returns the cascade, and its goals by person."""
    people = {}
    for person, text, given in rows:
        people.setdefault(person, []).append((text, given))
    analyzer = AlignmentAnalyzer(STRATEGY, claude_client=reader or BuiltInChecker())
    analyses = analyzer.analyze_batch([{
        'fileName': p, 'extractedText': 'x',
        'employeeMetadata': {'employeeName': p, 'manager': next((g['manager'] for _, g in goals if g.get('manager')), None),
                             'goalsWithWeights': [{'goalText': t, 'cascade': g} for t, g in goals]},
    } for p, goals in people.items()])
    cascade = analyzer.get_cascade(analyses)
    return cascade, {g['owner']: g for g in cascade['goals']}


TOP = ('Ana', 'Grow sales by 6% by December 2027', {'code': 'G1', 'parent': 'F1', 'role': 'Own'})


class TestStepsUp:
    def test_translated(self):
        _, goals = run(TOP, ('Ben', 'Grow store sales from $2.0m to $2.2m by December 2027', {'parent': 'G1'}))
        assert goals['Ben']['label'] == 'translated' and goals['Ben']['lineOfSight'] == 'clear'
        assert [s['id'] for s in goals['Ben']['trail']] == ['G1', 'F1']

    def test_copied_down(self):
        _, goals = run(TOP, ('Ben', 'Grow sales by 6% by December 2027.', {'parent': 'g1'}))
        assert goals['Ben']['label'] == 'copied'
        assert goals['Ben']['lineOfSight'] == 'weak'

    def test_same_words_with_an_own_target_is_not_a_copy(self):
        _, goals = run(TOP, ('Ben', 'Grow north region sales by 9% by June 2027', {'parent': 'G1'}))
        assert goals['Ben']['label'] == 'translated'

    @pytest.mark.parametrize('text,copy', [
        ('Cut the product return rate in all stores from 9% to 6% by Q3 2027', True),
        ('Cut the product return rate in all stores from 9% to 6% by Q2 2026', True),   # only the date moved
        ('Cut the product return rate in all stores from 9% to 7% by Q3 2027', False),  # a target of its own
    ])
    def test_a_long_goal_with_its_own_target_is_not_a_copy(self, text, copy):
        """One changed number among many shared words used to be outvoted."""
        assert is_copy(text, 'Cut the product return rate in all stores from 9% to 6% by Q3 2027') is copy

    def test_kpi_owner_may_restate_the_kpi_but_a_contributor_may_not(self):
        _, goals = run(('Ana', 'Grow sales by 6%', {'parent': 'F1', 'role': 'Own'}),
                       ('Ben', 'Sales growth: grow sales by 6%', {'parent': 'F1', 'role': 'Contribute'}))
        assert goals['Ana']['label'] == 'translated' and goals['Ben']['label'] == 'copied'

    @pytest.mark.parametrize('text', [
        'Repaint 2 office doors by December 2027',            # shares only the date with the goal above
        'Cut workplace accidents from 9 to 5 by December 2027',  # a good goal, but for something else
        'Support sales',                                      # right area, no result
    ])
    def test_naming_a_parent_is_not_enough(self, text):
        """Anyone can type "G1". The words have to show it."""
        _, goals = run(TOP, ('Ben', text, {'parent': 'G1'}))
        assert goals['Ben']['label'] == 'drifted' and goals['Ben']['lineOfSight'] == 'weak'

    def test_an_explanation_counts_only_if_it_is_about_the_goal_above(self):
        text = 'Answer 95% of questions within 5 minutes by June 2027'
        _, good = run(TOP, ('Ben', text, {'parent': 'G1', 'because': 'faster answers turn more visits into sales'}))
        _, empty = run(TOP, ('Ben', text, {'parent': 'G1', 'because': 'it is important to the company'}))
        assert good['Ben']['label'] == 'translated' and good['Ben']['explainedByOwner'] is True
        assert empty['Ben']['label'] == 'drifted'

    def test_every_proof_is_word_for_word(self):
        cascade, _ = run(TOP, ('Ben', 'Grow store sales from $2.0m to $2.2m by December 2027', {'parent': 'G1'}))
        for goal in cascade['goals']:
            assert goal['proof']['goalQuote'].lower() in goal['text'].lower()
            above = goal['parent']['text'] + ' Grow sales by 6%'
            assert goal['proof']['parentQuote'].lower() in above.lower()

    def test_unlinked(self):
        _, goals = run(('Ben', 'Repaint 2 office doors', {}))
        assert (goals['Ben']['label'], goals['Ben']['lineOfSight']) == ('unlinked', 'broken')

    def test_one_weak_step_weakens_everything_below_it(self):
        _, goals = run(TOP, ('Ben', 'Support sales', {'code': 'G2', 'parent': 'G1'}),
                       ('Cai', 'Raise online sales from $1m to $2m by June 2027', {'parent': 'G2'}))
        assert goals['Cai']['label'] == 'translated' and goals['Cai']['lineOfSight'] == 'weak'

    def test_trail_that_stops_short_is_broken(self):
        _, goals = run(('Ana', 'Repaint 2 office doors', {'code': 'G1'}),
                       ('Ben', 'Repaint 1 office door by June 2027', {'parent': 'G1'}))
        assert goals['Ben']['lineOfSight'] == 'broken'


class TestMistakesInTheFile:
    @pytest.mark.parametrize('rows,words', [
        ([('Ben', 'Raise sales by 5%', {'parent': 'G9'})], 'no goal or KPI has that ID'),
        ([('Ben', 'Raise sales by 5%', {'code': 'G1', 'parent': 'G1'})], 'Supports itself'),
        ([TOP, ('Ben', 'Raise sales by 5%', {'code': 'G1'})], 'share the ID'),
        ([('Ben', 'Raise sales by 5%', {'code': 'F1'})], 'both a goal ID and a KPI ID'),
        ([('Ben', 'Raise sales by 5%', {'role': 'Boss'})], 'not a role the app knows'),
        ([('Ben', 'Raise sales by 5%', {'worksWith': 'Zed'})], 'not in this file'),
    ])
    def test_each_is_reported(self, rows, words):
        cascade, _ = run(*rows)
        assert any(words in i['text'] for i in cascade['issues'])

    def test_goals_that_support_each_other_do_not_reach_the_strategy(self):
        cascade, goals = run(('Ana', 'Raise sales by 5%', {'code': 'G1', 'parent': 'G2'}),
                             ('Ben', 'Raise store sales by 9%', {'code': 'G2', 'parent': 'G1'}))
        assert {g['lineOfSight'] for g in goals.values()} == {'broken'}
        assert sum('further up, supports this one' in i['text'] for i in cascade['issues']) == 2

    def test_a_parent_can_be_named_by_its_text(self):
        _, goals = run(TOP, ('Ben', 'Raise store sales by 9%', {'parent': TOP[1]}))
        assert goals['Ben']['parent']['id'] == 'G1'


class TestOwners:
    def status(self, *rows):
        return {k['id']: k for k in run(*rows)[0]['kpis']}

    def test_one_owner_several_owners_none(self):
        kpis = self.status(
            TOP, ('Ben', 'Raise store sales by 9%', {'parent': 'G1', 'role': 'Own'}),
            ('Cai', 'Cut cost per order by 5%', {'parent': 'F2', 'role': 'Own'}),
            ('Dee', 'Cut order cost by 7%', {'parent': 'F2', 'role': 'Owner'}),
            ('Eve', 'Raise customer satisfaction to 85', {'parent': 'C1', 'role': 'C'}))
        assert (kpis['F1']['status'], kpis['F1']['owners'], kpis['F1']['contributors']) == ('owned', ['Ana'], ['Ben'])
        assert kpis['F2']['status'] == 'several_owners'
        assert kpis['C1']['status'] == 'no_owner'
        assert kpis['P1']['status'] == 'untouched'

    def test_watching_is_not_owning(self):
        kpis = self.status(('Ana', 'Track sales growth monthly', {'parent': 'F1', 'role': 'Monitor'}))
        assert (kpis['F1']['status'], kpis['F1']['monitors']) == ('no_owner', ['Ana'])

    def test_no_claim_about_owners_when_roles_were_not_recorded(self):
        assert self.status(('Ana', 'Grow sales by 6%', {}))['F1']['status'] == 'role_not_recorded'


class TestSharedWork:
    def pairs(self, *rows):
        return [(p['from'], p['to'], p['status']) for p in run(*rows)[0]['partnerships']]

    def test_one_side_is_not_enough(self):
        """Marking everything as shared with everyone used to raise a score."""
        ana = ('Ana', 'Grow sales by 6%', {'worksWith': 'ben'})
        assert self.pairs(ana, ('Ben', 'Raise store sales by 9%', {})) == [('Ana', 'Ben', 'one_sided')]
        assert self.pairs(ana, ('Ben', 'Raise store sales by 9%', {'worksWith': 'Ana; Ben'})) == [('Ana', 'Ben', 'confirmed')]


class TestGuardrails:
    def advice(self, *rows):
        return run(*rows)[1]['Ana']['guardrailAdvice']

    def test_risky_target_gets_advice_that_names_a_real_kpi(self):
        assert 'P1 (Workplace accidents)' in self.advice(('Ana', 'Cut cost per order from $14 to $12 by June 2027', {}))

    def test_no_advice_when_covered_or_not_risky(self):
        cost = 'Cut cost per order from $14 to $12 by June 2027'
        assert self.advice(('Ana', cost, {'guardrail': 'Returns stay below 6%'})) is None
        assert self.advice(('Ana', cost, {}), ('Ana', 'Cut workplace accidents from 9 to 5 by June 2027', {})) is None
        assert self.advice(('Ana', 'Raise customer satisfaction from 78 to 85 by June 2027', {})) is None


class TestItStaysSeparateFromScores:
    def test_cascade_columns_never_change_a_score(self):
        """Otherwise typing the right ID would be a way to raise your score."""
        text = 'Repaint 2 office doors'
        score = lambda given: {k: v for k, v in AlignmentAnalyzer(STRATEGY, claude_client=BuiltInChecker()).analyze({
            'fileName': 'x', 'extractedText': 'x', 'employeeMetadata': {'goalsWithWeights': [{'goalText': text, 'cascade': given}]},
        }).items() if k.startswith('overall') or k == 'coherenceIndex'}
        assert score({}) == score({'parent': 'F1', 'role': 'Own', 'because': 'sales will grow', 'worksWith': 'Ben'})

    def test_reader_failure_keeps_the_results(self):
        class Breaks(BuiltInChecker):
            def read_goals(self, items, goals):
                if any(g.get('claimed') for g in goals):
                    raise RuntimeError('Anthropic is busy.')
                return super().read_goals(items, goals)

        cascade, goals = run(TOP, reader=Breaks())
        assert 'Anthropic is busy' in cascade['problem'] and goals['Ana']['label'] == 'not_checked'

    def test_no_names_are_sent_with_a_step(self):
        seen = []

        class Recorder(BuiltInChecker):
            def read_goals(self, items, goals):
                seen.append(str([(i.text, i.keywords) for i in items]) + str([g['goalText'] for g in goals]))
                return super().read_goals(items, goals)

        run(TOP, ('Benjamin', 'Raise store sales by 9%', {'parent': 'G1', 'worksWith': 'Ana', 'manager': 'Ana'}), reader=Recorder())
        assert 'Benjamin' not in str(seen) and 'Ana' not in str(seen)


class TestThroughTheApp:
    @pytest.fixture()
    def client(self):
        with TestClient(app) as client:
            client.post('/api/reset')
            client.post('/api/upload/strategy', files={'file': ('s.xlsx', client.get('/api/templates/strategy?example=true').content)})
            client.post('/api/analyze/strategy', json={'api_key': ''})
            yield client
            client.post('/api/reset')

    def analyse(self, client, name, content):
        assert client.post('/api/upload/goals-table', files={'file': (name, content)}).status_code == 200
        response = client.post('/api/analyze/goals', json={'api_key': ''})
        assert response.status_code == 200, response.text
        return response.json()

    PLAIN = ('Employee Name,Goal,Weight\n'
             'Ana,Grow company sales by 6% by December 2027,100\n'
             'Ben,Cut the product return rate from 9% to 6% by December 2027,60\nBen,Repaint 2 office doors,40\n')

    def test_a_file_without_the_new_columns_still_works(self, client):
        cascade = self.analyse(client, 'g.csv', self.PLAIN.encode())['cascade']
        assert cascade['recorded'] == {'parents': False, 'roles': False, 'partners': False}
        assert [(g['owner'], g['label'], g['kpi']) for g in cascade['goals']] == [
            ('Ana', 'translated', 'F1'), ('Ben', 'translated', 'P1'), ('Ben', 'unlinked', None)]

    def test_round_trip(self, client):
        """Plain export in, template out with IDs and likely KPIs, completed, back in."""
        before = self.analyse(client, 'g.csv', self.PLAIN.encode())
        book = load_workbook(io.BytesIO(client.get('/api/cascade/workbook').content))
        sheet = book['Goals']
        rows = [[c.value for c in row[:9]] for row in sheet.iter_rows(min_row=2, max_row=4)]
        assert [(r[0], r[6], r[8]) for r in rows] == [('Ana', 101, 'F1'), ('Ben', 102, 'P1'), ('Ben', 103, None)]
        for row, (role, partner) in zip(range(2, 4), (('Own', 'Ben'), ('Own', 'Ana'))):
            sheet.cell(row, 10).value, sheet.cell(row, 11).value = role, partner
        file = io.BytesIO()
        book.save(file)
        after = self.analyse(client, 'goals_to_complete.xlsx', file.getvalue())
        assert after['cascade']['summary']['kpisWithOneOwner'] == 2
        assert after['cascade']['summary']['confirmedPartnerships'] == 1
        scores = lambda d: [(a['overallAlignmentScore'], a['overallQualityScore']) for a in d['analyses']]
        assert scores(before) == scores(after)

    def test_codes_with_leading_zeros_survive_the_round_trip(self, client):
        self.analyse(client, 'g.xlsx', self.zeros())
        sheet = load_workbook(io.BytesIO(client.get('/api/cascade/workbook').content))['Goals']
        assert sheet['A2'].value == '007'

    def zeros(self):
        book = Workbook()
        book.active.append(['Employee Name', 'Goal'])
        book.active.append(['007', 'Grow company sales by 6% by December 2027'])
        file = io.BytesIO()
        book.save(file)
        return file.getvalue()

    def test_goal_id_columns_do_not_confuse_the_reader(self, client):
        """ "Goal ID" looks like both a goal and an employee ID. Numbers must not turn into 7.0."""
        csv = ('Goal ID,Employee Name,Manager Name,Goal,Supports\n'
               '7,Ana,,Grow company sales by 6% by December 2027,F1\n,Ben,Ana,Grow store sales by 9% by June 2027,7\n')
        data = self.analyse(client, 'g.csv', csv.encode())
        assert [a['employeeContext']['employeeName'] for a in data['analyses']] == ['Ana', 'Ben']
        assert data['analyses'][1]['goals'][0]['goalText'] == 'Grow store sales by 9% by June 2027'
        assert data['cascade']['goals'][1]['parent']['owner'] == 'Ana'
        assert data['cascade']['goals'][1]['manager'] == 'Ana'

    def test_advice_agrees_with_the_line_of_sight(self, client):
        """One screen said a goal reached the strategy, and then suggested dropping it."""
        data = self.analyse(client, 'g.xlsx', client.get('/api/templates/goals?example=true').content)
        person = next(a for a in data['analyses'] if a['employeeContext']['employeeName'] == 'E006')
        goal = next(g for g in person['goals'] if g['cascade']['code'] == '107')
        assert goal['alignmentScore'] == 0  # the score still rests on the goal's own words
        assert goal['reachesUnsaid'] == 'C1' and 'how it helps C1' in goal['gaps'][0]
        assert person['recommendations'] == ['G2: say in the goal itself how it helps C1.']
        unlinked = next(g for a in data['analyses'] for g in a['goals'] if g['cascade'].get('code') == '111')
        assert unlinked['reachesUnsaid'] is None and 'question whether it is needed' in unlinked['gaps'][0]

    def test_suggested_wording_uses_the_reason_given_and_reaches_the_pdf(self, client):
        """The PDF looked only at the first five people, so a sixth person's suggestions were lost."""
        data = self.analyse(client, 'g.xlsx', client.get('/api/templates/goals?example=true').content)
        person = next(a for a in data['analyses'] if a['employeeContext']['employeeName'] == 'E006')
        assert person is data['analyses'][5]
        reply = client.post(f"/api/recommendations/{person['documentId']}", json={'api_key': ''}).json()
        rec = reply['recommendations'][0]
        assert rec['suggestedWording'].endswith('because quick answers are what shoppers rate highest in the satisfaction score')
        assert [l['itemId'] for l in rec['links']] == ['C1']
        assert not any('still worth doing' in q for q in rec['questions'])
        import pdfplumber
        with pdfplumber.open(io.BytesIO(client.post('/api/export/pdf').content)) as pdf:
            text = ' '.join(' '.join((p.extract_text() or '') for p in pdf.pages).split())
        assert 'because quick answers are what shoppers rate highest' in text

    def test_reports_carry_the_line_of_sight(self, client):
        self.analyse(client, 'g.xlsx', client.get('/api/templates/goals?example=true').content)
        book = load_workbook(io.BytesIO(client.post('/api/export/excel').content))
        rows = {r[0]: r for r in book['Line of Sight'].iter_rows(min_row=2, values_only=True)}
        assert rows['106'][6] == 'Copied down' and rows['107'][9] == '104 (E001) > 102 (E005) > C1'
        assert {r[0]: r[3] for r in book['KPI Owners'].iter_rows(min_row=2, values_only=True)}['P2'] == 'No owner'
        import pdfplumber
        with pdfplumber.open(io.BytesIO(client.post('/api/export/pdf').content)) as pdf:
            text = ' '.join((p.extract_text() or '') for p in pdf.pages)
        assert '8 of 12 goals reach a KPI or priority' in text and 'E002 has not listed E004 in return' in text
