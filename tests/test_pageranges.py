"""Page-selection parsing: the input users type by hand, so the messiest input."""

from __future__ import annotations

import pytest

from pdf_manager.core.errors import PageRangeError
from pdf_manager.core.pageranges import format_page_ranges, parse_page_ranges


class TestParsing:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("1", [0]),
            ("1-3", [0, 1, 2]),
            ("1-3, 5", [0, 1, 2, 4]),
            ("1,2,3", [0, 1, 2]),
            ("  1 - 3 ,  5  ", [0, 1, 2, 4]),
            ("1-1", [0]),
            ("10", [9]),
        ],
    )
    def test_accepts_common_forms(self, text, expected):
        assert parse_page_ranges(text, 10) == expected

    def test_preserves_the_order_the_user_typed(self):
        # The old implementation sorted silently, so "5,1" produced pages 1 then 5.
        assert parse_page_ranges("5,1", 10) == [4, 0]

    def test_descending_range_reads_backwards(self):
        assert parse_page_ranges("3-1", 10) == [2, 1, 0]

    def test_keeps_repeated_pages(self):
        assert parse_page_ranges("1,1", 10) == [0, 0]

    def test_ordered_false_collapses_to_a_sorted_set(self):
        assert parse_page_ranges("5,1,1", 10, ordered=False) == [0, 4]

    @pytest.mark.parametrize("separator", ["-", "\u2013", "\u2014"])
    def test_accepts_dashes_pasted_from_a_word_processor(self, separator):
        assert parse_page_ranges(f"1{separator}3", 10) == [0, 1, 2]

    @pytest.mark.parametrize("text", ["1-3,", "1,,3", " , 1 , "])
    def test_tolerates_stray_commas(self, text):
        assert parse_page_ranges(text, 10)


class TestRejection:
    @pytest.mark.parametrize("text", ["", "   ", "abc", "1-", "-3", "1-2-3", "1.5"])
    def test_rejects_malformed_input(self, text):
        with pytest.raises(PageRangeError):
            parse_page_ranges(text, 10)

    @pytest.mark.parametrize("text", ["0", "11", "1-11", "0-3"])
    def test_rejects_pages_outside_the_document(self, text):
        with pytest.raises(PageRangeError):
            parse_page_ranges(text, 10)

    def test_names_the_offending_page_in_the_message(self):
        with pytest.raises(PageRangeError, match="99"):
            parse_page_ranges("99", 10)

    def test_reports_the_document_length(self):
        with pytest.raises(PageRangeError, match="10"):
            parse_page_ranges("50", 10)

    def test_rejects_an_empty_document(self):
        with pytest.raises(PageRangeError):
            parse_page_ranges("1", 0)


class TestFormatting:
    @pytest.mark.parametrize(
        ("indices", "expected"),
        [
            ([], ""),
            ([0], "1"),
            ([0, 1, 2], "1-3"),
            ([0, 1, 2, 4], "1-3, 5"),
            ([0, 2, 4], "1, 3, 5"),
            ([3, 4, 5, 9], "4-6, 10"),
        ],
    )
    def test_renders_compact_ranges(self, indices, expected):
        assert format_page_ranges(indices) == expected

    def test_round_trips_through_the_parser(self):
        indices = [0, 1, 2, 5, 7, 8]
        assert parse_page_ranges(format_page_ranges(indices), 10) == indices
