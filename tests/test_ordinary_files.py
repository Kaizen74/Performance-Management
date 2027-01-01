"""Strategies and goals as people usually write them, in every file type the app accepts, read without an API key."""

import base64
import sys
import zlib
from pathlib import Path

import docx
import pandas as pd
import pptx
import pytest
from pptx.util import Inches
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Table

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))

from analyzers import BuiltInStrategyReader, StrategySynthesizer
from processors import DocumentProcessor
from processors.goals_table_processor import GoalsTableProcessor

SCORECARD = [
    ('Financial', 'Sales growth of 6%'), ('Financial', 'Operating cost per order below $12'),
    ('Customer', 'Customer satisfaction of 85'), ('Internal Process', 'Product return rate below 6%'),
    ('Learning & Growth', 'Staff retention of 88%'),
]
ROWS = [
    ['Perspective', 'KPI', 'Target'], ['Financial', 'Sales growth', '6%'], ['', 'Operating cost per order', '$12'],
    ['Customer', 'Customer satisfaction', '85'], ['Internal Process', 'Product return rate', '6%'],
    ['Learning & Growth', 'Staff retention', '88%'],
]
GROUPS = {
    'financial': 2, 'customer': 1, 'internalProcess': 1, 'learningGrowth': 1,
}
# One sheet, "Goals", with one person and one goal, saved by an old version of Excel
OLD_EXCEL = (
    'c-rk)O=uHA6#izDG(R-yrlvwGl%>$BZ7(87FYUHM&B;)`C?e>_?m?O+B@rZEtkxU_!IR>p(2JL<7k|)$-'
    'aH5uJqV(Z=+Tp);Gxa>=4Dn=+d~6df0%EXZ{EInv-5W6&CJfcTuD|J@AcI16UGog-HW2FNhc^p{TmZh?s-'
    '!5^9UtR<DWt_LLJ!_!sGahu<S$G-'
    '!&Mx8+=9#e4um^bI26(uC<Lg$UZni`Y=i?aEmkvbhB5T%x9Q)FyCRzC(Prlxyn3BwpDQgD|TjZL`Cs&qmRoHkk5U<b>6aOAG+{dM'
    ')AdKqG21tMDeVX`#TGIgY8%X^;_D_yG18gMT$Cb312-6_~MV$r<T@luU>%k-'
    '`4BHo9M3_L0}%<X%6rT;&>O3B_X5>POh|y5s(3=I50Uomn)QA*UC7vF6pEVnNQ>$8p7#f;k;FHa&F1WmaPN*F*#TB*f!UV?KsDLJ'
    'MlC+SWa@}n>2f`-v0dRaCXW*#hQ7Z&l|ITzjPEHF3B2HIl(2y4<2M5V!q5z-'
    'NkYbbBbPw@`0%?B^+8{n=4#8K<(^jyta2Y$$Lnyd^+;5xAM{6OY(BMb|JO=#$H4ptwPgOUtS9s7Q^D^4T(p#p9?iZyl3v-'
    'Fk3_nQ~B<xrL6;Nh_RStZrsVQBb2?^#9pwyq3i|Q%N`svI&q&r&v?`N8H0v~hK7cQhK7d5pM_9=@By{Y2&sKSSe@&vQL5`>lK&P*'
    'QK0J_ZA>STr@V-AOYyT4A>ltuY_X1iUMO*lS}$S-S@vV5<@lw2o@jobEmt&u-4JTE{dy~Y{^s_-1BF4z?E'
)


def by_heading():
    groups = {}
    for heading, kpi in SCORECARD:
        groups.setdefault(heading, []).append(kpi)
    return groups.items()


def word(path, title, table):
    document = docx.Document()
    document.add_heading(title, 0)
    if table:
        grid = document.add_table(len(ROWS), 3)
        for r, row in enumerate(ROWS):
            for c, text in enumerate(row):
                grid.cell(r, c).text = text
    else:
        for heading, kpis in by_heading():
            document.add_heading(heading, 1)
            for kpi in kpis:
                document.add_paragraph(kpi, style='List Bullet')
    document.save(path)


def slides(path, title, table):
    deck = pptx.Presentation()
    deck.slides.add_slide(deck.slide_layouts[0]).shapes.title.text = title
    if table:
        slide = deck.slides.add_slide(deck.slide_layouts[5])
        slide.shapes.title.text = 'Our scorecard'
        grid = slide.shapes.add_table(len(ROWS), 3, Inches(1), Inches(2), Inches(8), Inches(3)).table
        for r, row in enumerate(ROWS):
            for c, text in enumerate(row):
                grid.cell(r, c).text = text
    else:
        for heading, kpis in by_heading():
            slide = deck.slides.add_slide(deck.slide_layouts[1])
            slide.shapes.title.text = heading
            slide.placeholders[1].text = '\n'.join(kpis)
    deck.slides.add_slide(deck.slide_layouts[0]).shapes.title.text = 'Thank you all'
    deck.save(path)


def pdf(path, title, table):
    style = getSampleStyleSheet()
    parts = [Paragraph(title, style['Title'])]
    if table:
        grid = [('GRID', (0, 0), (-1, -1), 1, colors.black)]
        parts += [Table(ROWS[:4], style=grid), PageBreak(), Table([ROWS[0], *ROWS[4:]], style=grid)]
    else:
        for heading, kpis in by_heading():
            parts.append(Paragraph(heading, style['Heading1']))
            parts += [Paragraph('• ' + kpi, style['Normal']) for kpi in kpis]
    SimpleDocTemplate(str(path)).build(parts)


def read(path):
    document = DocumentProcessor().extract(str(path), document_type='strategy')
    framework = StrategySynthesizer(claude_client=BuiltInStrategyReader()).analyze([document])
    kpis = {p: [o['objective'] for o in v['objectives']] for p, v in framework['strategicPerspectives'].items()}
    return framework, kpis


def read_text(text):
    document = {'documentId': 'd', 'fileName': 'x.docx', 'extractedText': text, 'metadata': {'fileFormat': 'docx'}}
    framework = StrategySynthesizer(claude_client=BuiltInStrategyReader()).analyze([document])
    return [o['objective'] for v in framework['strategicPerspectives'].values() for o in v['objectives']]


@pytest.mark.parametrize('table', [False, True], ids=['headings', 'table'])
@pytest.mark.parametrize('make,name', [(word, 's.docx'), (slides, 's.pptx'), (pdf, 's.pdf')])
def test_a_scorecard_is_read_from_every_kind_of_document(tmp_path, make, name, table):
    make(tmp_path / name, 'Brightwell strategy 2027', table)
    framework, kpis = read(tmp_path / name)
    assert {p: len(found) for p, found in kpis.items()} == GROUPS  # all of them, once each, in the right place
    assert kpis['financial'][0].startswith('Sales growth') and kpis['learningGrowth'][0].startswith('Staff retention')
    assert framework['strategyScope'] == 'organization'


@pytest.mark.parametrize('make,name', [(word, 's.docx'), (slides, 's.pptx'), (pdf, 's.pdf')])
@pytest.mark.parametrize('title,scope,entity', [
    ('Sales Department Strategy 2027', 'department', 'Sales'),
    ('Brightwell Company Strategy 2027', 'organization', None),
])
def test_the_title_says_whose_strategy_it_is(tmp_path, make, name, title, scope, entity):
    make(tmp_path / name, title, True)
    framework, _ = read(tmp_path / name)
    assert (framework['strategyScope'], framework['scopeEntity']) == (scope, entity)


def test_an_introduction_under_the_title_is_not_a_priority():
    assert read_text(
        'Sales Department Strategic Goals 2027\nPrepared by the sales office\nStrategic priorities\n'
        '- Grow online sales by 10%\n- Cut delivery cost by 5%'
    ) == ['Grow online sales by 10%', 'Cut delivery cost by 5%']


def test_ordinary_headings_do_not_make_a_scorecard():
    assert read_text(
        'Brightwell overview\nCustomers\n- Families in 12 countries\nPeople\n- We employ 4,000 staff\n'
        'Strategic priorities\n- Grow online sales by 10%'
    ) == ['Grow online sales by 10%']


def test_an_action_plan_is_not_a_scorecard(tmp_path):
    document = docx.Document()
    document.add_paragraph('Strategic priorities')
    document.add_paragraph('Grow online sales by 10%', style='List Bullet')
    grid = document.add_table(2, 3)
    for c, (heading, value) in enumerate((('Action', 'Hire a buyer'), ('Priority', 'High'), ('Target date', 'June'))):
        grid.cell(0, c).text, grid.cell(1, c).text = heading, value
    document.save(tmp_path / 's.docx')
    _, kpis = read(tmp_path / 's.docx')
    assert sum(kpis.values(), []) == ['Grow online sales by 10%']


def test_headings_below_a_title_row_are_found(tmp_path):
    pd.DataFrame([['Brightwell scorecard', None, None], *ROWS]).to_excel(tmp_path / 's.xlsx', header=False, index=False)
    _, kpis = read(tmp_path / 's.xlsx')
    assert len(sum(kpis.values(), [])) == 5


def test_goals_from_an_old_excel_file(tmp_path):
    (tmp_path / 'goals.xls').write_bytes(zlib.decompress(base64.b85decode(OLD_EXCEL)))
    data = GoalsTableProcessor().process(str(tmp_path / 'goals.xls'))
    assert [(e['employeeName'], e['goals'][0]['goalText']) for e in data['employees']] == [('Ana', 'Grow sales by 6%')]


def test_a_file_without_goals_is_refused_and_says_what_it_needs(tmp_path):
    pd.DataFrame({'Name': ['Ana'], 'Shoe size': [5]}).to_excel(tmp_path / 'a.xlsx', index=False)
    with pytest.raises(ValueError, match='"Goal", "KPI" or "Objective".*Name, Shoe size'):
        GoalsTableProcessor().process(str(tmp_path / 'a.xlsx'))


def test_a_damaged_excel_file_is_explained_in_plain_words(tmp_path):
    (tmp_path / 'a.xlsx').write_bytes(b'nonsense')
    with pytest.raises(ValueError, match='not a working Excel file'):
        GoalsTableProcessor().process(str(tmp_path / 'a.xlsx'))
