"""
PDF Export Engine
Generates PDF reports from analysis results using ReportLab.
"""

import os
import re
from datetime import datetime
from typing import Dict, Any, List, Optional
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, Image, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from xml.sax.saxutils import escape

from scoring.rubric import plural

from .notes import ADVISORY, KPI_LABELS, STEP_LABELS, how_scored


def _text(value: Any, limit: int = 0) -> str:
    """Text that is safe to print: shortened only if too long, with & and < made harmless."""
    value = str(value or '').strip()
    if limit and len(value) > limit:
        value = value[:limit].rsplit(' ', 1)[0] + '...'
    return escape(value)


PERSPECTIVE_NAMES = {
    'financial': 'Financial',
    'customer': 'Customer',
    'internalProcess': 'Internal Process',
    'learningGrowth': 'Learning &amp; Growth',
}


class PDFExportEngine:
    """
    Generates PDF reports from strategic goal alignment analysis.
    Creates a professional consultant-ready document.
    """

    # Color scheme matching frontend
    COLORS = {
        'high': colors.Color(13/255, 148/255, 136/255),      # Teal
        'moderate': colors.Color(245/255, 158/255, 11/255),  # Amber
        'low': colors.Color(225/255, 29/255, 72/255),        # Rose
        'header': colors.Color(47/255, 84/255, 150/255),     # Dark blue
        'text': colors.black,
        'light_gray': colors.Color(0.9, 0.9, 0.9),
    }

    def __init__(
        self,
        strategic_framework: Dict[str, Any],
        analysis_results: List[Dict[str, Any]],
        recommendations: Optional[Dict[str, Dict[str, Any]]] = None,
        cascade: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize the PDF export engine.

        Args:
            strategic_framework: Strategic framework from StrategySynthesizer
            analysis_results: List of document analysis results
            recommendations: Optional dict mapping documentId to recommendations
        """
        self.framework = strategic_framework
        self.results = analysis_results
        self.recommendations = recommendations or {}
        self.cascade = cascade
        self.styles = getSampleStyleSheet()
        self._setup_styles()

    def _setup_styles(self):
        """Setup custom paragraph styles."""
        self.styles.add(ParagraphStyle(
            name='CustomTitle',
            parent=self.styles['Heading1'],
            fontSize=24,
            spaceAfter=30,
            textColor=self.COLORS['header'],
            alignment=TA_CENTER
        ))

        self.styles.add(ParagraphStyle(
            name='SectionHeader',
            parent=self.styles['Heading2'],
            fontSize=14,
            spaceBefore=20,
            spaceAfter=10,
            textColor=self.COLORS['header']
        ))

        self.styles.add(ParagraphStyle(
            name='SubSection',
            parent=self.styles['Heading3'],
            fontSize=12,
            spaceBefore=15,
            spaceAfter=8,
            textColor=self.COLORS['header']
        ))

        self.styles.add(ParagraphStyle(
            name='CustomBodyText',
            parent=self.styles['Normal'],
            fontSize=10,
            spaceAfter=8
        ))

        self.styles.add(ParagraphStyle(
            name='SmallText',
            parent=self.styles['Normal'],
            fontSize=8,
            textColor=colors.gray
        ))

    def generate_report(self, output_path: str) -> str:
        """
        Generate the complete PDF report.

        Args:
            output_path: Path to save the PDF file

        Returns:
            Path to the generated file
        """
        doc = SimpleDocTemplate(
            output_path,
            pagesize=letter,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=0.75*inch,
            bottomMargin=0.75*inch
        )

        story = []

        # Title page
        story.extend(self._create_title_page())
        story.append(PageBreak())

        # Executive summary
        story.extend(self._create_executive_summary())
        story.append(PageBreak())

        # Strategic framework summary
        story.extend(self._create_framework_summary())
        story.append(PageBreak())

        # Analysis results
        story.extend(self._create_analysis_section())

        # Gap analysis
        story.extend(self._create_gap_analysis_section())

        # Portfolio Strategic Analysis (Coherence)
        story.extend(self._create_portfolio_strategic_analysis())

        # Line of sight
        if self.cascade:
            story.append(PageBreak())
            story.extend(self._create_line_of_sight_section())

        # Recommendations overview
        if self.recommendations:
            story.append(PageBreak())
            story.extend(self._create_recommendations_section())

        doc.build(story)
        return output_path

    def _create_title_page(self) -> List:
        """Create title page content."""
        elements = []

        elements.append(Spacer(1, 2*inch))

        elements.append(Paragraph(
            "Strategic Goal Alignment Analysis",
            self.styles['CustomTitle']
        ))

        elements.append(Spacer(1, 0.5*inch))

        vision = self.framework.get('organizationalPurpose', {}).get('vision')
        if vision and not re.search(r'not (explicitly )?stated in', vision):
            elements.append(Paragraph(
                f"<b>Strategy:</b> {_text(vision, 120)}",
                ParagraphStyle('CenterBody', parent=self.styles['CustomBodyText'], alignment=TA_CENTER)
            ))
            elements.append(Spacer(1, 0.3*inch))

        elements.append(Paragraph(
            f"<b>Report Date:</b> {datetime.now().strftime('%B %d, %Y')}",
            ParagraphStyle('CenterBody', parent=self.styles['CustomBodyText'], alignment=TA_CENTER)
        ))

        elements.append(Paragraph(
            f"<b>Employees:</b> {len(self.results)}",
            ParagraphStyle('CenterBody', parent=self.styles['CustomBodyText'], alignment=TA_CENTER)
        ))

        elements.append(Spacer(1, 1.5*inch))

        elements.append(Paragraph(
            "Generated by Strategic Goal Alignment Analyzer (SGAA)",
            self.styles['SmallText']
        ))

        return elements

    def _create_executive_summary(self) -> List:
        """Create executive summary section."""
        elements = []

        elements.append(Paragraph("Executive Summary", self.styles['SectionHeader']))

        valid_results = [r for r in self.results if 'error' not in r]

        # Key metrics
        if valid_results:
            avg_alignment = sum(r.get('overallAlignmentScore', 0) for r in valid_results) / len(valid_results)
            avg_quality = sum(r.get('overallQualityScore', 0) for r in valid_results) / len(valid_results)
        else:
            avg_alignment = avg_quality = 0

        metrics_data = [
            ['Metric', 'Value'],
            ['Total Employees Analyzed', str(len(self.results))],
            ['Average Alignment Score', f"{avg_alignment:.1f}"],
            ['Average Goal Quality Score', f"{avg_quality:.1f}"],
        ]

        metrics_table = Table(metrics_data, colWidths=[3*inch, 2*inch])
        metrics_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.COLORS['header']),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.gray),
        ]))
        elements.append(metrics_table)
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph(how_scored(self.results), self.styles['SmallText']))
        elements.append(Paragraph(ADVISORY, self.styles['SmallText']))

        elements.append(Spacer(1, 0.3*inch))

        # Tier distribution
        elements.append(Paragraph("Tier Distribution", self.styles['SubSection']))

        tier_counts = {'High': 0, 'Moderate': 0, 'Low': 0}
        for result in valid_results:
            alignment = result.get('overallAlignmentScore', 0)
            quality = result.get('overallQualityScore', 0)
            composite = (alignment * 0.6) + (quality * 0.4)
            if composite >= 80:
                tier_counts['High'] += 1
            elif composite >= 50:
                tier_counts['Moderate'] += 1
            else:
                tier_counts['Low'] += 1

        tier_data = [['Tier', 'Count', 'Description']]
        tier_colors_map = {
            'High': (self.COLORS['high'], 'Strong Strategic Fit'),
            'Moderate': (self.COLORS['moderate'], 'Partial Alignment'),
            'Low': (self.COLORS['low'], 'Requires Revision')
        }

        for tier, count in tier_counts.items():
            tier_data.append([tier, str(count), tier_colors_map[tier][1]])

        tier_table = Table(tier_data, colWidths=[1.5*inch, 1*inch, 3*inch])
        tier_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.COLORS['header']),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.gray),
        ]))
        elements.append(tier_table)

        elements.append(Spacer(1, 0.3*inch))

        # Key findings
        elements.append(Paragraph("Key Findings", self.styles['SubSection']))

        findings = self._generate_key_findings()
        for finding in findings:
            elements.append(Paragraph(f"- {finding}", self.styles['CustomBodyText']))

        return elements

    def _create_framework_summary(self) -> List:
        """Create strategic framework summary section."""
        elements = []

        elements.append(Paragraph("Strategic Framework Summary", self.styles['SectionHeader']))

        purpose = self.framework.get('organizationalPurpose', {})

        # Vision and Mission
        elements.append(Paragraph("Vision", self.styles['SubSection']))
        elements.append(Paragraph(
            _text(purpose.get('vision'), 300) or 'Not stated in the document',
            self.styles['CustomBodyText']
        ))

        elements.append(Paragraph("Mission", self.styles['SubSection']))
        elements.append(Paragraph(
            _text(purpose.get('mission'), 300) or 'Not stated in the document',
            self.styles['CustomBodyText']
        ))

        # Strategic Perspectives
        elements.append(Paragraph("Strategic Perspectives (Balanced Scorecard)", self.styles['SubSection']))

        perspectives = self.framework.get('strategicPerspectives', {})
        for p_name, display_name in PERSPECTIVE_NAMES.items():
            p_data = perspectives.get(p_name, {})
            objectives = p_data.get('objectives', [])

            elements.append(Paragraph(f"<b>{display_name}</b> ({plural(len(objectives), 'objective')})", self.styles['CustomBodyText']))

            for obj in objectives[:3]:  # Show first 3
                obj_text = f"  - {_text(obj.get('id'))}: {_text(obj.get('objective'), 90)}"
                elements.append(Paragraph(obj_text, self.styles['SmallText']))

            if len(objectives) > 3:
                elements.append(Paragraph(f"  ... and {len(objectives) - 3} more", self.styles['SmallText']))

        return elements

    def _create_analysis_section(self) -> List:
        """Create detailed analysis results section."""
        elements = []

        elements.append(Paragraph("Individual Analysis Results", self.styles['SectionHeader']))

        # Summary table
        table_data = [['Employee', 'Alignment', 'Goal Quality', 'Band']]

        for result in self.results:
            if 'error' in result:
                continue

            metadata = result.get('employeeContext', {}) or result.get('employeeMetadata', {})
            name = metadata.get('employeeName', result.get('fileName', 'Unknown'))[:25]
            alignment = result.get('overallAlignmentScore', 0)
            quality = result.get('overallQualityScore', 0)
            composite = (alignment * 0.6) + (quality * 0.4)

            if composite >= 80:
                tier = 'High'
            elif composite >= 50:
                tier = 'Moderate'
            else:
                tier = 'Low'

            table_data.append([name, str(alignment), str(quality), tier])

        if len(table_data) > 1:
            summary_table = Table(table_data, colWidths=[3*inch, 1.2*inch, 1.2*inch, 1.2*inch])
            summary_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), self.COLORS['header']),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('GRID', (0, 0), (-1, -1), 1, colors.gray),
            ]))
            elements.append(summary_table)
        else:
            elements.append(Paragraph("No valid analysis results available.", self.styles['CustomBodyText']))

        return elements

    def _create_gap_analysis_section(self) -> List:
        """Create gap analysis section."""
        elements = []

        elements.append(Spacer(1, 0.3*inch))
        elements.append(Paragraph("Gap Analysis", self.styles['SectionHeader']))

        # Calculate objective coverage
        objective_coverage = self._calculate_objective_coverage()

        critical_gaps = [
            (obj_id, data) for obj_id, data in objective_coverage.items()
            if data['coverage_count'] == 0
        ]

        if critical_gaps:
            elements.append(Paragraph("Critical Gaps (No Coverage)", self.styles['SubSection']))
            for obj_id, data in critical_gaps[:5]:
                elements.append(Paragraph(
                    f"- {_text(obj_id)}: {_text(data['objective'], 90)} ({PERSPECTIVE_NAMES[data['perspective']]})",
                    self.styles['CustomBodyText']
                ))
            if len(critical_gaps) > 5:
                elements.append(Paragraph(f"... and {len(critical_gaps) - 5} more", self.styles['SmallText']))
        else:
            elements.append(Paragraph("Every strategic objective has at least one goal linked to it.", self.styles['CustomBodyText']))

        return elements

    def _create_portfolio_strategic_analysis(self) -> List:
        """Create portfolio strategic analysis (coherence) section."""
        elements = []

        # Calculate aggregate coherence metrics from analysis results
        portfolio_coherence = {
            'avg_score': 0,
            'total_strategic_drivers': 0,
            'total_busy_work': 0,
            'total_rogue_projects': 0,
            'total_distractions': 0,
            'analyses_with_coherence': 0,
        }

        for result in self.results:
            if 'error' in result:
                continue

            coherence_index = result.get('coherenceIndex')
            if coherence_index:
                portfolio_coherence['avg_score'] += coherence_index.get('score', 0)
                quadrant_dist = coherence_index.get('quadrantDistribution', {})
                portfolio_coherence['total_strategic_drivers'] += quadrant_dist.get('Strategic Driver', 0)
                portfolio_coherence['total_busy_work'] += quadrant_dist.get('Busy Work Trap', 0)
                portfolio_coherence['total_rogue_projects'] += quadrant_dist.get('Rogue Project', 0)
                portfolio_coherence['total_distractions'] += quadrant_dist.get('Distraction', 0)
                portfolio_coherence['analyses_with_coherence'] += 1

        # Skip section if no coherence data available
        if portfolio_coherence['analyses_with_coherence'] == 0:
            return elements

        # Calculate average
        portfolio_coherence['avg_score'] = round(
            portfolio_coherence['avg_score'] / portfolio_coherence['analyses_with_coherence']
        )

        total_goals = (
            portfolio_coherence['total_strategic_drivers'] +
            portfolio_coherence['total_busy_work'] +
            portfolio_coherence['total_rogue_projects'] +
            portfolio_coherence['total_distractions']
        )

        elements.append(PageBreak())
        elements.append(Paragraph("Portfolio Strategic Analysis", self.styles['SectionHeader']))

        # Coherence Score Summary
        elements.append(Paragraph("Portfolio Coherence Index", self.styles['SubSection']))

        avg_score = portfolio_coherence['avg_score']
        if avg_score >= 80:
            verdict = "Mostly strategy-linked results"
            verdict_color = self.COLORS['high']
        elif avg_score >= 50:
            verdict = "Linked, but light on results"
            verdict_color = self.COLORS['moderate']
        else:
            verdict = "Weak link to the strategy"
            verdict_color = self.COLORS['low']

        coherence_data = [
            ['Metric', 'Value'],
            ['Average Coherence Score', f"{avg_score} out of 100"],
            ['Overall Assessment', verdict],
            ['Employees', str(portfolio_coherence['analyses_with_coherence'])],
            ['Total Goals Classified', str(total_goals)],
        ]

        coherence_table = Table(coherence_data, colWidths=[3*inch, 2*inch])
        coherence_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.COLORS['header']),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.gray),
        ]))
        elements.append(coherence_table)

        elements.append(Spacer(1, 0.3*inch))

        # Goal Classification Distribution
        elements.append(Paragraph("Goal Classification Distribution", self.styles['SubSection']))

        quadrant_data = [
            ['Category', 'Count', 'Percentage', 'Description'],
            [
                'Strategic Drivers',
                str(portfolio_coherence['total_strategic_drivers']),
                f"{round((portfolio_coherence['total_strategic_drivers'] / max(total_goals, 1)) * 100)}%",
                'Linked, states a result'
            ],
            [
                'Busy Work Traps',
                str(portfolio_coherence['total_busy_work']),
                f"{round((portfolio_coherence['total_busy_work'] / max(total_goals, 1)) * 100)}%",
                'Linked, describes an activity'
            ],
            [
                'Rogue Projects',
                str(portfolio_coherence['total_rogue_projects']),
                f"{round((portfolio_coherence['total_rogue_projects'] / max(total_goals, 1)) * 100)}%",
                'States a result, no link found'
            ],
            [
                'Distractions',
                str(portfolio_coherence['total_distractions']),
                f"{round((portfolio_coherence['total_distractions'] / max(total_goals, 1)) * 100)}%",
                'No link found, no result stated'
            ],
        ]

        quadrant_table = Table(quadrant_data, colWidths=[1.5*inch, 0.8*inch, 1*inch, 2.5*inch])
        quadrant_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.COLORS['header']),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('BACKGROUND', (0, 1), (-1, 1), colors.Color(0.9, 1, 0.95)),  # Light green for Strategic Drivers
            ('BACKGROUND', (0, 2), (-1, 2), colors.Color(1, 0.98, 0.9)),  # Light amber for Busy Work
            ('BACKGROUND', (0, 3), (-1, 3), colors.Color(1, 0.95, 0.9)),  # Light orange for Rogue
            ('BACKGROUND', (0, 4), (-1, 4), colors.Color(0.95, 0.95, 0.95)),  # Light gray for Distractions
            ('ALIGN', (1, 1), (2, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 1, colors.gray),
        ]))
        elements.append(quadrant_table)

        elements.append(Spacer(1, 0.3*inch))

        elements.append(Paragraph("What This Shows", self.styles['SubSection']))

        strategic_pct = round((portfolio_coherence['total_strategic_drivers'] / max(total_goals, 1)) * 100)

        summary = (
            f"{portfolio_coherence['total_strategic_drivers']} of {total_goals} goals ({strategic_pct}%) are linked to the "
            f"strategy and state a result. {plural(portfolio_coherence['total_busy_work'], 'is', 'are')} linked but without a result, "
            f"{plural(portfolio_coherence['total_rogue_projects'], 'states', 'state')} a result with no link in the wording, and "
            f"{plural(portfolio_coherence['total_distractions'], 'has', 'have')} neither."
        )

        elements.append(Paragraph(summary, self.styles['CustomBodyText']))

        elements.append(Spacer(1, 0.2*inch))

        elements.append(Paragraph("Next Steps", self.styles['SubSection']))

        actions = []
        if portfolio_coherence['total_busy_work'] > 0:
            actions.append(f"Ask what result is expected from {plural(portfolio_coherence['total_busy_work'], 'goal that only names', 'goals that only name')} an activity")
        scored = [g for a in self.results for g in a.get('goals', []) if g.get('assessed')]
        unsaid = sum(bool(g.get('reachesUnsaid')) for g in scored)
        unlinked = portfolio_coherence['total_rogue_projects'] + portfolio_coherence['total_distractions'] - unsaid
        if unsaid > 0:
            actions.append(f"Reword {plural(unsaid, 'goal')} so that the link to a KPI shows in the goal itself")
        if unlinked > 0:
            actions.append(f"Agree which KPI or priority {plural(unlinked, 'unlinked goal supports', 'unlinked goals support')}, or whether to drop them")
        if not actions:
            actions.append("No gaps were found in the wording. Check that each goal is realistic and right for the role")

        for i, action in enumerate(actions, 1):
            elements.append(Paragraph(f"{i}. {action}", self.styles['CustomBodyText']))

        return elements

    def _create_line_of_sight_section(self) -> List:
        """How goals connect to each other and up to the strategy."""
        body, small, heading = self.styles['CustomBodyText'], self.styles['SmallText'], self.styles['SubSection']
        summary = self.cascade['summary']
        grid = [
            ('BACKGROUND', (0, 0), (-1, 0), self.COLORS['header']), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ]
        cell = ParagraphStyle('Cell', parent=self.styles['Normal'], fontSize=9, leading=11)
        elements = [
            Paragraph('Line of Sight', self.styles['SectionHeader']),
            Paragraph(f"{summary['reachStrategy']} of {plural(summary['goals'], 'goal')} reach a KPI or priority with every "
                      'step shown.', body),
            Paragraph('How goals were passed on', heading),
            Table([['Step up', 'Goals']] + [[STEP_LABELS[l], str(n)] for l, n in summary['labels'].items()],
                  colWidths=[3*inch, 1*inch], style=TableStyle(grid)),
            Paragraph('Who owns each KPI', heading),
        ]
        rows = [['KPI or priority', 'Status', 'Owner', 'Others']]
        for kpi in self.cascade['kpis']:
            others = kpi['contributors'] + kpi['monitors'] + kpi['roleNotStated']
            rows.append([Paragraph(_text(text), cell) for text in (
                f"{kpi['id']}: {kpi['text']}", KPI_LABELS[kpi['status']], ', '.join(kpi['owners']),
                ', '.join(others[:4]) + (f' and {len(others) - 4} more' if len(others) > 4 else ''))])
        elements.append(Table(rows, colWidths=[2.9*inch, 1.3*inch, 1.3*inch, 1.5*inch], repeatRows=1, style=TableStyle(grid)))
        waiting = [p for p in self.cascade['partnerships'] if p['status'] == 'one_sided']
        if waiting:
            elements.append(Paragraph('Shared work not yet confirmed', heading))
            elements.extend(Paragraph(f"- {_text(p['to'])} has not listed {_text(p['from'])} in return.", body) for p in waiting[:10])
            if len(waiting) > 10:
                elements.append(Paragraph(f'... and {len(waiting) - 10} more. The Excel export has the full list.', small))
        return elements

    def _create_recommendations_section(self) -> List:
        """Create recommendations overview section."""
        elements = []

        elements.append(Paragraph("Recommendations Overview", self.styles['SectionHeader']))

        elements.append(Paragraph(
            "Suggested starting points for a conversation between manager and employee. Blanks in [brackets] are for them to fill in.",
            self.styles['CustomBodyText']
        ))

        suggested = [r for r in self.results if 'error' not in r
                     and self.recommendations.get(r.get('documentId', ''), {}).get('recommendations')]
        if not suggested:
            elements.append(Paragraph("None yet. Open a person's scorecard and choose Suggest better wording.", self.styles['CustomBodyText']))

        for result in suggested[:5]:
            doc_id = result.get('documentId', '')
            doc_recs = self.recommendations[doc_id]['recommendations']

            metadata = result.get('employeeContext', {}) or result.get('employeeMetadata', {})
            name = metadata.get('employeeName', result.get('fileName', 'Unknown'))

            elements.append(Paragraph(f"<b>{_text(name)}</b>", self.styles['SubSection']))

            for rec in doc_recs[:2]:  # Show first 2 recommendations per person
                elements.append(Paragraph(
                    f"- {_text(rec.get('suggestedWording'))}", self.styles['CustomBodyText']
                ))

        elements.append(Spacer(1, 0.3*inch))
        elements.append(Paragraph(
            "For complete recommendations, please refer to the Excel export.",
            self.styles['SmallText']
        ))

        return elements

    def _generate_key_findings(self) -> List[str]:
        """Generate key findings from analysis."""
        findings = []
        valid_results = [r for r in self.results if 'error' not in r]

        if not valid_results:
            return ["No valid analyses to generate findings."]

        # Average alignment
        avg_alignment = sum(r.get('overallAlignmentScore', 0) for r in valid_results) / len(valid_results)
        if avg_alignment >= 75:
            findings.append(f"Most goals link directly to the strategy (average alignment {avg_alignment:.0f} out of 100)")
        elif avg_alignment >= 50:
            findings.append(f"Many goals link to the strategy only in part (average alignment {avg_alignment:.0f} out of 100)")
        else:
            findings.append(f"Few goals link to the strategy (average alignment {avg_alignment:.0f} out of 100)")

        # Tier distribution insight
        low_count = sum(
            1 for r in valid_results
            if (r.get('overallAlignmentScore', 0) * 0.6 + r.get('overallQualityScore', 0) * 0.4) < 50
        )
        if low_count > 0:
            findings.append(f"{low_count} of {len(valid_results)} people have goals that need rework")

        # Coverage gaps
        objective_coverage = self._calculate_objective_coverage()
        critical_gaps = sum(1 for d in objective_coverage.values() if d['coverage_count'] == 0)
        if critical_gaps > 0:
            findings.append(f"{critical_gaps} of {len(objective_coverage)} strategic objectives have no goal linked to them")

        return findings

    def _calculate_objective_coverage(self) -> Dict[str, Dict[str, Any]]:
        """Calculate coverage for each strategic objective."""
        objective_coverage = {}

        perspectives = self.framework.get('strategicPerspectives', {})
        for p_name in ['financial', 'customer', 'internalProcess', 'learningGrowth']:
            p_data = perspectives.get(p_name, {})
            for obj in p_data.get('objectives', []):
                obj_id = obj.get('id', '')
                covered_by = []

                for result in self.results:
                    if 'error' in result:
                        continue

                    for goal in result.get('goals', []):
                        if obj_id in goal.get('alignedObjectives', []):
                            covered_by.append(result.get('fileName', 'Unknown'))
                            break

                objective_coverage[obj_id] = {
                    'objective': obj.get('objective', ''),
                    'perspective': p_name,
                    'coverage_count': len(set(covered_by)),
                    'covered_by': list(set(covered_by))
                }

        return objective_coverage


def generate_pdf_export(
    strategic_framework: Dict[str, Any],
    analysis_results: List[Dict[str, Any]],
    recommendations: Optional[Dict[str, Dict[str, Any]]] = None,
    output_path: Optional[str] = None
) -> str:
    """
    Convenience function to generate PDF export.

    Args:
        strategic_framework: Strategic framework data
        analysis_results: List of analysis results
        recommendations: Optional recommendations dict
        output_path: Optional output path (defaults to temp file)

    Returns:
        Path to generated PDF file
    """
    if not output_path:
        import tempfile
        output_path = tempfile.mktemp(suffix='.pdf')

    engine = PDFExportEngine(strategic_framework, analysis_results, recommendations)
    return engine.generate_report(output_path)
