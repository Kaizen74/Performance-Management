"""
The built-in checker: reads goals without AI, for free, offline.

It matches whole words and common business synonyms, and reports the words it
matched. It cannot understand a goal that describes the strategy in entirely
different language; it then says it found no link rather than guessing.
"""

import math
import re
from typing import Any, Dict, List, Optional, Tuple

from .strategy_items import StrategyItem
from .text import GENERIC_STEMS, concepts_in, distinctive_terms, find_phrase, stem, tokenize
from .vocabulary import ACTIVITY_VERBS, CHANGE_VERBS, CONNECTORS, MEASURE_WORDS, RESULT_VERBS, VAGUE_VERBS

MAX_LINKS = 3

_MONTH = r'(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)'
_TIME = re.compile(
    r"\b(?:(?:by|before|from|until|till|end of|end|in|during|for|within)\s+)*"
    r"(?:the\s+)?(?:"
    r"(?:fy|cy)\s?'?\d{2,4}(?:\s*/\s*\d{2,4})?(?:\s+year[- ]end)?|"
    r"(?:q[1-4]|[12]h|h[12])(?:\s*(?:of\s+)?(?:fy\s?)?\d{2,4})?|"
    r"(?:\d{1,2}(?:st|nd|rd|th)?\s+)?" + _MONTH + r"\s+(?:\d{1,2},?\s+)?\d{4}|"
    r"(?:financial |fiscal |calendar )?year[- ]end(?:\s+\d{4})?|"
    r"(?:19|20)\d{2}|"
    r"\d+\s+(?:working |business )?(?:days?|weeks?|months?|quarters?|years?)|"
    r"(?:this|next|the|each|every)\s+(?:financial |fiscal )?(?:month|quarter|year))\b"
    r"|\b(?:by|before|end of)\s+(?:the end of\s+)?" + _MONTH + r"\b", re.I)
# Numbers that label something rather than set a target: "phase 1", "top 20 accounts", "ISO 9001"
_LABEL_NUMBER = re.compile(r'\b(?:phase|stage|wave|tier|level|version|terminal|station|iso|grade|batch|no\.?|top|t)[\s-]?\d+(?:\.\d+)?\b', re.I)
_TARGET = re.compile(
    r"(?:(?:at least|at most|more than|less than|up to|below|above|under|over|minimum|maximum|from|to|>=?|<=?|≥|≤)\s*)*"
    r"(?:[a-z]{0,3}[$€£¥]\s?)?[+-]?\d[\d,]*(?:\.\d+)?\s*"
    r"(?:%|percent|ppt?s?\b|points?\b|bps\b|k\b|m\b|bn\b|million\b|billion\b|hours?\b|hrs?\b|h\b|minutes?\b|mins?\b|days?\b|x\b|/\s*\d+(?:\.\d+)?)?"
    r"|\bzero\b(?!\s+trust)|\bno more than\b|\bhalve\b|\bdouble\b|\btriple\b", re.I)
_RESULT_CLAUSE = re.compile(r'\b(?:to|so that|in order to|resulting in|leading to|that will|which will|thereby)\b', re.I)


def _blank(text: str, spans: List[Tuple[int, int]]) -> str:
    """Hide spans without moving anything else, so positions stay valid."""
    chars = list(text)
    for start, end in spans:
        chars[start:end] = ' ' * (end - start)
    return ''.join(chars)


class BuiltInChecker:
    """Reads goals with whole-word matching. Same output shape as the Claude reader."""

    method = 'builtin'
    model = None

    def read_goals(self, items: List[StrategyItem], goals: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        weights = self._term_weights(items)
        return [self._read(goal, items, weights) for goal in goals]

    # -- Criteria -----------------------------------------------------------

    def _read(self, goal: Dict[str, Any], items: List[StrategyItem], weights: Dict[str, float]) -> Dict[str, Any]:
        text = goal['goalText']
        if not self._is_readable(text):
            return {'goalId': goal['goalId'], 'readable': False, 'links': [], 'criteria': {}}

        time = _TIME.search(text)
        target = self._target(text)
        outcome = self._outcome(text, target)
        specific = self._specific(text, target)
        return {
            'goalId': goal['goalId'],
            'readable': True,
            'links': self._links(text, items, weights, bool(outcome), goal.get('claimed', False)),
            'criteria': {
                'specific': specific,
                'measurable': {'met': bool(target), 'quote': target or '',
                               'reason': '' if target else 'No target number was found.'},
                'timeBound': {'met': bool(time), 'quote': time.group().strip() if time else '',
                              'reason': '' if time else 'No date or period was found.'},
                'outcome': {'met': bool(outcome), 'quote': outcome or '',
                            'reason': '' if outcome else 'It describes an activity or intention, not a result that can be checked.'},
            },
        }

    def _is_readable(self, text: str) -> bool:
        """False for text this checker cannot judge: another language, codes, or gibberish."""
        words = [t.word for t in tokenize(text)]
        if not words:
            return False
        known = sum(
            1 for w in words
            if w in CONNECTORS or stem(w) in GENERIC_STEMS or w in RESULT_VERBS or w in ACTIVITY_VERBS
        )
        return bool(known) or bool(concepts_in(text))

    def _target(self, text: str) -> Optional[str]:
        """The number the goal is aiming for, ignoring dates and labels such as 'phase 1'."""
        hidden = [m.span() for m in _TIME.finditer(text)] + [m.span() for m in _LABEL_NUMBER.finditer(text)]
        match = _TARGET.search(_blank(text, hidden))
        return text[match.start():match.end()].strip(' ,') if match else None

    def _first_verb(self, text: str) -> Optional[str]:
        for token in tokenize(text)[:6]:
            if token.word in RESULT_VERBS or token.word in ACTIVITY_VERBS or token.word in VAGUE_VERBS:
                return token.word
        return None

    def _outcome(self, text: str, target: Optional[str]) -> Optional[str]:
        """
        The words that state a result, if the goal states one.

        A result moves a measure: "reduce waiting time to 4 minutes", "staff turnover at 9%".
        A number on its own is not enough: "attend 5 meetings" counts activity.
        """
        if not target:
            return None
        verb = self._first_verb(text)
        scope, offset = text, 0
        if verb in ACTIVITY_VERBS and verb not in RESULT_VERBS:
            # An activity still counts if it says what will change as a result
            clause = next((m for m in _RESULT_CLAUSE.finditer(text)
                           if self._first_verb(text[m.end():m.end() + 30]) in RESULT_VERBS), None)
            if not clause:
                return None
            scope, offset = text[clause.end():], clause.end()
            if not self._target(scope):
                return None
        if (any(c.kind == 'measure' for c in concepts_in(scope)) or self._names_a_measure(scope)
                or self._first_verb(scope) in CHANGE_VERBS
                or (verb is None and re.search(r'%|percent|points?|[$€£¥]', target, re.I))):
            return text[offset:].strip(' .')
        return None

    @staticmethod
    def _names_a_measure(text: str) -> bool:
        return bool({t.word for t in tokenize(text)} & MEASURE_WORDS)

    def _specific(self, text: str, target: Optional[str]) -> Dict[str, Any]:
        verb = self._first_verb(text)
        subject = distinctive_terms(text)
        if verb in VAGUE_VERBS and not target:
            return {'met': False, 'quote': verb if verb in text else verb.capitalize(),
                    'reason': f'"{verb.capitalize()}" does not say what will be different.'}
        if not subject and not any(c.kind == 'measure' for c in concepts_in(text)):
            return {'met': False, 'quote': '', 'reason': 'It does not name what will change.'}
        return {'met': True, 'quote': '', 'reason': ''}

    # -- Links --------------------------------------------------------------

    def _term_weights(self, items: List[StrategyItem]) -> Dict[str, float]:
        """A word that appears in most of the strategy says little about any one item."""
        counts: Dict[str, int] = {}
        for item in items:
            for term in distinctive_terms(item.full_text):
                counts[term] = counts.get(term, 0) + 1
        total = max(len(items), 1)
        return {t: math.log(1 + total / n) / math.log(1 + total) for t, n in counts.items()}

    def _links(self, text: str, items: List[StrategyItem], weights: Dict[str, float], outcome: bool, claimed: bool) -> List[Dict[str, Any]]:
        goal_concepts = concepts_in(text)
        goal_terms = distinctive_terms(text)
        goal_tokens = tokenize(text)
        scored = []
        for item in items:
            evidence = self._compare(text, goal_concepts, goal_terms, goal_tokens, item, weights, claimed, outcome)
            if evidence:
                scored.append(evidence)
        if not scored:
            return []
        scored.sort(key=lambda s: -s[0])
        best = scored[0][0]
        # A weak match beside a strong one is usually a coincidence. A KPI named in full is not,
        # unless its name is only part of a longer one: "Safety" inside "Food safety".
        named = [s[-1] for s in scored if s[-1]]
        whole = lambda span: span and not any(o != span and o[0] <= span[0] and span[1] <= o[1] for o in named)
        kept = [s for s in scored if s[0] >= best * 0.6 or whole(s[-1])]
        kept.sort(key=lambda s: not whole(s[-1]))  # named in full first, each group strongest first
        links = []
        for score, exact, synonyms, moves_measure, goal_span, item_quote, why, item, _ in sorted(kept[:MAX_LINKS], key=lambda s: -s[0]):
            # "On-time" matches an on-time KPI exactly, so it should not also claim other
            # measures of time through a synonym
            if synonyms and not exact and synonyms <= scored[0][1]:
                continue
            links.append({
                'itemId': item.id,
                'strength': 'direct' if moves_measure and outcome else 'partial',
                'goalQuote': text[goal_span[0]:goal_span[1]],
                'strategyQuote': item_quote,
                'reason': why,
            })
        return links

    def _name_of(self, text: str) -> Optional[Tuple[int, int]]:
        """Where the KPI's name sits in its text: 'On-time delivery' in 'Raise on-time delivery to 95% by June'."""
        hidden = [m.span() for pattern in (_TIME, _TARGET, re.compile(r'\([^)]*\)')) for m in pattern.finditer(text)]
        tokens = tokenize(_blank(text, hidden))
        while tokens and tokens[0].word in RESULT_VERBS | VAGUE_VERBS | CONNECTORS:
            tokens = tokens[1:]
        while tokens and tokens[-1].word in CONNECTORS:
            tokens = tokens[:-1]
        return (tokens[0].start, tokens[-1].end) if tokens else None

    def _compare(self, text, goal_concepts, goal_terms, goal_tokens, item, weights, claimed, outcome):
        """Score one goal against one strategy item, or return None if nothing real is shared."""
        source = item.full_text
        item_concepts = {}
        for concept in concepts_in(source):
            item_concepts.setdefault(concept.name, []).append(concept)
        score, moves_measure, spans, item_spans, shared = 0.0, False, [], [], []
        exact, synonyms = set(), set()
        used = set()

        for concept in goal_concepts:
            twins = item_concepts.get(concept.name)
            if not twins or concept.name in shared:
                continue
            # Quote the strategy's closest wording: the same words if it has them, else its first mention
            twin = next((t for t in twins if t.stems == concept.stems), twins[0])
            same_words = twin.stems == concept.stems
            score += (3 if concept.kind == 'measure' else 2) + (1 if same_words else 0)
            (exact if same_words else synonyms).add(concept.name)
            moves_measure = moves_measure or concept.kind == 'measure'
            spans.append((concept.start, concept.end))
            item_spans.append((twin.start, twin.end))
            shared.append(concept.name)
            used.update(concept.stems)

        # A goal that repeats the KPI's own name is about that KPI, however ordinary the words are
        named = None
        name = self._name_of(item.text)
        hits = find_phrase(goal_tokens, source[name[0]:name[1]]) if name else []
        if hits:
            stems = {t.stem for t in tokenize(source[name[0]:name[1]])}
            plain = len(stems) == 1 and stems <= GENERIC_STEMS
            if not plain or outcome:  # "Orders" alone is thin: it needs a result, and shows only the right area
                start, end = hits[0]
                moves_measure = moves_measure or not plain
                # One common business word, such as "Revenue", is ranked by the usual rules
                if len(stems) > 1 or not concepts_in(source[name[0]:name[1]]):
                    named = (start, end)
                if not stems <= used:
                    spans.append((goal_tokens[start].start, goal_tokens[end - 1].end))
                    item_spans.append(name)
                    shared.append(text[goal_tokens[start].start:goal_tokens[end - 1].end].lower())
                    # Part of the name may have counted already. Then the usual rules score the rest.
                    if not stems & used:
                        score += 4
                        used.update(stems)
                exact.add(item.text)

        for keyword in item.keywords:
            hits = find_phrase(goal_tokens, keyword)
            stems = {t.stem for t in tokenize(keyword)}
            if hits and not stems <= used:
                start, end = hits[0]
                score += 3
                moves_measure = True
                exact.add(keyword)
                spans.append((goal_tokens[start].start, goal_tokens[end - 1].end))
                at = source.lower().find(keyword.lower())
                item_spans.append((at, at + len(keyword)))
                shared.append(keyword)
                used.update(stems)

        item_terms = distinctive_terms(source)
        common = [t for t in goal_terms if t in item_terms and t not in used]
        # One ordinary word in common is a coincidence; two, or one alongside a
        # shared concept, is a connection. One is enough to back up a link that the
        # goal's owner has already stated.
        if common and (shared or claimed or len(common) >= 2):
            for term in common:
                score += 1.5 * weights.get(term, 1)
                spans.append((goal_terms[term].start, goal_terms[term].end))
                item_spans.append((item_terms[term].start, item_terms[term].end))
                shared.append(goal_terms[term].word)

        if not shared:
            return None
        goal_span = self._tight_span(spans, text)
        item_span = self._tight_span(item_spans, source)
        why = 'Both are about ' + ', '.join(dict.fromkeys(shared)) + '.'
        return score, exact, synonyms, moves_measure, goal_span, source[item_span[0]:item_span[1]], why, item, named

    @staticmethod
    def _tight_span(spans: List[Tuple[int, int]], text: str) -> Tuple[int, int]:
        """One continuous quote covering the matches if they sit together, else the first match."""
        start, end = min(s for s, _ in spans), max(e for _, e in spans)
        if end - start <= 70 and '|' not in text[start:end]:
            return start, end
        return spans[0]
