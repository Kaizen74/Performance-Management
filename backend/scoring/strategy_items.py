"""The list of things a goal can link to: the KPIs and priorities in the strategy."""

from dataclasses import dataclass, field
from typing import Any, Dict, List

PERSPECTIVES = ['financial', 'customer', 'internalProcess', 'learningGrowth']

_PLACEHOLDER = ('to be defined', 'not specified', 'tbd', 'n/a')


@dataclass(frozen=True)
class StrategyItem:
    id: str
    text: str
    perspective: str
    measures: tuple = ()
    keywords: tuple = ()
    themes: tuple = ()

    @property
    def full_text(self) -> str:
        """Everything the strategy says about this item. Quotes must come from here."""
        return ' | '.join([self.text, *self.measures, *self.keywords])


def _real(values: Any) -> tuple:
    return tuple(
        str(v).strip() for v in (values or [])
        if str(v).strip() and not str(v).strip().lower().startswith(_PLACEHOLDER)
    )


def strategy_items(framework: Dict[str, Any]) -> List[StrategyItem]:
    """Flatten a strategic framework into linkable items."""
    items = []
    perspectives = framework.get('strategicPerspectives', {})
    for perspective in PERSPECTIVES:
        for obj in perspectives.get(perspective, {}).get('objectives', []):
            if obj.get('id') and obj.get('objective'):
                items.append(StrategyItem(
                    id=str(obj['id']),
                    text=str(obj['objective']).strip(),
                    perspective=perspective,
                    measures=_real(obj.get('keyMeasures')),
                    keywords=_real(obj.get('keywords')),
                    themes=_real(obj.get('strategicThemes')),
                ))
    return items
