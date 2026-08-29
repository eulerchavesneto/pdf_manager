"""Parsing human-written page selections such as ``1-5, 7, 12-9``.

Users type these by hand, so the parser's job is as much about producing a
message that says exactly which fragment was wrong as it is about parsing.
"""

from __future__ import annotations

from .errors import PageRangeError

#: Accepted between the two ends of a range. ``-`` is what the UI documents; the
#: unicode dashes show up whenever a range is pasted out of a word processor.
_DASHES = ("-", "\u2013", "\u2014")  # hyphen, en dash, em dash


def parse_page_ranges(text: str, page_count: int, *, ordered: bool = True) -> list[int]:
    """Convert a page selection into 0-based page indices.

    Page numbers are 1-based in the text and inclusive on both ends. A descending
    range like ``9-5`` is read as "these pages, backwards" rather than rejected.

    With ``ordered`` (the default) the caller's sequence and repetitions are kept,
    so ``3,1,1`` yields ``[2, 0, 0]``. Pass ``ordered=False`` to collapse the
    result into a sorted set of distinct pages.

    Raises:
        PageRangeError: the text is empty, malformed, or names a page outside
            ``1..page_count``.

    >>> parse_page_ranges("1-3, 5", 10)
    [0, 1, 2, 4]
    >>> parse_page_ranges("3-1", 10)
    [2, 1, 0]
    """
    if page_count < 1:
        raise PageRangeError("O documento não possui páginas.")

    stripped = text.strip()
    if not stripped:
        raise PageRangeError("Informe ao menos uma página (ex: 1-5, 7).")

    indices: list[int] = []
    for raw_part in stripped.split(","):
        part = raw_part.strip()
        if not part:
            # Tolerates the trailing comma in "1-3," and the double comma in "1,,2".
            continue
        indices.extend(_parse_part(part, page_count))

    if not indices:
        raise PageRangeError("Informe ao menos uma página (ex: 1-5, 7).")

    if not ordered:
        return sorted(set(indices))
    return indices


def _parse_part(part: str, page_count: int) -> list[int]:
    """Parse one comma-separated fragment into 0-based indices."""
    separator = next((d for d in _DASHES if d in part), None)

    if separator is None:
        return [_parse_number(part, part, page_count) - 1]

    ends = part.split(separator)
    if len(ends) != 2:
        raise PageRangeError(
            f"O intervalo '{part}' é inválido. Use o formato início-fim, como 1-5."
        )

    start = _parse_number(ends[0], part, page_count)
    end = _parse_number(ends[1], part, page_count)

    if start <= end:
        return list(range(start - 1, end))
    return list(range(start - 1, end - 2, -1))


def _parse_number(token: str, context: str, page_count: int) -> int:
    """Parse a single 1-based page number, validating it against the document."""
    token = token.strip()
    if not token.isdigit():
        raise PageRangeError(
            f"'{context}' não é uma página válida. Use apenas números e intervalos, "
            f"como 1-5, 7."
        )

    number = int(token)
    if not 1 <= number <= page_count:
        raise PageRangeError(
            f"A página {number} está fora do documento, que tem {page_count} "
            f"página(s)."
        )
    return number


def format_page_ranges(indices: list[int]) -> str:
    """Render 0-based indices back into a compact 1-based string.

    Used when importing an outline, so the split table shows ``4-9`` rather than
    every page spelled out.

    >>> format_page_ranges([0, 1, 2, 4])
    '1-3, 5'
    """
    if not indices:
        return ""

    parts: list[str] = []
    run_start = previous = indices[0]

    for index in indices[1:]:
        if index == previous + 1:
            previous = index
            continue
        parts.append(_format_run(run_start, previous))
        run_start = previous = index

    parts.append(_format_run(run_start, previous))
    return ", ".join(parts)


def _format_run(start: int, end: int) -> str:
    return f"{start + 1}" if start == end else f"{start + 1}-{end + 1}"
