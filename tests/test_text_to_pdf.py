"""Rendering text files as PDFs, including the Unicode handling."""

from __future__ import annotations

import pymupdf
import pytest

from pdf_manager.core.errors import InvalidInputError
from pdf_manager.core.fonts import MISSING_GLYPH, resolve_family, substitute_missing
from pdf_manager.core.text_to_pdf import (
    TextStyle,
    read_text_lines,
    text_files_to_pdfs,
    text_files_to_single_pdf,
)


def extract(path) -> str:
    with pymupdf.open(path) as document:
        return "\n".join(page.get_text() for page in document)


class TestReading:
    def test_reads_utf8(self, tmp_path):
        source = tmp_path / "a.txt"
        source.write_text("café naïve — “curly quotes”", encoding="utf-8")
        assert read_text_lines(source) == ["café naïve — “curly quotes”"]

    def test_falls_back_to_latin1(self, tmp_path):
        source = tmp_path / "a.txt"
        source.write_bytes("café à la carte".encode("latin-1"))
        assert read_text_lines(source) == ["café à la carte"]

    def test_strips_the_windows_byte_order_mark(self, tmp_path):
        source = tmp_path / "a.txt"
        source.write_bytes(b"\xef\xbb\xbffirst")
        assert read_text_lines(source) == ["first"]

    def test_expands_tabs(self, tmp_path):
        # A font has no glyph for U+0009, so an unexpanded tab would render as a
        # missing-character marker.
        source = tmp_path / "a.txt"
        source.write_text("a\tb", encoding="utf-8")
        assert "\t" not in read_text_lines(source)[0]

    def test_keeps_blank_lines(self, text_file):
        assert read_text_lines(text_file) == [
            "first line", "second line", "", "fourth line"]

    def test_reports_a_missing_file(self, tmp_path):
        with pytest.raises(InvalidInputError):
            read_text_lines(tmp_path / "ausente.txt")


class TestFonts:
    def test_resolves_every_family(self):
        for family in ("sans", "serif", "mono"):
            fonts = resolve_family(family)
            assert fonts.regular and fonts.bold

    def test_leaves_supported_text_untouched(self):
        fonts = resolve_family("sans")
        assert substitute_missing("café — naïve", fonts.regular) == "café — naïve"

    def test_marks_characters_the_font_cannot_draw(self):
        # reportlab draws nothing for a missing glyph, so without this the text
        # would be silently altered with no sign to the user.
        from pathlib import Path

        import reportlab
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont

        vera = Path(reportlab.__file__).parent / "fonts" / "Vera.ttf"
        try:
            pdfmetrics.getFont("vera-test")
        except KeyError:
            pdfmetrics.registerFont(TTFont("vera-test", str(vera)))

        assert substitute_missing("日", "vera-test") == MISSING_GLYPH

    def test_is_a_no_op_for_a_type1_font(self):
        assert substitute_missing("anything at all", "Helvetica") == "anything at all"


class TestSeparatePdfs:
    def test_writes_one_pdf_per_input(self, tmp_path):
        sources = []
        for name in ("one", "two"):
            path = tmp_path / f"{name}.txt"
            path.write_text(f"content {name}", encoding="utf-8")
            sources.append(path)

        written = text_files_to_pdfs(sources, tmp_path / "out")

        assert [path.name for path in written] == ["one.pdf", "two.pdf"]
        assert "content one" in extract(written[0])

    def test_rejects_an_empty_list(self, tmp_path):
        with pytest.raises(InvalidInputError):
            text_files_to_pdfs([], tmp_path / "out")

    def test_disambiguates_inputs_with_the_same_stem(self, tmp_path):
        first = tmp_path / "a" / "note.txt"
        second = tmp_path / "b" / "note.txt"
        for path in (first, second):
            path.parent.mkdir(parents=True)
            path.write_text("content", encoding="utf-8")

        written = text_files_to_pdfs([first, second], tmp_path / "out")
        assert len({path.name for path in written}) == 2


class TestCombinedPdf:
    def test_merges_every_input(self, tmp_path):
        sources = []
        for name in ("one", "two"):
            path = tmp_path / f"{name}.txt"
            path.write_text(f"content {name}", encoding="utf-8")
            sources.append(path)

        output = text_files_to_single_pdf(sources, tmp_path / "combined.pdf")
        text = extract(output)

        assert "content one" in text
        assert "content two" in text

    def test_labels_each_file(self, text_file, tmp_path):
        output = text_files_to_single_pdf([text_file], tmp_path / "combined.pdf")
        assert text_file.name in extract(output)

    def test_starts_each_file_on_a_new_page(self, tmp_path):
        sources = []
        for name in ("one", "two"):
            path = tmp_path / f"{name}.txt"
            path.write_text("short", encoding="utf-8")
            sources.append(path)

        output = text_files_to_single_pdf(sources, tmp_path / "combined.pdf")
        with pymupdf.open(output) as document:
            assert document.page_count == 2

    def test_never_writes_over_a_source_file(self, text_file):
        # Naming the output after an input is harmless here: the destination is
        # forced to .pdf, so a .txt source cannot be the target.
        before = text_file.read_bytes()

        output = text_files_to_single_pdf([text_file], text_file)

        assert output.suffix == ".pdf"
        assert output != text_file
        assert text_file.read_bytes() == before


class TestRendering:
    def test_preserves_accented_and_typographic_characters(self, tmp_path):
        # The Type 1 core fonts silently mangled anything outside Latin-1;
        # "日本語" came out as "III".
        source = tmp_path / "a.txt"
        source.write_text("café naïve — “curly quotes” €", encoding="utf-8")

        output = text_files_to_single_pdf([source], tmp_path / "out.pdf")
        text = extract(output)

        assert "café naïve" in text
        assert "—" in text
        assert "“curly quotes”" in text

    def test_wraps_long_lines_instead_of_running_off_the_page(self, tmp_path):
        source = tmp_path / "a.txt"
        source.write_text("word " * 2500, encoding="utf-8")

        output = text_files_to_single_pdf([source], tmp_path / "out.pdf")
        with pymupdf.open(output) as document:
            # One logical line long enough to need several pages once wrapped.
            assert document.page_count > 1
            widest = max(block[2] for block in document[0].get_text("blocks"))
            assert widest <= document[0].rect.width

    def test_breaks_a_single_unspaced_run(self, tmp_path):
        # simpleSplit only breaks at spaces, so a long URL used to overflow.
        source = tmp_path / "a.txt"
        source.write_text("x" * 2000, encoding="utf-8")

        output = text_files_to_single_pdf([source], tmp_path / "out.pdf")
        with pymupdf.open(output) as document:
            widest = max(block[2] for block in document[0].get_text("blocks"))
            assert widest <= document[0].rect.width

    def test_spills_onto_further_pages(self, tmp_path):
        source = tmp_path / "a.txt"
        source.write_text("\n".join(f"line {n}" for n in range(200)), encoding="utf-8")

        output = text_files_to_single_pdf([source], tmp_path / "out.pdf")
        with pymupdf.open(output) as document:
            assert document.page_count >= 3

    @pytest.mark.parametrize("page_size", ["letter", "A4"])
    def test_honours_the_page_size(self, text_file, tmp_path, page_size):
        output = text_files_to_single_pdf(
            [text_file], tmp_path / f"{page_size}.pdf", style=TextStyle(page_size=page_size))
        with pymupdf.open(output) as document:
            assert document.page_count == 1

    def test_rejects_an_unknown_page_size(self, text_file, tmp_path):
        with pytest.raises(InvalidInputError):
            text_files_to_single_pdf(
                [text_file], tmp_path / "out.pdf", style=TextStyle(page_size="A17"))

    @pytest.mark.parametrize("family", ["sans", "serif", "mono"])
    def test_renders_in_every_family(self, text_file, tmp_path, family):
        output = text_files_to_single_pdf(
            [text_file], tmp_path / f"{family}.pdf", style=TextStyle(family=family))
        assert "first line" in extract(output)
