"""
Workbooks people download, fill in and upload.

Each has a tab to fill in, a tab that explains the columns, and a worked example.
The app reads only the tabs to fill in. Everything in the examples is made up:
"Brightwell Home" is not a real company and no real person is described.
"""

import re
from typing import Any, Dict, List, Sequence, Tuple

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

# Optional. They record how goals connect, and never change a score.
CASCADE_COLUMNS = [
    ('Goal ID', 10, False, 'A short code for this goal, such as 101. Use each code once. Others use it to point to this goal.'),
    ('Manager', 16, False, "The manager's name or code, exactly as it appears in the Employee Name column."),
    ('Supports', 12, False, 'The ID of the one goal or KPI directly above this goal, such as 101 or F1.'),
    ('Own, Contribute or Monitor', 16, False, 'Own: you answer for the result. Contribute: your work moves it. Monitor: you only track it. '
                                              'Each KPI should have one owner.'),
    ('Works with', 16, False, 'Names or codes of people who share this goal or whose work it needs, separated by commas. '
                              'It counts only when they list you too.'),
    ('It moves because', 44, False, 'Finish the sentence: "If I achieve this, the goal above moves because..."'),
    ('Guardrail', 30, False, 'What must not get worse while you chase this target, such as quality while cutting cost.'),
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
    ('E005', 'Sales Director', 'Sales', 'Senior management', 'Grow company sales by 6% by December 2027', 60,
     '101', '', 'F1', 'Own', '', '', 'Margin stays above 40%',
     'Strong. Owns KPI F1, and names what must not get worse.'),
    ('E005', 'Sales Director', 'Sales', 'Senior management', 'Raise customer satisfaction from 78 to 85 by December 2027', 40,
     '102', '', 'C1', 'Own', '', '', '',
     'Strong. Owns KPI C1.'),
    ('E001', 'Store Manager', 'Stores', 'Team leader', 'Grow store sales from $2.0m to $2.2m by December 2027', 50,
     '103', 'E005', '101', 'Contribute', '', '', '',
     "Strong. Translates the director's goal 101 into this store's own target."),
    ('E001', 'Store Manager', 'Stores', 'Team leader', 'Raise the store satisfaction score from 76 to 84 by September 2027', 30,
     '104', 'E005', '102', 'Contribute', 'E002', '', '',
     'Strong. E001 and E002 name each other, so the shared work is confirmed.'),
    ('E001', 'Store Manager', 'Stores', 'Team leader', 'Attend monthly leadership meetings', 20,
     '105', 'E005', '', '', '', '', '',
     'Weak. Describes an activity and supports nothing. What should change because of the meetings?'),
    ('E006', 'Shop Assistant', 'Stores', 'Individual contributor', 'Grow company sales by 6% by December 2027', 50,
     '106', 'E001', '101', 'Contribute', '', '', '',
     "Copied down. It repeats the director's goal, which a shop assistant cannot deliver. What is this person's part?"),
    ('E006', 'Shop Assistant', 'Stores', 'Individual contributor', 'Answer 95% of customer questions within 5 minutes by June 2027', 50,
     '107', 'E001', '104', 'Contribute', '', 'quick answers are what shoppers rate highest in the satisfaction score', '',
     'Strong. The reason shows how a small goal moves a bigger one.'),
    ('E002', 'Quality Lead', 'Supply', 'Team leader', 'Cut the product return rate from 9% to 6% by December 2027', 60,
     '108', '', 'P1', 'Own', 'E001', '', '',
     'Strong. Owns KPI P1.'),
    ('E002', 'Quality Lead', 'Supply', 'Team leader', 'Improve workplace safety', 40,
     '109', '', 'P2', 'Contribute', '', '', '',
     'Drifted. It names KPI P2 but not what will change. Better: "Cut workplace accidents from 9 to 5 by December 2027". '
     'P2 also has no owner.'),
    ('E003', 'HR Partner', 'People', 'Individual contributor', 'Raise staff retention from 82% to 88% by December 2027', 70,
     '110', '', 'L1', 'Own', '', '', '',
     'Strong. Owns KPI L1.'),
    ('E003', 'HR Partner', 'People', 'Individual contributor', 'Redesign the staff newsletter by June 2027', 30,
     '111', '', '', '', '', '', '',
     'Has a date, but no link to the strategy. Drop it, or say which KPI it helps.'),
    ('E004', 'Finance Director', 'Finance', 'Senior management', 'Cut operating cost per order from $14 to $12 by December 2027', 100,
     '112', '', 'F2', 'Own', 'E002', '', '',
     'Strong, with two things to settle. E002 has not listed E004 in return, and cutting cost needs a guardrail.'),
]

HEADER = PatternFill('solid', fgColor='1E3A5F')
REQUIRED = PatternFill('solid', fgColor='2563EB')
CONNECTS = PatternFill('solid', fgColor='0F766E')
LINE = Border(bottom=Side(style='thin', color='CBD5E1'))
WRAP = Alignment(wrap_text=True, vertical='top')


def _headers(sheet, columns: Sequence[Tuple[str, int]], required: Sequence[str] = ()) -> None:
    for i, (name, width) in enumerate(columns, 1):
        cell = sheet.cell(1, i, name)
        cell.font = Font(name='Calibri', bold=True, color='FFFFFF')
        cell.fill = REQUIRED if name in required else CONNECTS if name in {c[0] for c in CASCADE_COLUMNS} else HEADER
        cell.alignment = Alignment(wrap_text=True, vertical='center')
        sheet.column_dimensions[get_column_letter(i)].width = width
    sheet.row_dimensions[1].height = 32
    sheet.freeze_panes = 'A2'


def _rows(sheet, rows: Sequence[Sequence[Any]]) -> None:
    for row in rows:
        # IDs such as 101 go in as numbers, or Excel flags them. 007 stays text, to keep its zeros.
        sheet.append([int(v) if re.fullmatch(r'0|[1-9]\d{0,14}', str(v)) else None if v == '' else v for v in row])
        for cell in sheet[sheet.max_row]:
            cell.alignment, cell.border = WRAP, LINE
            if isinstance(cell.value, str):
                cell.data_type = 's'  # a goal starting with "=" is text, not a formula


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


def _goals(filled: bool, rows: Sequence[Sequence[Any]] = ()) -> Workbook:
    columns = GOALS_COLUMNS + CASCADE_COLUMNS
    book = Workbook()
    sheet = book.active
    sheet.title = 'Goals'
    _headers(sheet, [c[:2] for c in columns], [c[0] for c in columns if c[2]])
    if filled or rows:
        _rows(sheet, rows or [row[:-1] for row in GOALS_EXAMPLE])
    last = max(ROWS_TO_FORMAT, sheet.max_row + 100)
    _blank_rows(sheet)
    _choices(sheet, 'D', SENIORITY, last=last)
    _choices(sheet, 'J', ['Own', 'Contribute', 'Monitor'], last=last)
    sheet.freeze_panes = 'B2'

    _help(book, [
        'Fill in the "Goals" tab, one goal per row. The bright blue columns are required.',
        'For someone with three goals, use three rows with the same name or code.',
        'The green columns are optional. They show how goals connect to each other and to the strategy. '
        'Fill them in from the top of the organisation down.',
        'Save the file as Excel (.xlsx) and upload it on the Goals screen.',
        'Keep the tab names and column headings as they are. The app ignores this tab and the worked example.',
    ], columns)
    example = book.create_sheet(EXAMPLE)
    _headers(example, [c[:2] for c in columns] + [('What makes it strong or weak', 64)])
    _rows(example, GOALS_EXAMPLE)
    return book


def goals_to_complete(analyses: List[Dict[str, Any]], cascade: Dict[str, Any]) -> Workbook:
    """
    The goals just analysed, in the template, with the green columns started.

    Every goal gets an ID. "Supports" holds what the person stated or, failing
    that, the KPI the app found in the wording, for them to confirm or change.
    """
    placed = {n['key']: n for n in cascade['goals']}
    used = {n['code'].lower() for n in cascade['goals']} | {k['id'].lower() for k in cascade['kpis']}
    rows, number = [], 100
    for analysis in analyses:
        person = analysis.get('employeeContext') or {}
        for goal in analysis['goals']:
            node = placed[f"{analysis['documentId']}:{goal['goalId']}"]
            code = node['code']
            while not code:
                number += 1
                code = str(number) if str(number) not in used else ''
            rows.append([
                node['owner'], person.get('jobTitle'), person.get('department'), (person.get('seniorityLevel') or '').capitalize(),
                goal['goalText'], goal['weight'], code, node['manager'],
                node['parentStated'] or (node['parent'] or {}).get('id'), (node['role'] or '').capitalize(),
                ', '.join(node['worksWith']), node['because'], node['guardrail'],
            ])
    return _goals(False, rows)


def build_template(kind: str, filled: bool = False) -> Workbook:
    """The strategy or goals workbook, blank or filled in with the made-up example."""
    return {'strategy': _strategy, 'goals': _goals}[kind](filled)
