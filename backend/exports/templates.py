"""
Workbooks people download, fill in and upload.

Each has a tab to fill in, a tab that explains the columns, and a worked example.
The app reads only the tabs to fill in. Everything in the examples is made up:
"Brightwell Home" is not a real company and no real person is described.
"""

from typing import Any, List, Sequence, Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

HELP, EXAMPLE = 'How to fill this in', 'Worked example'
ROWS_TO_FORMAT = 300

PERSPECTIVES = ['Financial', 'Customer', 'Internal Process', 'Learning & Growth']
SENIORITY = ['Individual contributor', 'Team leader', 'Senior management']

# Column: (header, width, required?, what to write)
STRATEGY_COLUMNS = [
    ('ID', 8, False, 'A short code for each row, such as F1 or C2. The app makes one if you leave it blank.'),
    ('KPI or priority', 40, True, 'One KPI or priority per row, in the words your organisation uses.'),
    ('Perspective', 20, False, 'Pick from the list. The app guesses if you leave it blank.'),
    ('Target', 34, False, 'The level you want and by when.'),
    ('Weight (%)', 12, False, 'How much this KPI counts on the scorecard. For your records: it does not change goal scores.'),
    ('Keywords', 54, False, 'Other words people use for the same thing, separated by commas. These help the built-in checker most.'),
]
GOALS_COLUMNS = [
    ('Employee Name', 20, True, 'A name or a code. Use a different one for each person, and repeat it on every row for that person. '
                                'A code such as E001 keeps the file anonymous.'),
    ('Job Title', 24, False, 'Shown in the results. It does not affect scores.'),
    ('Department', 20, False, 'Shown in the results. It does not affect scores.'),
    ('Seniority Level', 22, False, 'Pick from the list. Used only to filter results. It does not affect scores.'),
    ('Goal', 72, True, 'One goal per row. Say what will change, from what to what, and by when.'),
    ('Weight (%)', 12, False, "How much this goal counts for the person. Each person's weights should add up to 100. "
                              'Leave them all blank to count goals equally.'),
]

ABOUT_QUESTIONS = [
    ('Whose strategy is this?', 'Whole organisation'),
    ('Name', 'Brightwell Home (a made-up company)'),
    ('Vision', 'A well-made home within reach of every household'),
    ('Mission', 'We sell furniture that lasts, at a fair price, with help that people trust'),
    ('Values', 'Honesty; Care; Craft; Curiosity'),
]

STRATEGY_EXAMPLE = [
    ('F1', 'Sales growth', 'Financial', 'Grow sales by 6% by December 2027', 25, 'revenue, sales, turnover'),
    ('F2', 'Operating cost per order', 'Financial', 'Cut from $14 to $12 by December 2027', 15, 'cost per order, overheads, savings'),
    ('C1', 'Customer satisfaction', 'Customer', 'Raise from 78 to 85 out of 100', 20, 'satisfaction score, complaints, reviews'),
    ('P1', 'Product return rate', 'Internal Process', 'Cut from 9% to 6%', 15, 'returns, faulty items, damaged items'),
    ('P2', 'Workplace accidents', 'Internal Process', 'Fewer than 5 a year', 10, 'safety, injuries, near misses'),
    ('L1', 'Staff retention', 'Learning & Growth', 'Keep 88% of staff each year', 15, 'staff turnover, attrition, leavers'),
]

# The last column is a comment for the reader. It appears only on the example tab.
GOALS_EXAMPLE = [
    ('E001', 'Store Manager', 'Stores', 'Team leader', 'Grow store sales from $2.0m to $2.2m by December 2027', 50,
     'Strong. Moves KPI F1, with a start, a target and a date.'),
    ('E001', 'Store Manager', 'Stores', 'Team leader', 'Raise the store satisfaction score from 76 to 84 by September 2027', 30,
     'Strong. Moves KPI C1.'),
    ('E001', 'Store Manager', 'Stores', 'Team leader', 'Attend monthly leadership meetings', 20,
     'Weak. Describes an activity, and no KPI depends on it. What should change because of the meetings?'),
    ('E002', 'Quality Lead', 'Supply', 'Team leader', 'Cut the product return rate from 9% to 6% by December 2027', 60,
     'Strong. Moves KPI P1.'),
    ('E002', 'Quality Lead', 'Supply', 'Team leader', 'Improve workplace safety', 40,
     'Partly there. It is in the area of KPI P2, but has no result, target or date. '
     'Better: "Cut workplace accidents from 9 to 5 by December 2027".'),
    ('E003', 'HR Partner', 'People', 'Individual contributor', 'Raise staff retention from 82% to 88% by December 2027', 70,
     'Strong. Moves KPI L1.'),
    ('E003', 'HR Partner', 'People', 'Individual contributor', 'Redesign the staff newsletter by June 2027', 30,
     'Has a date, but no link to the strategy. Drop it, or say which KPI it helps.'),
    ('E004', 'Finance Director', 'Finance', 'Senior management', 'Cut operating cost per order from $14 to $12 by December 2027', 100,
     'Strong. Moves KPI F2.'),
]

HEADER = PatternFill('solid', fgColor='1E3A5F')
REQUIRED = PatternFill('solid', fgColor='2563EB')
LINE = Border(bottom=Side(style='thin', color='CBD5E1'))
WRAP = Alignment(wrap_text=True, vertical='top')


def _headers(sheet, columns: Sequence[Tuple[str, int]], required: Sequence[str] = ()) -> None:
    for i, (name, width) in enumerate(columns, 1):
        cell = sheet.cell(1, i, name)
        cell.font = Font(name='Calibri', bold=True, color='FFFFFF')
        cell.fill = REQUIRED if name in required else HEADER
        cell.alignment = Alignment(wrap_text=True, vertical='center')
        sheet.column_dimensions[get_column_letter(i)].width = width
    sheet.row_dimensions[1].height = 24
    sheet.freeze_panes = 'A2'


def _rows(sheet, rows: Sequence[Sequence[Any]]) -> None:
    for row in rows:
        sheet.append(list(row))
        for cell in sheet[sheet.max_row]:
            cell.alignment, cell.border = WRAP, LINE


def _blank_rows(sheet, count: int = 60) -> None:
    """Ruled rows, so it is plain where to type."""
    for row in sheet.iter_rows(min_row=sheet.max_row + 1, max_row=count, max_col=sheet.max_column):
        for cell in row:
            cell.alignment, cell.border = WRAP, LINE


def _choices(sheet, column: str, options: List[str], first: int = 2, last: int = ROWS_TO_FORMAT) -> None:
    rule = DataValidation(type='list', formula1=f'"{",".join(options)}"', allow_blank=True)
    rule.error, rule.errorTitle = 'Please pick one from the list.', 'Not on the list'
    sheet.add_data_validation(rule)
    rule.add(f'{column}{first}:{column}{last}')


def _help(book: Workbook, steps: Sequence[str], columns) -> None:
    sheet = book.create_sheet(HELP)
    sheet.column_dimensions['A'].width, sheet.column_dimensions['B'].width = 26, 100
    for i, step in enumerate(steps, 1):
        sheet.append([f'Step {i}', step])
    sheet.append([])
    sheet.append(['Column', 'What to write'])
    title = sheet.max_row
    for name, _, required, text in columns:
        sheet.append([name, ('Required. ' if required else 'Optional. ') + text])
    for row in sheet.iter_rows():
        row[0].font, row[1].alignment, row[0].alignment = Font(name='Calibri', bold=True), WRAP, WRAP
    for cell in sheet[title]:
        cell.font, cell.fill = Font(name='Calibri', bold=True, color='FFFFFF'), HEADER


def _strategy(filled: bool) -> Workbook:
    book = Workbook()
    sheet = book.active
    sheet.title = 'Strategy'
    _headers(sheet, [c[:2] for c in STRATEGY_COLUMNS], [c[0] for c in STRATEGY_COLUMNS if c[2]])
    if filled:
        _rows(sheet, STRATEGY_EXAMPLE)
    _blank_rows(sheet)
    _choices(sheet, 'C', PERSPECTIVES)

    about = book.create_sheet('About')
    _headers(about, [('Question', 28), ('Your answer', 80)])
    _rows(about, [(q, a if filled else None) for q, a in ABOUT_QUESTIONS])
    _choices(about, 'B', ['Whole organisation', 'Department', 'Team'], 2, 2)

    _help(book, [
        'Fill in the "Strategy" tab, one KPI or priority per row. The bright blue column is required.',
        'Fill in the "About" tab if you can. It tells the app whether this is for the whole organisation, a department or a team.',
        'Save the file as Excel (.xlsx) and upload it on the Strategy screen.',
        'Keep the tab names and column headings as they are. The app ignores this tab and the worked example.',
    ], STRATEGY_COLUMNS)
    example = book.create_sheet(EXAMPLE)
    _headers(example, [c[:2] for c in STRATEGY_COLUMNS])
    _rows(example, STRATEGY_EXAMPLE)
    return book


def _goals(filled: bool) -> Workbook:
    book = Workbook()
    sheet = book.active
    sheet.title = 'Goals'
    _headers(sheet, [c[:2] for c in GOALS_COLUMNS], [c[0] for c in GOALS_COLUMNS if c[2]])
    if filled:
        _rows(sheet, [row[:-1] for row in GOALS_EXAMPLE])
    _blank_rows(sheet)
    _choices(sheet, 'D', SENIORITY)

    _help(book, [
        'Fill in the "Goals" tab, one goal per row. The bright blue columns are required.',
        'For someone with three goals, use three rows with the same name or code.',
        'Save the file as Excel (.xlsx) and upload it on the Goals screen.',
        'Keep the tab names and column headings as they are. The app ignores this tab and the worked example.',
    ], GOALS_COLUMNS)
    example = book.create_sheet(EXAMPLE)
    _headers(example, [c[:2] for c in GOALS_COLUMNS] + [('What makes it strong or weak', 64)])
    _rows(example, GOALS_EXAMPLE)
    return book


def build_template(kind: str, filled: bool = False) -> Workbook:
    """The strategy or goals workbook, blank or filled in with the made-up example."""
    return {'strategy': _strategy, 'goals': _goals}[kind](filled)
