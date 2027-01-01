"""
Goals Table Processor
Processes CSV/Excel files containing employee goals from HR systems (Workday, SAP SuccessFactors, etc.)
"""

import csv
import os
import re
import uuid
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict
from datetime import datetime

from scoring.goals import split_cell

SENIORITY_LEVELS = ('individual contributor', 'team leader', 'senior management')


# Optional columns that record how goals connect. Headings must match exactly, so
# an ordinary HR export cannot trigger them by accident.
CASCADE_COLUMNS = {
    'code': ('goal id', 'goal code', 'goal reference', 'goal ref'),
    'manager': ('manager', 'line manager', 'manager name', 'reports to'),
    'parent': ('supports', 'supports goal or kpi', 'parent goal', 'parent goal id', 'parent'),
    'role': ('own, contribute or monitor', 'own / contribute / monitor', 'goal role', 'accountability'),
    'worksWith': ('works with', 'shared with', 'depends on'),
    'because': ('it moves because', 'because'),
    'guardrail': ('guardrail', 'must not get worse'),
}


# Some sheets keep the target beside the goal instead of in it
MEASURE_HEADINGS = ('measure', 'measures', 'measure / target', 'measure/target', 'measure or target')


def grade_level(grade: Optional[str], setting: str) -> Optional[str]:
    """
    Look a grade up in the SGAA_GRADES setting, such as
    "G1-G5 = individual contributor; G6-G9 = team leader; VP = senior management".
    Grade structures are private to each organisation, so none are built in.
    """
    code = (grade or '').split('(')[0].strip().lower()
    if not code:
        return None
    for rule in setting.split(';'):
        names, _, level = rule.partition('=')
        level = level.strip().lower()
        if level not in SENIORITY_LEVELS:
            continue
        for name in (n.strip().lower() for n in names.split(',')):
            span = re.fullmatch(r'([a-z]+)(\d+)\s*-\s*\1(\d+)', name)
            own = re.fullmatch(r'([a-z]+)(\d+)', code)
            if name == code or (span and own and span[1] == own[1] and int(span[2]) <= int(own[2]) <= int(span[3])):
                return level
    return None


@dataclass
class EmployeeGoalRecord:
    """Represents a single employee's goal data extracted from the table."""
    employeeId: str
    employeeName: str
    jobTitle: Optional[str]
    department: Optional[str]
    businessUnit: Optional[str]
    group: Optional[str]
    company: Optional[str]
    seniorityLevel: Optional[str]
    goals: List[Dict[str, str]]
    rawData: Dict[str, Any]
    manager: Optional[str] = None


class GoalsTableProcessor:
    """
    Processes tabular employee goals data from CSV or Excel files.
    Supports exports from HR systems like Workday, SAP SuccessFactors, etc.
    """

    # Common column name patterns for employee identification
    # Includes standard HR system exports AND "Subject" prefix patterns (e.g., from SAP SuccessFactors)
    # NOTE: Order matters! More specific patterns should come first to avoid false matches
    EMPLOYEE_NAME_PATTERNS = [
        'subject full name',  # SAP SuccessFactors - most specific, must come first
        'subject name',
        'employee name', 'full name', 'worker name',
        'employee_name', 'emp_name', 'worker_name',
        'staff name', 'staff_name', 'staffname',  # Common alternative names
        'personnel name', 'person name',
    ]
    # Headings that mean the person when they stand alone
    NAME_HEADINGS = {
        'name', 'names', 'employee', 'owner', 'goal owner', 'leader', 'leader name', 'person', 'worker', 'associate',
        'colleague', 'member', 'member name', 'team member', 'team member name', 'staff', 'staff member', 'personnel',
    }
    # These words in a heading hint at a person, unless the heading also names something or someone else
    NAME_HINT = re.compile(r'\b(employees?|names?|workers?|associates?|staff|personnel|persons?|members?|owners?|leaders?)\b')
    NOT_THE_PERSON = re.compile(
        r'\b(shared|depends?|works|partners?|managers?|supervisors?|approvers?|reviewers?|departments?|dept|divisions?|teams?|'
        r'units?|business|company|legal|projects?|goals?|objectives?|kpis?|files?|positions?|jobs?|roles?|types?|status|class|'
        r'category|groups?|subgroup|grades?|levels?|numbers?|no|count|e-?mails?|locations?|country|sites?|area|system|cost|dates?)\b')

    EMPLOYEE_ID_PATTERNS = [
        'subject employee id',  # SAP SuccessFactors - most specific
        'subject id',
        'employee id', 'employee_id', 'emp id', 'emp_id', 'worker id',
        'worker_id', 'employee number', 'emp_number', 'badge',
    ]

    JOB_TITLE_PATTERNS = [
        'subject title',  # SAP SuccessFactors - Job/Position Title
        'job title', 'position title', 'job_title', 'position_title',
        'title', 'position', 'role', 'job', 'designation'
    ]

    DEPARTMENT_PATTERNS = [
        'subject department',  # SAP SuccessFactors - most specific department pattern
        'department', 'dept',
        'division', 'org unit', 'team', 'cost center'
    ]

    # Business unit patterns - separate from department for more accurate mapping
    BUSINESS_UNIT_PATTERNS = [
        'subject business unit',  # SAP SuccessFactors
        'business unit', 'business_unit', 'bu'
    ]

    # Group/Division patterns for organizational hierarchy (less specific than department)
    GROUP_PATTERNS = [
        'subject group business unit',  # SAP SuccessFactors group level
        'group', 'segment', 'division'
    ]

    # Company patterns - for organizational context
    COMPANY_PATTERNS = [
        'subject company', 'company', 'organization', 'entity', 'legal entity'
    ]

    # Grade/Seniority patterns - includes grade groups and pay scale
    SENIORITY_PATTERNS = [
        'subject grade group', 'subject payscale group',  # SAP SuccessFactors grade indicators
        'grade group', 'payscale group', 'pay scale',
        'level', 'grade', 'seniority', 'job level', 'career level',
        'band', 'tier', 'management level', 'job_level', 'job grade'
    ]

    # Grade group patterns for explicit grade detection (SVP, VP, AVP, etc.)
    GRADE_GROUP_PATTERNS = [
        'subject grade group', 'grade group', 'job grade', 'position grade'
    ]

    # Pay scale patterns for salary grade 
    PAYSCALE_PATTERNS = [
        'subject payscale group', 'payscale group', 'pay scale', 'salary grade', 'pay grade'
    ]

    GOAL_PATTERNS = [
        'goal', 'objective', 'target', 'kpi', 'performance goal',
        'goal_description', 'objective_description'
    ]

    # Goal title patterns - these are category/short title columns, not the main goal text
    # Includes KPI Name from SAP SuccessFactors
    GOAL_TITLE_PATTERNS = [
        'kpi name',  # SAP SuccessFactors - Goal Title
        'goal title', 'goal_title', 'objective title', 'goal name',
        'objective name', 'goal type', 'goal category'
    ]

    # Goal description patterns - the actual detailed goal/objective text
    # Includes KPI Metric from SAP SuccessFactors
    GOAL_DESCRIPTION_PATTERNS = [
        'kpi metric',  # SAP SuccessFactors - Goal Description/Objectives
        'goal description', 'description', 'details', 'notes',
        'goal_detail', 'objective_detail', 'measure', 'success criteria',
        'goal_description', 'objective_description'
    ]

    GOAL_WEIGHT_PATTERNS = [
        'weight', 'weightage', 'importance', 'priority', '%', 'percent'
    ]

    # Goal category patterns - maps to BSC perspectives
    # Includes KPI Category from SAP SuccessFactors
    GOAL_CATEGORY_PATTERNS = [
        'kpi category',  # SAP SuccessFactors - Goal Category (similar to BSC)
        'category', 'type', 'goal type', 'goal category', 'pillar',
        'perspective', 'focus area', 'strategic theme'
    ]

    def __init__(self):
        self.pd = None
        self._import_pandas()

    def _import_pandas(self):
        """Lazy import of pandas."""
        try:
            import pandas as pd
            self.pd = pd
        except ImportError:
            raise ImportError(
                "pandas is required for goals table processing. "
                "Install it with: pip install pandas openpyxl"
            )

    def process(self, file_path: str) -> Dict[str, Any]:
        """
        Process a goals table file and extract employee goal records.

        Args:
            file_path: Path to the CSV or Excel file

        Returns:
            Dictionary containing processed employee goals
        """
        # Read the file
        df = self._read_file(file_path).dropna(how='all')

        if df.empty:
            raise ValueError("The file contains no data")

        # Detect column mappings
        # Cascade columns are set aside first: "Goal ID" is neither a goal nor an employee ID
        cascade = self._cascade_columns(df)
        column_mapping = self._detect_columns(df.drop(columns=[c for group in cascade.values() for c in group]))
        column_mapping['cascade'] = cascade

        # Extract employee goals
        employee_records = self._extract_employee_goals(df, column_mapping)

        if not any(column_mapping[key] for key in (
                'all_goal_text_columns', 'goal_columns', 'goal_description_columns', 'goal_title_columns')):
            headings = ', '.join(str(c) for c in list(df.columns)[:12])
            raise ValueError(
                'No goals were found. The file needs a column with "Goal", "KPI" or "Objective" in its heading, '
                f'with the headings in the first row. The headings found are: {headings}')
        if column_mapping['employee_name'] is None and column_mapping['employee_id'] is None:
            headings = ', '.join(str(c) for c in list(df.columns)[:12])
            raise ValueError(
                'It is not clear whose goals these are. Put each person\'s name or code in a column with the heading '
                f'"Employee Name", and upload the file again. The headings found are: {headings}')

        # Convert to output format
        return {
            'employeeCount': len(employee_records),
            'employees': [self._record_to_dict(r) for r in employee_records],
            'columnMapping': column_mapping,
            'metadata': {
                'totalRows': len(df),
                'columns': list(df.columns),
                'processedAt': datetime.utcnow().isoformat() + 'Z'
            }
        }

    def _read_file(self, file_path: str) -> Any:
        """Read CSV or Excel file into a DataFrame."""
        lower_path = file_path.lower()

        try:
            if lower_path.endswith('.csv'):
                # Try different encodings. Cells stay as typed: a code like 007 keeps its zeros.
                for encoding in ['utf-8', 'latin-1', 'cp1252']:
                    try:
                        return self.pd.read_csv(file_path, encoding=encoding, dtype=object)
                    except UnicodeDecodeError:
                        continue
                raise ValueError("Could not decode CSV file")

            elif lower_path.endswith(('.xlsx', '.xls')):
                # Read first sheet by default, or sheet named 'Goals' if exists
                # Use context manager to ensure file handle is closed (important for Windows)
                with self.pd.ExcelFile(file_path) as xlsx:
                    # Look for a goals-related sheet
                    goal_sheet = None
                    for sheet in xlsx.sheet_names:
                        if 'goal' in sheet.lower() or 'objective' in sheet.lower():
                            goal_sheet = sheet
                            break

                    if goal_sheet:
                        return self.pd.read_excel(xlsx, sheet_name=goal_sheet, dtype=object)
                    else:
                        return self.pd.read_excel(xlsx, sheet_name=0, dtype=object)

            else:
                raise ValueError(f"Unsupported file type. Use CSV or Excel (.xlsx, .xls)")

        except Exception as e:
            reason = str(e).lower()
            if 'password' in reason or 'encrypted' in reason:
                raise ValueError("This Excel file has a password. Remove the password in Excel, save it and upload it again.")
            if 'format cannot be determined' in reason or 'not a zip file' in reason or 'bof' in reason:
                raise ValueError("This is not a working Excel file. Open it in Excel, save it as .xlsx and upload it again.")
            raise ValueError(f"Failed to read file: {str(e)}")

    @staticmethod
    def _plain(heading: Any) -> str:
        """A heading without the hints people put in brackets: 'Shared with (names)' is 'shared with'."""
        return re.sub(r'\s+', ' ', re.sub(r'\([^)]*\)', ' ', str(heading)).replace('_', ' ')).strip().lower()

    def _name_column(self, columns: List[Any]) -> Optional[Any]:
        """
        The column that says whose goals these are.

        A wrong guess would put goals under the wrong people without anyone
        noticing, so when more than one column could be it, the person is asked.
        """
        columns = [c for c in columns if not self._is_id(str(c).lower().strip())]
        for column in columns:
            if any(pattern in str(column).lower() for pattern in self.EMPLOYEE_NAME_PATTERNS):
                return column
        for column in columns:
            if self._plain(column) in self.NAME_HEADINGS:
                return column
        hints = [c for c in columns if self.NAME_HINT.search(self._plain(c)) and not self.NOT_THE_PERSON.search(self._plain(c))]
        if len(hints) > 1:
            raise ValueError(
                'It is not clear which column says whose goals these are: '
                + ' or '.join(f'"{c}"' for c in hints[:4])
                + '. Put each person\'s full name or code in one column with the heading "Employee Name", and upload the file again.')
        return hints[0] if hints else None

    def _is_id(self, column: str) -> bool:
        if any(pattern in column for pattern in self.EMPLOYEE_ID_PATTERNS):
            return True
        # "ID" as a word or an ending, as in "UserID", but not inside "Individual"
        return bool(re.search(r'(?<![a-z])id(?![a-z])|[a-z]id$', column))

    def _cascade_columns(self, df) -> Dict[str, List[Any]]:
        found: Dict[str, List[Any]] = {}
        for column in df.columns:
            heading = self._plain(column)
            for field, headings in CASCADE_COLUMNS.items():
                if heading in headings:
                    found.setdefault(field, []).append(column)
        return found

    def _with_cascade(self, goals: List[Dict[str, Any]], row, column_mapping) -> List[Dict[str, Any]]:
        """Add what this row says about how its goal connects to others."""
        given = {
            field: '; '.join(v for v in (self._get_value(row, c) for c in columns) if v)
            for field, columns in (column_mapping.get('cascade') or {}).items() if field != 'manager'
        }
        # A column of numbers with gaps is read as 7.0 rather than 7
        given = {field: re.sub(r'^(\d+)\.0$', r'\1', value) for field, value in given.items() if value}
        if len(goals) > 1:
            given.pop('code', None)  # one ID cannot stand for several goals
        return [{**goal, 'cascade': given} for goal in goals] if given else goals

    def _manager(self, rows, column_mapping) -> Optional[str]:
        columns = (column_mapping.get('cascade') or {}).get('manager') or []
        return next((v for row in rows for v in (self._get_value(row, c) for c in columns) if v), None)

    def _detect_columns(self, df) -> Dict[str, Optional[str]]:
        """
        Detect which columns map to which data fields.

        Args:
            df: pandas DataFrame

        Returns:
            Dictionary mapping field names to column names
        """
        columns = [str(col).lower().strip() for col in df.columns]
        original_columns = list(df.columns)

        mapping = {
            'employee_name': None,
            'employee_id': None,
            'job_title': None,
            'department': None,
            'business_unit': None,  # Subject Business Unit
            'group': None,  # Subject Group Business Unit (organizational group)
            'company': None,  # Company/Organization
            'seniority': None,
            'grade_group': None,  # Subject Grade Group (SVP, VP, AVP, etc.)
            'payscale': None,  # Subject Payscale Group
            'goal_columns': [],
            'goal_title_columns': [],  # Short title/category columns like "Goal Title" or "KPI Name"
            'goal_description_columns': [],  # Detailed goal text columns like "Goal Description" or "KPI Metric"
            'goal_weight_columns': [],
            'goal_category_columns': [],  # BSC perspective categories like "KPI Category"
            'all_goal_text_columns': [],  # ALL columns containing 'goal' or 'kpi' for flexible text synthesis
            'measure': None,
        }
        mapping['employee_name'] = self._name_column(original_columns)

        # First pass: identify all columns with 'goal', 'kpi', or 'objective' in the name for flexible synthesis
        for i, col in enumerate(columns):
            original = original_columns[i]
            # Capture ANY column with 'goal', 'kpi', or 'objective' in name (except weight/weightage)
            if ('goal' in col or 'objective' in col or 'kpi' in col) and not any(w in col for w in ['weight', 'weightage', '%', 'percent']):
                # Check if column contains text data (not just numbers)
                if self._is_text_column(df, original):
                    mapping['all_goal_text_columns'].append(original)

        if mapping['all_goal_text_columns']:
            mapping['measure'] = next((c for c in original_columns if self._plain(c) in MEASURE_HEADINGS), None)

        # Helper function for exact match on SAP SuccessFactors columns
        def matches_pattern(col_name: str, patterns: list) -> bool:
            """Check if column matches any pattern. Uses exact match for 'subject' patterns."""
            for pattern in patterns:
                if pattern.startswith('subject '):
                    # For Subject patterns, require exact match (minus any trailing codes)
                    # e.g., "subject full name" should match column "Subject Full Name"
                    col_base = col_name.split('(')[0].strip()  # Remove trailing codes in brackets
                    if col_base == pattern or col_name == pattern:
                        return True
                else:
                    # Elsewhere a part of the heading is enough, but not a hint in brackets:
                    # "Type (Individual/Team)" is not a team
                    if pattern in re.sub(r'\([^)]*\)', ' ', col_name):
                        return True
            return False

        for i, col in enumerate(columns):
            original = original_columns[i]
            if original in (mapping['employee_name'], mapping['measure']):
                continue

            if mapping['employee_id'] is None and self._is_id(col):
                mapping['employee_id'] = original
                continue

            # Check job title
            if mapping['job_title'] is None:
                if matches_pattern(col, self.JOB_TITLE_PATTERNS):
                    mapping['job_title'] = original
                    continue

            # Check group FIRST (Subject Group Business Unit - organizational group)
            # Must check before business_unit since "group business unit" contains "business unit"
            if mapping['group'] is None:
                if matches_pattern(col, self.GROUP_PATTERNS):
                    mapping['group'] = original
                    continue

            # Check business unit (Subject Business Unit)
            if mapping['business_unit'] is None:
                if matches_pattern(col, self.BUSINESS_UNIT_PATTERNS):
                    mapping['business_unit'] = original
                    continue

            # Check department (most specific - Subject Department)
            if mapping['department'] is None:
                if matches_pattern(col, self.DEPARTMENT_PATTERNS):
                    mapping['department'] = original
                    continue

            # Check company
            if mapping['company'] is None:
                if matches_pattern(col, self.COMPANY_PATTERNS):
                    mapping['company'] = original
                    continue

            # Check grade group (Subject Grade Group - SVP, VP, AVP, etc.)
            if mapping['grade_group'] is None:
                if any(pattern in col for pattern in self.GRADE_GROUP_PATTERNS):
                    mapping['grade_group'] = original
                    continue

            # Check payscale (Subject Payscale Group)
            if mapping['payscale'] is None:
                if any(pattern in col for pattern in self.PAYSCALE_PATTERNS):
                    mapping['payscale'] = original
                    continue

            # Check seniority (generic level/grade)
            if mapping['seniority'] is None:
                if any(pattern in col for pattern in self.SENIORITY_PATTERNS):
                    mapping['seniority'] = original
                    continue

            # Check goal category columns FIRST (e.g., "KPI Category" - BSC perspective)
            # Must check before generic goal patterns since 'kpi' appears in both
            if any(pattern in col for pattern in self.GOAL_CATEGORY_PATTERNS):
                mapping['goal_category_columns'].append(original)
                continue

            # Check goal title columns (e.g., "Goal Title", "KPI Name" - short category names)
            if any(pattern in col for pattern in self.GOAL_TITLE_PATTERNS):
                mapping['goal_title_columns'].append(original)
                continue

            # Check goal description columns (e.g., "Goal Description", "KPI Metric" - detailed goal text)
            if any(pattern in col for pattern in self.GOAL_DESCRIPTION_PATTERNS):
                mapping['goal_description_columns'].append(original)
                continue

            # Check goal weight columns
            if any(pattern in col for pattern in self.GOAL_WEIGHT_PATTERNS):
                mapping['goal_weight_columns'].append(original)
                continue

            # Check generic goal columns (can have multiple: Goal 1, Goal 2, etc.)
            # This is last to avoid matching more specific patterns above
            if any(pattern in col for pattern in self.GOAL_PATTERNS):
                # Exclude columns already matched to more specific categories
                if not any(pattern in col for pattern in self.GOAL_TITLE_PATTERNS):
                    if not any(pattern in col for pattern in self.GOAL_DESCRIPTION_PATTERNS):
                        if not any(pattern in col for pattern in self.GOAL_CATEGORY_PATTERNS):
                            mapping['goal_columns'].append(original)
                            continue

        # If no goal columns found, look for numbered columns or any text columns
        if not mapping['goal_columns']:
            for i, col in enumerate(columns):
                original = original_columns[i]
                # Look for numbered goals (Goal 1, Goal 2, Objective 1, etc.)
                if any(f'{pattern} ' in col or f'{pattern}_' in col or f'{pattern}1' in col
                       for pattern in ['goal', 'objective', 'target']):
                    mapping['goal_columns'].append(original)

        return mapping

    def _extract_employee_goals(
        self,
        df,
        column_mapping: Dict[str, Any]
    ) -> List[EmployeeGoalRecord]:
        """
        Extract individual employee goal records from the DataFrame.

        Args:
            df: pandas DataFrame
            column_mapping: Detected column mappings

        Returns:
            List of EmployeeGoalRecord objects
        """
        records = []

        # Group by employee if we have employee name
        name_col = column_mapping.get('employee_name')
        id_col = column_mapping.get('employee_id')

        if name_col is None and id_col is None:
            # Can't identify employees - treat each row as separate
            for idx, row in df.iterrows():
                record = self._row_to_record(row, column_mapping, idx)
                if record:
                    records.append(record)
        else:
            # Group by employee
            group_col = name_col or id_col
            grouped = df.groupby(group_col, dropna=False)

            for employee_key, group_df in grouped:
                if self.pd.isna(employee_key) or str(employee_key).strip() == '':
                    continue

                # Combine all rows for this employee
                record = self._group_to_record(group_df, column_mapping, employee_key)
                if record:
                    records.append(record)

        return records

    def _row_to_record(
        self,
        row,
        column_mapping: Dict[str, Any],
        row_idx: int
    ) -> Optional[EmployeeGoalRecord]:
        """Convert a single row to an EmployeeGoalRecord."""
        name_col = column_mapping.get('employee_name')
        id_col = column_mapping.get('employee_id')

        employee_name = None
        if name_col and not self.pd.isna(row.get(name_col)):
            employee_name = str(row[name_col]).strip()

        if not employee_name:
            employee_name = f"Employee Row {row_idx + 1}"

        employee_id = str(uuid.uuid4())[:8]
        if id_col and not self.pd.isna(row.get(id_col)):
            employee_id = str(row[id_col]).strip()

        # Extract goals
        goals = self._with_cascade(self._extract_goals_from_row(row, column_mapping), row, column_mapping)

        if not goals:
            return None

        return EmployeeGoalRecord(
            employeeId=employee_id,
            employeeName=employee_name,
            jobTitle=self._get_value(row, column_mapping.get('job_title')),
            department=self._get_value(row, column_mapping.get('department')),
            businessUnit=self._get_value(row, column_mapping.get('business_unit')),
            group=self._get_value(row, column_mapping.get('group')),
            company=self._get_value(row, column_mapping.get('company')),
            seniorityLevel=self._infer_seniority(
                self._get_value(row, column_mapping.get('seniority')),
                self._get_value(row, column_mapping.get('job_title')),
                self._get_value(row, column_mapping.get('grade_group')),
                self._get_value(row, column_mapping.get('payscale'))
            ),
            goals=goals,
            rawData=row.to_dict(),
            manager=self._manager([row], column_mapping)
        )

    def _group_to_record(
        self,
        group_df,
        column_mapping: Dict[str, Any],
        employee_key: str
    ) -> Optional[EmployeeGoalRecord]:
        """Convert a group of rows (same employee) to an EmployeeGoalRecord."""
        first_row = group_df.iloc[0]

        name_col = column_mapping.get('employee_name')
        id_col = column_mapping.get('employee_id')

        employee_name = str(employee_key).strip()
        if name_col and name_col != id_col:
            name_val = self._get_value(first_row, name_col)
            if name_val:
                employee_name = name_val

        employee_id = str(uuid.uuid4())[:8]
        if id_col:
            id_val = self._get_value(first_row, id_col)
            if id_val:
                employee_id = id_val

        # Collect goals from all rows
        all_goals = []
        for _, row in group_df.iterrows():
            goals = self._extract_goals_from_row(row, column_mapping)
            all_goals.extend(self._with_cascade(goals, row, column_mapping))

        # If no goals extracted, still include employee with a placeholder
        # This ensures we don't silently drop employees from the analysis
        if not all_goals:
            all_goals = [{
                'goalText': '(No goals defined in source data)',
                'description': '',
                'weight': '',
                'category': 'Undefined'
            }]

        return EmployeeGoalRecord(
            employeeId=employee_id,
            employeeName=employee_name,
            jobTitle=self._get_value(first_row, column_mapping.get('job_title')),
            department=self._get_value(first_row, column_mapping.get('department')),
            businessUnit=self._get_value(first_row, column_mapping.get('business_unit')),
            group=self._get_value(first_row, column_mapping.get('group')),
            company=self._get_value(first_row, column_mapping.get('company')),
            seniorityLevel=self._infer_seniority(
                self._get_value(first_row, column_mapping.get('seniority')),
                self._get_value(first_row, column_mapping.get('job_title')),
                self._get_value(first_row, column_mapping.get('grade_group')),
                self._get_value(first_row, column_mapping.get('payscale'))
            ),
            goals=all_goals,
            rawData=first_row.to_dict(),
            manager=self._manager([r for _, r in group_df.iterrows()], column_mapping)
        )

    def _extract_goals_from_row(self, row, column_mapping: Dict[str, Any]) -> List[Dict[str, str]]:
        """The goals in one row. A target kept in its own column joins a goal that states no number."""
        goals = self._read_goals_from_row(row, column_mapping)
        measure = self._get_value(row, column_mapping.get('measure'))
        if len(goals) == 1 and measure and re.search(r'\d', measure) and not re.search(r'\d', goals[0]['goalText']):
            goals[0]['goalText'] = f"{goals[0]['goalText']} | {measure}"
        return goals

    def _read_goals_from_row(
        self,
        row,
        column_mapping: Dict[str, Any]
    ) -> List[Dict[str, str]]:
        """Extract goals from a single row, combining text from all goal-related columns."""
        goals = []

        goal_cols = column_mapping.get('goal_columns', [])
        title_cols = column_mapping.get('goal_title_columns', [])
        desc_cols = column_mapping.get('goal_description_columns', [])
        weight_cols = column_mapping.get('goal_weight_columns', [])
        category_cols = column_mapping.get('goal_category_columns', [])
        all_goal_cols = column_mapping.get('all_goal_text_columns', [])

        # STRATEGY A: Enumerated goal columns ("Goal 1", "Goal 2", "KPI 3") hold
        # SEPARATE goals, one per number, and must not be merged. Descriptive
        # columns ("KPI Name" + "KPI Metric") are facets of a SINGLE goal and are
        # merged by Strategy B below. Merging enumerated columns would understate
        # the goal count and corrupt the Coherence Index denominator.
        enumerated = self._group_enumerated_goal_columns(all_goal_cols)
        if len(enumerated) > 1:
            weight_by_index = self._index_columns_by_number(weight_cols)
            category_by_index = self._index_columns_by_number(category_cols)

            for number in sorted(enumerated):
                parts = []
                for col in enumerated[number]:
                    text = self._get_value(row, col)
                    if text and len(text) > 2:
                        parts.append(text)
                if not parts:
                    continue

                weight = ''
                weight_col = weight_by_index.get(number)
                if weight_col:
                    weight = self._get_value(row, weight_col) or ''
                elif len(weight_cols) == 1:
                    weight = self._get_value(row, weight_cols[0]) or ''

                category = ''
                category_col = category_by_index.get(number)
                if category_col:
                    category = self._get_value(row, category_col) or ''
                elif len(category_cols) == 1:
                    category = self._get_value(row, category_cols[0]) or ''

                goals.append({
                    'goalText': ' | '.join(parts),
                    'description': '',
                    'weight': weight,
                    'category': category
                })

            if goals:
                return goals

        # STRATEGY B: Combine and synthesize text from ALL goal-related columns.
        # This ensures flexibility across different HR system formats.

        # Collect all text from goal-related columns
        all_goal_texts = []
        for col in all_goal_cols:
            text = self._get_value(row, col)
            if text and len(text) > 2:
                # Store column name and text for intelligent combining
                col_lower = str(col).lower()
                # KPI Name = Goal Title (short category)
                # KPI Metric = Goal Description (detailed objectives)
                # KPI Category = BSC perspective category
                is_title = any(p in col_lower for p in ['kpi name', 'title', 'name', 'type'])
                is_description = any(p in col_lower for p in ['kpi metric', 'description', 'detail', 'measure', 'criteria', 'metric'])
                is_category = any(p in col_lower for p in ['kpi category', 'category', 'perspective'])

                # If it's a category column, don't include in text synthesis
                if is_category:
                    continue

                all_goal_texts.append({
                    'column': col,
                    'text': text,
                    'is_title': is_title and not is_description,  # KPI Name is title
                    'is_description': is_description  # KPI Metric is description
                })

        # If we have multiple goal-related columns, combine them intelligently
        if all_goal_texts:
            # Separate titles/categories from descriptions
            titles = [g for g in all_goal_texts if g['is_title']]
            descriptions = [g for g in all_goal_texts if g['is_description']]
            other_texts = [g for g in all_goal_texts if not g['is_title'] and not g['is_description']]

            # Build combined goal text - prioritize description, then other, then title
            combined_parts = []

            # Add descriptions first (most detailed)
            for desc in descriptions:
                combined_parts.append(desc['text'])

            # Add other goal text (generic goal columns)
            for other in other_texts:
                # Avoid duplicating if already in descriptions
                if other['text'] not in combined_parts:
                    combined_parts.append(other['text'])

            # If no descriptions or other text found, use title text as the goal
            # This ensures we don't skip employees who only have title filled in
            if not combined_parts and titles:
                for title in titles:
                    combined_parts.append(title['text'])

            # Build the final goal text
            if combined_parts:
                goal_text = ' | '.join(combined_parts)

                # Get category - prioritize KPI Category / category columns (BSC perspective)
                category = ''
                if category_cols:
                    # Use KPI Category column first (maps to BSC perspective)
                    category = self._get_value(row, category_cols[0]) or ''
                elif titles and titles[0]['text'] not in combined_parts:
                    # Fall back to title column if title wasn't used as main text
                    category = titles[0]['text']

                # Get weight
                weight = ''
                if weight_cols:
                    weight = self._get_value(row, weight_cols[0]) or ''

                goal = {
                    'goalText': goal_text,
                    'description': '',
                    'weight': weight,
                    'category': category
                }
                if titles:
                    # The KPI has a name, so a numbered list under it describes one KPI
                    return [goal]
                return [
                    {**goal, 'goalText': text, 'weight': f'{share:g}' if share else weight}
                    for text, share in split_cell(goal_text, weight)
                ]

        # FALLBACK 1: If we have goal description columns, use them as primary goal text
        if desc_cols:
            for i, desc_col in enumerate(desc_cols):
                desc_text = self._get_value(row, desc_col)
                if desc_text:
                    goal = {
                        'goalText': desc_text,
                        'description': '',
                        'weight': '',
                        'category': ''
                    }

                    # Prioritize KPI Category / category columns for BSC perspective
                    if i < len(category_cols):
                        goal['category'] = self._get_value(row, category_cols[i]) or ''
                    elif len(category_cols) == 1:
                        goal['category'] = self._get_value(row, category_cols[0]) or ''
                    # Fall back to title columns
                    elif i < len(title_cols):
                        goal['category'] = self._get_value(row, title_cols[i]) or ''
                    elif len(title_cols) == 1:
                        goal['category'] = self._get_value(row, title_cols[0]) or ''

                    # Get weight
                    if i < len(weight_cols):
                        goal['weight'] = self._get_value(row, weight_cols[i]) or ''
                    elif len(weight_cols) == 1:
                        goal['weight'] = self._get_value(row, weight_cols[0]) or ''

                    goals.append(goal)

            return goals

        # FALLBACK 2: If we have goal columns but no description columns
        if goal_cols:
            for i, goal_col in enumerate(goal_cols):
                goal_text = self._get_value(row, goal_col)
                if goal_text:
                    goal = {
                        'goalText': goal_text,
                        'description': '',
                        'weight': '',
                        'category': ''
                    }

                    if i < len(weight_cols):
                        goal['weight'] = self._get_value(row, weight_cols[i]) or ''

                    # Prioritize KPI Category for BSC perspective
                    if i < len(category_cols):
                        goal['category'] = self._get_value(row, category_cols[i]) or ''
                    elif len(category_cols) == 1:
                        goal['category'] = self._get_value(row, category_cols[0]) or ''
                    elif i < len(title_cols):
                        goal['category'] = self._get_value(row, title_cols[i]) or ''

                    goals.append(goal)

            return goals

        # FALLBACK 3: If only title columns exist
        if title_cols:
            for i, title_col in enumerate(title_cols):
                title_text = self._get_value(row, title_col)
                if title_text:
                    goal = {
                        'goalText': title_text,
                        'description': '',
                        'weight': '',
                        'category': ''
                    }

                    if i < len(weight_cols):
                        goal['weight'] = self._get_value(row, weight_cols[i]) or ''

                    goals.append(goal)

        return goals

    @staticmethod
    def _trailing_number(column: str) -> Optional[int]:
        """Return the enumerating number in a column name, if any.

        "Goal 1" -> 1, "KPI 2 Metric" -> 2, "Goal Description" -> None.
        A 4-digit run is treated as a year (e.g. "Goal 2026"), not an index.
        """
        matches = re.findall(r'(?<!\d)(\d{1,3})(?!\d)', str(column))
        return int(matches[0]) if matches else None

    @classmethod
    def _group_enumerated_goal_columns(cls, columns: List[str]) -> Dict[int, List[str]]:
        """Group goal text columns by their enumerating number.

        Columns without a number are excluded: they describe a single goal
        rather than enumerating separate ones.
        """
        grouped: Dict[int, List[str]] = {}
        for col in columns:
            number = cls._trailing_number(col)
            if number is not None:
                grouped.setdefault(number, []).append(col)
        return grouped

    @classmethod
    def _index_columns_by_number(cls, columns: List[str]) -> Dict[int, str]:
        """Map each enumerated column to its number, e.g. 'Goal 2 Weight' -> 2."""
        indexed: Dict[int, str] = {}
        for col in columns:
            number = cls._trailing_number(col)
            if number is not None and number not in indexed:
                indexed[number] = col
        return indexed

    def _get_value(self, row, column: Optional[str]) -> Optional[str]:
        """Safely get a value from a row."""
        if column is None:
            return None
        try:
            val = row.get(column)
            if self.pd.isna(val):
                return None
            return str(val).strip()
        except Exception:
            return None

    def _is_text_column(self, df, column: str) -> bool:
        """Check if a column contains meaningful text data (not just numbers)."""
        try:
            # Sample non-null values from the column (sample more for better accuracy)
            non_null = df[column].dropna()
            if len(non_null) == 0:
                return False

            # Sample up to 20 values spread across the column
            sample_size = min(20, len(non_null))
            if len(non_null) > sample_size:
                # Sample evenly across the column
                indices = [int(i * len(non_null) / sample_size) for i in range(sample_size)]
                sampled = [non_null.iloc[i] for i in indices]
            else:
                sampled = non_null.tolist()

            # Check if ANY values contain text (not just numbers)
            # Be more lenient - if even one value has text, consider it a text column
            text_count = 0
            for val in sampled:
                str_val = str(val).strip()
                # Consider it text if it has letters
                if any(c.isalpha() for c in str_val):
                    text_count += 1

            # If at least 25% of sampled values have text, consider it a text column
            # This is more lenient to handle columns with some empty values
            return text_count >= max(1, len(sampled) * 0.25)
        except Exception:
            return False

    def _infer_seniority(
        self,
        seniority_value: Optional[str],
        job_title: Optional[str],
        grade_group: Optional[str] = None,
        payscale: Optional[str] = None
    ) -> Optional[str]:
        """
        Place someone in one of three groups, used only for filtering results:
        'individual contributor', 'team leader' or 'senior management'.

        Order: a level stated in those words, the organisation's own grades
        (the SGAA_GRADES setting), common grade names, then the job title.
        """
        stated = (seniority_value or '').strip().lower().rstrip('s')
        for level in SENIORITY_LEVELS:
            if stated == level:
                return level

        for grade in (grade_group, payscale):
            level = grade_level(grade, os.environ.get('SGAA_GRADES', ''))
            if level:
                return level
            lower = (grade or '').lower()
            if re.search(r'\b(ceo|chief|svp|evp|global head)\b', lower):
                return 'senior management'
            if re.search(r'\b(avp|sm|mgr|manager)\b', lower):
                return 'team leader'
            if re.search(r'\bassociate\b', lower):
                return 'individual contributor'

        # Otherwise go by the job title
        if not job_title:
            return 'individual contributor'

        lower = job_title.lower()

        # SENIOR MANAGEMENT indicators
        senior_management_patterns = [
            'ceo', 'cfo', 'cto', 'coo', 'cio', 'cmo', 'chief',
            'svp', 'senior vice president',
            'global head', 'regional head', 'country head',
            'managing director', 'president'
        ]

        for pattern in senior_management_patterns:
            if pattern in lower:
                return 'senior management'

        # TEAM LEADER indicators: AVP, VP, Director, Manager, etc.
        team_leader_patterns = [
            'vice president', 'vp ',
            'avp', 'assistant vice president',
            'director',
            'country manager', 'regional manager', 'general manager',
            'head of',
            'senior manager',
            'manager',
            'supervisor',
            'team lead', 'team leader',
            'head',
            'lead ', ' lead'
        ]

        for pattern in team_leader_patterns:
            if pattern in lower:
                return 'team leader'

        # INDIVIDUAL CONTRIBUTOR - no managerial element detected
        return 'individual contributor'

    def _record_to_dict(self, record: EmployeeGoalRecord) -> Dict[str, Any]:
        """Convert an EmployeeGoalRecord to a dictionary."""
        return {
            'employeeId': record.employeeId,
            'employeeName': record.employeeName,
            'jobTitle': record.jobTitle,
            'department': record.department,
            'businessUnit': record.businessUnit,
            'group': record.group,
            'company': record.company,
            'seniorityLevel': record.seniorityLevel,
            'manager': record.manager,
            'goals': record.goals,
            'goalCount': len(record.goals)
        }

    def can_handle(self, file_path: str) -> bool:
        """Check if this processor can handle the given file."""
        lower_path = file_path.lower()
        return lower_path.endswith(('.csv', '.xlsx', '.xls'))

    def to_goal_documents(self, processed_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Convert processed employee data to goal document format for analysis.

        Args:
            processed_data: Output from process() method

        Returns:
            List of goal documents suitable for AlignmentAnalyzer
        """
        documents = []

        for employee in processed_data.get('employees', []):
            # Combine goals into text format
            goals_text = []
            for i, goal in enumerate(employee.get('goals', []), 1):
                goal_text = goal.get('goalText', '')
                description = goal.get('description', '')
                category = goal.get('category', '')
                weight = goal.get('weight', '')

                parts = [f"Goal {i}: {goal_text}"]
                if description:
                    parts.append(f"  Description: {description}")
                if category:
                    parts.append(f"  Category: {category}")
                if weight:
                    parts.append(f"  Weight: {weight}")

                goals_text.append('\n'.join(parts))

            # Build extracted text
            header_parts = [f"Employee: {employee.get('employeeName', 'Unknown')}"]
            if employee.get('jobTitle'):
                header_parts.append(f"Position: {employee['jobTitle']}")
            if employee.get('company'):
                header_parts.append(f"Company: {employee['company']}")
            if employee.get('group'):
                header_parts.append(f"Group: {employee['group']}")
            if employee.get('businessUnit'):
                header_parts.append(f"Business Unit: {employee['businessUnit']}")
            if employee.get('department'):
                header_parts.append(f"Department: {employee['department']}")
            if employee.get('seniorityLevel'):
                header_parts.append(f"Level: {employee['seniorityLevel'].capitalize()}")

            extracted_text = '\n'.join(header_parts) + '\n\nGoals:\n' + '\n\n'.join(goals_text)

            documents.append({
                'documentId': str(uuid.uuid4()),
                'fileName': f"{employee.get('employeeName', 'Unknown')}_goals",
                'documentType': 'goals',
                'extractedText': extracted_text,
                'structuredSections': [
                    {
                        'heading': 'Employee Information',
                        'content': '\n'.join(header_parts),
                        'hierarchy': 1
                    },
                    {
                        'heading': 'Goals',
                        'content': '\n\n'.join(goals_text),
                        'hierarchy': 1
                    }
                ],
                # Include raw goals data for direct access by analyzer
                'goals': employee.get('goals', []),
                'employeeMetadata': {
                    'employeeName': employee.get('employeeName'),
                    'jobTitle': employee.get('jobTitle'),
                    'company': employee.get('company'),
                    'group': employee.get('group'),
                    'businessUnit': employee.get('businessUnit'),
                    'department': employee.get('department'),
                    'seniorityLevel': employee.get('seniorityLevel'),
                    'manager': employee.get('manager'),
                    # Also include goals in metadata for backward compatibility
                    'goalsWithWeights': employee.get('goals', [])
                },
                'metadata': {
                    'pageCount': 1,
                    'wordCount': len(extracted_text.split()),
                    'goalCount': len(employee.get('goals', [])),
                    'extractionTimestamp': datetime.utcnow().isoformat() + 'Z',
                    'source': 'goals_table'
                }
            })

        return documents
