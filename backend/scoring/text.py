"""Whole-word text matching that remembers where each word came from."""

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, List, NamedTuple, Tuple

from .vocabulary import CONCEPTS, GENERIC, STOPWORDS

_WORD = re.compile(r"[^\W\d_][\w&]*", re.UNICODE)


class Token(NamedTuple):
    word: str
    stem: str
    start: int
    end: int


@lru_cache(maxsize=20000)
def stem(word: str) -> str:
    """Fold spelling and endings together: 'utilization', 'utilised' -> 'utilis'."""
    w = word.lower()
    if len(w) <= 3:
        return w
    w = re.sub(r'yz(?=e|ing|ed|er)', 'ys', w)
    w = re.sub(r'iz(?=e|ing|ed|ation|er)', 'is', w)
    w = w.replace('labor', 'labour') if w.startswith('labor') else w
    for suffix, replacement, shortest in (
        ('isation', 'is', 8), ('ations', '', 9), ('ation', '', 8), ('ies', 'y', 5), ('sses', 'ss', 5),
        ('ings', '', 7), ('ing', '', 6), ('ed', '', 5), ('es', '', 5), ('s', '', 4),
    ):
        if w.endswith(suffix) and len(w) >= shortest and not (suffix == 's' and w.endswith(('ss', 'us', 'is'))):
            w = w[:-len(suffix)] + replacement
            break
    if len(w) > 4 and w[-1] == w[-2] and w[-1] not in 'sel':
        w = w[:-1]
    return w[:-1] if len(w) > 4 and w.endswith('e') else w


def tokenize(text: str) -> List[Token]:
    return [Token(m.group().lower(), stem(m.group()), m.start(), m.end()) for m in _WORD.finditer(text)]


GENERIC_STEMS = {stem(w) for w in GENERIC} | {stem(w) for w in STOPWORDS}


@dataclass(frozen=True)
class Match:
    name: str
    kind: str
    start: int
    end: int
    stems: Tuple[str, ...]


@lru_cache(maxsize=1)
def _concept_phrases() -> Dict[str, List[Tuple[Tuple[str, ...], str, str]]]:
    index: Dict[str, List[Tuple[Tuple[str, ...], str, str]]] = {}
    for name, (kind, phrases) in CONCEPTS.items():
        for phrase in phrases:
            stems = tuple(t.stem for t in tokenize(phrase))
            index.setdefault(stems[0], []).append((stems, name, kind))
    for options in index.values():
        options.sort(key=lambda o: -len(o[0]))
    return index


def find_phrase(tokens: List[Token], phrase: str) -> List[Tuple[int, int]]:
    """Every place a phrase appears as whole words, as token ranges."""
    wanted = [t.stem for t in tokenize(phrase)]
    if not wanted:
        return []
    size = len(wanted)
    return [(i, i + size) for i in range(len(tokens) - size + 1)
            if [t.stem for t in tokens[i:i + size]] == wanted]


@lru_cache(maxsize=5000)
def concepts_in(text: str) -> Tuple[Match, ...]:
    """Business concepts mentioned in a text, longest phrase first ('food safety' beats 'safety')."""
    tokens = tokenize(text)
    index = _concept_phrases()
    found, i = [], 0
    while i < len(tokens):
        for stems, name, kind in index.get(tokens[i].stem, []):
            if tuple(t.stem for t in tokens[i:i + len(stems)]) == stems:
                found.append(Match(name, kind, tokens[i].start, tokens[i + len(stems) - 1].end, stems))
                i += len(stems)
                break
        else:
            i += 1
    return tuple(found)


def distinctive_terms(text: str) -> Dict[str, Token]:
    """Words that carry meaning of their own: not grammar, not business filler."""
    terms: Dict[str, Token] = {}
    for token in tokenize(text):
        if len(token.word) >= 3 and token.stem not in GENERIC_STEMS:
            terms.setdefault(token.stem, token)
    return terms
