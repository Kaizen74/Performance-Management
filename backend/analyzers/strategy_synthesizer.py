"""
Strategy reading.

Turns uploaded strategy documents into a framework: purpose, objectives by
Balanced Scorecard perspective, and themes. A scorecard table is used exactly
as written. Anything else is read by Claude or, without an API key, by the
built-in reader. Neither may add objectives the documents do not contain.
"""

import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from scoring.builtin_checker import BuiltInChecker, _TIME
from scoring.text import concepts_in, distinctive_terms
from .claude_client import ClaudeClient

PREFIX = {'financial': 'F', 'customer': 'C', 'internalProcess': 'P', 'learningGrowth': 'L'}

CONCEPT_PERSPECTIVE = {
    'revenue': 'financial', 'profit': 'financial', 'return on capital': 'financial', 'cash': 'financial',
    'cost': 'financial', 'commercial wins': 'customer', 'pricing': 'customer', 'market share': 'customer',
    'customer satisfaction': 'customer', 'customer': 'customer',
    'engagement': 'learningGrowth', 'attrition': 'learningGrowth', 'succession': 'learningGrowth',
    'capability': 'learningGrowth', 'culture': 'learningGrowth',
}


def guess_perspective(text: str) -> str:
    """Which scorecard perspective a line belongs to. The title counts double."""
    title = re.split(r'\s[-\u2013\u2014:]\s|:\s', text, maxsplit=1)[0]
    votes: Dict[str, int] = {}
    for part, points in ((title, 2), (text, 1)):
        for concept in concepts_in(part):
            home = CONCEPT_PERSPECTIVE.get(concept.name, 'internalProcess')
            votes[home] = votes.get(home, 0) + points
    return max(votes, key=votes.get) if votes else 'internalProcess'


def read_scorecard(documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Read KPIs or priorities from spreadsheet tables.

    A sheet, or a table in a document, counts as a scorecard when it has a KPI /
    priority / objective column and at least one of: perspective, target, weight,
    keywords. The headings may sit below a title row or two.
    """
    columns = {
        'name': r'^(kpis?|kpi or priority|kpi name|(strategic )?(priority|priorities|objectives?)|measure|goal)$',
        'id': r'^(id|ids|code|ref|reference|no\.?|(kpi|priority|objective) (id|code|no\.?))$',
        'perspective': r'perspective|^bsc( category)?$|^category$',
        'target': r'^targets?\b|^threshold',
        'weight': r'^weight(age)?\b',
        'keywords': r'^key ?words?$|^also known as$|^synonyms?$',
    }
    objectives, used = [], set()
    for document in documents:
        for table in document.get('tables') or []:
            found: Dict[str, int] = {}
            lines = [table['columns'], *table['rows']]
            for start, headers in enumerate(lines[:4], 1):
                found = {}
                for i, header in enumerate(headers):
                    for field, pattern in columns.items():
                        if field not in found and re.search(pattern, header.strip().lower()):
                            found[field] = i
                            break
                if 'name' in found and {'perspective', 'target', 'weight', 'keywords'} & set(found):
                    break
            else:
                continue
            heading = ''
            for row in lines[start:]:
                cell = lambda field: row[found[field]].strip() if field in found and found[field] < len(row) else ''
                # One perspective cell merged over several rows comes out filled in only once
                heading = cell('perspective') or (heading if table.get('mergedCells') else '')
                # "Priority: High" in an action plan is not the name of a priority
                if re.fullmatch(r'|high|medium|low|[\d.%]+', cell('name').lower()):
                    continue
                perspective = _named_perspective(heading) or guess_perspective(cell('name'))
                code = cell('id')
                if not code or code in used:
                    number = 1
                    while f'{PREFIX[perspective]}{number}' in used:
                        number += 1
                    code = f'{PREFIX[perspective]}{number}'
                used.add(code)
                objectives.append({
                    'id': code, 'objective': cell('name'), 'perspective': perspective,
                    'keyMeasures': [cell('target')] if cell('target') else [],
                    'keywords': [w.strip() for w in re.split(r'[;,]', cell('keywords')) if w.strip()],
                    'strategicThemes': [], 'weight': cell('weight') or None,
                })
    return objectives


def _says_the_same(text: str, row: Dict[str, Any]) -> bool:
    """Whether a line read from the text is a row of the table again."""
    words = lambda s: set(re.findall(r'[^\W_]+', s.lower())) - _ACTION - {'of', 'to', 'the', 'by', 'a', 'an', 'in', 'at', 'for', 'our'}
    line, name = words(text), words(row['objective'])
    everything = name | words(' '.join([*row['keyMeasures'], 'financial customer internal business process learning growth people kpi target']))
    return bool(line) and (line <= everything or (len(name) > 2 and name <= line))


def read_about(documents: List[Dict[str, Any]]) -> Dict[str, str]:
    """Answers from the "About" tab of the strategy template. Blank answers are left out."""
    answers: Dict[str, str] = {}
    for document in documents:
        for table in document.get('tables') or []:
            if table['sheet'].strip().lower() == 'about':
                answers.update({row[0].strip().lower(): row[1].strip() for row in table['rows'] if len(row) > 1 and row[1].strip()})
    return answers


def _named_perspective(label: str) -> Optional[str]:
    label = label.lower()
    for pattern, perspective in (
        (r'financ', 'financial'), (r'customer|client', 'customer'),
        (r'learn|growth|people|capab|talent', 'learningGrowth'), (r'internal|process|operation', 'internalProcess'),
    ):
        if re.search(pattern, label):
            return perspective
    return None


class StrategySynthesizer:
    """Builds the strategic framework from uploaded documents."""

    MAX_DOCUMENTS = 5
    PERSPECTIVES = ['financial', 'customer', 'internalProcess', 'learningGrowth']

    def __init__(self, claude_client: Optional[Any] = None, api_key: Optional[str] = None):
        self.client = claude_client or ClaudeClient(api_key=api_key)

    def analyze(self, documents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Read up to five strategy documents into one framework."""
        if not documents:
            raise ValueError("At least one strategy document is required")
        if len(documents) > self.MAX_DOCUMENTS:
            raise ValueError(f"Maximum {self.MAX_DOCUMENTS} documents allowed")

        scorecard = read_scorecard(documents)
        # A spreadsheet is its tables. Other documents also have words around theirs,
        # such as the title and the vision.
        words = lambda d: (d.get('metadata') or {}).get('fileFormat') in ('docx', 'pptx', 'pdf')
        prose = [d for d in documents if words(d) or not read_scorecard([d])]
        in_words = read_scorecard([d for d in prose if words(d)])
        text = self._combine_documents(prose)
        framework = self.client.analyze_strategy(text) if prose else {
            'strategyScope': 'organization', 'scopeEntity': None,
            'organizationalPurpose': {
                'vision': 'Vision not explicitly stated in uploaded documents',
                'mission': 'Mission/Purpose not explicitly stated in uploaded documents', 'values': [],
            },
        }
        framework = self._validate_framework(framework)
        for perspective in framework['strategicPerspectives'].values():
            perspective['objectives'] = [
                o for o in perspective['objectives'] if not any(_says_the_same(o['objective'], row) for row in in_words)
            ]
        self._add_scorecard(framework, scorecard)
        self._add_about(framework, read_about(documents))

        framework['metadata'] = {
            'frameworkId': str(uuid.uuid4()),
            'sourceDocuments': len(documents),
            'analysisTimestamp': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
            'totalSourceWords': len(text.split()),
            'objectivesFromScorecard': len(scorecard),
        }
        return framework

    def _add_scorecard(self, framework: Dict[str, Any], scorecard: List[Dict[str, Any]]) -> None:
        """Scorecard rows keep their own codes; anything read from prose gives way."""
        codes = {o['id'] for o in scorecard}
        for perspective in framework['strategicPerspectives'].values():
            for obj in perspective['objectives']:
                if obj['id'] in codes:
                    obj['id'] = f"{obj['id']}-doc"
        for obj in scorecard:
            row = {k: v for k, v in obj.items() if k != 'perspective'}
            framework['strategicPerspectives'][obj['perspective']]['objectives'].append(row)

    def _add_about(self, framework: Dict[str, Any], about: Dict[str, str]) -> None:
        """What the person filled in themselves beats anything worked out from the text."""
        scope = about.get('whose strategy is this?', '').lower()
        for word, value in (('department', 'department'), ('team', 'team'), ('organisation', 'organization'), ('organization', 'organization')):
            if word in scope:
                framework['strategyScope'] = value
                framework['scopeEntity'] = about.get('name') if value != 'organization' else None
                break
        purpose = framework['organizationalPurpose']
        for key in ('vision', 'mission'):
            if about.get(key):
                purpose[key] = about[key]
        if about.get('values'):
            purpose['values'] = [v.strip() for v in re.split(r'[;,\n]', about['values']) if v.strip()]

    def _combine_documents(self, documents: List[Dict[str, Any]]) -> str:
        """Join the full text of every document. Nothing is filtered out here."""
        return '\n'.join(
            f"=== DOCUMENT: {doc.get('fileName', f'Document {i}')} ===\n{doc.get('extractedText', '')}\n"
            for i, doc in enumerate(documents, 1)
        )

    def _validate_framework(self, framework: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate and ensure framework has required structure.

        Args:
            framework: Raw framework from Claude

        Returns:
            Validated framework with any missing fields filled
        """
        # Ensure organizational purpose
        if 'organizationalPurpose' not in framework:
            framework['organizationalPurpose'] = {
                'vision': 'Not specified',
                'mission': 'Not specified',
                'values': []
            }

        purpose = framework['organizationalPurpose']
        purpose['vision'] = purpose.get('vision', 'Not specified')
        purpose['mission'] = purpose.get('mission', 'Not specified')
        purpose['values'] = purpose.get('values', [])

        # Ensure strategic perspectives
        if 'strategicPerspectives' not in framework:
            framework['strategicPerspectives'] = {}

        perspectives = framework['strategicPerspectives']
        for p in self.PERSPECTIVES:
            if p not in perspectives:
                perspectives[p] = {'objectives': []}
            elif 'objectives' not in perspectives[p]:
                perspectives[p]['objectives'] = []

            # Ensure each objective has required fields
            for i, obj in enumerate(perspectives[p]['objectives']):
                if 'id' not in obj:
                    prefix = p[0].upper()  # F, C, I, L
                    obj['id'] = f"{prefix}{i+1}"
                obj['objective'] = obj.get('objective', '')
                obj['keyMeasures'] = obj.get('keyMeasures', [])
                obj['strategicThemes'] = obj.get('strategicThemes', [])

        # Ensure strategic themes
        if 'strategicThemes' not in framework:
            framework['strategicThemes'] = []

        for i, theme in enumerate(framework['strategicThemes']):
            if 'themeId' not in theme:
                theme['themeId'] = f"T{i+1}"
            theme['name'] = theme.get('name', f'Theme {i+1}')
            theme['description'] = theme.get('description', '')
            theme['linkedObjectives'] = theme.get('linkedObjectives', [])

        # Ensure key performance requirements
        if 'keyPerformanceRequirements' not in framework:
            framework['keyPerformanceRequirements'] = []

        for i, kpr in enumerate(framework['keyPerformanceRequirements']):
            if 'id' not in kpr:
                kpr['id'] = f"KPR{i+1}"
            kpr['requirement'] = kpr.get('requirement', '')
            kpr['perspective'] = kpr.get('perspective', 'process')
            kpr['priority'] = kpr.get('priority', 'medium')
            kpr['linkedObjectiveIds'] = kpr.get('linkedObjectiveIds', [])

        return framework

    def get_objective_count(self, framework: Dict[str, Any]) -> Dict[str, int]:
        """
        Get count of objectives per perspective.

        Args:
            framework: Strategic framework

        Returns:
            Dictionary with perspective names and objective counts
        """
        counts = {}
        perspectives = framework.get('strategicPerspectives', {})
        for p in self.PERSPECTIVES:
            objectives = perspectives.get(p, {}).get('objectives', [])
            counts[p] = len(objectives)
        counts['total'] = sum(counts.values())
        return counts

    def get_all_objective_ids(self, framework: Dict[str, Any]) -> List[str]:
        """
        Get all objective IDs from the framework.

        Args:
            framework: Strategic framework

        Returns:
            List of all objective IDs
        """
        ids = []
        perspectives = framework.get('strategicPerspectives', {})
        for p in self.PERSPECTIVES:
            objectives = perspectives.get(p, {}).get('objectives', [])
            for obj in objectives:
                if 'id' in obj:
                    ids.append(obj['id'])
        return ids

    def validate_cross_perspective_linkages(self, framework: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate that strategic themes link across multiple perspectives.

        Args:
            framework: Strategic framework

        Returns:
            Validation result with linkage analysis
        """
        all_ids = self.get_all_objective_ids(framework)
        themes = framework.get('strategicThemes', [])

        results = {
            'valid': True,
            'themes': [],
            'warnings': []
        }

        # Map objective IDs to perspectives
        id_to_perspective = {}
        perspectives = framework.get('strategicPerspectives', {})
        for p in self.PERSPECTIVES:
            objectives = perspectives.get(p, {}).get('objectives', [])
            for obj in objectives:
                if 'id' in obj:
                    id_to_perspective[obj['id']] = p

        for theme in themes:
            linked = theme.get('linkedObjectives', [])
            linked_perspectives = set()

            for obj_id in linked:
                if obj_id in id_to_perspective:
                    linked_perspectives.add(id_to_perspective[obj_id])

            theme_result = {
                'themeId': theme.get('themeId'),
                'name': theme.get('name'),
                'linkedPerspectives': list(linked_perspectives),
                'crossPerspective': len(linked_perspectives) > 1
            }
            results['themes'].append(theme_result)

            if len(linked_perspectives) < 2:
                results['warnings'].append(
                    f"Theme '{theme.get('name')}' only links objectives in {len(linked_perspectives)} perspective(s)"
                )

        # Check if any theme has cross-perspective linkages
        has_cross_linkage = any(t['crossPerspective'] for t in results['themes'])
        if not has_cross_linkage and themes:
            results['warnings'].append(
                "No strategic themes link objectives across multiple perspectives"
            )

        results['valid'] = len(results['warnings']) == 0

        return results


# A heading such as "Strategic Priorities", "Our objectives 2026", "Talent Priorities:"
_PRIORITY_HEADING = re.compile(
    r'\b(priorit(y|ies)|objectives?|goals|pillars?|focus areas?|imperatives?|strategic initiatives|'
    r'strategic thrusts?|thrusts|ambitions?|strategic themes|key results|kpis?)\b', re.I)
_OTHER_HEADING = re.compile(
    r'\b(vision|mission|purpose|values|culture|behaviou?rs|about|agenda|contents|introduction|background|overview|'
    r'risks?|appendix|next steps|summary|conclusion|glossary|history|contact|milestones|timeline)\b', re.I)
# A heading that is only a perspective, such as "Financial" or "2. Customer perspective"
_PERSPECTIVE_HEADING = re.compile(
    r'^(?:\d{1,2}[.)]?\s+)?(?:'
    r'(?P<financial>financials?(?: performance)?)|'
    r'(?P<customer>customers?(?: (?:&|and) (?:markets?|stakeholders?))?)|'
    r'(?P<internalProcess>internal (?:business )?process(?:es)?|process(?:es)?|operations|operational excellence)|'
    r'(?P<learningGrowth>(?:organi[sz]ational )?learning (?:&|and) (?:growth|development)|'
    r'organi[sz]ational capacity|people(?: (?:&|and) (?:culture|capability|organi[sz]ation))?)'
    r')(?: (?:perspective|kpis?|objectives?|goals?|priorities|measures|targets))?(?: \(cont[a-z.\']*\))?$', re.I)
_NEW_SLIDE = '\f'
_ITEM = re.compile(r'^(\s*)(?:[-\u2022*\u25cb\u25cf\u25ba\u25aa\u2192]+|\d{1,2}[.)]|[a-zA-Z][.)])\s+(.+)$')
_ACTION = set("""
achieve improve increase reduce maintain deliver ensure drive develop build create implement establish enhance optimise
optimize grow expand strengthen provide enable transform lead leverage innovate scale accelerate become win
""".split())


class BuiltInStrategyReader:
    """Reads strategy documents without AI. Takes only what the documents say."""

    MAX_OBJECTIVES = 40

    def analyze_strategy(self, documents_text: str) -> Dict[str, Any]:
        text = '\n'.join(self._whole_lines(documents_text))
        scope = self._detect_strategy_scope(text)
        objectives = self._extract_objectives(text)
        vision, mission = self._extract_vision(text), self._extract_mission(text)
        if scope['is_team_specific'] and objectives:
            focus = '; '.join(o['objective'] for o in objectives[:3])
            if 'not explicitly stated' in vision.lower():
                vision = f"No vision is stated for {scope['entity_name']}. Its stated priorities are: {focus}"
        themes = self._themes(objectives)

        perspectives: Dict[str, Dict[str, Any]] = {p: {'objectives': []} for p in PREFIX}
        for obj in objectives:
            perspectives[obj.pop('perspective')]['objectives'].append(obj)
        return {
            'strategyScope': scope['scope'],
            'scopeEntity': scope['entity_name'],
            'organizationalPurpose': {'vision': vision, 'mission': mission, 'values': self._extract_values(text)},
            'strategicPerspectives': perspectives,
            'strategicThemes': themes,
            'keyPerformanceRequirements': self._requirements(perspectives),
        }

    def _whole_lines(self, text: str) -> List[str]:
        """Undo line wrapping from PDFs, so each priority is one complete line."""
        lines: List[str] = []
        for raw in text.replace('\r', '').split('\n'):
            if re.fullmatch(r'\s*<!--.*-->\s*', raw):
                lines.append(_NEW_SLIDE)
                continue
            line = raw.rstrip()
            previous = lines[-1] if lines else ''
            continues = (
                line.strip() and previous.strip()
                and len(previous.strip()) > 40
                and not previous.rstrip().endswith(('.', ':', ';', '!', '?'))
                and not _ITEM.match(line)
                and re.match(r'\s*[a-z(&%]|\s*\d+(?:\.\d+)?\s*%', line)
            )
            if continues:
                lines[-1] = previous.rstrip() + ' ' + line.strip()
            else:
                lines.append(line)
        return lines

    def _heading(self, line: str) -> Optional[str]:
        """'priority', 'other', or None when the line is not a heading."""
        text = line.strip().strip('#*').strip()
        if not text or len(text) > 70 or _ITEM.match(line) or text.endswith('.') or text.startswith('==='):
            return None
        looks_like_one = text.endswith(':') or text.isupper() or line.lstrip().startswith('#')
        words = len(text.split())
        if _PRIORITY_HEADING.search(text) and words <= 8 and not re.search(r'[:]\s*\S', text):
            return 'priority'
        if _OTHER_HEADING.search(text) and words <= 6 and not re.search(r'[:]\s*\S', text):
            return 'other'
        return 'other' if looks_like_one and words <= 6 else None

    def _perspective(self, line: str) -> Optional[str]:
        """The perspective a heading names, if that is all the heading says."""
        match = _PERSPECTIVE_HEADING.match(re.sub(r'\s+', ' ', line.strip().strip('#*:').strip()))
        return match.lastgroup if match else None

    def _extract_objectives(self, text: str) -> List[Dict[str, Any]]:
        """Every item listed under a priorities heading; failing that, lines that read like objectives."""
        found = self._listed_priorities(text) or [(line, None) for line in self._loose_objectives(text)]
        objectives, counters, seen = [], {p: 0 for p in PREFIX}, set()
        for line, heading in found:
            line = re.sub(r'\s+', ' ', re.sub(r'[*_#|]+', ' ', line)).strip(' -;,')
            if line.lower() in seen or self._is_metadata_line(line) or len(line.split()) < 2:
                continue
            seen.add(line.lower())
            perspective = heading or guess_perspective(line)
            counters[perspective] += 1
            target = re.sub(r'^to\s+', '', BuiltInChecker()._target(line) or '')
            objectives.append({
                'id': f'{PREFIX[perspective]}{counters[perspective]}', 'objective': line, 'perspective': perspective,
                'keyMeasures': [target] if target else [], 'strategicThemes': [],
            })
        return objectives[:self.MAX_OBJECTIVES]

    def _listed_priorities(self, text: str) -> List[Tuple[str, Optional[str]]]:
        """Each listed item, with the perspective whose heading it sits under."""
        items: List[Tuple[str, Optional[str]]] = []
        active, indent, perspective = False, None, None
        lines = text.split('\n')
        # "Customer" or "People" alone can head any page. Headings count as a scorecard's
        # when the document has several, one of them a name only scorecards use.
        headings = {self._perspective(line): line.lower() for line in lines if self._perspective(line)}
        scorecard = len(headings) > 1 and re.search(r'financial|internal|learning', ' '.join(headings.values()))
        lists = sum(self._heading(line) == 'priority' for line in lines)
        title = bulleted_only = in_table = False
        for line in lines:
            if line == _NEW_SLIDE and (perspective or in_table):
                active = False  # the next slide has its own title, such as "Thank you"
            if not line.strip():
                continue
            if line.startswith('==='):
                active, title = False, True
                continue
            # A document called "Strategic goals 2027" opens with an introduction, not a list
            first, title = title, False
            if scorecard and self._perspective(line):
                active, indent, perspective, bulleted_only = True, None, self._perspective(line), False
                continue
            heading = self._heading(line)
            if heading:
                active, indent, perspective = heading == 'priority', None, None
                bulleted_only, in_table = first and lists > 1, line.lstrip().startswith('|')
                continue
            if not active:
                continue
            item = _ITEM.match(line)
            if item:
                depth = len(item.group(1))
                indent = depth if indent is None else indent
                if depth > indent and items:
                    items[-1] = (f'{items[-1][0]}; {item.group(2).strip()}'[:300], items[-1][1])
                else:
                    items.append((item.group(2).strip(), perspective))
            elif indent is None and not bulleted_only and len(line.split()) >= 2:
                # Under a perspective, a full sentence is commentary rather than a KPI
                if not perspective or len(line.split()) <= (12 if line.rstrip().endswith('.') else 25):
                    items.append((line.strip(), perspective))
        return items

    def _loose_objectives(self, text: str) -> List[str]:
        items, skipping = [], False
        for line in text.split('\n'):
            if self._heading(line):
                skipping = bool(re.search(r'values|culture|behaviou?r|vision|mission', line, re.I))
                continue
            item = _ITEM.match(line)
            body = (item.group(2) if item else line).strip()
            if skipping or len(body) < 15 or len(body) > 300 or re.match(r'(our )?(vision|mission|purpose)\b', body, re.I):
                continue
            parts = re.split(r'\s+[-\u2013\u2014]\s+', body, maxsplit=1)
            opens = lambda s: bool(s.split()) and s.split()[0].lower().strip(',') in _ACTION
            if opens(body) or (len(parts) == 2 and (opens(parts[1]) or re.search(r'\d', parts[1]))):
                items.append(body)
        return items

    def _themes(self, objectives: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Themes are the titles the document gives its own priorities."""
        themes = []
        for obj in objectives:
            parts = re.split(r'\s+[-\u2013\u2014]\s+|:\s+', obj['objective'], maxsplit=1)
            title = parts[0].strip()
            if len(title.split()) > (6 if len(parts) == 2 else 3):
                continue
            wanted = {c.name for c in concepts_in(title)} | set(distinctive_terms(title))
            linked = [o['id'] for o in objectives if o is obj or wanted & (
                {c.name for c in concepts_in(o['objective'])} | set(distinctive_terms(o['objective'])))]
            themes.append({
                'themeId': f'T{len(themes) + 1}', 'name': title,
                'description': parts[1].strip() if len(parts) == 2 else '', 'linkedObjectives': linked,
            })
            obj['strategicThemes'] = [title]
        return themes[:12]

    def _requirements(self, perspectives: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Objectives that carry a target or a deadline."""
        names = {'financial': 'financial', 'customer': 'customer', 'internalProcess': 'process', 'learningGrowth': 'learning'}
        requirements = []
        for perspective, data in perspectives.items():
            for obj in data['objectives']:
                if obj['keyMeasures'] or _TIME.search(obj['objective']):
                    requirements.append({
                        'id': f'KPR{len(requirements) + 1}', 'requirement': obj['objective'],
                        'perspective': names[perspective], 'priority': 'high', 'linkedObjectiveIds': [obj['id']],
                    })
        return requirements

    def _detect_strategy_scope(self, documents_text: str) -> Dict[str, Any]:
        """
        Detect if the strategy document is team/department-specific or organization-wide.
        """
        text_lower = documents_text.lower()
        # Titles and headings say whose strategy this is. A department merely
        # mentioned in the body of a company strategy does not change the scope.
        lines = [l for l in documents_text.split('\n') if l.strip() and not l.startswith('===')]
        titles = '\n'.join(lines[:3] + [l for l in lines[3:] if self._heading(l)])

        # Check for company-wide indicators FIRST
        company_indicators = ['corporate strategy', 'company strategy', 'enterprise strategy',
                            'our vision', 'our mission', 'company-wide', 'organization-wide']
        has_company_context = any(ind in text_lower for ind in company_indicators)

        # If explicit company context, return organization scope
        if has_company_context:
            return {
                'is_team_specific': False,
                'entity_name': None,
                'scope': 'organization'
            }

        # Check for specific department/team patterns
        # Order matters - check more specific patterns first
        specific_patterns = [
            (r'(Talent\s*Management)\s+(?:team|department|strateg(?:y|ic)|goals)', 'Talent Management'),
            (r'(Organisation(?:al)?\s*Development|Organizational\s*Development)', 'Organizational Development'),
            (r'(Human\s*Resources?|HR)\s+(?:Strateg(?:y|ic)|Plan|Goals|Department)', 'Human Resources'),
            (r'(People\s*(?:&\s*)?(?:Culture|Operations))\s+(?:team|strateg(?:y|ic))', 'People & Culture'),
            (r'(Finance)\s+(?:Department|Team|Strateg(?:y|ic)|Goals)', 'Finance'),
            (r'(IT|Information\s*Technology)\s+(?:Department|Team|Strateg(?:y|ic)|Goals)', 'IT'),
            (r'(Marketing)\s+(?:Department|Team|Strateg(?:y|ic)|Goals)', 'Marketing'),
            (r'(Sales)\s+(?:Department|Team|Strateg(?:y|ic)|Goals)', 'Sales'),
            (r'(Operations)\s+(?:Department|Team|Strateg(?:y|ic)|Goals)', 'Operations'),
        ]

        # A title such as "Customer Care & Talent Strategy 2027" names its own unit
        functions = (r'talent|people|learning|hr|human resources?|finance|procurement|marketing|sales|operations|'
                     r'technology|it|legal|risk|audit|safety|communications|customer care|support|engineering')
        for line in titles.split('\n'):
            title = re.match(r'^\W*(.{2,50}?)\s+(?:team |department |division )?(?:strategy|strategic (?:plan|goals|priorities))\b', line, re.I)
            unit = title.group(1).strip() if title else ''
            if '&' in unit and re.search(rf'\b(?:{functions})\b', unit, re.I):
                return {'is_team_specific': True, 'entity_name': unit, 'scope': 'department'}

        for pattern, entity_name in specific_patterns:
            if re.search(r'\b' + pattern, titles, re.IGNORECASE):
                return {
                    'is_team_specific': True,
                    'entity_name': entity_name,
                    'scope': 'department'
                }

        # Generic team/department patterns
        generic_patterns = [
            r'([A-Za-z&]+(?:\s+[A-Za-z&]+)?)\s+(?:team|department|division)\s+(?:strategy|strategic|goals)',
            r'([A-Z]{2,6})\s+Strategic\s+Goals',
        ]

        for pattern in generic_patterns:
            matches = re.findall(pattern, titles, re.IGNORECASE)
            if matches:
                entity_name = matches[0].strip() if isinstance(matches[0], str) else matches[0]
                entity_name = re.sub(r'\s+', ' ', entity_name).strip()
                # Filter out common words that aren't department names
                skip_words = ['the', 'our', 'and', 'for', 'strategic', 'strategy']
                if len(entity_name) > 2 and entity_name.lower() not in skip_words:
                    return {
                        'is_team_specific': True,
                        'entity_name': entity_name,
                        'scope': 'department'
                    }

        # Check for functional keywords without company context
        functional_keywords = [
            'talent management', 'talent development', 'talent acquisition',
            'organisational development', 'organizational development',
            'succession planning', 'employee engagement', 'workforce planning',
            'learning and development', 'l&d strategy'
        ]
        keyword_matches = sum(1 for kw in functional_keywords if kw in text_lower)

        if keyword_matches >= 2:
            # Infer department from keywords
            if any(kw in text_lower for kw in ['talent', 'organisational development', 'organizational development']):
                return {
                    'is_team_specific': True,
                    'entity_name': 'Talent Management',
                    'scope': 'department'
                }
            elif any(kw in text_lower for kw in ['hr ', 'human resource', 'people strategy']):
                return {
                    'is_team_specific': True,
                    'entity_name': 'Human Resources',
                    'scope': 'department'
                }

        return {
            'is_team_specific': False,
            'entity_name': None,
            'scope': 'organization'
        }

    def _extract_vision(self, text: str) -> str:
        """Extract vision statement from document text.

        STRICTLY header-based: Only extracts content from 'Vision' header lines.
        Handles both "Vision: content" and "Vision" + content on next line formats.
        """
        lines = text.split('\n')

        # Look for "Vision" as a header
        for i, line in enumerate(lines):
            line_clean = line.strip()
            line_lower = line_clean.lower()

            # Check for "VISION: content" format (content on same line)
            if line_lower.startswith('vision:') or line_lower.startswith('our vision:'):
                # Extract content after the colon
                colon_pos = line_clean.find(':')
                if colon_pos != -1:
                    content = line_clean[colon_pos + 1:].strip()
                    if content and len(content) > 20:
                        return self._clean_extracted_text(content.strip('"\''))

            # Check for header-only line (content on next line)
            is_vision_header = False
            vision_header_patterns = [
                'vision', 'our vision', 'vision statement', 'company vision',
                'corporate vision', 'strategic vision'
            ]

            if len(line_clean) < 50:
                line_stripped = line_lower.strip(':').strip()
                if line_stripped in vision_header_patterns:
                    is_vision_header = True

            if is_vision_header:
                # Collect content directly below the header
                vision_parts = []
                for j in range(i + 1, min(i + 8, len(lines))):
                    next_line = lines[j].strip()

                    # Skip empty lines at the beginning
                    if not next_line and not vision_parts:
                        continue
                    # Stop at empty line after we've collected content
                    if not next_line and vision_parts:
                        break
                    # Stop at new section headers
                    if len(next_line) < 50:
                        next_lower = next_line.lower()
                        if next_line.endswith(':') or any(h in next_lower for h in ['mission', 'purpose', 'values', 'culture', 'strategy', 'objective']):
                            break
                    # Skip metadata lines
                    if self._is_metadata_line(next_line):
                        continue
                    # Add this line to vision
                    vision_parts.append(next_line.strip('"\''))

                if vision_parts:
                    vision = ' '.join(vision_parts)
                    vision = self._clean_extracted_text(vision)
                    if len(vision) > 20:
                        return vision

        return "Vision not explicitly stated in uploaded documents"

    def _extract_mission(self, text: str) -> str:
        """Extract mission/purpose statement from document text.

        STRICTLY header-based: Only extracts content from 'Mission' or 'Purpose' header lines.
        Handles both "Mission: content" and "Mission" + content on next line formats.
        """
        lines = text.split('\n')

        # Look for "Mission" or "Purpose" as a header
        for i, line in enumerate(lines):
            line_clean = line.strip()
            line_lower = line_clean.lower()

            # Check for "MISSION: content" format (content on same line)
            mission_prefixes = ['mission:', 'our mission:', 'purpose:', 'our purpose:']
            for prefix in mission_prefixes:
                if line_lower.startswith(prefix):
                    # Extract content after the colon
                    colon_pos = line_clean.find(':')
                    if colon_pos != -1:
                        content = line_clean[colon_pos + 1:].strip()
                        if content and len(content) > 15:
                            return self._clean_extracted_text(content.strip('"\''))

            # Check for header-only line (content on next line)
            is_mission_header = False
            mission_header_patterns = [
                'mission', 'our mission', 'mission statement', 'company mission',
                'purpose', 'our purpose', 'purpose statement', 'company purpose',
                'corporate mission', 'corporate purpose'
            ]

            if len(line_clean) < 50:
                line_stripped = line_lower.strip(':').strip()
                if line_stripped in mission_header_patterns:
                    is_mission_header = True

            if is_mission_header:
                # Collect content directly below the header
                mission_parts = []
                for j in range(i + 1, min(i + 8, len(lines))):
                    next_line = lines[j].strip()

                    # Skip empty lines at the beginning
                    if not next_line and not mission_parts:
                        continue
                    # Stop at empty line after we've collected content
                    if not next_line and mission_parts:
                        break
                    # Stop at new section headers
                    if len(next_line) < 50:
                        next_lower = next_line.lower()
                        if next_line.endswith(':') or any(h in next_lower for h in ['vision', 'values', 'culture', 'strategy', 'objective']):
                            break
                    # Skip metadata lines
                    if self._is_metadata_line(next_line):
                        continue
                    # Add this line to mission
                    mission_parts.append(next_line.strip('"\''))

                if mission_parts:
                    mission = ' '.join(mission_parts)
                    mission = self._clean_extracted_text(mission)
                    if len(mission) > 15:
                        return mission

        return "Mission/Purpose not explicitly stated in uploaded documents"

    def _extract_values(self, text: str) -> List[str]:
        """Extract organizational values from document text.

        STRICTLY header-based: Only extracts content directly below 'Values' or 'Culture' headers.
        """
        values = []
        lines = text.split('\n')

        # Known corporate values for validation
        known_values = [
            'safety', 'customer focus', 'respect', 'excellence', 'teamwork',
            'integrity', 'innovation', 'collaboration', 'accountability',
            'transparency', 'sustainability', 'quality', 'diversity',
            'inclusion', 'trust', 'agility', 'passion', 'empowerment',
            'commitment', 'responsibility', 'ethics', 'professionalism',
            'ownership', 'openness', 'courage', 'learning', 'curiosity'
        ]

        # Words that name a unit, region or plan rather than a value
        excluded_terms = [
            'services', 'service', 'solutions', 'operations', 'business', 'division', 'segment', 'management',
            'region', 'global', 'international', 'strategy', 'strategic', 'objective', 'goal', 'target',
            'digital', 'technology', 'platform', 'provider', 'countries',
        ]

        # Headers that indicate a values or culture section
        values_header_patterns = [
            'values', 'our values', 'core values', 'people values', 'company values',
            'culture', 'our culture', 'company culture',
        ]

        # Look for values/culture headers and extract content below
        for i, line in enumerate(lines):
            line_clean = line.strip()
            line_lower = line_clean.lower()

            # Check if this line is a values/culture header
            is_values_header = False
            if len(line_clean) < 50:  # Headers are typically short
                line_stripped = line_lower.strip(':').strip()
                # "Our Values", or a company's own name in front: "Acme Values"
                if line_stripped in values_header_patterns or re.fullmatch(r'[\w&.-]+( people)? values', line_stripped):
                    is_values_header = True
                elif line_clean.endswith(':') and any(p in line_lower for p in ['value', 'culture']):
                    # "Values:" or "Our Culture:" style headers
                    if 'vision' not in line_lower and 'mission' not in line_lower:
                        is_values_header = True

            if is_values_header:
                # Extract values from lines directly below the header
                found_values = []
                for j in range(i + 1, min(i + 20, len(lines))):
                    next_line = lines[j].strip()

                    # Skip empty lines at beginning
                    if not next_line and not found_values:
                        continue
                    # Stop at empty line after content
                    if not next_line and found_values:
                        break
                    # Stop at new section headers
                    if len(next_line) < 50:
                        next_lower = next_line.lower()
                        if next_line.endswith(':'):
                            break
                        if any(h in next_lower for h in ['vision', 'mission', 'strategy', 'objective', 'goal']):
                            break
                    # Skip metadata
                    if self._is_metadata_line(next_line):
                        continue

                    # Clean bullet points and numbering
                    clean_line = re.sub(r'^[\s\-•*\d.○◯●►▪→]+', '', next_line).strip()

                    # Extract value name (before colon or dash)
                    value_name = clean_line
                    if ':' in clean_line:
                        value_name = clean_line.split(':')[0].strip()
                    if ' - ' in value_name:
                        value_name = value_name.split(' - ')[0].strip()
                    if '–' in value_name:
                        value_name = value_name.split('–')[0].strip()

                    value_name = self._clean_extracted_text(value_name)
                    value_lower = value_name.lower() if value_name else ''

                    # Validate: must be short, capitalized, and not excluded
                    if (value_name and
                        3 < len(value_name) < 40 and
                        len(value_name.split()) <= 4 and
                        value_name[0].isupper() and
                        value_name not in found_values and
                        not any(term in value_lower for term in excluded_terms)):

                        # Prefer known values
                        is_known = any(kv in value_lower for kv in known_values)
                        if is_known or len(value_name.split()) <= 3:
                            found_values.append(value_name)

                if found_values:
                    return found_values[:10]

        # No values found under headers
        return []

    def _is_metadata_line(self, line: str) -> bool:
        """Check if a line appears to be metadata (page numbers, security markers, etc.)."""
        line_stripped = line.strip()

        # Pure numbers (page numbers)
        if line_stripped.isdigit():
            return True

        # Lines that are just security markers
        security_patterns = ['<restricted>', '<confidential>', '<internal>', '<public>',
                           'restricted', 'confidential', 'internal use', 'page ']
        line_lower = line_stripped.lower()
        if any(line_lower == pattern or line_lower.startswith(pattern) for pattern in security_patterns):
            return True

        # Lines that are very short and contain only numbers/special chars
        if len(line_stripped) < 10 and not any(c.isalpha() for c in line_stripped):
            return True

        return False

    def _clean_extracted_text(self, text: str) -> str:
        """Clean extracted text by removing artifacts, page numbers, and security markers."""
        # Remove common document artifacts
        # Security classification markers
        text = re.sub(r'<\s*(Restricted|Confidential|Internal|Public)\s*>', '', text, flags=re.IGNORECASE)
        text = re.sub(r'\(\s*(Restricted|Confidential|Internal|Public)\s*\)', '', text, flags=re.IGNORECASE)
        text = re.sub(r'\[\s*(Restricted|Confidential|Internal|Public)\s*\]', '', text, flags=re.IGNORECASE)

        # Trailing page numbers (e.g., "... text 32" or "... text | 32")
        text = re.sub(r'\s*[\|/\\]\s*\d+\s*$', '', text)
        text = re.sub(r'\s+\d{1,3}\s*$', '', text)  # Standalone numbers at end

        # Page references
        text = re.sub(r'\s*page\s+\d+\s*', ' ', text, flags=re.IGNORECASE)

        # Clean up quotes and punctuation at boundaries
        text = re.sub(r'^[:\s\-"\']+', '', text)
        text = re.sub(r'["\'\s]+$', '', text)

        # Clean up any double spaces
        text = re.sub(r'\s+', ' ', text).strip()

        # Remove trailing fragments that look incomplete (ending with numbers or single words after period)
        text = re.sub(r'\.\s+\d+\s*$', '.', text)
        text = re.sub(r'\.\s+[A-Z][a-z]{0,3}\s*$', '.', text)  # Trailing partial words

        return text.strip()
