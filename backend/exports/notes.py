"""Wording shared by every report, so readers know what a score is and is not."""

from typing import Any, Dict, List

from analyzers.claude_client import model_name

ADVISORY = (
    'These scores describe how goals are written, not how people perform. They support a conversation between '
    'manager and employee. They should not be used for ratings, pay or promotion.'
)


def how_scored(results: List[Dict[str, Any]]) -> str:
    """One line on how the scores were produced."""
    methods = {(r.get('scoring') or {}).get('method') for r in results if 'error' not in r}
    if 'claude' in methods:
        model = next(r['scoring'].get('model') for r in results if (r.get('scoring') or {}).get('method') == 'claude')
        return f'Goals read by {model_name(model)}. Quotes checked and scores calculated by fixed rules.'
    if 'builtin' in methods:
        return ('Goals read by the built-in checker, which matches words and common synonyms. '
                'It can miss links that are worded very differently.')
    return 'Scoring method not recorded.'
