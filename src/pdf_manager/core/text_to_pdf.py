"""Rendering plain-text files as PDFs, one per file or all in one document."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.units import inch
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from .documents import (
    atomic_write,
    ensure_distinct,
    require_directory,
    require_existing_file,
    require_output_path,
)
from .errors import InvalidInputError
from .fonts import FontPair, resolve_family, substitute_missing
from .naming import sanitize_filename, unique_path
from .progress import ProgressReporter, resolve

PAGE_SIZES = {"letter": letter, "A4": A4}

#: Encodings tried in order. ``utf-8-sig`` strips the BOM Windows editors add;
#: latin-1 accepts any byte, so it always succeeds and ends the chain.
_ENCODINGS = ("utf-8-sig", "utf-8", "latin-1")

TAB_WIDTH = 4
LINE_SPACING = 1.2
MARGIN = inch


@dataclass(frozen=True, slots=True)
class TextStyle:
    """Typography settings for a text-to-PDF conversion."""

    family: str = "sans"
    size: int = 12
    page_size: str = "letter"

    def fonts(self) -> FontPair:
        return resolve_family(self.family)

    def dimensions(self) -> tuple[float, float]:
        try:
            return PAGE_SIZES[self.page_size]
        except KeyError as exc:
            raise InvalidInputError(
                f"Tamanho de página desconhecido: '{self.page_size}'."
            ) from exc


def read_text_lines(path: str | Path) -> list[str]:
    """Read a text file, trying UTF-8 before falling back to latin-1.

    Tabs are expanded here because a PDF font has no glyph for U+0009 and would
    otherwise render the tab as a missing-character marker.
    """
    resolved = require_existing_file(path, description="arquivo de texto")

    for encoding in _ENCODINGS:
        try:
            content = resolved.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
        except OSError as exc:
            raise InvalidInputError(f"Não foi possível ler '{resolved.name}': {exc}") from exc
        return [line.expandtabs(TAB_WIDTH) for line in content.splitlines()]

    raise InvalidInputError(f"Não foi possível decodificar '{resolved.name}'.")


def text_files_to_pdfs(
    inputs: Sequence[str | Path],
    output_folder: str | Path,
    *,
    style: TextStyle | None = None,
    reporter: ProgressReporter | None = None,
) -> list[Path]:
    """Convert each input into its own PDF inside ``output_folder``."""
    progress = resolve(reporter)
    style = style or TextStyle()
    folder = require_directory(output_folder)

    if not inputs:
        raise InvalidInputError("Adicione ao menos um arquivo TXT.")

    written: list[Path] = []
    reserved: set[Path] = set()

    for position, source in enumerate(inputs):
        name = Path(source).name
        progress.report(f"Convertendo {name}", position, len(inputs))

        stem = sanitize_filename(Path(source).stem)
        destination = unique_path(folder, stem, ".pdf", taken=reserved)
        reserved.add(destination)

        lines = read_text_lines(source)
        _render([(None, lines)], destination, style, progress)
        written.append(destination)

    return written


def text_files_to_single_pdf(
    inputs: Sequence[str | Path],
    output: str | Path,
    *,
    style: TextStyle | None = None,
    reporter: ProgressReporter | None = None,
) -> Path:
    """Convert every input into one PDF, each file starting on a new page.

    A heading carrying the source filename precedes each file's content, so the
    combined document stays navigable.
    """
    progress = resolve(reporter)
    style = style or TextStyle()

    if not inputs:
        raise InvalidInputError("Adicione ao menos um arquivo TXT.")

    destination = require_output_path(output)
    ensure_distinct(destination, inputs)

    sections: list[tuple[str | None, list[str]]] = []
    for position, source in enumerate(inputs):
        name = Path(source).name
        progress.report(f"Lendo {name}", position, len(inputs))
        sections.append((f"Arquivo: {name}", read_text_lines(source)))

    _render(sections, destination, style, progress)
    return destination


def _render(
    sections: Sequence[tuple[str | None, list[str]]],
    destination: Path,
    style: TextStyle,
    progress: ProgressReporter,
) -> None:
    """Draw every section into a PDF written atomically to ``destination``."""
    page_size = style.dimensions()
    fonts = style.fonts()

    def write(stream) -> None:
        canvas = Canvas(stream, pagesize=page_size)
        for position, (heading, lines) in enumerate(sections):
            if position > 0:
                canvas.showPage()
            progress.report("Compondo páginas", position, len(sections))
            _draw_section(canvas, heading, lines, page_size, style, fonts)
        canvas.save()

    atomic_write(destination, write)


def _draw_section(
    canvas: Canvas,
    heading: str | None,
    lines: Iterable[str],
    page_size: tuple[float, float],
    style: TextStyle,
    fonts: FontPair,
) -> None:
    """Lay out one file's text, opening new pages as the current one fills up."""
    width, height = page_size
    usable_width = width - 2 * MARGIN
    top = height - MARGIN

    cursor = top
    text_object = canvas.beginText()
    text_object.setTextOrigin(MARGIN, cursor)

    for content, font_name, font_size in _entries(heading, lines, style, fonts, usable_width):
        step = font_size * LINE_SPACING
        if cursor - step < MARGIN:
            canvas.drawText(text_object)
            canvas.showPage()
            cursor = top
            text_object = canvas.beginText()
            text_object.setTextOrigin(MARGIN, cursor)

        text_object.setFont(font_name, font_size)
        text_object.textLine(content)
        cursor -= step

    canvas.drawText(text_object)


def _entries(
    heading: str | None,
    lines: Iterable[str],
    style: TextStyle,
    fonts: FontPair,
    usable_width: float,
) -> Iterator[tuple[str, str, int]]:
    """Yield ``(text, font, size)`` for every physical line to be drawn."""
    if heading:
        yield substitute_missing(heading, fonts.bold), fonts.bold, style.size + 2
        yield "", fonts.regular, style.size

    for line in lines:
        safe = substitute_missing(line, fonts.regular)
        for piece in _wrap(safe, fonts.regular, style.size, usable_width):
            yield piece, fonts.regular, style.size


def _wrap(line: str, font_name: str, font_size: int, usable_width: float) -> list[str]:
    """Wrap one logical line to ``usable_width``, breaking unspaced runs too.

    ``simpleSplit`` only breaks at spaces, so a long URL or a base64 blob would
    run off the page; anything still too wide afterwards is split by character.
    """
    if not line:
        # simpleSplit returns [] for an empty line; keep it as a blank line.
        return [""]

    pieces = simpleSplit(line, font_name, font_size, usable_width) or [""]

    wrapped: list[str] = []
    for piece in pieces:
        if stringWidth(piece, font_name, font_size) <= usable_width:
            wrapped.append(piece)
        else:
            wrapped.extend(_hard_break(piece, font_name, font_size, usable_width))
    return wrapped


def _hard_break(text: str, font_name: str, font_size: int, usable_width: float) -> list[str]:
    """Split a single unbreakable run into chunks that fit the page width."""
    chunks: list[str] = []
    current = ""

    for character in text:
        candidate = current + character
        if current and stringWidth(candidate, font_name, font_size) > usable_width:
            chunks.append(current)
            current = character
        else:
            current = candidate

    if current:
        chunks.append(current)
    return chunks
