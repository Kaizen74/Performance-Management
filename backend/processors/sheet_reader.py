"""
Opens a goals file as people really make them, as one table with its headings.

Excel and CSV arrive with title rows, other separators and other encodings. A
file that cannot be read safely is refused, with what to do about it: a shifted
column would put goals under the wrong people.
"""

import csv
import io
import re
from typing import Any, Callable, List

MISSING = {'', '#n/a', 'n/a', 'na', 'nan', 'null', 'none'}
TITLE_ROWS = 10


class CannotRead(ValueError):
    """A reason written for the person who uploaded the file."""


def csv_rows(data: bytes) -> List[List[Any]]:
    """Rows of text, whatever the separator: comma, semicolon (common in Europe) or tab."""
    if data[:2] in (b'\xff\xfe', b'\xfe\xff'):
        text = data.decode('utf-16')
    else:
        for encoding in ('utf-8-sig', 'cp1252', 'latin-1'):
            try:
                text = data.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
    first = next((line for line in text.splitlines() if re.sub(r'[\s,;"]', '', line)), '')
    outside_quotes = re.sub(r'"[^"]*"', '', first)
    separator = max(',;\t', key=outside_quotes.count)
    return [[None if cell.strip().lower() in MISSING else cell for cell in row]
            for row in csv.reader(io.StringIO(text, newline=''), delimiter=separator)]


def heading_row(rows: List[List[Any]], is_heading: Callable[[List[Any]], bool]) -> int:
    """Where the headings are. Usually the first row, but a title may sit above them."""
    filled = [i for i, row in enumerate(rows) if any(c is not None for c in row)]
    if not filled:
        raise CannotRead('The file contains no data')
    return next((i for i in filled[:TITLE_ROWS] if is_heading(rows[i])), filled[0])


def table(pd, rows: List[List[Any]], is_heading: Callable[[List[Any]], bool], separated: bool) -> Any:
    """The rows under their headings. Each row keeps its number in the file as its index."""
    at = heading_row(rows, is_heading)
    headings = list(rows[at])
    while headings and headings[-1] is None:
        headings.pop()
    names: List[Any] = []
    for i, heading in enumerate(headings):
        name = f'Column {i + 1}' if heading is None else heading.strip() if isinstance(heading, str) else heading
        twin, n = name, 1
        while twin in names:
            twin, n = f'{name}.{n}', n + 1
        names.append(twin)
    body = []
    for number, row in enumerate(rows[at + 1:], at + 2):
        if separated and any(c is not None for c in row[len(names):]):
            raise CannotRead(
                f'Row {number} has more columns than there are headings. A goal with a comma in it usually causes this. '
                'Open the file in Excel, put that goal back into one cell, save it as .xlsx and upload it again.')
        body.append((list(row) + [None] * len(names))[:len(names)])
    return pd.DataFrame(body, columns=names, index=range(at + 2, at + 2 + len(body)), dtype=object)
