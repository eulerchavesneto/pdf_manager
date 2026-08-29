"""Merging and interleaving."""

from __future__ import annotations

import pytest

from conftest import make_pdf, page_marker, read_markers
from pdf_manager.core.errors import InvalidInputError, SamePathError
from pdf_manager.core.merge import merge_pdfs


@pytest.fixture
def two_sources(tmp_path):
    return make_pdf(tmp_path / "a.pdf", pages=2), make_pdf(tmp_path / "b.pdf", pages=3)


class TestConcatenation:
    def test_appends_documents_in_order(self, two_sources, tmp_path):
        first, second = two_sources
        output = merge_pdfs([first, second], tmp_path / "merged.pdf")

        assert read_markers(output) == [page_marker(n) for n in (1, 2, 1, 2, 3)]

    def test_respects_the_given_order(self, two_sources, tmp_path):
        first, second = two_sources
        output = merge_pdfs([second, first], tmp_path / "merged.pdf")
        assert len(read_markers(output)) == 5
        assert read_markers(output)[:3] == [page_marker(n) for n in (1, 2, 3)]

    def test_merges_a_single_file(self, three_page_pdf, tmp_path):
        output = merge_pdfs([three_page_pdf], tmp_path / "merged.pdf")
        assert read_markers(output) == [page_marker(n) for n in (1, 2, 3)]

    def test_adds_the_pdf_extension_when_missing(self, two_sources, tmp_path):
        first, second = two_sources
        assert merge_pdfs([first, second], tmp_path / "merged").suffix == ".pdf"


class TestInterleaving:
    def test_alternates_pages_between_documents(self, two_sources, tmp_path):
        first, second = two_sources  # 2 pages and 3 pages
        output = merge_pdfs([first, second], tmp_path / "merged.pdf", interleave=True)

        # a1, b1, a2, b2, then b3 alone once "a" has run out.
        assert read_markers(output) == [page_marker(n) for n in (1, 1, 2, 2, 3)]

    def test_keeps_every_page(self, two_sources, tmp_path):
        first, second = two_sources
        output = merge_pdfs([first, second], tmp_path / "merged.pdf", interleave=True)
        assert len(read_markers(output)) == 5

    def test_requires_at_least_two_documents(self, three_page_pdf, tmp_path):
        with pytest.raises(InvalidInputError):
            merge_pdfs([three_page_pdf], tmp_path / "merged.pdf", interleave=True)


class TestGuards:
    def test_rejects_an_empty_list(self, tmp_path):
        with pytest.raises(InvalidInputError):
            merge_pdfs([], tmp_path / "merged.pdf")

    def test_refuses_to_write_over_one_of_its_inputs(self, two_sources):
        first, second = two_sources
        with pytest.raises(SamePathError):
            merge_pdfs([first, second], first)

    def test_leaves_that_input_untouched(self, two_sources):
        first, second = two_sources
        before = first.read_bytes()
        with pytest.raises(SamePathError):
            merge_pdfs([first, second], first)
        assert first.read_bytes() == before

    def test_reports_a_missing_input(self, three_page_pdf, tmp_path):
        with pytest.raises(InvalidInputError):
            merge_pdfs([three_page_pdf, tmp_path / "ausente.pdf"], tmp_path / "merged.pdf")

    def test_writes_nothing_when_an_input_is_missing(self, three_page_pdf, tmp_path):
        output = tmp_path / "merged.pdf"
        with pytest.raises(InvalidInputError):
            merge_pdfs([three_page_pdf, tmp_path / "ausente.pdf"], output)
        assert not output.exists()


class TestEncrypted:
    def test_merges_a_protected_document_when_given_its_password(
        self, encrypted_pdf, three_page_pdf, tmp_path
    ):
        locked, password = encrypted_pdf
        output = merge_pdfs(
            [locked, three_page_pdf],
            tmp_path / "merged.pdf",
            passwords={str(locked): password},
        )
        assert len(read_markers(output)) == 6
