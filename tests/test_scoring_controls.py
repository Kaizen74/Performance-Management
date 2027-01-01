"""
Scoring control tests.

Like control samples in a lab, these are cases where the right answer is
already known. Every release must pass them. If one fails, the scores cannot be
trusted, whatever else works. Do not loosen one to make a build pass.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))

from analyzers import AlignmentAnalyzer, BuiltInStrategyReader, StrategySynthesizer
from scoring import BuiltInChecker, split_goals, strategy_items, verify_evidence
from scoring.goals import split_cell


def framework(*rows):
    """A strategy from (id, perspective, text) rows."""
    perspectives = {p: {'objectives': []} for p in ('financial', 'customer', 'internalProcess', 'learningGrowth')}
    for code, perspective, text in rows:
        perspectives[perspective]['objectives'].append({'id': code, 'objective': text, 'keyMeasures': []})
    return {'strategicPerspectives': perspectives}


RETAILER = framework(
    ('F1', 'financial', 'Grow revenue by 8% by March 2028'),
    ('C1', 'customer', 'On-time delivery of 95%'),
    ('P1', 'internalProcess', 'Lost-time injury rate below 0.8'),
    ('P2', 'internalProcess', 'Average waiting time of 4 minutes'),
    ('L1', 'learningGrowth', 'Key role succession cover of 80%'),
)
BAKERY = framework(
    ('F1', 'financial', 'Sell 5,000 sourdough loaves a week'),
    ('C1', 'customer', 'Open a second cafe with outdoor seating'),
    ('P1', 'internalProcess', 'Bake croissants with French butter'),
)
REAL_GOALS = [
    'Cut lost-time injuries from 12 to 8 by March 2028',
    'Raise on-time delivery from 91% to 95% by December 2027',
    'Reduce average waiting time from 6 to 4 minutes by June 2027',
]
JUNK_GOALS = [
    'Attend 5 customer meetings', 'Send 3 birthday emails to employees', 'Repaint 2 office doors',
    'Spend $500 on snacks', 'Organise 1 team lunch',
]


def score(goals, strategy=RETAILER, reader=None, **person):
    """Score goals given as text, or as (text, weight)."""
    rows = [{'goalText': g, 'weight': None} if isinstance(g, str) else {'goalText': g[0], 'weight': g[1]} for g in goals]
    return AlignmentAnalyzer(strategy, claude_client=reader or BuiltInChecker()).analyze({
        'fileName': 'goals', 'extractedText': 'goals', 'employeeMetadata': {'goalsWithWeights': rows, **person},
    })


class TestKnownAnswers:
    def test_real_goals_score_high(self):
        result = score(REAL_GOALS)
        assert result['overallAlignmentScore'] == 100
        assert result['overallQualityScore'] == 100
        assert [g['alignedObjectives'][0] for g in result['goals']] == ['P1', 'C1', 'P2']

    def test_same_goals_against_an_unrelated_strategy_score_zero(self):
        """The old version gave the same score whichever strategy was uploaded."""
        result = score(REAL_GOALS, BAKERY)
        assert result['overallAlignmentScore'] == 0
        assert all(g['linkStrength'] == 'none' for g in result['goals'])
        # Well-written goals are still well written
        assert result['overallQualityScore'] == 100

    def test_busy_work_scores_low(self):
        """The old version gave goals like these 99 out of 100."""
        result = score(JUNK_GOALS)
        assert result['overallAlignmentScore'] <= 10
        assert result['coherenceIndex']['score'] <= 10

    @pytest.mark.parametrize('text', ['xyzzy foo bar baz', '减少货物停留时间 30%', '#### 12345'])
    def test_unreadable_text_is_flagged_not_scored(self, text):
        result = score([REAL_GOALS[0], text])
        assert result['goals'][1]['assessed'] is False
        assert result['unassessedGoals'] == 1
        assert result['overallAlignmentScore'] == 100  # the unread goal does not drag the average
        assert result['notes']

    def test_nothing_readable_is_an_error_not_a_zero(self):
        with pytest.raises(ValueError, match='review them by hand'):
            score(['xyzzy foo bar baz'])

    def test_person_without_goals_is_an_error_not_a_zero(self):
        with pytest.raises(ValueError, match='No goals were found'):
            score(['(No goals defined in source data)'])


class TestNothingIrrelevantCounts:
    @pytest.mark.parametrize('label', ['Customer Excellence', 'Lost-time injury rate', 'Revenue'])
    def test_category_labels_do_not_change_the_score(self, label):
        """The old version read a label in front of a goal as proof of alignment."""
        plain, tagged = score(JUNK_GOALS), score([f'[{label}] {g}' for g in JUNK_GOALS])
        assert tagged['overallAlignmentScore'] == plain['overallAlignmentScore']
        assert tagged['goals'][0]['category'] == label

    def test_who_the_person_is_does_not_change_the_score(self):
        goals = REAL_GOALS + JUNK_GOALS
        results = [
            score(goals, employeeName='A', jobTitle='Shop Assistant', seniorityLevel='individual contributor'),
            score(goals, employeeName='B', jobTitle='Chief Executive', seniorityLevel='senior management'),
        ]
        for key in ('overallAlignmentScore', 'overallQualityScore', 'goals'):
            assert results[0][key] == results[1][key]

    def test_the_reader_is_never_told_who_the_person_is(self):
        seen = []

        class Recorder(BuiltInChecker):
            def read_goals(self, items, goals):
                seen.extend(goals)
                return super().read_goals(items, goals)

        score(REAL_GOALS, reader=Recorder(), employeeName='Somebody', jobTitle='Chief Executive')
        assert 'Somebody' not in str(seen) and 'Chief Executive' not in str(seen)

    def test_order_does_not_change_the_score(self):
        goals = REAL_GOALS + JUNK_GOALS
        assert score(goals)['overallAlignmentScore'] == score(goals[::-1])['overallAlignmentScore']

    @pytest.mark.parametrize('goal,kpi', [
        ('Maintain the garden by June 2027', 'AI use cases in production'),         # mAIntain
        ('Pay the starters by June 2027', 'ART engagement score of 80%'),          # st-ART-ers
        ('Grow 20 plants in the lobby by 2027', 'Plant closure cost'),              # plants / plant
    ])
    def test_parts_of_words_are_not_matches(self, goal, kpi):
        strategy = framework(('X1', 'customer', kpi))
        assert score([goal], strategy)['goals'][0]['links'] == []
        # Nor when the same words are given as scorecard keywords
        strategy['strategicPerspectives']['customer']['objectives'][0]['keywords'] = ['AI', 'ART', 'plant closure']
        assert score([goal], strategy)['goals'][0]['links'] == []

    def test_on_time_does_not_also_claim_waiting_time(self):
        """Both are about time, but they are different measures."""
        assert score([REAL_GOALS[1]])['goals'][0]['alignedObjectives'] == ['C1']


class TestWeights:
    def test_weights_matter(self):
        """The old version read the weights and then ignored them."""
        good, junk = REAL_GOALS[0], JUNK_GOALS[2]
        assert score([(good, 90), (junk, 10)])['overallAlignmentScore'] == 90
        assert score([(good, 10), (junk, 90)])['overallAlignmentScore'] == 10

    def test_missing_weight_means_equal_weights_and_says_so(self):
        result = score([(REAL_GOALS[0], 90), (JUNK_GOALS[2], None)])
        assert result['overallAlignmentScore'] == 50
        assert result['weightBasis'] == 'equal'
        assert any('no weight' in n for n in result['notes'])


class TestEvidence:
    """Nothing counts unless the words can be found."""

    ITEMS = strategy_items(RETAILER)
    GOALS = split_goals('1. Cut lost-time injuries from 12 to 8 by March 2028')

    def reading(self, **link):
        met = {'met': True, 'quote': 'Cut lost-time injuries from 12 to 8', 'reason': ''}
        return [{
            'goalId': 'G1',
            'links': [{'itemId': 'P1', 'strength': 'direct', 'goalQuote': 'lost-time injuries',
                       'strategyQuote': 'Lost-time injury rate', 'reason': '', **link}],
            'criteria': {c: dict(met) for c in ('specific', 'measurable', 'timeBound', 'outcome')},
        }]

    def check(self, reading):
        return verify_evidence(reading, self.ITEMS, self.GOALS)[0]

    def test_real_quotes_are_accepted(self):
        assert len(self.check(self.reading())['links']) == 1

    @pytest.mark.parametrize('change', [
        {'goalQuote': 'improve customer satisfaction'},    # not in the goal
        {'strategyQuote': 'zero harm culture'},            # not in the strategy
        {'strategyQuote': 'On-time delivery'},          # in the strategy, but a different KPI
        {'itemId': 'P99'},                                 # no such KPI
        {'goalQuote': ''},
    ])
    def test_made_up_evidence_is_rejected(self, change):
        checked = self.check(self.reading(**change))
        assert checked['links'] == [] and checked['rejected'] == 1

    def test_made_up_target_is_rejected(self):
        reading = self.reading()
        reading[0]['criteria']['measurable']['quote'] = 'by 40%'
        assert self.check(reading)['criteria']['measurable']['met'] is False

    def test_goal_the_ai_skipped_is_flagged(self):
        assert self.check([])['readable'] is False

    def test_an_activity_cannot_be_a_direct_link(self):
        """However confident the reader is, a direct link needs a stated result."""
        class Keen(BuiltInChecker):
            def read_goals(self, items, goals):
                readings = super().read_goals(items, goals)
                for r in readings:
                    for link in r['links']:
                        link['strength'] = 'direct'
                return readings

        goal = score(['Hold 10 safety talks by June 2027'], framework(('P1', 'internalProcess', 'Safety: lost-time injuries')), Keen())['goals'][0]
        assert goal['linkStrength'] == 'partial' and goal['alignmentScore'] == 50

    def test_every_built_in_quote_is_word_for_word(self):
        result = score(REAL_GOALS + JUNK_GOALS + ['Improve safety', 'Support revenue growth'])
        texts = {i.id: i.full_text.lower() for i in self.ITEMS}
        for goal in result['goals']:
            for link in goal['links']:
                assert link['goalQuote'].lower() in goal['goalText'].lower()
                assert link['strategyQuote'].lower() in texts[link['itemId']]


class TestSeveralGoalsInOneCell:
    def test_numbered_goals_on_one_line_are_separate(self):
        parts = split_cell('1. Cut injuries from 12 to 8 (40%) 2. Win 3 customers (40%) 3. Attend workshops (20%)')
        assert parts == [('Cut injuries from 12 to 8', 40), ('Win 3 customers', 40), ('Attend workshops', 20)]

    def test_numbered_goals_on_separate_lines_share_the_weight(self):
        assert split_cell('1. Cut cost by 5%\n2) Win 3 customers', 60) == [('Cut cost by 5%', 30), ('Win 3 customers', 30)]

    @pytest.mark.parametrize('text', [
        'Reduce cost in phase 1. 2. then more', '1. <90% 2. 90-95% 3. >95%', 'Cut cost by 5%', '1. Cut cost to $2. 5m',
    ])
    def test_anything_else_stays_one_goal(self, text):
        assert split_cell(text) == [(text, None)]


class TestStrategyReading:
    """A goal can only be matched with a priority the app managed to read."""

    def read(self, *documents):
        reader = StrategySynthesizer(claude_client=BuiltInStrategyReader())
        return reader.analyze([{'fileName': 'strategy', 'structuredSections': [], **d} for d in documents])

    def test_nothing_is_added_to_the_strategy(self):
        result = self.read({'extractedText': 'STRATEGIC PRIORITIES:\n1. Safety - Cut injuries by 10%\n2. Growth - Grow revenue by 8%'})
        assert sorted(i.text for i in strategy_items(result)) == ['Growth - Grow revenue by 8%', 'Safety - Cut injuries by 10%']

    def test_word_list_keeps_every_priority(self, tmp_path):
        """The old version lost 2 of 4 priorities from a Word document."""
        from docx import Document
        from processors import DocumentProcessor
        doc = Document()
        doc.add_heading('Strategic Priorities', 1)
        for text in ('Safety - Cut injuries by 10%', 'Growth - Grow revenue by 8%',
                     'Service - On-time delivery of 95%', 'People - Fill 80% of key roles internally'):
            doc.add_paragraph(text, style='List Number')
        path = tmp_path / 'strategy.docx'
        doc.save(path)
        result = self.read(DocumentProcessor().extract(str(path), 'strategy'))
        assert len(strategy_items(result)) == 4

    def test_scorecard_table_is_read_as_it_is(self, tmp_path):
        from openpyxl import Workbook
        from processors import DocumentProcessor
        book = Workbook()
        book.active.append(['ID', 'KPI', 'Perspective', 'Target', 'Weight', 'Keywords'])
        book.active.append(['K1', 'Lost-time injury rate', 'Internal Process', '0.8', 60, 'safety, accidents'])
        book.active.append(['K2', 'Revenue growth', 'Financial', '8%', 40, 'sales'])
        path = tmp_path / 'scorecard.xlsx'
        book.save(path)
        items = {i.id: i for i in strategy_items(self.read(DocumentProcessor().extract(str(path), 'strategy')))}
        assert set(items) == {'K1', 'K2'}
        assert items['K1'].perspective == 'internalProcess'
        assert items['K1'].keywords == ('safety', 'accidents') and items['K1'].measures == ('0.8',)


class TestAKpiNamedInFull:
    """A goal that repeats the KPI's own name must link to it, however ordinary the words are."""

    NAMES = ['Online orders', 'Store openings', 'Order accuracy', 'New members', 'Membership', 'Sales growth',
             'Operating cost per order', 'Workplace accidents', 'Staff retention', 'Service level']
    STRATEGY = framework(*((name, 'customer', name) for name in NAMES))

    def links(self, goal, strategy=None):
        return {l['itemId']: l for l in score([goal], strategy or self.STRATEGY)['goals'][0]['links']}

    @pytest.mark.parametrize('name', NAMES)
    def test_it_links_first_to_that_kpi(self, name):
        goal = f'Grow {name.lower()} by 10% by June 2027'
        links = self.links(goal)
        assert next(iter(links)) == name and links[name]['strength'] == 'direct'
        assert links[name]['goalQuote'] in goal and links[name]['strategyQuote'] in name

    @pytest.mark.parametrize('first', NAMES)
    def test_two_named_kpis_are_both_kept(self, first):
        for second in self.NAMES:
            if second != first:
                found = self.links(f'Improve {first.lower()} by 10% and {second.lower()} by 5% by June 2027')
                assert {first, second} <= set(found)

    def test_naming_a_kpi_without_a_result_is_only_partial(self):
        assert self.links('Send a monthly email about online orders')['Online orders']['strength'] == 'partial'

    def test_the_name_is_found_inside_a_longer_line(self):
        strategy = framework(('P1', 'internalProcess', 'Raise order accuracy (all sites) to 98% by June 2028'))
        assert self.links('Raise order accuracy from 90% to 95% by June 2027', strategy)['P1']['strength'] == 'direct'

    def test_one_everyday_word_needs_a_result_and_stays_partial(self):
        strategy = framework(('L1', 'learningGrowth', 'Growth'))
        assert not self.links('Support personal growth of colleagues', strategy)
        assert self.links('Raise growth from 2% to 4% by June 2027', strategy)['L1']['strength'] == 'partial'

    def test_the_longer_name_comes_first(self):
        strategy = framework(('P1', 'internalProcess', 'Parking permits'), ('P2', 'internalProcess', 'Visitor parking permits'),
                             ('C1', 'customer', 'Online orders'))
        links = self.links('Cut visitor parking permits from 90 to 40 by June 2027', strategy)
        assert next(iter(links)) == 'P2' and 'C1' not in links
