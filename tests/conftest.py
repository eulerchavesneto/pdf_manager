"""Shared fixtures: small PDFs and text files built on the fly.

Tests never rely on checked-in binary samples. Every document is generated here,
with each page carrying its own marker text, so an assertion can state exactly
which original page ended up where.
"""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4, letter
from reportlab.pdfgen.canvas import Canvas


def page_marker(number: int) -> str:
    """The text stamped on page ``number`` of a generated PDF."""
    return f"PAGINA-{number:02d}"


def make_pdf(path: Path, pages: int = 3, *, size=letter) -> Path:
    """Write a PDF whose every page is identifiable by its stamped marker."""
    canvas = Canvas(str(path), pagesize=size)
    for number in range(1, pages + 1):
        canvas.setFont("Helvetica", 24)
        canvas.drawString(72, size[1] - 100, page_marker(number))
        canvas.showPage()
    canvas.save()
    return path


def read_markers(path: Path) -> list[str]:
    """Extract each page's marker, in document order."""
    with pymupdf.open(path) as document:
        return [page.get_text().strip().splitlines()[0].strip()
                if page.get_text().strip() else ""
                for page in document]


def page_count_of(path: Path) -> int:
    with pymupdf.open(path) as document:
        return document.page_count


@pytest.fixture
def three_page_pdf(tmp_path: Path) -> Path:
    return make_pdf(tmp_path / "three.pdf", pages=3)


@pytest.fixture
def five_page_pdf(tmp_path: Path) -> Path:
    return make_pdf(tmp_path / "five.pdf", pages=5)


@pytest.fixture
def a4_pdf(tmp_path: Path) -> Path:
    return make_pdf(tmp_path / "a4.pdf", pages=2, size=A4)


@pytest.fixture
def encrypted_pdf(tmp_path: Path, three_page_pdf: Path) -> tuple[Path, str]:
    """A password-protected copy of a three-page document."""
    password = "segredo"
    writer = PdfWriter()
    with three_page_pdf.open("rb") as handle:
        for page in PdfReader(handle).pages:
            writer.add_page(page)
        writer.encrypt(password)
        destination = tmp_path / "locked.pdf"
        with destination.open("wb") as output:
            writer.write(output)
    return destination, password


@pytest.fixture
def outlined_pdf(tmp_path: Path) -> Path:
    """A six-page PDF with two top-level bookmarks and one nested child."""
    source = make_pdf(tmp_path / "source.pdf", pages=6)
    writer = PdfWriter()
    with source.open("rb") as handle:
        for page in PdfReader(handle).pages:
            writer.add_page(page)

        first = writer.add_outline_item("Capítulo 1", 0)
        writer.add_outline_item("Seção 1.1", 2, parent=first)
        writer.add_outline_item("Capítulo 2", 4)

        destination = tmp_path / "outlined.pdf"
        with destination.open("wb") as output:
            writer.write(output)
    return destination


@pytest.fixture
def text_file(tmp_path: Path) -> Path:
    path = tmp_path / "amostra.txt"
    path.write_text("primeira linha\nsegunda linha\n\nquarta linha\n", encoding="utf-8")
    return path
