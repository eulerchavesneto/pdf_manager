"""Filename sanitising and collision avoidance.

Bookmark titles reach these functions unfiltered, so the cases below are the ones
that used to produce hidden files, silent overwrites, or an OSError.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pdf_manager.core.naming import (
    FALLBACK_NAME,
    MAX_STEM_LENGTH,
    sanitize_filename,
    unique_path,
)


class TestSanitize:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("relatorio", "relatorio"),
            ("Cap. 1/2: Introdução", "Cap. 12 Introdução"),
            ("a<b>c:d\"e|f?g*h", "abcdefgh"),
            ("com\\barra", "combarra"),
        ],
    )
    def test_strips_illegal_characters(self, raw, expected):
        assert sanitize_filename(raw) == expected

    def test_collapses_newlines_and_repeated_spaces(self):
        assert sanitize_filename("linha um\nlinha  dois\r") == "linha um linha dois"

    @pytest.mark.parametrize("raw", ["", "   ", "???", "///", "...", "\n\n"])
    def test_falls_back_when_nothing_usable_remains(self, raw):
        # Without this the caller would write a file literally named ".pdf".
        assert sanitize_filename(raw) == FALLBACK_NAME

    def test_honours_a_custom_fallback(self):
        assert sanitize_filename("***", fallback="capitulo") == "capitulo"

    @pytest.mark.parametrize("name", ["CON", "con", "PRN", "NUL", "COM1", "LPT9", "aux.txt"])
    def test_escapes_windows_device_names(self, name):
        assert sanitize_filename(name) != name
        assert sanitize_filename(name).endswith("_")

    def test_truncates_very_long_titles(self):
        result = sanitize_filename("A" * 500)
        assert len(result) == MAX_STEM_LENGTH

    def test_drops_leading_and_trailing_dots_and_spaces(self):
        # Windows silently removes these, which would merge distinct names.
        assert sanitize_filename("  .oculto.  ") == "oculto"

    def test_result_is_a_single_path_component(self):
        assert Path(sanitize_filename("../../etc/passwd")).name == sanitize_filename(
            "../../etc/passwd")


class TestUniquePath:
    def test_returns_the_plain_name_when_free(self, tmp_path):
        assert unique_path(tmp_path, "relatorio", ".pdf") == tmp_path / "relatorio.pdf"

    def test_avoids_a_file_already_on_disk(self, tmp_path):
        (tmp_path / "relatorio.pdf").write_bytes(b"")
        assert unique_path(tmp_path, "relatorio", ".pdf") == tmp_path / "relatorio (2).pdf"

    def test_avoids_names_reserved_earlier_in_the_same_batch(self, tmp_path):
        # Two bookmarks titled the same used to overwrite one another, because
        # neither file existed yet when the second name was chosen.
        reserved = {tmp_path / "capitulo.pdf"}
        assert unique_path(tmp_path, "capitulo", ".pdf", taken=reserved) == (
            tmp_path / "capitulo (2).pdf")

    def test_keeps_counting_past_the_second_collision(self, tmp_path):
        (tmp_path / "x.pdf").write_bytes(b"")
        (tmp_path / "x (2).pdf").write_bytes(b"")
        assert unique_path(tmp_path, "x", ".pdf") == tmp_path / "x (3).pdf"
