"""Reading bookmarks and turning them into split definitions."""

from __future__ import annotations

from pdf_manager.core.documents import open_pdf
from pdf_manager.core.outline import Bookmark, outline_to_splits, read_outline


class TestReadOutline:
    def test_finds_every_bookmark(self, outlined_pdf):
        with open_pdf(outlined_pdf) as reader:
            bookmarks = read_outline(reader)
        assert [bookmark.title for bookmark in bookmarks] == [
            "Capítulo 1", "Seção 1.1", "Capítulo 2"]

    def test_resolves_page_numbers(self, outlined_pdf):
        with open_pdf(outlined_pdf) as reader:
            bookmarks = read_outline(reader)
        assert [bookmark.page_index for bookmark in bookmarks] == [0, 2, 4]

    def test_records_nesting_depth(self, outlined_pdf):
        with open_pdf(outlined_pdf) as reader:
            bookmarks = read_outline(reader)
        assert [bookmark.level for bookmark in bookmarks] == [1, 2, 1]

    def test_max_level_excludes_children(self, outlined_pdf):
        with open_pdf(outlined_pdf) as reader:
            bookmarks = read_outline(reader, max_level=1)
        assert [bookmark.title for bookmark in bookmarks] == ["Capítulo 1", "Capítulo 2"]

    def test_zero_means_every_level(self, outlined_pdf):
        with open_pdf(outlined_pdf) as reader:
            assert len(read_outline(reader, max_level=0)) == 3

    def test_returns_empty_for_a_document_without_an_outline(self, three_page_pdf):
        with open_pdf(three_page_pdf) as reader:
            assert read_outline(reader) == []


class TestOutlineToSplits:
    def test_each_bookmark_runs_until_the_next(self):
        bookmarks = [
            Bookmark("Um", 0, 1),
            Bookmark("Dois", 3, 1),
            Bookmark("Três", 7, 1),
        ]
        definitions = outline_to_splits(bookmarks, total_pages=10)
        assert [definition.pages for definition in definitions] == ["1-3", "4-7", "8-10"]

    def test_the_last_bookmark_reaches_the_end(self):
        definitions = outline_to_splits([Bookmark("Único", 0, 1)], total_pages=5)
        assert definitions[0].pages == "1-5"

    def test_sorts_bookmarks_that_point_backwards(self):
        # Outline order and page order disagree on real files; taking "the next
        # entry" literally would yield an inverted, silently clamped range.
        bookmarks = [Bookmark("Depois", 5, 1), Bookmark("Antes", 0, 1)]
        definitions = outline_to_splits(bookmarks, total_pages=8)
        assert [definition.name for definition in definitions] == ["Antes", "Depois"]
        assert [definition.pages for definition in definitions] == ["1-5", "6-8"]

    def test_bookmarks_sharing_a_page_keep_outline_order(self):
        bookmarks = [Bookmark("Primeiro", 2, 1), Bookmark("Segundo", 2, 2)]
        definitions = outline_to_splits(bookmarks, total_pages=5)
        assert [definition.name for definition in definitions] == ["Primeiro", "Segundo"]

    def test_returns_empty_without_bookmarks(self):
        assert outline_to_splits([], total_pages=10) == []

    def test_end_to_end_against_a_real_document(self, outlined_pdf):
        with open_pdf(outlined_pdf) as reader:
            bookmarks = read_outline(reader, max_level=1)
            definitions = outline_to_splits(bookmarks, len(reader.pages))

        assert [(d.name, d.pages) for d in definitions] == [
            ("Capítulo 1", "1-4"),
            ("Capítulo 2", "5-6"),
        ]
