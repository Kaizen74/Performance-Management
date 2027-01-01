"""
Excel Export Engine
Generates comprehensive Excel workbook consolidating all employee goal analyses.
Following openpyxl best practices.
"""

import os
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from scoring.rubric import PERSPECTIVE_NAMES

from .notes import ADVISORY, KPI_LABELS, SIGHT_LABELS, STEP_LABELS, how_scored
from openpyxl.chart import RadarChart, Reference, BarChart


class ExcelExportEngine:
    """
    Generates master Excel export with all employee goal analyses.
    Creates a multi-sheet workbook following consultant-ready formatting standards.
    """

    # Color scheme matching frontend
    COLORS = {
        'high': '0D9488',      # Teal - High alignment (>80)
        'moderate': 'F59E0B',  # Amber - Moderate (50-79)
        'low': 'E11D48',       # Rose - Low (<50)
        'header': '2F5496',    # Dark blue header
        'header_alt': '4472C4',  # Alt blue header
        'success': '548235',   # Green for recommendations
        'background': 'C6EFCE',  # Light green
        'warning': 'FFEB9C',   # Light yellow
        'danger': 'FFC7CE',    # Light red
        'white': 'FFFFFF',
    }

    def __init__(
        self,
        strategic_framework: Dict[str, Any],
        analysis_results: List[Dict[str, Any]],
        recommendations: Optional[Dict[str, Dict[str, Any]]] = None,
        cascade: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize the Excel export engine.

        Args:
            strategic_framework: Strategic framework from StrategySynthesizer
            analysis_results: List of document analysis results from AlignmentAnalyzer
            recommendations: Optional dict mapping documentId to recommendations
            cascade: Optional line of sight from build_cascade
        """
        self.framework = strategic_framework
        self.results = analysis_results
        self.recommendations = recommendations or {}
        self.cascade = cascade
        self.wb = Workbook()
        self._thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )

    def generate_workbook(self, output_path: str) -> str:
        """
        Generate the complete Excel workbook.

        Args:
            output_path: Path to save the Excel file

        Returns:
            Path to the generated file
        """
        self._create_executive_summary_sheet()
        self._create_employee_details_sheet()
        self._create_alignment_matrix_sheet()
        self._create_recommendations_sheet()
        self._create_gap_analysis_sheet()
        self._create_evidence_sheet()
        if self.cascade:
            self._create_line_of_sight_sheets()

        # Remove default sheet if empty
        if 'Sheet' in self.wb.sheetnames and len(self.wb.sheetnames) > 1:
            del self.wb['Sheet']

        self.wb.save(output_path)
        return output_path

    def _create_executive_summary_sheet(self):
        """Create executive summary with key metrics."""
        ws = self.wb.active
        ws.title = "Executive Summary"

        # Title
        ws['A1'] = "Strategic Goal Alignment Analysis - Executive Summary"
        ws['A1'].font = Font(bold=True, size=16)
        ws.merge_cells('A1:F1')

        # Analysis metadata
        ws['A3'] = "Analysis Date:"
        ws['B3'] = datetime.now().strftime("%Y-%m-%d %H:%M")
        ws['A3'].font = Font(bold=True)

        ws['A4'] = "Total Employees Analyzed:"
        ws['B4'] = len(self.results)
        ws['A4'].font = Font(bold=True)

        # Calculate stats from results
        valid_results = [r for r in self.results if 'error' not in r]

        ws['A5'] = "Average Alignment Score:"
        if valid_results:
            ws['B5'] = f"=AVERAGE('Employee Details'!E2:E{len(self.results)+1})"
        else:
            ws['B5'] = 0
        ws['A5'].font = Font(bold=True)

        ws['A6'] = "Average Goal Quality Score:"
        if valid_results:
            ws['B6'] = f"=AVERAGE('Employee Details'!F2:F{len(self.results)+1})"
        else:
            ws['B6'] = 0
        ws['A6'].font = Font(bold=True)

        ws['A7'] = "Average Coherence Score:"
        if valid_results:
            ws['B7'] = f"=AVERAGE('Employee Details'!G2:G{len(self.results)+1})"
        else:
            ws['B7'] = 0
        ws['A7'].font = Font(bold=True)

        ws['A8'] = how_scored(self.results)
        ws['A9'] = ADVISORY
        for note in ('A8', 'A9'):
            ws[note].font = Font(italic=True, color='555555')
            ws[note].alignment = Alignment(wrap_text=True, vertical='top')
            ws.merge_cells(f'{note}:F{note[1:]}')
            ws.row_dimensions[int(note[1:])].height = 32

        # Score Distribution by Seniority
        ws['A10'] = "Score Distribution by Seniority Level"
        ws['A10'].font = Font(bold=True, size=12)
        ws.merge_cells('A10:F10')

        # Headers for seniority breakdown
        headers = ['Seniority', 'Count', 'Avg Alignment', 'Avg Goal Quality', 'Avg Coherence', 'Avg Composite']
        header_fill = PatternFill('solid', fgColor=self.COLORS['header'])
        header_font = Font(bold=True, color=self.COLORS['white'])

        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=11, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center')
            cell.border = self._thin_border

        # Calculate seniority stats
        seniority_stats = self._calculate_seniority_stats()
        for row_idx, (level, stats) in enumerate(seniority_stats.items(), 12):
            ws.cell(row=row_idx, column=1, value=level.title()).border = self._thin_border
            ws.cell(row=row_idx, column=2, value=stats['count']).border = self._thin_border
            ws.cell(row=row_idx, column=3, value=stats['avg_alignment']).border = self._thin_border
            ws.cell(row=row_idx, column=4, value=stats['avg_quality']).border = self._thin_border
            ws.cell(row=row_idx, column=5, value=stats['avg_coherence']).border = self._thin_border
            ws.cell(row=row_idx, column=6, value=stats['avg_composite']).border = self._thin_border

        # Tier Distribution
        tier_row = 17
        ws[f'A{tier_row}'] = "Tier Distribution"
        ws[f'A{tier_row}'].font = Font(bold=True, size=12)

        tier_headers = ['Tier', 'Count', 'Percentage']
        for col, header in enumerate(tier_headers, 1):
            cell = ws.cell(row=tier_row + 1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.border = self._thin_border

        tier_dist = self._calculate_tier_distribution()
        tier_colors = {'High': 'high', 'Moderate': 'moderate', 'Low': 'low'}
        for row_idx, (tier, data) in enumerate(tier_dist.items(), tier_row + 2):
            tier_cell = ws.cell(row=row_idx, column=1, value=tier)
            tier_cell.fill = PatternFill('solid', fgColor=self.COLORS[tier_colors[tier]])
            tier_cell.border = self._thin_border
            ws.cell(row=row_idx, column=2, value=data['count']).border = self._thin_border
            ws.cell(row=row_idx, column=3, value=f"{data['percentage']:.1f}%").border = self._thin_border

        # Strategic Coverage Overview
        cov_row = 23
        ws[f'A{cov_row}'] = "Strategic Perspective Coverage"
        ws[f'A{cov_row}'].font = Font(bold=True, size=12)

        cov_headers = ['Perspective', 'KPIs With a Linked Goal', 'Status']
        for col, header in enumerate(cov_headers, 1):
            cell = ws.cell(row=cov_row + 1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.border = self._thin_border

        coverage_stats = self._calculate_perspective_coverage()
        for row_idx, (perspective, (covered, total)) in enumerate(coverage_stats.items(), cov_row + 2):
            ws.cell(row=row_idx, column=1, value=PERSPECTIVE_NAMES.get(perspective, perspective)).border = self._thin_border
            ws.cell(row=row_idx, column=2, value=f"{covered} of {total}").border = self._thin_border
            status_cell = ws.cell(row=row_idx, column=3)
            if not total:
                status_cell.value = "Not in this strategy"
            elif covered == total:
                status_cell.value = "All covered"
            elif covered:
                status_cell.value = "Some covered"
                status_cell.fill = PatternFill('solid', fgColor=self.COLORS['warning'])
            else:
                status_cell.value = "None covered"
                status_cell.fill = PatternFill('solid', fgColor=self.COLORS['danger'])
            status_cell.border = self._thin_border

        # Auto-fit columns
        for col in range(1, 7):
            ws.column_dimensions[get_column_letter(col)].width = 18 if col > 1 else 30
        ws.column_dimensions['B'].width = 24
        for row in range(5, 8):
            ws[f'B{row}'].number_format = '0.0'

    def _create_employee_details_sheet(self):
        """Create master employee details with all data."""
        ws = self.wb.create_sheet("Employee Details")

        # Column headers
        headers = [
            'Employee Name',           # A
            'Job Title',               # B
            'Department',              # C
            'Seniority Level',         # D
            'Alignment Score',         # E
            'Goal Quality Score',      # F
            'Coherence Score',         # G
            'Goals With No Link Found',# H
            'Weighted Composite',      # I
            'Tier',                    # J
            'Original Goals',          # K
            'Goal Count',              # L
            'Strategic Coverage %',    # M
            'What To Fix',             # N
            'Proposed Adjustment 1',   # O
            'Proposed Adjustment 2',   # P
            'Proposed Adjustment 3',   # Q
            'Proposed Adjustment 4',   # R
            'Proposed Adjustment 5'    # S
        ]

        # Write headers with formatting
        header_fill = PatternFill('solid', fgColor=self.COLORS['header'])
        header_font = Font(bold=True, color=self.COLORS['white'])

        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center', wrap_text=True)
            cell.border = self._thin_border

        # Freeze header row
        ws.freeze_panes = 'A2'

        # Write data rows
        for row_idx, result in enumerate(self.results, 2):
            if 'error' in result:
                # Handle error results
                ws.cell(row=row_idx, column=1, value=result.get('fileName', 'Unknown'))
                ws.cell(row=row_idx, column=5, value="ERROR")
                continue

            # Employee metadata - check both 'employeeContext' (analysis) and 'employeeMetadata' (document)
            metadata = result.get('employeeContext', {}) or result.get('employeeMetadata', {})
            ws.cell(row=row_idx, column=1, value=metadata.get('employeeName', result.get('fileName', 'Unknown')))
            ws.cell(row=row_idx, column=2, value=metadata.get('jobTitle', 'N/A'))
            ws.cell(row=row_idx, column=3, value=metadata.get('department', 'N/A'))
            ws.cell(row=row_idx, column=4, value=metadata.get('seniorityLevel', 'N/A'))

            # Scores
            alignment = result.get('overallAlignmentScore', 0)
            quality = result.get('overallQualityScore', 0)
            coherence = result.get('coherenceIndex', {}).get('score', 0)
            unlinked = sum(1 for g in result.get('goals', []) if g.get('assessed') and not g.get('links'))

            ws.cell(row=row_idx, column=5, value=alignment)
            ws.cell(row=row_idx, column=6, value=quality)
            ws.cell(row=row_idx, column=7, value=coherence)
            ws.cell(row=row_idx, column=8, value=unlinked)

            # Weighted composite score
            composite = (alignment * 0.6) + (quality * 0.4)
            ws.cell(row=row_idx, column=9, value=round(composite, 1))

            # Tier formula based on composite score
            ws.cell(row=row_idx, column=10,
                    value=f'=IF(I{row_idx}>=80,"High",IF(I{row_idx}>=50,"Moderate","Low"))')

            # Original goals (concatenated)
            original_goals = "; ".join([g.get('goalText', '')[:100] for g in result.get('goals', [])])
            ws.cell(row=row_idx, column=11, value=original_goals[:500])

            ws.cell(row=row_idx, column=12, value=len(result.get('goals', [])))

            # Strategic coverage calculation
            coverage = result.get('strategicCoverage', {})
            total_covered = sum([p.get('covered', 0) for p in coverage.values()])
            total_possible = sum([p.get('total', 1) for p in coverage.values()])
            coverage_pct = (total_covered / total_possible * 100) if total_possible > 0 else 0
            ws.cell(row=row_idx, column=13, value=f"{coverage_pct:.1f}%")

            # Primary gaps from recommendations
            recs = result.get('recommendations', [])
            gaps = "; ".join(recs[:2]) if recs else "No gaps identified"
            ws.cell(row=row_idx, column=14, value=gaps[:300])

            # Get recommendations for this document
            doc_id = result.get('documentId', '')
            doc_recs = self.recommendations.get(doc_id, {}).get('recommendations', [])

            # Proposed adjustments
            for i in range(5):
                if i < len(doc_recs):
                    rec = doc_recs[i]
                    goal_obj = rec.get('suggestedWording', '')
                    ws.cell(row=row_idx, column=15+i, value=goal_obj[:200])
                else:
                    ws.cell(row=row_idx, column=15+i, value='')

        # Apply score color formatting
        self._apply_score_formatting(ws, len(self.results))

        # Auto-fit column widths
        column_widths = [20, 25, 18, 15, 12, 12, 12, 15, 15, 10, 50, 10, 15, 40, 40, 40, 40, 40, 40]
        for col, width in enumerate(column_widths, 1):
            ws.column_dimensions[get_column_letter(col)].width = width

    def _create_alignment_matrix_sheet(self):
        """
        Creates heatmap-style matrix showing which employees' goals
        align to which strategic objectives.
        """
        ws = self.wb.create_sheet("Alignment Matrix")

        # Get all strategic objectives
        objectives = []
        perspectives = self.framework.get('strategicPerspectives', {})
        for p_name in ['financial', 'customer', 'internalProcess', 'learningGrowth']:
            p_data = perspectives.get(p_name, {})
            for obj in p_data.get('objectives', []):
                obj_text = f"{obj.get('id', 'X')}: {obj.get('objective', 'Unknown')[:35]}"
                objectives.append((p_name, obj.get('id', ''), obj_text))

        # Title
        ws['A1'] = "Strategic Objective Alignment Matrix"
        ws['A1'].font = Font(bold=True, size=14)
        ws.merge_cells(f'A1:{get_column_letter(len(self.results)+2)}1')

        # Headers: Employee names across columns
        header_fill = PatternFill('solid', fgColor=self.COLORS['header'])
        header_font = Font(bold=True, color=self.COLORS['white'])

        ws.cell(row=3, column=1, value="Perspective").font = header_font
        ws.cell(row=3, column=1).fill = header_fill
        ws.cell(row=3, column=2, value="Strategic Objective").font = header_font
        ws.cell(row=3, column=2).fill = header_fill

        for col, result in enumerate(self.results, 3):
            metadata = result.get('employeeContext', {}) or result.get('employeeMetadata', {})
            name = metadata.get('employeeName', result.get('fileName', f'Doc {col-2}'))
            cell = ws.cell(row=3, column=col, value=name[:15])
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center', text_rotation=45)

        # Rows: Strategic objectives
        for row, (perspective, obj_id, obj_text) in enumerate(objectives, 4):
            # Perspective column
            ws.cell(row=row, column=1, value=PERSPECTIVE_NAMES.get(perspective, perspective))
            ws.cell(row=row, column=2, value=obj_text)

            for col, result in enumerate(self.results, 3):
                # Check if any of this employee's goals align to this objective
                aligned = False
                for goal in result.get('goals', []):
                    if obj_id in goal.get('alignedObjectives', []):
                        aligned = True
                        break

                cell = ws.cell(row=row, column=col)
                if aligned:
                    cell.value = "X"
                    cell.fill = PatternFill('solid', fgColor='90EE90')  # Light green
                    cell.alignment = Alignment(horizontal='center')
                else:
                    cell.value = ""
                cell.border = self._thin_border

        # Set column widths
        ws.column_dimensions['A'].width = 15
        ws.column_dimensions['B'].width = 40
        for col in range(3, len(self.results) + 3):
            ws.column_dimensions[get_column_letter(col)].width = 12

    def _create_recommendations_sheet(self):
        """Create recommendations summary sheet."""
        ws = self.wb.create_sheet("Recommendations")

        headers = [
            'Employee Name',
            'Current Score',
            'Recommendation #',
            'Original Goal',
            'What To Fix',
            'Suggested Wording (fill in the blanks together)',
            'KPI or Priority',
            'Questions To Settle'
        ]

        header_fill = PatternFill('solid', fgColor=self.COLORS['success'])
        header_font = Font(bold=True, color=self.COLORS['white'])

        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.border = self._thin_border

        ws.freeze_panes = 'A2'

        row_idx = 2
        for result in self.results:
            if 'error' in result:
                continue

            doc_id = result.get('documentId', '')
            doc_recs = self.recommendations.get(doc_id, {}).get('recommendations', [])
            metadata = result.get('employeeContext', {}) or result.get('employeeMetadata', {})
            employee_name = metadata.get('employeeName', result.get('fileName', 'Unknown'))
            current_score = result.get('overallAlignmentScore', 0)

            if not doc_recs:
                # Add row indicating no recommendations
                ws.cell(row=row_idx, column=1, value=employee_name)
                ws.cell(row=row_idx, column=2, value=current_score)
                ws.cell(row=row_idx, column=3, value="N/A")
                ws.cell(row=row_idx, column=4, value="No recommendations generated")
                row_idx += 1
                continue

            for i, rec in enumerate(doc_recs, 1):
                ws.cell(row=row_idx, column=1, value=employee_name)
                ws.cell(row=row_idx, column=2, value=current_score)
                ws.cell(row=row_idx, column=3, value=i)

                ws.cell(row=row_idx, column=4, value=rec.get('originalGoal', ''))
                ws.cell(row=row_idx, column=5, value=' '.join(rec.get('gaps', [])))
                ws.cell(row=row_idx, column=6, value=rec.get('suggestedWording', ''))
                ws.cell(row=row_idx, column=7, value=', '.join(l['itemId'] for l in rec.get('links', [])))
                ws.cell(row=row_idx, column=8, value=' '.join(rec.get('questions', [])))

                row_idx += 1

        # Set column widths
        column_widths = [20, 12, 15, 50, 40, 60, 16, 60]
        for col, width in enumerate(column_widths, 1):
            ws.column_dimensions[get_column_letter(col)].width = width

    def _create_gap_analysis_sheet(self):
        """Create gap analysis sheet."""
        ws = self.wb.create_sheet("Gap Analysis")

        # Title
        ws['A1'] = "Strategic Objective Gap Analysis"
        ws['A1'].font = Font(bold=True, size=14)
        ws.merge_cells('A1:F1')

        # Calculate objective coverage
        objective_coverage = self._calculate_objective_coverage()

        headers = ['Objective ID', 'Objective', 'Perspective', 'Coverage Count', 'Employees Covering', 'Gap Status']
        header_fill = PatternFill('solid', fgColor=self.COLORS['header'])
        header_font = Font(bold=True, color=self.COLORS['white'])

        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.border = self._thin_border

        ws.freeze_panes = 'A4'

        for row, (obj_id, data) in enumerate(objective_coverage.items(), 4):
            ws.cell(row=row, column=1, value=obj_id).border = self._thin_border
            ws.cell(row=row, column=2, value=data['objective'][:50]).border = self._thin_border
            ws.cell(row=row, column=3, value=PERSPECTIVE_NAMES[data['perspective']]).border = self._thin_border
            ws.cell(row=row, column=4, value=data['coverage_count']).border = self._thin_border

            covered_names = ", ".join(data['covered_by'][:5])
            if len(data['covered_by']) > 5:
                covered_names += f" (+{len(data['covered_by']) - 5} more)"
            ws.cell(row=row, column=5, value=covered_names).border = self._thin_border

            # Gap status with conditional formatting
            gap_cell = ws.cell(row=row, column=6)
            if data['coverage_count'] == 0:
                gap_cell.value = "CRITICAL GAP"
                gap_cell.fill = PatternFill('solid', fgColor=self.COLORS['danger'])
            elif data['coverage_count'] < 3:
                gap_cell.value = "PARTIAL COVERAGE"
                gap_cell.fill = PatternFill('solid', fgColor=self.COLORS['warning'])
            else:
                gap_cell.value = "ADEQUATE"
                gap_cell.fill = PatternFill('solid', fgColor=self.COLORS['background'])
            gap_cell.border = self._thin_border

        # Summary section
        summary_row = len(objective_coverage) + 6
        ws.cell(row=summary_row, column=1, value="Summary").font = Font(bold=True, size=12)

        critical_gaps = sum(1 for d in objective_coverage.values() if d['coverage_count'] == 0)
        partial_coverage = sum(1 for d in objective_coverage.values() if 0 < d['coverage_count'] < 3)
        adequate = sum(1 for d in objective_coverage.values() if d['coverage_count'] >= 3)

        ws.cell(row=summary_row + 1, column=1, value="Critical Gaps:")
        ws.cell(row=summary_row + 1, column=2, value=critical_gaps)
        ws.cell(row=summary_row + 2, column=1, value="Partial Coverage:")
        ws.cell(row=summary_row + 2, column=2, value=partial_coverage)
        ws.cell(row=summary_row + 3, column=1, value="Adequate Coverage:")
        ws.cell(row=summary_row + 3, column=2, value=adequate)

        # Set column widths
        column_widths = [15, 50, 15, 15, 40, 18]
        for col, width in enumerate(column_widths, 1):
            ws.column_dimensions[get_column_letter(col)].width = width

    def _create_evidence_sheet(self):
        """One row per goal, with the words behind its score, so any score can be checked."""
        ws = self.wb.create_sheet("Goal Evidence")
        headers = [
            'Employee Name', 'Goal', 'Weight', 'Link', 'KPI or Priority', 'Words in the goal',
            'Words in the strategy', 'Why', 'Alignment', 'Goal Quality',
            'Specific', 'Has a target', 'Has a date', 'States a result', 'Type',
        ]
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True, color=self.COLORS['white'])
            cell.fill = PatternFill('solid', fgColor=self.COLORS['header'])
            cell.alignment = Alignment(horizontal='center', wrap_text=True)
            cell.border = self._thin_border
        ws.freeze_panes = 'C2'

        labels = {'direct': 'Direct', 'partial': 'Partial', 'none': 'No link found'}
        row = 2
        for result in self.results:
            if 'error' in result:
                continue
            person = result.get('employeeContext') or result.get('employeeMetadata') or {}
            name = person.get('employeeName') or result.get('fileName', 'Unknown')
            for goal in result.get('goals', []):
                if not goal.get('assessed', True):
                    values = [name, goal.get('goalText'), goal.get('weight'), 'Needs a manual look', '', '', '',
                              goal.get('alignmentRationale')]
                else:
                    links = goal.get('links', [])
                    top = links[0] if links else {}
                    criteria = goal.get('criteria', {})
                    values = [
                        name, goal.get('goalText'), goal.get('weight'), labels.get(goal.get('linkStrength'), ''),
                        '; '.join(f"{l['itemId']}: {l['itemText']}" for l in links),
                        top.get('goalQuote'), top.get('strategyQuote'), top.get('reason'),
                        goal.get('alignmentScore'), goal.get('qualityScore'),
                        *['Yes' if criteria.get(c, {}).get('met') else 'No'
                          for c in ('specific', 'measurable', 'timeBound', 'outcome')],
                        (goal.get('quadrantClassification') or {}).get('quadrant'),
                    ]
                for col, value in enumerate(values, 1):
                    cell = ws.cell(row=row, column=col, value=value)
                    if isinstance(value, str):
                        cell.data_type = 's'  # a goal starting with "=" is text, not a formula
                    cell.alignment = Alignment(wrap_text=True, vertical='top')
                row += 1
        for col, width in enumerate([22, 55, 9, 15, 45, 28, 28, 38, 11, 11, 10, 12, 10, 14, 18], 1):
            ws.column_dimensions[get_column_letter(col)].width = width
        if row > 2:
            ws.auto_filter.ref = f'A1:{get_column_letter(len(headers))}{row - 1}'

    def _table_sheet(self, title: str, columns: List[Tuple[str, int]], rows: List[List[Any]]):
        """A plain table with a frozen header, wrapped text and a filter."""
        ws = self.wb.create_sheet(title)
        for col, (header, width) in enumerate(columns, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True, color=self.COLORS['white'])
            cell.fill = PatternFill('solid', fgColor=self.COLORS['header'])
            cell.alignment = Alignment(wrap_text=True, vertical='center')
            ws.column_dimensions[get_column_letter(col)].width = width
        for row, values in enumerate(rows, 2):
            for col, value in enumerate(values, 1):
                cell = ws.cell(row=row, column=col, value=value)
                if isinstance(value, str):
                    cell.data_type = 's'
                cell.alignment = Alignment(wrap_text=True, vertical='top')
        ws.freeze_panes = 'C2'
        if rows:
            ws.auto_filter.ref = f'A1:{get_column_letter(len(columns))}{len(rows) + 1}'

    def _create_line_of_sight_sheets(self):
        """How each goal connects upwards, and who owns each KPI."""
        issues: Dict[str, List[str]] = {}
        for issue in self.cascade['issues']:
            issues.setdefault(issue['goal'], []).append(issue['text'])
        rows = []
        for goal in self.cascade['goals']:
            parent = goal['parent'] or {}
            trail = ' > '.join(step['id'] + (f" ({step['owner']})" if step['owner'] else '') for step in goal['trail'])
            to_settle = [*issues.get(goal['key'], []), *([goal['guardrailAdvice']] if goal['guardrailAdvice'] else [])]
            rows.append([
                goal['code'] or goal['goalId'], goal['owner'], goal['text'], (goal['role'] or '').capitalize(),
                f"{parent['id']}: {parent['text']}" if parent else '',
                ('Stated' if parent.get('stated') else 'Found in the wording') if parent else '',
                STEP_LABELS[goal['label']], goal['reason'], SIGHT_LABELS[goal['lineOfSight']], trail,
                goal['because'], goal['guardrail'], ' '.join(to_settle),
            ])
        self._table_sheet('Line of Sight', [
            ('Goal ID', 10), ('Employee Name', 22), ('Goal', 50), ('Role', 13), ('Supports', 40), ('How we know', 14),
            ('Step up', 14), ('Why', 44), ('Line of sight', 20), ('Trail', 28), ('It moves because', 36),
            ('Guardrail', 26), ('To settle', 50),
        ], rows)
        self._table_sheet('KPI Owners', [
            ('ID', 8), ('KPI or Priority', 44), ('Perspective', 18), ('Status', 20), ('Owner', 24),
            ('Contributors', 34), ('Monitors', 24), ('Role not stated', 30), ('Goals', 8),
        ], [[
            k['id'], k['text'], k['perspective'], KPI_LABELS[k['status']], ', '.join(k['owners']), ', '.join(k['contributors']),
            ', '.join(k['monitors']), ', '.join(k['roleNotStated']), len(k['goals']),
        ] for k in self.cascade['kpis']])
        if self.cascade['partnerships']:
            self._table_sheet('Shared Work', [('From', 24), ('With', 24), ('Status', 46)], [[
                p['from'], p['to'],
                'Confirmed by both' if p['status'] == 'confirmed' else f"Not confirmed: {p['to']} has not listed {p['from']}",
            ] for p in self.cascade['partnerships']])

    def _apply_score_formatting(self, ws, num_rows: int):
        """Apply conditional formatting to score columns."""
        # Score columns: E (Alignment), F (Goal quality), G (Coherence), I (Composite)
        score_columns = ['E', 'F', 'G', 'I']

        for row in range(2, num_rows + 2):
            for col in score_columns:
                cell = ws[f'{col}{row}']
                if cell.value and isinstance(cell.value, (int, float)):
                    if cell.value >= 80:
                        cell.fill = PatternFill('solid', fgColor=self.COLORS['background'])
                    elif cell.value >= 50:
                        cell.fill = PatternFill('solid', fgColor=self.COLORS['warning'])
                    else:
                        cell.fill = PatternFill('solid', fgColor=self.COLORS['danger'])

    # Canonical seniority buckets emitted by GoalsTableProcessor._infer_seniority.
    # Must stay in sync with frontend/src/lib/seniority.ts so the dashboard
    # filter and this export report identical headcounts.
    SENIORITY_LEVELS = ['senior management', 'team leader', 'individual contributor']
    SENIORITY_UNSPECIFIED = 'seniority not stated'

    def _calculate_seniority_stats(self) -> Dict[str, Dict[str, Any]]:
        """Calculate statistics by seniority level.

        Employees with no seniority recorded are reported under their own
        'seniority not stated' bucket rather than being dropped, so the totals
        here reconcile with the dashboard's filter counts.
        """
        seniority_data = {}
        levels = self.SENIORITY_LEVELS + [self.SENIORITY_UNSPECIFIED]

        for level in levels:
            if level == self.SENIORITY_UNSPECIFIED:
                level_results = [
                    r for r in self.results
                    if 'error' not in r
                    and not ((r.get('employeeContext', {}) or r.get('employeeMetadata', {})).get('seniorityLevel') or '').strip()
                ]
            else:
                level_results = [
                    r for r in self.results
                    if ((r.get('employeeContext', {}) or r.get('employeeMetadata', {})).get('seniorityLevel') or '').lower().strip() == level
                    and 'error' not in r
                ]

            if level_results:
                avg_alignment = sum(r.get('overallAlignmentScore', 0) for r in level_results) / len(level_results)
                avg_quality = sum(r.get('overallQualityScore', 0) for r in level_results) / len(level_results)
                avg_coherence = sum(
                    r.get('coherenceIndex', {}).get('score', 0)
                    for r in level_results
                ) / len(level_results)
                avg_composite = (avg_alignment * 0.6) + (avg_quality * 0.4)
            else:
                avg_alignment = avg_quality = avg_coherence = avg_composite = 0

            seniority_data[level] = {
                'count': len(level_results),
                'avg_alignment': round(avg_alignment, 1),
                'avg_quality': round(avg_quality, 1),
                'avg_coherence': round(avg_coherence, 1),
                'avg_composite': round(avg_composite, 1)
            }

        return seniority_data

    def _calculate_tier_distribution(self) -> Dict[str, Dict[str, Any]]:
        """Calculate tier distribution."""
        tier_counts = {'High': 0, 'Moderate': 0, 'Low': 0}
        valid_results = [r for r in self.results if 'error' not in r]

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

        total = len(valid_results) if valid_results else 1
        return {
            tier: {'count': count, 'percentage': (count / total) * 100}
            for tier, count in tier_counts.items()
        }

    def _calculate_perspective_coverage(self) -> Dict[str, Tuple[int, int]]:
        """Per perspective: KPIs and priorities with at least one linked goal, and how many there are."""
        objectives = self._calculate_objective_coverage().values()
        return {
            name: (
                sum(1 for o in objectives if o['perspective'] == name and o['coverage_count'] > 0),
                sum(1 for o in objectives if o['perspective'] == name),
            )
            for name in PERSPECTIVE_NAMES
        }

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
                    metadata = result.get('employeeContext', {}) or result.get('employeeMetadata', {})
                    employee_name = metadata.get('employeeName', result.get('fileName', 'Unknown'))

                    for goal in result.get('goals', []):
                        if obj_id in goal.get('alignedObjectives', []):
                            covered_by.append(employee_name)
                            break

                objective_coverage[obj_id] = {
                    'objective': obj.get('objective', ''),
                    'perspective': p_name,
                    'coverage_count': len(set(covered_by)),
                    'covered_by': list(set(covered_by))
                }

        return objective_coverage


def generate_excel_export(
    strategic_framework: Dict[str, Any],
    analysis_results: List[Dict[str, Any]],
    recommendations: Optional[Dict[str, Dict[str, Any]]] = None,
    output_path: Optional[str] = None
) -> str:
    """
    Convenience function to generate Excel export.

    Args:
        strategic_framework: Strategic framework data
        analysis_results: List of analysis results
        recommendations: Optional recommendations dict
        output_path: Optional output path (defaults to temp file)

    Returns:
        Path to generated Excel file
    """
    if not output_path:
        import tempfile
        output_path = tempfile.mktemp(suffix='.xlsx')

    engine = ExcelExportEngine(strategic_framework, analysis_results, recommendations)
    return engine.generate_workbook(output_path)
