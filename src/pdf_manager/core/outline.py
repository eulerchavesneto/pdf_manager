"""Reading a PDF's outline (bookmarks) and turning it into split definitions.

A real-world outline is messier than the nested list it looks like: entries can
point at pages pypdf cannot resolve, nested children are not guaranteed to come
after their parent in page order, and several entries can share a page. The
functions here flatten it defensively — one unresolvable bookmark is skipped, not
allowed to abort the whole import.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import dataclass

from pypdf import PdfReader

from .pageranges import format_page_ranges
from .pages import SplitDefinition

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Bookmark:
    """One outline entry resolved to a concrete page."""

    title: str
    page_index: int
    """0-based index of the page this bookmark points at."""
    level: int
    """1 for a top-level entry, 2 for its children, and so on."""


def read_outline(reader: PdfReader, *, max_level: int = 0) -> list[Bookmark]:
    """Flatten ``reader``'s outline into a list of resolvable bookmarks.

    Args:
        max_level: Deepest level to include; ``0`` means every level.

    Returns:
        The bookmarks in outline order. Entries whose destination cannot be
        resolved to a page are logged and left out.
    """
    outline = getattr(reader, "outline", None)
    if not outline:
        return []

    total_pages = len(reader.pages)
    return list(_flatten(outline, reader, max_level, total_pages, level=1))


def _flatten(
    items: Iterable[object],
    reader: PdfReader,
    max_level: int,
    total_pages: int,
    level: int,
) -> Iterable[Bookmark]:
    if max_level > 0 and level > max_level:
        return

    for item in items:
        # pypdf represents a nested sub-tree as a plain list following its parent.
        if isinstance(item, list):
            yield from _flatten(item, reader, max_level, total_pages, level + 1)
            continue

        title = getattr(item, "title", None)
        if not title:
            continue

        page_index = _resolve_page(reader, item)
        if page_index is None or not 0 <= page_index < total_pages:
            logger.warning("Skipping bookmark %r: its page could not be resolved.", str(title))
            continue

        yield Bookmark(title=str(title), page_index=page_index, level=level)


def _resolve_page(reader: PdfReader, destination: object) -> int | None:
    """Return the 0-based page a destination points at, or None if unresolvable.

    Failures here are expected on damaged or unusual files, so they are reported
    as ``None`` rather than raised — one bad entry must not cost the user the
    entire import.
    """
    try:
        index = reader.get_destination_page_number(destination)  # type: ignore[arg-type]
    except Exception:  # pypdf raises many unrelated types for a bad destination
        logger.debug("Failed to resolve a bookmark destination.", exc_info=True)
        return None

    # pypdf answers -1 when the destination does not correspond to a page.
    if index is None or index < 0:
        return None
    return int(index)


def outline_to_splits(bookmarks: list[Bookmark], total_pages: int) -> list[SplitDefinition]:
    """Turn bookmarks into contiguous, non-overlapping split definitions.

    Each bookmark owns the pages from its own start up to the page before the
    next bookmark that starts later; the last one runs to the end of the
    document. Bookmarks are sorted by page first, because outline order and page
    order disagree often enough — a nested chapter can point backwards — and the
    naive "next entry minus one" would then produce empty or inverted ranges.
    """
    if not bookmarks or total_pages < 1:
        return []

    # Stable sort: bookmarks sharing a page keep their original outline order.
    ordered = sorted(bookmarks, key=lambda bookmark: bookmark.page_index)
    starts = [bookmark.page_index for bookmark in ordered]

    definitions: list[SplitDefinition] = []
    for position, bookmark in enumerate(ordered):
        following = next(
            (start for start in starts[position + 1 :] if start > bookmark.page_index),
            total_pages,
        )
        page_indices = list(range(bookmark.page_index, following))
        if not page_indices:
            continue

        definitions.append(
            SplitDefinition(
                name=bookmark.title.strip(),
                pages=format_page_ranges(page_indices),
            )
        )

    return definitions
