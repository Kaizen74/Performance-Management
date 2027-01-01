"""
The pictures on the results page, drawn for the PDF report.

Counting and colours follow frontend/src/components/charts/StrategyMap.tsx, and a
test fails if the two part ways. Paper has no hover, so the numbers behind every
bar are printed beside it, and nothing relies on colour alone.
"""

from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Path, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import Flowable, Paragraph, Spacer, Table, TableStyle

from scoring.rubric import plural

from .notes import KPI_LABELS, LINK_LABELS

LINK_FILL = {'direct': '#0D9488', 'partial': '#F59E0B', 'none': '#CBD5E1'}
SHADES = ['#93B4F5', '#5B8DEF', '#2563EB', '#1E3A8A']  # more goals, darker blue
MOST_TEAMS = 8
OTHER = 'Other teams'
UNKNOWN = 'Not stated'
PERSPECTIVES = {
    'financial': 'Financial', 'customer': 'Customer', 'internalProcess': 'Internal Process', 'learningGrowth': 'Learning & Growth',
}

WIDTH = 6.8 * inch
INK, SOFT, LINE = colors.HexColor('#0F172A'), colors.HexColor('#475569'), colors.HexColor('#E2E8F0')
EMPTY = colors.HexColor('#F8FAFC')

TEXT = ParagraphStyle('ChartText', fontName='Helvetica', fontSize=9, leading=11, textColor=INK)
NOTE = ParagraphStyle('ChartNote', parent=TEXT, textColor=SOFT, spaceAfter=6)
GROUP = ParagraphStyle('ChartGroup', parent=TEXT, fontName='Helvetica-Bold', textColor=SOFT)


def strategy_map(framework: Dict[str, Any], results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Every KPI with the goals behind it, and the teams those goals come from."""
    people = [r for r in results if 'error' not in r]
    team_of = lambda r: ((r.get('employeeContext') or {}).get('department') or '').strip() or UNKNOWN
    sizes: Dict[str, int] = {}
    for person in people:
        sizes[team_of(person)] = sizes.get(team_of(person), 0) + 1
    by_size = sorted(sizes, key=lambda t: (-sizes[t], t.casefold()))
    # Keep the biggest teams as columns, and add the rest together so that nothing is lost
    shown = by_size if len(by_size) <= MOST_TEAMS else by_size[:MOST_TEAMS - 1]
    teams = sorted(shown, key=str.casefold) + ([OTHER] if len(shown) < len(by_size) else [])

    kpis = [
        {'id': o['id'], 'name': o['objective'], 'perspective': name, 'direct': 0, 'partial': 0, 'teams': dict.fromkeys(teams, 0)}
        for key, name in PERSPECTIVES.items()
        for o in (framework.get('strategicPerspectives', {}).get(key) or {}).get('objectives', [])
    ]
    by_id = {k['id']: k for k in kpis}
    for person in people:
        team = team_of(person) if team_of(person) in shown else OTHER
        for goal in person.get('goals', []):
            for link in goal.get('links') or []:
                kpi = by_id.get(link['itemId'])
                if kpi:
                    kpi[link['strength']] += 1
                    kpi['teams'][team] += 1
    return {'teams': teams, 'kpis': kpis, 'people': len(people)}


def _bar(drawing: Drawing, x: float, y: float, width: float, height: float, fill: str, last: bool) -> None:
    """One part of a bar. The far end of the last part is rounded, as on screen."""
    r = min(3, width / 2) if last else 0
    if not r:
        drawing.add(Rect(x, y, width, height, fillColor=colors.HexColor(fill), strokeColor=None))
        return
    k, right, top = 0.5523 * r, x + width, y + height
    path = Path(fillColor=colors.HexColor(fill), strokeColor=None)
    path.moveTo(x, y)
    path.lineTo(right - r, y)
    path.curveTo(right - r + k, y, right, y + r - k, right, y + r)
    path.lineTo(right, top - r)
    path.curveTo(right, top - r + k, right - r + k, top, right - r, top)
    path.lineTo(x, top)
    path.closePath()
    drawing.add(path)


def _segments(drawing: Drawing, width: float, height: float, parts: List[tuple], least: float) -> List[tuple]:
    """Draw the parts of one bar side by side, each wide enough to see. Returns where each landed."""
    parts = [(fill, count) for fill, count in parts if count]
    gap = 1.5
    room = width - gap * (len(parts) - 1)
    total = sum(count for _, count in parts)
    sizes = [max(least, room * count / total) for _, count in parts]
    scale = room / sum(sizes) if sizes else 1
    placed, x = [], 0.0
    for i, ((fill, count), size) in enumerate(zip(parts, sizes)):
        _bar(drawing, x, 0, size * scale, height, fill, i == len(parts) - 1)
        placed.append((x, size * scale, fill, count))
        x += size * scale + gap
    return placed


def _legend(strengths: List[str], counts: Optional[Dict[str, int]] = None) -> Drawing:
    """What each colour means, with the numbers beside the words when there are some."""
    drawing, x = Drawing(WIDTH, 12), 0.0
    for strength in strengths:
        label = LINK_LABELS[strength]
        words = label + (f' {counts[label]}' if counts else '')
        drawing.add(Rect(x, 2, 8, 8, rx=1.5, ry=1.5, fillColor=colors.HexColor(LINK_FILL[strength]), strokeColor=None))
        drawing.add(String(x + 12, 2.5, words, fontName='Helvetica', fontSize=9, fillColor=INK))
        x += 12 + stringWidth(words, 'Helvetica', 9) + 18
    return drawing


def headline(counts: Dict[str, int], facts: List[tuple]) -> List[Flowable]:
    """The answer first: how many goals would move a KPI, one bar, and three figures."""
    total = sum(counts.values())
    direct = counts[LINK_LABELS['direct']]
    elements: List[Flowable] = [
        Paragraph(f'<font size="30"><b>{direct}</b></font><font size="13"> of {plural(total, "goal")} would move a KPI</font>',
                  ParagraphStyle('Headline', parent=TEXT, leading=36, spaceAfter=8)),
    ]
    if total:
        bar = Drawing(WIDTH, 22)
        for x, size, fill, count in _segments(bar, WIDTH, 22, [(LINK_FILL[s], counts[LINK_LABELS[s]]) for s in LINK_FILL], 5):
            if size > stringWidth(str(count), 'Helvetica-Bold', 10) + 12:
                bar.add(String(x + 7, 7.5, str(count), fontName='Helvetica-Bold', fontSize=10,
                               fillColor=colors.white if fill == LINK_FILL['direct'] else INK))
        elements += [bar, Spacer(1, 8)]
    elements.append(_legend(list(LINK_FILL), counts))
    label_style = ParagraphStyle('FactLabel', parent=TEXT, textColor=SOFT)
    value_style = ParagraphStyle('FactValue', parent=TEXT, fontName='Helvetica-Bold', fontSize=16, leading=20)
    elements += [Spacer(1, 10), Table(
        [[Paragraph(label, label_style) for label, _ in facts], [Paragraph(str(value), value_style) for _, value in facts]],
        colWidths=[WIDTH / len(facts)] * len(facts),
        style=[('LINEABOVE', (0, 0), (-1, 0), 0.75, LINE), ('LINEBELOW', (0, -1), (-1, -1), 0.75, LINE),
               ('LEFTPADDING', (0, 0), (-1, -1), 0), ('TOPPADDING', (0, 0), (-1, 0), 8), ('BOTTOMPADDING', (0, 0), (-1, 0), 1),
               ('TOPPADDING', (0, 1), (-1, 1), 0), ('BOTTOMPADDING', (0, 1), (-1, 1), 9)])]
    return elements


def kpi_bars(found: Dict[str, Any], owners: Dict[str, str]) -> List[Flowable]:
    """Goals behind each KPI. A long scorecard runs on to the next page."""
    kpis = found['kpis']
    empty = sum(not (k['direct'] + k['partial']) for k in kpis)
    says = f"{plural(empty, 'KPI has', 'KPIs have')} no goals behind {'it' if empty == 1 else 'them'}." if empty \
        else 'Every KPI has at least one goal.'
    longest = max([k['direct'] + k['partial'] for k in kpis] or [1]) or 1
    name_width, bar_width = 2.75 * inch, 2.2 * inch
    rows, style = [], [
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]
    for i, kpi in enumerate(kpis):
        if i == 0 or kpis[i - 1]['perspective'] != kpi['perspective']:
            style += [('TOPPADDING', (0, len(rows)), (-1, len(rows)), 9), ('SPAN', (0, len(rows)), (-1, len(rows))),
                      ('NOSPLIT', (0, len(rows)), (-1, len(rows) + 1))]  # never a heading alone at the foot of a page
            rows.append([Paragraph(escape(kpi['perspective']), GROUP), '', ''])
        name = f"<font color=\"#475569\">{escape(kpi['id'])}</font>&nbsp; {escape(kpi['name'])}"
        if owners.get(kpi['id']) in ('no_owner', 'several_owners'):
            name += f" <font color=\"#475569\">({KPI_LABELS[owners[kpi['id']]]})</font>"
        count = kpi['direct'] + kpi['partial']
        bar: Any = ''
        if count:
            bar = Drawing(bar_width, 11)
            _segments(bar, max(6, bar_width * count / longest), 11, [(LINK_FILL[s], kpi[s]) for s in ('direct', 'partial')], 3)
        kinds = [s for s in ('direct', 'partial') if kpi[s]]
        split = ', '.join(f'{kpi[s]} {s}' for s in kinds) if len(kinds) > 1 else ''.join(kinds)
        rows.append([Paragraph(name, TEXT), bar or Paragraph('No goals yet', NOTE_TIGHT),
                     Paragraph(f'<b>{count}</b>&nbsp; <font color="#475569">{split}</font>', TEXT) if count else ''])
    return [
        Paragraph(f'{says} The number beside each bar counts its goals.', NOTE),
        _legend(['direct', 'partial']),
        Table(rows, colWidths=[name_width, bar_width + 8, WIDTH - name_width - bar_width - 8], style=TableStyle(style))
        if rows else Paragraph('The strategy lists no KPIs.', TEXT),
    ]


NOTE_TIGHT = ParagraphStyle('NoteTight', parent=NOTE, spaceAfter=0)


class Upright(Flowable):
    """Text turned on its side, read from the bottom up."""

    LENGTH = 82

    def __init__(self, paragraph: Paragraph):
        super().__init__()
        self.paragraph = paragraph

    def wrap(self, width, height):
        _, self.depth = self.paragraph.wrap(self.LENGTH, 1000)
        self.room = width
        return width, self.LENGTH

    def draw(self):
        self.canv.saveState()
        self.canv.translate((self.room + self.depth) / 2, 0)
        self.canv.rotate(90)
        self.paragraph.drawOn(self.canv, 0, 0)
        self.canv.restoreState()


def team_map(found: Dict[str, Any]) -> List[Flowable]:
    """Which teams serve which KPI. The number is printed in every cell."""
    teams, kpis = found['teams'], found['kpis']
    busiest = max([n for k in kpis for n in k['teams'].values()] or [1]) or 1
    # One goal is always the palest shade, and the busiest cell the darkest. Halves round up, as on screen.
    shade = lambda n: int((len(SHADES) - 1) * (n - 1) / (busiest - 1) + 0.5) if busiest > 1 else 0

    name_width = 2.3 * inch if len(teams) > 5 else 2.8 * inch
    width = min(1.1 * inch, (WIDTH - name_width) / len(teams))
    longest_word = max(stringWidth(word, 'Helvetica', 8) for team in teams for word in team.split())
    upright = longest_word > width - 5  # a long name stands on its side rather than shrink or break
    head = ParagraphStyle('TeamHead', parent=TEXT, fontSize=8, leading=9.5, textColor=SOFT,
                          alignment=TA_LEFT if upright else TA_CENTER)
    name = lambda t: Upright(Paragraph(escape(t[:48]), head)) if upright else Paragraph(escape(t[:48]), head)
    rows = [[Paragraph('KPI', ParagraphStyle('KpiHead', parent=TEXT, textColor=SOFT)), *(name(t) for t in teams)]]
    style = [
        ('VALIGN', (0, 0), (-1, 0), 'BOTTOM'), ('VALIGN', (0, 1), (-1, -1), 'MIDDLE'), ('ALIGN', (1, 1), (-1, -1), 'CENTER'),
        ('FONTNAME', (1, 1), (-1, -1), 'Helvetica-Bold'), ('FONTSIZE', (1, 1), (-1, -1), 9),
        ('LEFTPADDING', (0, 0), (0, -1), 0), ('LEFTPADDING', (1, 0), (-1, -1), 2), ('RIGHTPADDING', (1, 0), (-1, -1), 2),
        ('TOPPADDING', (0, 1), (-1, -1), 5), ('BOTTOMPADDING', (0, 1), (-1, -1), 5),
        ('BACKGROUND', (1, 1), (-1, -1), EMPTY), ('GRID', (1, 1), (-1, -1), 2, colors.white),
    ]
    for r, kpi in enumerate(kpis, 1):
        rows.append([Paragraph(f"<font color=\"#475569\">{escape(kpi['id'])}</font>&nbsp; {escape(kpi['name'])}", TEXT),
                     *(str(kpi['teams'][t] or '') for t in teams)])
        for c, team in enumerate(teams, 1):
            count = kpi['teams'][team]
            if count:
                style += [('BACKGROUND', (c, r), (c, r), colors.HexColor(SHADES[shade(count)])),
                          ('TEXTCOLOR', (c, r), (c, r), INK if shade(count) < 2 else colors.white)]
    return [
        Paragraph('The number of goals linked to each KPI. Darker means more. An empty cell may be fine: not every team '
                  'serves every KPI.', NOTE),
        Table(rows, colWidths=[name_width] + [width] * len(teams), repeatRows=1, hAlign='LEFT', style=TableStyle(style)),
    ]
