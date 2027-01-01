"""Turn an uploaded goal document into a clean list of goals."""

import re
from typing import Any, Dict, List, Optional, Tuple

# HR systems prefix goals with a category, e.g. "[Customer] Attend 5 meetings".
# The label says where a goal was filed, not what it achieves, so it is kept as
# information but never scored.
_TAG = re.compile(r'^\s*\[([^\]]{1,40})\]\s*')
_MARKER = re.compile(r'^\s*(?:[-•*○●►▪→]+|(?:goal|kpi|objective)\s*\d+\s*[:.)-]|\d{1,2}[.)]|[a-z][.)])\s*', re.I)
_DETAIL = re.compile(r'^\s*(weight(?:age)?|category|target|measure|metric|description)\s*[:=]\s*(.+)$', re.I)
_HEADER = re.compile(
    r'^\s*(?:employee(?: name)?|name|job title|title|role|department|manager|seniority(?: level)?|grade|'
    r'date|period|division|business unit|company|group)\s*:', re.I)


def parse_weight(value: Any) -> Optional[float]:
    """Read '30', '30%' or 0.3 as a number; anything else is no weight."""
    match = re.search(r'\d+(?:\.\d+)?', str(value if value is not None else ''))
    weight = float(match.group()) if match else 0
    return weight if weight > 0 else None


_NUMBERED = re.compile(r'(?:^|(?<=[\s;]))\(?(\d{1,2})[.)]\s+(?=\S)')
_OWN_WEIGHT = re.compile(r'[\s,;-]*[(\[]\s*(?:weight(?:age)?\s*[:=]?\s*)?(\d{1,3}(?:\.\d+)?)\s*%\s*[)\]][\s.;,]*$', re.I)


def split_cell(text: str, weight: Any = None) -> List[Tuple[str, Optional[float]]]:
    """
    Separate goals typed together in one cell: "1. Cut injuries to 8 2. Win 3 customers".

    Only a list that clearly counts 1, 2, 3 is split, and only when each part
    reads like a goal. Anything else is one goal. A weight for the whole cell is
    shared out equally, unless each goal states its own, as in "(40%)".
    """
    whole = [(str(text).strip(), parse_weight(weight))]
    starts, expected = [], 1
    for marker in _NUMBERED.finditer(str(text)):
        if int(marker.group(1)) == expected and (starts or not str(text)[:marker.start()].strip()):
            starts.append(marker)
            expected += 1
    if len(starts) < 2:
        return whole
    ends = [m.start() for m in starts[1:]] + [len(str(text))]
    parts = [str(text)[m.end():end].strip(' ;\n\t') for m, end in zip(starts, ends)]
    if any(len(re.findall(r'[^\W\d_]{2,}', part)) < 2 for part in parts):
        return whole

    own = [_OWN_WEIGHT.search(part) for part in parts]
    if all(own) and abs(sum(float(m.group(1)) for m in own) - 100) <= 1:
        return [(part[:m.start()].strip(), float(m.group(1))) for part, m in zip(parts, own)]
    shared = whole[0][1]
    return [(part, shared / len(parts) if shared else None) for part in parts]


def _goal(index: int, text: str, weight: Any = None, category: Any = None) -> Dict[str, Any]:
    text = re.sub(r'\s+', ' ', str(text)).strip()
    tag = _TAG.match(text)
    if tag:
        category = category or tag.group(1)
        text = text[tag.end():].strip() or text
    return {
        'goalId': f'G{index}',
        'goalText': text,
        'weight': parse_weight(weight),
        'category': str(category).strip() if category else '',
    }


def split_goals(document_text: str, context: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """
    List the goals in a document.

    Goals from an HR table arrive already separated and are used as they are.
    Otherwise goals are read from the text, one per line or list item.
    """
    structured = (context or {}).get('goalsWithWeights') or []
    if structured:
        # The table reader writes this when a person's goal cells are all empty
        rows = [g for g in structured
                if str(g.get('goalText') or '').strip() not in ('', '(No goals defined in source data)')]
        goals = [_goal(i, g['goalText'], g.get('weight'), g.get('category')) for i, g in enumerate(rows, 1)]
        for goal, row in zip(goals, rows):
            if row.get('cascade'):
                goal['cascade'] = row['cascade']
        return goals

    together = split_cell(document_text)
    if len(together) > 1 and len(document_text.strip().splitlines()) == 1:
        return [_goal(i, text, weight) for i, (text, weight) in enumerate(together, 1)]

    found: List[Dict[str, Any]] = []
    has_markers = any(_MARKER.match(line) for line in document_text.splitlines())
    for line in document_text.splitlines():
        stripped = line.strip()
        if not stripped or _HEADER.match(stripped) or stripped.startswith('==='):
            continue
        detail = _DETAIL.match(stripped)
        if detail and found:
            if detail.group(1).lower().startswith('weight'):
                found[-1]['weight'] = detail.group(2)
            elif detail.group(1).lower() == 'category':
                found[-1]['category'] = detail.group(2)
            else:
                found[-1]['text'] += f' ({detail.group(2).strip()})'
            continue
        marked = bool(_MARKER.match(stripped))
        text = _MARKER.sub('', stripped)
        if marked:
            found.append({'text': text})
        elif stripped.endswith(':'):
            continue
        elif found and has_markers and line[:1].isspace():
            found[-1]['text'] += ' ' + text
        elif not has_markers:
            found.append({'text': text})
    return [_goal(i, g['text'], g.get('weight'), g.get('category')) for i, g in enumerate(found, 1)]
