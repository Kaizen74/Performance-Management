"""The PDF report shows the same pictures, words and numbers as the results page."""

import re
import sys
from pathlib import Path

import pdfplumber
import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'backend'))

from exports import PDFExportEngine, pdf_charts
from exports.notes import LINK_LABELS
from exports.pdf_charts import strategy_map

MAP = (ROOT / 'frontend/src/components/charts/StrategyMap.tsx').read_text(encoding='utf-8')
WORDS = (ROOT / 'frontend/src/lib/scoring.ts').read_text(encoding='utf-8')
PERSPECTIVES = ['financial', 'customer', 'internalProcess', 'learningGrowth']


def framework(count):
    perspectives = {p: {'objectives': []} for p in PERSPECTIVES}
    for i in range(count):
        perspectives[PERSPECTIVES[i * 4 // count]]['objectives'].append({'id': f'K{i + 1}', 'objective': f'Measure {i + 1} & <more>'})
    return {'organizationalPurpose': {}, 'strategicPerspectives': perspectives}


def person(name, team, *links):
    goals = [{
        'goalId': str(i), 'goalText': 'A goal', 'assessed': True, 'linkStrength': strength,
        'alignedObjectives': [kpi] if kpi else [], 'links': [{'itemId': kpi, 'strength': strength}] if kpi else [],
    } for i, (kpi, strength) in enumerate(links)]
    return {'documentId': name, 'fileName': name, 'goals': goals, 'overallQualityScore': 62.5, 'overallAlignmentScore': 41,
            'employeeContext': {'employeeName': name, 'department': team}}


def report(tmp_path, *arguments, **more):
    path = PDFExportEngine(*arguments, **more).generate_report(str(tmp_path / 'r.pdf'))
    with pdfplumber.open(path) as pdf:
        return [' '.join((page.extract_text() or '').split()) for page in pdf.pages]


PEOPLE = [
    person('Ana', 'Sales', ('K1', 'direct'), ('K1', 'partial'), (None, 'none')),
    person('Ben', 'Sales', ('K1', 'direct'), ('K2', 'partial')),
    person('Cho', 'Supply', ('K2', 'partial')),
]


def test_colours_and_rules_are_those_on_screen():
    fills = re.search(r'LINK_FILL[^=]*= \{(.*?)\}', MAP)[1]
    assert dict(re.findall(r"(\w+): '(#\w+)'", fills)) == pdf_charts.LINK_FILL
    assert re.findall(r"'(#\w+)'", re.search(r'SHADES = \[(.*?)\]', MAP)[1]) == pdf_charts.SHADES
    assert int(re.search(r'MOST_TEAMS = (\d+)', MAP)[1]) == pdf_charts.MOST_TEAMS
    assert re.search(r"OTHER = '(.*?)'", MAP)[1] == pdf_charts.OTHER
    assert re.search(r"UNKNOWN = '(.*?)'", MAP)[1] == pdf_charts.UNKNOWN


def test_link_strengths_have_the_same_names_on_screen_and_in_reports():
    block = re.search(r'LINK_LABELS[^=]*= \{(.*?)\n\};', WORDS, re.S)[1]
    assert dict(re.findall(r"(\w+): \{ label: '([^']*)'", block)) == LINK_LABELS


def test_every_link_is_counted_once_under_its_kpi_and_team():
    found = strategy_map(framework(3), PEOPLE)
    assert found['teams'] == ['Sales', 'Supply']
    assert [(k['direct'], k['partial'], k['teams']) for k in found['kpis']] == [
        (2, 1, {'Sales': 3, 'Supply': 0}), (0, 2, {'Sales': 1, 'Supply': 1}), (0, 0, {'Sales': 0, 'Supply': 0})]


def test_small_teams_are_added_together_and_never_lost():
    people = [person(f'{team}{n}', f'Team {team}', ('K1', 'direct')) for team in 'ABCDEFGHIJ' for n in range(3 if team > 'C' else 1)]
    found = strategy_map(framework(1), people)
    assert found['teams'] == [f'Team {t}' for t in 'DEFGHIJ'] + ['Other teams']
    assert found['kpis'][0]['teams']['Other teams'] == 3 and sum(found['kpis'][0]['teams'].values()) == len(people)
    assert strategy_map(framework(1), [person('Ana', ' ', ('K1', 'direct'))])['teams'] == ['Not stated']


def test_the_report_prints_the_number_behind_every_picture(tmp_path):
    """Read without seeing any colour: words and numbers alone must carry it."""
    cascade = {'recorded': {'roles': False}, 'kpis': [], 'partnerships': [],
               'summary': {'goals': 0, 'reachStrategy': 0, 'labels': {}}}
    pages = report(tmp_path, framework(3), PEOPLE, cascade=cascade)
    assert '2 of 6 goals would move a KPI' in pages[1]
    assert 'Direct link 2' in pages[1] and 'Partial link 3' in pages[1] and 'No link found 1' in pages[1]
    assert '2 of 3' in pages[1] and '63 out of 100' in pages[1]  # a half rounds up, as on screen
    charts = pages[2]
    assert 'Goals behind each KPI' in charts and '1 KPI has no goals behind it.' in charts
    assert '3 2 direct, 1 partial' in charts and '2 partial' in charts and 'No goals yet' in charts
    assert 'Which teams serve which KPI' in charts and 'Sales' in charts and 'Measure 1 & <more>' in charts
    assert 'verage alignment' not in ' '.join(pages).lower()  # one figure that hid both pictures


def test_a_kpi_without_an_owner_says_so(tmp_path):
    cascade = {
        'recorded': {'roles': True}, 'partnerships': [], 'summary': {'goals': 0, 'reachStrategy': 0, 'labels': {}},
        'kpis': [{'id': f'K{i}', 'text': 'm', 'status': s, 'owners': [], 'contributors': [], 'monitors': [], 'roleNotStated': []}
                 for i, s in ((1, 'no_owner'), (2, 'several_owners'), (3, 'owned'))],
    }
    charts = report(tmp_path, framework(3), PEOPLE, cascade=cascade)[2]
    assert '(No owner)' in charts and '(Several owners)' in charts and '(One owner)' not in charts


def test_a_long_scorecard_runs_over_pages_without_losing_a_kpi(tmp_path):
    names = [f'The {word} department of the whole organisation' for word in
             ('Communications', 'Procurement', 'Engineering', 'Administration', 'Finance', 'Legal', 'Property', 'Digital', 'Stores')]
    people = [person(f'P{i}', names[i % 9], (f'K{i % 60 + 1}', 'direct')) for i in range(300)]
    pages = report(tmp_path, framework(60), people)
    first, last = (next(i for i, p in enumerate(pages) if text in p) for text in ('Goals behind each KPI', 'Which teams serve which KPI'))
    bars = ' '.join(pages[first:last + 1]).split('Which teams serve which KPI')[0]
    assert all(f'K{i} ' in bars for i in range(1, 61))


@pytest.mark.parametrize('people,kpis', [
    ([person('Ana', 'Sales', (None, 'none')), person('Ben', 'Supply', (None, 'none'))], 3),
    ([person('Ana', 'Sales')], 3), ([person('Ana', 'Sales', ('K1', 'direct'))], 1), ([person('Ana', None, (None, 'none'))], 0),
])
def test_thin_results_still_make_a_report(tmp_path, people, kpis):
    pages = report(tmp_path, framework(kpis), people)
    assert 'Goals behind each KPI' in pages[2]
    assert 'Which teams serve which KPI' not in pages[2]  # an empty grid, or one team, says nothing
