"""Tables found in Word, PowerPoint and PDF files, in the same shape as an Excel sheet."""

import re
from typing import Any, Dict, Iterable, List, Optional


def plain_table(rows: Iterable[Iterable[Any]], name: str) -> Optional[Dict[str, Any]]:
    """Headers and rows of text. None when there is nothing below the headers."""
    grid = [[re.sub(r'\s+', ' ', str(cell or '')).strip() for cell in row] for row in rows]
    grid = [row for row in grid if any(row)]
    if len(grid) < 2:
        return None
    return {'sheet': name, 'columns': grid[0], 'rows': grid[1:], 'mergedCells': True}


def plain_tables(tables: Iterable[Iterable[Iterable[Any]]]) -> List[Dict[str, Any]]:
    found = (plain_table(rows, f'Table {i}') for i, rows in enumerate(tables, 1))
    return [table for table in found if table]
