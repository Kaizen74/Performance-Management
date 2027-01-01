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


def link_counts(results: List[Dict[str, Any]]) -> Dict[str, int]:
    """How many goals link to the strategy. Goals are counted, never people, so nobody is put in a band."""
    goals = [g for r in results if 'error' not in r for g in r.get('goals', []) if g.get('assessed')]
    return {label: sum(g['linkStrength'] == strength for g in goals) for strength, label in LINK_LABELS.items()}


LINK_LABELS = {'direct': 'Would move a KPI', 'partial': 'Same area only', 'none': 'No link found'}

# The same words on screen (frontend/src/lib/cascade.ts) and in the reports
STEP_LABELS = {
    'translated': 'Translated', 'copied': 'Copied down', 'drifted': 'Drifted',
    'unlinked': 'Unlinked', 'not_checked': 'Not checked',
}
SIGHT_LABELS = {'clear': 'Reaches the strategy', 'weak': 'A step is not shown', 'broken': 'Does not reach it'}
KPI_LABELS = {
    'owned': 'One owner', 'several_owners': 'Several owners', 'no_owner': 'No owner',
    'untouched': 'In nobody\'s goals', 'role_not_recorded': 'Owner not recorded',
}
