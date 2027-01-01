"""Wording shared by every report, so readers know what a score is and is not."""

from typing import Any, Dict, List, Optional

from analyzers.claude_client import model_name

ADVISORY = (
    'These scores describe how goals are written, not how people perform. They support a conversation between '
    'manager and employee. They should not be used for ratings, pay or promotion.'
)


def read_by(results: List[Dict[str, Any]]) -> Optional[str]:
    """Who read these goals, which may not be the model chosen for the next run."""
    used = [r['scoring'] for r in results if 'error' not in r and r.get('scoring')]
    claude = next((s for s in used if s.get('method') == 'claude'), None)
    if claude:
        return model_name(claude.get('model'))
    return 'the built-in checker' if any(s.get('method') == 'builtin' for s in used) else None


def how_scored(results: List[Dict[str, Any]]) -> str:
    """One line on how the scores were produced."""
    reader = read_by(results)
    if reader and reader != 'the built-in checker':
        return f'Goals read by {reader}. Quotes checked and scores calculated by fixed rules.'
    if reader:
        return ('Goals read by the built-in checker, which matches words and common synonyms. '
                'It can miss links that are worded very differently.')
    return 'Scoring method not recorded.'


def link_counts(results: List[Dict[str, Any]]) -> Dict[str, int]:
    """How many goals link to the strategy. Goals are counted, never people, so nobody is put in a band."""
    goals = [g for r in results if 'error' not in r for g in r.get('goals', []) if g.get('assessed')]
    return {label: sum(g['linkStrength'] == strength for g in goals) for strength, label in LINK_LABELS.items()}


# The same words on screen (frontend/src/lib/scoring.ts) and in the reports
LINK_LABELS = {'direct': 'Direct link', 'partial': 'Partial link', 'none': 'No link found'}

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
