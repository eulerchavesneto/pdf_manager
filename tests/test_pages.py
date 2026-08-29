"""Extracting, splitting, reordering, and inserting pages."""

from __future__ import annotations

import pytest

from conftest import make_pdf, page_count_of, page_marker, read_markers
from pdf_manager.core.errors import InvalidInputError, PageRangeError, SamePathError
from pdf_manager.core.pages import (
    SplitDefinition,
    extract_pages,
    insert_pages,
    reorder_pages,
    split_pdf,
)


class TestExtract:
    def test_extracts_a_range(self, five_page_pdf, tmp_path):
        output = extract_pages(five_page_pdf, tmp_path / "cut.pdf", "2-4")
        assert read_markers(output) == [page_marker(n) for n in (2, 3, 4)]

    def test_extracts_scattered_pages(self, five_page_pdf, tmp_path):
        output = extract_pages(five_page_pdf, tmp_path / "cut.pdf", "1, 3, 5")
        assert read_markers(output) == [page_marker(n) for n in (1, 3, 5)]

    def test_honours_the_typed_order(self, five_page_pdf, tmp_path):
        output = extract_pages(five_page_pdf, tmp_path / "cut.pdf", "4,1")
        assert read_markers(output) == [page_marker(4), page_marker(1)]

    def test_rejects_a_page_past_the_end(self, three_page_pdf, tmp_path):
        with pytest.raises(PageRangeError):
            extract_pages(three_page_pdf, tmp_path / "cut.pdf", "9")

    def test_writes_nothing_when_the_range_is_invalid(self, three_page_pdf, tmp_path):
        output = tmp_path / "cut.pdf"
        with pytest.raises(PageRangeError):
            extract_pages(three_page_pdf, output, "9")
        assert not output.exists()

    def test_refuses_to_overwrite_its_source(self, three_page_pdf):
        with pytest.raises(SamePathError):
            extract_pages(three_page_pdf, three_page_pdf, "1")


class TestSplit:
    def test_creates_one_file_per_definition(self, five_page_pdf, tmp_path):
        folder = tmp_path / "out"
        written = split_pdf(
            five_page_pdf,
            folder,
            [SplitDefinition("parte1", "1-2"), SplitDefinition("parte2", "3-5")],
        )

        assert [path.name for path in written] == ["parte1.pdf", "parte2.pdf"]
        assert read_markers(written[0]) == [page_marker(1), page_marker(2)]
        assert read_markers(written[1]) == [page_marker(n) for n in (3, 4, 5)]

    def test_disambiguates_duplicate_names(self, five_page_pdf, tmp_path):
        # Two chapters sharing a title used to silently overwrite each other.
        written = split_pdf(
            five_page_pdf,
            tmp_path / "out",
            [SplitDefinition("Introdução", "1"), SplitDefinition("Introdução", "2")],
        )

        assert len({path.name for path in written}) == 2
        assert read_markers(written[0]) == [page_marker(1)]
        assert read_markers(written[1]) == [page_marker(2)]

    def test_sanitises_names_that_would_be_illegal(self, three_page_pdf, tmp_path):
        written = split_pdf(
            three_page_pdf, tmp_path / "out", [SplitDefinition("cap/1: início", "1")])
        assert "/" not in written[0].stem

    def test_reports_every_bad_range_at_once(self, three_page_pdf, tmp_path):
        with pytest.raises(PageRangeError) as info:
            split_pdf(
                three_page_pdf,
                tmp_path / "out",
                [
                    SplitDefinition("bom", "1"),
                    SplitDefinition("ruim", "99"),
                    SplitDefinition("pior", "abc"),
                ],
            )
        message = str(info.value)
        assert "ruim" in message
        assert "pior" in message

    def test_writes_nothing_when_any_range_is_invalid(self, three_page_pdf, tmp_path):
        folder = tmp_path / "out"
        with pytest.raises(PageRangeError):
            split_pdf(
                three_page_pdf,
                folder,
                [SplitDefinition("bom", "1"), SplitDefinition("ruim", "99")],
            )
        assert list(folder.iterdir()) == []

    def test_rejects_an_empty_definition_list(self, three_page_pdf, tmp_path):
        with pytest.raises(InvalidInputError):
            split_pdf(three_page_pdf, tmp_path / "out", [])

    def test_creates_the_output_folder(self, three_page_pdf, tmp_path):
        folder = tmp_path / "ainda" / "nao" / "existe"
        split_pdf(three_page_pdf, folder, [SplitDefinition("parte", "1")])
        assert folder.is_dir()


class TestReorder:
    def test_applies_an_arbitrary_order(self, three_page_pdf, tmp_path):
        output = reorder_pages(three_page_pdf, tmp_path / "out.pdf", [2, 0, 1])
        assert read_markers(output) == [page_marker(3), page_marker(1), page_marker(2)]

    def test_reverses(self, three_page_pdf, tmp_path):
        output = reorder_pages(three_page_pdf, tmp_path / "out.pdf", [2, 1, 0])
        assert read_markers(output) == [page_marker(n) for n in (3, 2, 1)]

    def test_can_duplicate_a_page(self, three_page_pdf, tmp_path):
        output = reorder_pages(three_page_pdf, tmp_path / "out.pdf", [0, 0])
        assert read_markers(output) == [page_marker(1), page_marker(1)]

    def test_rejects_an_index_past_the_end(self, three_page_pdf, tmp_path):
        with pytest.raises(PageRangeError):
            reorder_pages(three_page_pdf, tmp_path / "out.pdf", [0, 9])

    def test_rejects_an_empty_order(self, three_page_pdf, tmp_path):
        with pytest.raises(InvalidInputError):
            reorder_pages(three_page_pdf, tmp_path / "out.pdf", [])


class TestInsert:
    def test_inserts_another_document_in_the_middle(self, three_page_pdf, tmp_path):
        source = make_pdf(tmp_path / "src.pdf", pages=2)
        output = insert_pages(three_page_pdf, tmp_path / "out.pdf", 1, source=source)

        assert read_markers(output) == [
            page_marker(1), page_marker(1), page_marker(2), page_marker(2), page_marker(3)]

    def test_inserts_at_the_front(self, three_page_pdf, tmp_path):
        source = make_pdf(tmp_path / "src.pdf", pages=1)
        output = insert_pages(three_page_pdf, tmp_path / "out.pdf", 0, source=source)
        assert page_count_of(output) == 4

    def test_inserts_at_the_end(self, three_page_pdf, tmp_path):
        source = make_pdf(tmp_path / "src.pdf", pages=1)
        output = insert_pages(three_page_pdf, tmp_path / "out.pdf", 3, source=source)
        assert read_markers(output)[-1] == page_marker(1)

    def test_blank_page_at_the_front_does_not_crash(self, three_page_pdf, tmp_path):
        # Regression: an empty writer has no page size to inherit, so the old
        # code raised PageSizeNotDefinedError on exactly this — adding a cover.
        output = insert_pages(three_page_pdf, tmp_path / "out.pdf", 0)

        assert page_count_of(output) == 4
        assert read_markers(output) == ["", page_marker(1), page_marker(2), page_marker(3)]

    def test_blank_page_in_the_middle(self, three_page_pdf, tmp_path):
        output = insert_pages(three_page_pdf, tmp_path / "out.pdf", 2)
        assert read_markers(output) == [page_marker(1), page_marker(2), "", page_marker(3)]

    def test_blank_page_copies_the_document_size(self, a4_pdf, tmp_path):
        import pymupdf

        output = insert_pages(a4_pdf, tmp_path / "out.pdf", 0)
        with pymupdf.open(output) as document:
            assert round(document[0].rect.width) == round(document[1].rect.width)
            assert round(document[0].rect.height) == round(document[1].rect.height)

    def test_inserts_several_blank_pages(self, three_page_pdf, tmp_path):
        output = insert_pages(three_page_pdf, tmp_path / "out.pdf", 0, blank_pages=3)
        assert page_count_of(output) == 6

    def test_rejects_a_position_past_the_end(self, three_page_pdf, tmp_path):
        with pytest.raises(PageRangeError):
            insert_pages(three_page_pdf, tmp_path / "out.pdf", 9)

    def test_rejects_a_negative_position(self, three_page_pdf, tmp_path):
        with pytest.raises(PageRangeError):
            insert_pages(three_page_pdf, tmp_path / "out.pdf", -1)

    def test_refuses_to_overwrite_the_target(self, three_page_pdf):
        with pytest.raises(SamePathError):
            insert_pages(three_page_pdf, three_page_pdf, 0)
