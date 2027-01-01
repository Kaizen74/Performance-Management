"""Goals files as people really make them. No goal may vanish or change owner without a word."""

import sys
from pathlib import Path

import pytest
from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))

from analyzers import AlignmentAnalyzer
from processors.goals_table_processor import MOST_PEOPLE, GoalsTableProcessor

HEADINGS = ['Employee Name', 'Goal', 'Weight (%)']


def read_bytes(tmp_path, data):
    (tmp_path / 'g.csv').write_bytes(data)
    return GoalsTableProcessor().process(str(tmp_path / 'g.csv'))


def read(tmp_path, rows, merge=None):
    book = Workbook()
    for row in rows:
        book.active.append(row)
    if merge:
        book.active.merge_cells(merge)
    book.save(tmp_path / 'g.xlsx')
    return GoalsTableProcessor().process(str(tmp_path / 'g.xlsx'))


def goals(data):
    return {e['employeeName']: [g['goalText'] for g in e['goals']] for e in data['employees']}


@pytest.mark.parametrize('merge', [None, 'A2:A3'])
def test_a_name_written_once_covers_the_rows_below_it(tmp_path, merge):
    data = read(tmp_path, [HEADINGS, ['Ana', 'Grow sales', 50], [None, 'Cut returns', 50], ['Ben', 'Raise retention', 100],
                           [None, None, 200]], merge)
    assert goals(data) == {'Ana': ['Grow sales', 'Cut returns'], 'Ben': ['Raise retention']}
    assert len(data['notes']) == 1 and '1 goal row has no name' in data['notes'][0]


def test_a_goal_above_every_name_stops_the_upload(tmp_path):
    with pytest.raises(ValueError, match='Row 2 has a goal but no name'):
        read(tmp_path, [HEADINGS, [None, 'Grow sales', 50], ['Ana', 'Cut returns', 50]])


def test_two_people_with_one_name_stay_apart_by_their_ids(tmp_path):
    data = read(tmp_path, [['Employee ID', 'Employee Name', 'Goal'], [1, 'Ana Lim', 'Grow sales'], [2, 'Ana Lim', 'Cut returns'],
                           [1, 'ana lim ', 'Open stores'], [3, 'Ben', 'Raise retention'], [3, None, 'Hire buyers']])
    assert goals(data) == {'Ana Lim (1)': ['Grow sales', 'Open stores'], 'Ana Lim (2)': ['Cut returns'],
                           'Ben': ['Raise retention', 'Hire buyers']}
    assert 'more than one person has this name' in data['notes'][0]


def test_an_id_for_something_else_does_not_split_a_person(tmp_path):
    data = read(tmp_path, [['ID', 'Name', 'Goal'], [1, 'Ana', 'Grow sales'], [2, 'Ana ', 'Cut returns'], [3, 'ANA', 'Open stores']])
    assert goals(data) == {'Ana': ['Grow sales', 'Cut returns', 'Open stores']} and not data['notes']


def test_title_rows_above_the_headings(tmp_path):
    data = read(tmp_path, [['Team goals 2027'], [], HEADINGS, ['Ana', 'Grow sales', 100]])
    assert goals(data) == {'Ana': ['Grow sales']}


@pytest.mark.parametrize('weights', [[0.6, 0.4], ['60%', '40 %'], [60, 40]])
def test_weights_however_excel_keeps_them(tmp_path, weights):
    data = read(tmp_path, [HEADINGS, ['Ana', 'Grow sales', weights[0]], ['Ana', 'Cut returns', weights[1]]])
    assert [float(str(g['weight']).strip(' %')) for g in data['employees'][0]['goals']] == [60, 40]


@pytest.mark.parametrize('data', [
    'Employee Name;Goal;Weight\nJosé;Grow sales by 6%, by June – at most;100\n'.encode('cp1252'),
    'Employee Name\tGoal\tWeight\nJosé\tGrow sales by 6%, by June – at most\t100\n'.encode('utf-16'),
    'Employee Name,Goal,Weight\nJosé,"Grow sales by 6%, by June – at most",100\n'.encode('utf-8-sig'),
], ids=['semicolons', 'Excel Unicode text', 'commas'])
def test_csv_from_any_version_of_excel(tmp_path, data):
    assert goals(read_bytes(tmp_path, data)) == {'José': ['Grow sales by 6%, by June – at most']}


def test_a_comma_that_shifts_the_columns_stops_the_upload(tmp_path):
    """It used to be read as a person called "Grow sales"."""
    with pytest.raises(ValueError, match='Row 3 has more columns'):
        read_bytes(tmp_path, b'Employee Name,Goal,Weight\nAna,Cut returns,50\nAna,Grow sales, by 6%,50\n')


def test_a_person_without_goals_is_kept_and_counted_as_none(tmp_path):
    data = read(tmp_path, [HEADINGS, ['Ana', 'Grow sales', 100], ['Ben', None, None]])
    assert {e['employeeName']: e['goalCount'] for e in data['employees']} == {'Ana': 1, 'Ben': 0}


def test_a_bulleted_list_in_one_cell_is_pointed_out(tmp_path):
    data = read(tmp_path, [HEADINGS, ['Ana', '• Grow sales\n• Cut returns', 100]])
    assert 'bulleted list' in data['notes'][0]


def test_too_many_people_are_refused_at_once(tmp_path):
    assert MOST_PEOPLE == AlignmentAnalyzer.MAX_GOAL_DOCUMENTS
    with pytest.raises(ValueError, match='501 people.*Split it'):
        read(tmp_path, [HEADINGS] + [[f'P{i}', 'Grow sales', 100] for i in range(501)])


def test_the_worked_example_needs_no_notes(tmp_path):
    from exports.templates import build_template
    build_template('goals', True).save(tmp_path / 'g.xlsx')
    data = GoalsTableProcessor().process(str(tmp_path / 'g.xlsx'))
    assert data['notes'] == [] and data['employeeCount'] == 6


@pytest.mark.parametrize('name,data,says', [
    ('s.pdf', b'\x89PNG....', 'not a working PDF file'), ('s.docx', b'', 'not a working Word file'),
    ('s.pptx', b'nonsense', 'not a working PowerPoint file'), ('s.xlsx', b'nonsense', 'not a working Excel file'),
    ('s.docx', b'\xd0\xcf\x11\xe0' + b'0' * 600, 'has a password'),
])
def test_strategy_files_that_cannot_be_read_say_what_to_do(tmp_path, name, data, says):
    from processors import DocumentProcessor
    (tmp_path / name).write_bytes(data)
    with pytest.raises(ValueError, match=says) as error:
        DocumentProcessor().extract(str(tmp_path / name))
    assert str(tmp_path) not in str(error.value)


def test_a_scanned_strategy_is_explained(tmp_path):
    from reportlab.pdfgen.canvas import Canvas
    from processors import DocumentProcessor
    page = Canvas(str(tmp_path / 's.pdf'))
    page.rect(50, 50, 200, 200)
    page.save()
    with pytest.raises(ValueError, match='No text was found.*template'):
        DocumentProcessor().extract(str(tmp_path / 's.pdf'))


def test_typed_text_never_becomes_a_formula_in_the_report(tmp_path):
    """Opening a report must not run what someone typed in a goals file."""
    from openpyxl import load_workbook
    from exports import ExcelExportEngine
    from scoring import BuiltInChecker
    strategy = {'organizationalPurpose': {}, 'strategicPerspectives': {'financial': {'objectives': [
        {'id': '=1+1', 'objective': '=HYPERLINK("http://x","Sales growth")', 'keyMeasures': []}]}}}
    data = read(tmp_path, [['Employee Name', 'Job Title', 'Goal'], ['x', 'x', 'x']])
    employee = data['employees'][0]
    employee.update(employeeName='=2+2', jobTitle='=3+3', goals=[{'goalText': '=HYPERLINK("http://x","Grow sales by 6%")', 'weight': ''}])
    results = [AlignmentAnalyzer(strategy, claude_client=BuiltInChecker()).analyze(d) for d in GoalsTableProcessor().to_goal_documents(data)]
    ExcelExportEngine(strategy, results).generate_workbook(str(tmp_path / 'r.xlsx'))
    live = [c.value for s in load_workbook(tmp_path / 'r.xlsx') for row in s.iter_rows() for c in row if c.data_type == 'f']
    assert len(live) == 3 and all(v.startswith("=AVERAGE('Employee Details'!") for v in live)
