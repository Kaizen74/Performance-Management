"""
Check the scoring against people.

Two HR partners rate the same goals without seeing the app's answers or each
other's. If they agree with each other, the rating guide is clear. If the app
agrees with them about as well as they agree with each other, its scores can be
relied on for this strategy.
"""

import hashlib
import random
import re
from typing import Any, BinaryIO, Dict, List, Optional

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from .strategy_items import StrategyItem

SAMPLE_SIZE = 150
MIN_RATED = 50
# 0.61 and above is conventionally called "substantial" agreement (Landis & Koch, 1977)
GOOD_AGREEMENT = 0.61
TOLERANCE = 0.10

LINKS = {'none': 0, 'partial': 1, 'direct': 2}
HEADERS = ['Ref', 'Goal', 'Link to strategy', 'KPI or priority ID', 'States a result?', 'Comment (optional)']

GUIDE = [
    ('How to rate', None),
    (None, 'Work alone. Please do not discuss goals with the other rater until both sheets are returned.'),
    (None, 'Judge only the words of the goal. You do not know whose goal it is, and it does not matter.'),
    (None, 'Go with your first reading. Most goals take under a minute.'),
    ('Link to strategy', None),
    ('Direct', 'Achieving the goal would itself move the KPI or priority. Example: "Cut lost-time injuries from 12 to 8" for a safety KPI.'),
    ('Partial', 'Same area, but the goal does not say how it moves the measure. Example: "Improve safety awareness".'),
    ('None', 'You cannot find a KPI or priority it serves. This is a normal answer.'),
    ('KPI or priority ID', None),
    (None, 'For Direct or Partial, enter the ID of the best match from the "Strategy" sheet.'),
    ('States a result?', None),
    ('Yes', 'Something will have changed, and you could check it. Example: "Waiting time down to 4 minutes".'),
    ('No', 'It describes an activity. Example: "Attend 5 workshops", "Launch the programme".'),
]


def goal_ref(text: str) -> str:
    """A stable code for a goal that reveals nothing about its owner."""
    return 'G-' + hashlib.sha1(re.sub(r'\s+', ' ', text).strip().lower().encode()).hexdigest()[:8]


def tool_ratings(analyses: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """The app's own answers, by goal code."""
    return {
        goal_ref(g['goalText']): {
            'text': g['goalText'], 'link': g['linkStrength'], 'items': g['alignedObjectives'],
            'result': g['criteria']['outcome']['met'],
        }
        for a in analyses for g in a.get('goals', []) if g.get('assessed')
    }


def choose_sample(ratings: Dict[str, Dict[str, Any]], size: int = SAMPLE_SIZE, seed: int = 1) -> List[str]:
    """Pick goals evenly across the app's three link answers, so all three get tested."""
    pick = random.Random(seed)
    groups = [sorted(r for r, v in ratings.items() if v['link'] == link) for link in LINKS]
    for group in groups:
        pick.shuffle(group)
    chosen: List[str] = []
    while len(chosen) < size and any(groups):
        for group in groups:
            if group and len(chosen) < size:
                chosen.append(group.pop())
    pick.shuffle(chosen)  # the order must not hint at the app's answer
    return chosen


def build_rating_sheet(items: List[StrategyItem], analyses: List[Dict[str, Any]], size: int = SAMPLE_SIZE) -> Workbook:
    """A blank sheet for one rater. It contains no names and none of the app's answers."""
    ratings = tool_ratings(analyses)
    book = Workbook()
    header = PatternFill('solid', fgColor='1E3A5F')

    guide = book.active
    guide.title = 'Read first'
    for label, text in GUIDE:
        guide.append([label, text])
        if text is None:
            guide.cell(guide.max_row, 1).font = Font(bold=True, size=13)
        guide.cell(guide.max_row, 2).alignment = Alignment(wrap_text=True, vertical='top')
    guide.column_dimensions['A'].width, guide.column_dimensions['B'].width = 24, 100

    sheet = book.create_sheet('Ratings')
    sheet.append(HEADERS)
    for ref in choose_sample(ratings, size):
        sheet.append([ref, ratings[ref]['text']])
        sheet.cell(sheet.max_row, 2).data_type = 's'  # a goal starting with "=" is text, not a formula
    last = sheet.max_row

    strategy = book.create_sheet('Strategy')
    strategy.append(['ID', 'KPI or priority', 'Measure'])
    for item in items:
        strategy.append([item.id, item.text, '; '.join(item.measures)])

    for page, widths in ((sheet, (14, 80, 18, 20, 18, 40)), (strategy, (12, 80, 40))):
        page.freeze_panes = 'A2'
        for i, width in enumerate(widths):
            page.column_dimensions['ABCDEF'[i]].width = width
        for cell in page[1]:
            cell.font, cell.fill = Font(bold=True, color='FFFFFF'), header
        for row in page.iter_rows(min_row=2, max_col=2):
            row[1].alignment = Alignment(wrap_text=True, vertical='top')

    if last > 1:
        for column, options in (('C', '"Direct,Partial,None"'), ('D', f"Strategy!$A$2:$A${len(items) + 1}"), ('E', '"Yes,No"')):
            rule = DataValidation(type='list', formula1=options, allow_blank=True)
            sheet.add_data_validation(rule)
            rule.add(f'{column}2:{column}{last}')
    book.active = 1
    return book


def read_rating_sheet(file: BinaryIO) -> Dict[str, Dict[str, Any]]:
    """Read one rater's finished sheet. Unanswered rows are skipped."""
    try:
        book = load_workbook(file, data_only=True, read_only=True)
        rows = list(book['Ratings'].iter_rows(values_only=True))
    except Exception as e:
        raise ValueError('This does not look like a rating sheet. Please upload the sheet downloaded from this page.') from e
    ratings = {}
    for row in rows[1:]:
        ref, _, link, item, result = (list(row) + [None] * 5)[:5]
        link, result = str(link or '').strip().lower(), str(result or '').strip().lower()
        if ref and link in LINKS:
            ratings[str(ref).strip()] = {
                'link': link, 'item': str(item or '').strip(),
                'result': {'yes': True, 'no': False}.get(result),
            }
    if not ratings:
        raise ValueError('No ratings were found. Fill in the "Link to strategy" column on the "Ratings" sheet.')
    return ratings


def kappa(a: List[int], b: List[int], levels: int) -> Optional[float]:
    """
    Agreement beyond chance: 1 is perfect, 0 is no better than guessing.

    Near misses count for something: Direct against Partial is a smaller
    disagreement than Direct against None (quadratic weights).
    """
    if not a:
        return None
    n = len(a)
    cost = lambda i, j: (i - j) ** 2
    observed = sum(cost(x, y) for x, y in zip(a, b)) / n
    expected = sum(a.count(i) * b.count(j) * cost(i, j) for i in range(levels) for j in range(levels)) / n ** 2
    return None if expected == 0 else round(1 - observed / expected, 2)


def compare(
    first: Dict[str, Dict[str, Any]], second: Dict[str, Dict[str, Any]], tool: Dict[str, Dict[str, Any]]
) -> Dict[str, Any]:
    """Compare both raters with each other and with the app."""
    refs = sorted(set(first) & set(second) & set(tool))
    if not refs:
        raise ValueError('None of the rated goals match the goals analysed here. Run the analysis on the same goals file first.')

    link = {name: [LINKS[r[ref]['link']] for ref in refs] for name, r in (('a', first), ('b', second), ('app', tool))}
    both = [ref for ref in refs if first[ref]['result'] is not None and second[ref]['result'] is not None]
    result = {name: [int(r[ref]['result']) for ref in both] for name, r in (('a', first), ('b', second), ('app', tool))}

    def agreement(answers, levels):
        people, a, b = (kappa(answers[x], answers[y], levels) for x, y in (('a', 'b'), ('a', 'app'), ('b', 'app')))
        mean = round((a + b) / 2, 2) if a is not None and b is not None else None
        exact = lambda x, y: round(100 * sum(p == q for p, q in zip(answers[x], answers[y])) / max(len(answers[x]), 1))
        return {'betweenRaters': people, 'appWithRaters': mean,
                'betweenRatersExact': exact('a', 'b'), 'appWithRatersExact': round((exact('a', 'app') + exact('b', 'app')) / 2)}

    named = [ref for ref in refs if first[ref]['item'] and first[ref]['item'] == second[ref]['item']]
    links, results = agreement(link, 3), agreement(result, 2)
    status, message = _verdict(len(refs), links, results)
    return {
        'rated': len(refs),
        'status': status,
        'message': message,
        'threshold': GOOD_AGREEMENT,
        'links': links,
        'results': results,
        'sameItem': {
            'agreedByRaters': len(named),
            'appFoundIt': sum(first[ref]['item'] in tool[ref]['items'] for ref in named),
        },
        'toReview': [
            {'ref': ref, 'goal': tool[ref]['text'], 'raters': first[ref]['link'], 'app': tool[ref]['link']}
            for ref in refs if first[ref]['link'] == second[ref]['link'] != tool[ref]['link']
        ][:25],
    }


def _verdict(count: int, links: Dict[str, Any], results: Dict[str, Any]):
    if count < MIN_RATED:
        return 'too_few', f'Only {count} goals were rated by both people. At least {MIN_RATED} are needed for a fair test.'
    pairs = [links, results]
    if any(p['betweenRaters'] is None or p['betweenRaters'] < GOOD_AGREEMENT for p in pairs):
        return 'raters_disagree', ('The two raters often disagree with each other, so the app cannot be judged yet. '
                                   'Talk through a few differences, agree how to read the guide, and rate again.')
    if any(p['appWithRaters'] is None or p['appWithRaters'] < max(GOOD_AGREEMENT, p['betweenRaters'] - TOLERANCE) for p in pairs):
        return 'not_ready', ('The raters agree with each other, but the app does not agree with them closely enough. '
                             'Do not rely on its scores yet. The goals below show where it went wrong.')
    return 'ready', 'The app agrees with your raters about as well as they agree with each other.'
