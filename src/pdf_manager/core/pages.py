"""Page-level operations: extracting, splitting, reordering, and inserting."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfWriter

from .documents import (
    ensure_distinct,
    open_pdf,
    require_directory,
    require_output_path,
    write_pdf,
)
from .errors import InvalidInputError, PageRangeError
from .naming import sanitize_filename, unique_path
from .pageranges import parse_page_ranges
from .progress import ProgressReporter, resolve


@dataclass(slots=True)
class SplitDefinition:
    """One output file of a split: a filename stem and a page selection."""

    name: str
    pages: str

    def cleaned_name(self) -> str:
        return sanitize_filename(self.name)


def extract_pages(
    source: str | Path,
    output: str | Path,
    page_selection: str,
    *,
    password: str | None = None,
    reporter: ProgressReporter | None = None,
) -> Path:
    """Write the pages named by ``page_selection`` into a new PDF.

    The selection's order is honoured, so ``3,1`` produces a two-page document
    with the original page 3 first.
    """
    progress = resolve(reporter)
    destination = require_output_path(output)
    ensure_distinct(destination, [source])

    with open_pdf(source, password) as reader:
        indices = parse_page_ranges(page_selection, len(reader.pages))
        writer = PdfWriter()

        for position, index in enumerate(indices):
            progress.report(f"Extracting page {index + 1}", position, len(indices))
            writer.add_page(reader.pages[index])

        progress.report("Writing the file", len(indices), len(indices))
        write_pdf(writer, destination)

    return destination


def split_pdf(
    source: str | Path,
    output_folder: str | Path,
    definitions: Sequence[SplitDefinition],
    *,
    password: str | None = None,
    reporter: ProgressReporter | None = None,
) -> list[Path]:
    """Split ``source`` into one PDF per definition inside ``output_folder``.

    Every page range is validated before anything is written, so a typo in the
    last definition cannot leave a half-finished batch on disk. Definitions that
    sanitise down to the same filename are disambiguated rather than allowed to
    overwrite one another.

    Returns:
        The paths written, in definition order.
    """
    progress = resolve(reporter)
    folder = require_directory(output_folder)

    if not definitions:
        raise InvalidInputError("Add at least one split definition.")

    with open_pdf(source, password) as reader:
        total_pages = len(reader.pages)

        # Validate everything up front and collect *all* problems, so the user
        # fixes one list instead of rerunning to discover the next bad range.
        selections: list[list[int]] = []
        problems: list[str] = []
        for definition in definitions:
            try:
                selections.append(parse_page_ranges(definition.pages, total_pages))
            except PageRangeError as exc:
                selections.append([])
                problems.append(f"• {definition.name or '(unnamed)'}: {exc}")

        if problems:
            raise PageRangeError(
                "Fix the page ranges below before splitting:\n\n" + "\n".join(problems)
            )

        written: list[Path] = []
        reserved: set[Path] = set()

        for position, (definition, indices) in enumerate(
            zip(definitions, selections, strict=True)
        ):
            stem = definition.cleaned_name()
            progress.report(f"Creating '{stem}'", position, len(definitions))

            writer = PdfWriter()
            for index in indices:
                writer.add_page(reader.pages[index])

            destination = unique_path(folder, stem, ".pdf", taken=reserved)
            reserved.add(destination)
            ensure_distinct(destination, [source])
            write_pdf(writer, destination)
            written.append(destination)

    return written


def reorder_pages(
    source: str | Path,
    output: str | Path,
    order: Sequence[int],
    *,
    password: str | None = None,
    reporter: ProgressReporter | None = None,
) -> Path:
    """Rewrite ``source`` with its pages in the given 0-based ``order``."""
    progress = resolve(reporter)
    destination = require_output_path(output)
    ensure_distinct(destination, [source])

    if not order:
        raise InvalidInputError("No pages selected to reorder.")

    with open_pdf(source, password) as reader:
        total = len(reader.pages)
        out_of_range = [index + 1 for index in order if not 0 <= index < total]
        if out_of_range:
            raise PageRangeError(
                f"Pages {out_of_range} do not exist in the document, which has "
                f"{total} page(s)."
            )

        writer = PdfWriter()
        for position, index in enumerate(order):
            progress.report(f"Reordering page {index + 1}", position, len(order))
            writer.add_page(reader.pages[index])

        progress.report("Writing the file", len(order), len(order))
        write_pdf(writer, destination)

    return destination


def insert_pages(
    target: str | Path,
    output: str | Path,
    position: int,
    *,
    source: str | Path | None = None,
    blank_pages: int = 1,
    target_password: str | None = None,
    source_password: str | None = None,
    reporter: ProgressReporter | None = None,
) -> Path:
    """Insert pages into ``target`` after page ``position`` (0 means the front).

    Pass ``source`` to insert another PDF's pages, or leave it out to insert
    ``blank_pages`` empty pages. A blank page copies the dimensions of the page it
    follows, which is what makes inserting at the very front work at all — an
    empty writer has no size to inherit.
    """
    progress = resolve(reporter)
    destination = require_output_path(output)
    ensure_distinct(destination, [target, source] if source else [target])

    with open_pdf(target, target_password) as reader:
        total = len(reader.pages)
        if not 0 <= position <= total:
            raise PageRangeError(
                f"Position {position} is invalid. Choose a value between 0 and {total}."
            )

        writer = PdfWriter()

        progress.report("Copying the leading pages", 0, 3)
        for index in range(position):
            writer.add_page(reader.pages[index])

        progress.report("Inserting pages", 1, 3)
        if source is not None:
            _insert_from_pdf(writer, source, source_password)
        else:
            _insert_blank(writer, reader, position, blank_pages)

        progress.report("Copying the remaining pages", 2, 3)
        for index in range(position, total):
            writer.add_page(reader.pages[index])

        write_pdf(writer, destination)

    return destination


def _insert_from_pdf(writer: PdfWriter, source: str | Path, password: str | None) -> None:
    with open_pdf(source, password) as source_reader:
        for page in source_reader.pages:
            writer.add_page(page)


def _insert_blank(writer: PdfWriter, reader, position: int, count: int) -> None:
    if count < 1:
        raise InvalidInputError("Enter at least one blank page.")

    # Match the neighbouring page so the blank does not change the paper size
    # mid-document; at the front, borrow from what will become page 2.
    reference = reader.pages[position - 1] if position > 0 else reader.pages[0]
    box = reference.mediabox

    for _ in range(count):
        writer.add_blank_page(width=box.width, height=box.height)
