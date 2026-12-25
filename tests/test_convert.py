"""Exporting to images, DOCX, and HTML."""

from __future__ import annotations

import docx
import pytest

from conftest import page_marker
from pdf_manager.core.convert import OutputFormat, convert_pdf
from pdf_manager.core.errors import EncryptedPdfError, InvalidInputError


class TestImages:
    @pytest.mark.parametrize("fmt", ["jpg", "png"])
    def test_writes_one_file_per_page(self, three_page_pdf, tmp_path, fmt):
        written = convert_pdf(three_page_pdf, tmp_path / "out", fmt, dpi=72)
        assert len(written) == 3
        assert all(path.exists() and path.stat().st_size > 0 for path in written)

    def test_names_files_after_the_source(self, three_page_pdf, tmp_path):
        written = convert_pdf(three_page_pdf, tmp_path / "out", "png", dpi=72)
        assert all(path.stem.startswith(three_page_pdf.stem) for path in written)

    def test_zero_pads_page_numbers_so_they_sort(self, tmp_path):
        from conftest import make_pdf

        source = make_pdf(tmp_path / "big.pdf", pages=11)
        written = convert_pdf(source, tmp_path / "out", "png", dpi=72)
        assert [path.name for path in written] == sorted(path.name for path in written)

    def test_higher_dpi_produces_a_larger_image(self, three_page_pdf, tmp_path):
        low = convert_pdf(three_page_pdf, tmp_path / "low", "png", dpi=72)
        high = convert_pdf(three_page_pdf, tmp_path / "high", "png", dpi=150)
        assert high[0].stat().st_size > low[0].stat().st_size

    def test_rejects_a_nonsense_dpi(self, three_page_pdf, tmp_path):
        with pytest.raises(InvalidInputError):
            convert_pdf(three_page_pdf, tmp_path / "out", "png", dpi=0)


class TestDocx:
    def test_writes_a_single_document(self, three_page_pdf, tmp_path):
        written = convert_pdf(three_page_pdf, tmp_path / "out", "docx")
        assert len(written) == 1
        assert written[0].suffix == ".docx"

    def test_keeps_each_line_as_its_own_paragraph(self, tmp_path):
        # The old code passed a whole page, newlines and all, to a single
        # paragraph; Word does not honour "\n" inside one, so the text ran together.
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen.canvas import Canvas

        source = tmp_path / "lines.pdf"
        canvas = Canvas(str(source), pagesize=letter)
        for offset, text in enumerate(["line one", "line two", "line three"]):
            canvas.drawString(72, 700 - offset * 20, text)
        canvas.save()

        written = convert_pdf(source, tmp_path / "out", "docx")
        paragraphs = [p.text for p in docx.Document(written[0]).paragraphs if p.text.strip()]

        assert paragraphs == ["line one", "line two", "line three"]

    def test_carries_the_page_text_across(self, three_page_pdf, tmp_path):
        written = convert_pdf(three_page_pdf, tmp_path / "out", "docx")
        text = "\n".join(p.text for p in docx.Document(written[0]).paragraphs)
        assert page_marker(1) in text
        assert page_marker(3) in text


class TestHtml:
    def test_writes_a_single_document(self, three_page_pdf, tmp_path):
        written = convert_pdf(three_page_pdf, tmp_path / "out", "html")
        assert len(written) == 1 and written[0].suffix == ".html"

    def test_interpolates_the_title(self, three_page_pdf, tmp_path):
        # Regression: the title line was missing its f-string prefix, so every
        # exported file carried the literal text "{base_name}".
        html = convert_pdf(three_page_pdf, tmp_path / "out", "html")[0].read_text(
            encoding="utf-8")

        assert "{base_name}" not in html
        assert f"<title>{three_page_pdf.stem}</title>" in html

    def test_uses_a_section_per_page(self, three_page_pdf, tmp_path):
        html = convert_pdf(three_page_pdf, tmp_path / "out", "html")[0].read_text(
            encoding="utf-8")
        assert html.count("<section") == 3

    def test_escapes_a_title_containing_markup(self, tmp_path):
        from conftest import make_pdf

        # "&" needs escaping too and, unlike "<" and ">", is a legal filename on Windows.
        source = make_pdf(tmp_path / "a&b.pdf", pages=1)
        html = convert_pdf(source, tmp_path / "out", "html")[0].read_text(encoding="utf-8")
        assert "<title>a&amp;b</title>" in html

    def test_declares_utf8(self, three_page_pdf, tmp_path):
        html = convert_pdf(three_page_pdf, tmp_path / "out", "html")[0].read_text(
            encoding="utf-8")
        assert 'charset="utf-8"' in html


class TestGuards:
    def test_rejects_an_unknown_format(self, three_page_pdf, tmp_path):
        # The old if/elif chain had no else and silently did nothing.
        with pytest.raises(InvalidInputError):
            convert_pdf(three_page_pdf, tmp_path / "out", "tiff")

    def test_accepts_the_enum_as_well_as_the_string(self, three_page_pdf, tmp_path):
        assert convert_pdf(three_page_pdf, tmp_path / "out", OutputFormat.PNG, dpi=72)

    def test_accepts_an_uppercase_format(self, three_page_pdf, tmp_path):
        assert convert_pdf(three_page_pdf, tmp_path / "out", "PNG", dpi=72)

    def test_reports_a_missing_source(self, tmp_path):
        with pytest.raises(InvalidInputError):
            convert_pdf(tmp_path / "ausente.pdf", tmp_path / "out", "png")

    def test_requires_the_password_of_a_protected_document(self, encrypted_pdf, tmp_path):
        locked, _ = encrypted_pdf
        with pytest.raises(EncryptedPdfError):
            convert_pdf(locked, tmp_path / "out", "png", dpi=72)

    def test_converts_a_protected_document_when_given_its_password(
        self, encrypted_pdf, tmp_path
    ):
        locked, password = encrypted_pdf
        assert convert_pdf(locked, tmp_path / "out", "png", dpi=72, password=password)

    def test_creates_the_output_folder(self, three_page_pdf, tmp_path):
        folder = tmp_path / "does" / "not" / "exist"
        convert_pdf(three_page_pdf, folder, "png", dpi=72)
        assert folder.is_dir()
