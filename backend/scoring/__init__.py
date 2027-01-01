"""
Goal scoring.

Evidence first, numbers second. Something reads each goal and reports evidence:
which strategy item it serves, and the exact words that show it. That reader is
either Claude or the built-in checker. The evidence is then checked and turned
into scores by one shared set of rules (rubric.py), so both readers are held to
the same standard and every score can be traced back to words on the page.
"""

from .strategy_items import StrategyItem, strategy_items
from .goals import split_goals
from .builtin_checker import BuiltInChecker
from .evidence import verify_evidence
from .rubric import RUBRIC_VERSION, score_employee, score_goal
from .cascade import align_advice, build_cascade

__all__ = [
    'StrategyItem', 'strategy_items', 'split_goals', 'BuiltInChecker',
    'verify_evidence', 'RUBRIC_VERSION', 'score_employee', 'score_goal',
    'align_advice', 'build_cascade',
]
