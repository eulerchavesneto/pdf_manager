"""Exporting a PDF to images, Word documents, or HTML."""

from __future__ import annotations

import html
import logging
from enum import StrEnum
from pathlib import Path

import docx

from .documents import require_directory, require_existing_file
from .errors import EncryptedPdfError, InvalidInputError
from .progress import ProgressReporter, resolve

try:  # PyMuPDF renamed its import to ``pymupdf``; ``fitz`` remains as an alias.
    import pymupdf
except ImportError:  # pragma: no cover - only on PyMuPDF < 1.24.3
    import fitz as pymupdf

logger = logging.getLogger(__name__)

#: PDF user space is defined at 72 dots per inch.
PDF_NATIVE_DPI = 72


class OutputFormat(StrEnum):
    """Formats a PDF can be exported to."""

    JPG = "jpg"
    PNG = "png"
    DOCX = "docx"
    HTML = "html"

    @property
    def is_image(self) -> bool:
        return self in (OutputFormat.JPG, OutputFormat.PNG)


def convert_pdf(
    source: str | Path,
    output_folder: str | Path,
    output_format: OutputFormat | str,
    *,
    dpi: int = 300,
    password: str | None = None,
    reporter: ProgressReporter | None = None,
) -> list[Path]:
    """Export ``source`` into ``output_folder`` in the requested format.

    Image formats produce one file per page; DOCX and HTML produce a single file
    holding every page's extracted text.

    Returns:
        The paths written, in page order.
    """
    progress = resolve(reporter)

    try:
        fmt = OutputFormat(str(output_format).lower())
    except ValueError as exc:
        raise InvalidInputError(
            f"Formato de saída desconhecido: '{output_format}'."
        ) from exc

    resolved = require_existing_file(source, description="arquivo PDF")
    folder = require_directory(output_folder)

    with _open_document(resolved, password) as document:
        if fmt.is_image:
            return _to_images(document, resolved.stem, folder, fmt, dpi, progress)
        if fmt is OutputFormat.DOCX:
            return [_to_docx(document, resolved.stem, folder, progress)]
        return [_to_html(document, resolved.stem, folder, progress)]


def _open_document(path: Path, password: str | None):
    """Open a PDF with PyMuPDF, authenticating when it is protected."""
    try:
        document = pymupdf.open(path)
    except Exception as exc:  # PyMuPDF raises library-specific types
        raise InvalidInputError(
            f"Não foi possível abrir '{path.name}'. O arquivo pode estar corrompido."
        ) from exc

    if document.needs_pass and (not password or not document.authenticate(password)):
        document.close()
        raise EncryptedPdfError(path, wrong_password=bool(password))

    return document


def _to_images(
    document,
    stem: str,
    folder: Path,
    fmt: OutputFormat,
    dpi: int,
    progress: ProgressReporter,
) -> list[Path]:
    if dpi < 1:
        raise InvalidInputError("A resolução (DPI) deve ser maior que zero.")

    scale = dpi / PDF_NATIVE_DPI
    matrix = pymupdf.Matrix(scale, scale)
    total = document.page_count
    written: list[Path] = []

    # Page numbers are zero padded so the files sort correctly in a file manager.
    width = len(str(total))

    for index, page in enumerate(document):
        progress.report(f"Convertendo página {index + 1}", index, total)
        # JPEG has no alpha channel; rendering without one keeps both formats on
        # the same path and avoids a save-time failure.
        pixmap = page.get_pixmap(matrix=matrix, alpha=False)
        destination = folder / f"{stem}_pagina_{index + 1:0{width}d}.{fmt.value}"
        pixmap.save(destination)
        written.append(destination)

    return written


def _to_docx(document, stem: str, folder: Path, progress: ProgressReporter) -> Path:
    word_document = docx.Document()
    total = document.page_count

    for index, page in enumerate(document):
        progress.report(f"Convertendo página {index + 1}", index, total)
        # One paragraph per line: Word has no concept of "\n" inside a run, so
        # passing the page's whole text at once would collapse it into a wall.
        for line in page.get_text().splitlines():
            word_document.add_paragraph(line)
        if index < total - 1:
            word_document.add_page_break()

    destination = folder / f"{stem}.docx"
    word_document.save(destination)
    return destination


def _to_html(document, stem: str, folder: Path, progress: ProgressReporter) -> Path:
    total = document.page_count
    title = html.escape(stem)

    parts = [
        "<!doctype html>",
        '<html lang="pt-BR">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{title}</title>",
        "</head>",
        "<body>",
        f"<h1>{title}</h1>",
    ]

    for index, page in enumerate(document):
        progress.report(f"Convertendo página {index + 1}", index, total)
        # PyMuPDF emits block-level markup, so it goes in a <section> — wrapping
        # it in a <p>, as the original did, produces invalid HTML.
        parts.append(f'<section id="pagina-{index + 1}">')
        parts.append(f"<h2>Página {index + 1}</h2>")
        parts.append(page.get_text("html"))
        parts.append("</section>")

    parts.extend(["</body>", "</html>"])

    destination = folder / f"{stem}.html"
    destination.write_text("\n".join(parts), encoding="utf-8")
    return destination
