"""
Check evidence before it is allowed to count.

A link only counts if the strategy item exists, the quoted goal words are really
in the goal, and the quoted strategy words are really in that item. This is what
stops an AI reader from crediting a goal with something nobody wrote.
"""

import re
from typing import Any, Dict, List

from .strategy_items import StrategyItem

CRITERIA = ('specific', 'measurable', 'timeBound', 'outcome')


def _normalise(text: str) -> str:
    text = re.sub(r'[\u2018\u2019]', "'", str(text or ''))
    text = re.sub(r'[\u201c\u201d]', '"', text)
    text = re.sub(r'[\u2010-\u2015]', '-', text)
    return re.sub(r'\s+', ' ', text).strip(' ."\'').lower()


def is_quote_from(quote: str, source: str) -> bool:
    quote = _normalise(quote)
    return (len(quote) >= 2 or quote.isdigit()) and quote in _normalise(source)


def verify_evidence(
    readings: List[Dict[str, Any]],
    items: List[StrategyItem],
    goals: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """Return one reading per goal, in goal order, keeping only evidence that checks out."""
    by_item = {i.id: i for i in items}
    by_goal = {r.get('goalId'): r for r in readings}
    verified = []
    for goal in goals:
        reading = by_goal.get(goal['goalId'])
        if reading is None:
            verified.append({'goalId': goal['goalId'], 'readable': False, 'links': [], 'criteria': {}, 'rejected': 0})
            continue

        links, rejected, seen = [], 0, set()
        for link in reading.get('links', []):
            item = by_item.get(link.get('itemId'))
            if link.get('strength') not in ('direct', 'partial') or (item and item.id in seen):
                continue
            if (not item or not is_quote_from(link.get('goalQuote'), goal['goalText'])
                    or not is_quote_from(link.get('strategyQuote'), item.full_text)):
                rejected += 1
                continue
            seen.add(item.id)
            links.append({**link, 'itemText': item.text, 'perspective': item.perspective})

        criteria = {}
        for name in CRITERIA:
            given = reading.get('criteria', {}).get(name) or {}
            met, quote, reason = bool(given.get('met')), given.get('quote') or '', given.get('reason') or ''
            # A number, a date or a result must be there to be quoted
            if met and name != 'specific' and not is_quote_from(quote, goal['goalText']):
                met, quote, reason, rejected = False, '', 'No supporting words were found in the goal.', rejected + 1
            criteria[name] = {'met': met, 'quote': quote, 'reason': reason}

        verified.append({
            'goalId': goal['goalId'], 'readable': reading.get('readable', True),
            'links': links, 'criteria': criteria, 'rejected': rejected,
        })
    return verified
