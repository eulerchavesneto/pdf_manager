"""Opening, validating, and writing documents safely."""

from __future__ import annotations

from pathlib import Path

import pytest

from pdf_manager.core.documents import (
    atomic_write,
    ensure_distinct,
    open_pdf,
    page_count,
    require_directory,
    require_existing_file,
    require_output_path,
)
from pdf_manager.core.errors import EncryptedPdfError, InvalidInputError, SamePathError


class TestValidation:
    def test_accepts_an_existing_file(self, three_page_pdf):
        assert require_existing_file(three_page_pdf) == three_page_pdf

    @pytest.mark.parametrize("value", ["", "   "])
    def test_rejects_a_blank_path(self, value):
        with pytest.raises(InvalidInputError):
            require_existing_file(value)

    def test_names_the_missing_file(self, tmp_path):
        with pytest.raises(InvalidInputError, match=r"missing\.pdf"):
            require_existing_file(tmp_path / "missing.pdf")

    def test_rejects_a_directory_where_a_file_is_expected(self, tmp_path):
        with pytest.raises(InvalidInputError):
            require_existing_file(tmp_path)

    def test_creates_a_missing_output_directory(self, tmp_path):
        target = tmp_path / "new" / "subfolder"
        assert require_directory(target).is_dir()

    def test_rejects_a_file_where_a_directory_is_expected(self, three_page_pdf):
        with pytest.raises(InvalidInputError):
            require_directory(three_page_pdf)

    def test_forces_the_pdf_extension(self, tmp_path):
        assert require_output_path(tmp_path / "output.txt").suffix == ".pdf"

    def test_creates_the_parent_of_the_output(self, tmp_path):
        result = require_output_path(tmp_path / "new" / "output.pdf")
        assert result.parent.is_dir()


class TestEnsureDistinct:
    def test_allows_a_different_destination(self, three_page_pdf, tmp_path):
        ensure_distinct(tmp_path / "other.pdf", [three_page_pdf])

    def test_refuses_to_overwrite_an_input(self, three_page_pdf):
        # Readers are lazy, so writing over a source is how an original is lost.
        with pytest.raises(SamePathError):
            ensure_distinct(three_page_pdf, [three_page_pdf])

    def test_detects_the_same_file_reached_by_a_different_path(self, three_page_pdf):
        indirect = three_page_pdf.parent / "." / three_page_pdf.name
        with pytest.raises(SamePathError):
            ensure_distinct(three_page_pdf, [indirect])

    def test_ignores_blank_entries(self, tmp_path):
        ensure_distinct(tmp_path / "output.pdf", ["", "   "])


class TestOpening:
    def test_reads_page_count(self, three_page_pdf):
        assert page_count(three_page_pdf) == 3

    def test_closes_the_file_afterwards(self, three_page_pdf):
        with open_pdf(three_page_pdf) as reader:
            assert len(reader.pages) == 3
        # A closed handle means the file can be replaced, which Windows would
        # refuse while the reader still held it.
        three_page_pdf.write_bytes(three_page_pdf.read_bytes())

    def test_rejects_a_file_that_is_not_a_pdf(self, tmp_path):
        fake = tmp_path / "fake.pdf"
        fake.write_text("this is not a pdf", encoding="utf-8")
        with pytest.raises(InvalidInputError):
            page_count(fake)

    def test_encrypted_without_password_is_reported_as_such(self, encrypted_pdf):
        path, _ = encrypted_pdf
        with pytest.raises(EncryptedPdfError):
            page_count(path)

    def test_encrypted_with_the_right_password_opens(self, encrypted_pdf):
        path, password = encrypted_pdf
        assert page_count(path, password) == 3

    def test_encrypted_with_a_wrong_password_says_so(self, encrypted_pdf):
        path, _ = encrypted_pdf
        with pytest.raises(EncryptedPdfError) as info:
            page_count(path, "wrong")
        assert info.value.wrong_password


class TestAtomicWrite:
    def test_writes_the_content(self, tmp_path):
        destination = tmp_path / "output.bin"
        atomic_write(destination, lambda stream: stream.write(b"content"))
        assert destination.read_bytes() == b"content"

    def test_leaves_the_previous_file_intact_when_writing_fails(self, tmp_path):
        destination = tmp_path / "output.bin"
        destination.write_bytes(b"original")

        def explode(stream):
            stream.write(b"partial")
            raise RuntimeError("failure midway through the write")

        with pytest.raises(RuntimeError):
            atomic_write(destination, explode)

        assert destination.read_bytes() == b"original"

    def test_removes_its_temporary_file_on_failure(self, tmp_path):
        destination = tmp_path / "output.bin"

        def explode(stream):
            raise RuntimeError("failure")

        with pytest.raises(RuntimeError):
            atomic_write(destination, explode)

        assert list(tmp_path.iterdir()) == []

    def test_replaces_an_existing_file(self, tmp_path):
        destination = tmp_path / "output.bin"
        destination.write_bytes(b"old")
        atomic_write(destination, lambda stream: stream.write(b"new"))
        assert destination.read_bytes() == b"new"
        assert not list(Path(tmp_path).glob("*.tmp"))
