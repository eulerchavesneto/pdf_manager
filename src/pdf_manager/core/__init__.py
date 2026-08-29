"""Pure PDF operations, free of any user-interface dependency.

Nothing in this package imports tkinter. Every entry point takes plain paths and
values, reports progress through an optional :class:`~.progress.ProgressReporter`,
and signals failure with a typed :class:`~.errors.PdfManagerError`. That is what
lets the same functions run under the GUI's worker thread and directly inside the
test suite.
"""

from __future__ import annotations

from .convert import OutputFormat, convert_pdf
from .documents import ensure_distinct, open_pdf, page_count
from .errors import (
    EncryptedPdfError,
    InvalidInputError,
    OperationCancelled,
    PageRangeError,
    PdfManagerError,
    SamePathError,
)
from .fonts import FAMILY_LABELS
from .merge import merge_pdfs
from .naming import sanitize_filename, unique_path
from .outline import Bookmark, outline_to_splits, read_outline
from .pageranges import format_page_ranges, parse_page_ranges
from .pages import SplitDefinition, extract_pages, insert_pages, reorder_pages, split_pdf
from .progress import ProgressReporter
from .text_to_pdf import (
    PAGE_SIZES,
    TextStyle,
    read_text_lines,
    text_files_to_pdfs,
    text_files_to_single_pdf,
)

__all__ = [
    "FAMILY_LABELS",
    "PAGE_SIZES",
    "Bookmark",
    "EncryptedPdfError",
    "InvalidInputError",
    "OperationCancelled",
    "OutputFormat",
    "PageRangeError",
    "PdfManagerError",
    "ProgressReporter",
    "SamePathError",
    "SplitDefinition",
    "TextStyle",
    "convert_pdf",
    "ensure_distinct",
    "extract_pages",
    "format_page_ranges",
    "insert_pages",
    "merge_pdfs",
    "open_pdf",
    "outline_to_splits",
    "page_count",
    "parse_page_ranges",
    "read_outline",
    "read_text_lines",
    "reorder_pages",
    "sanitize_filename",
    "split_pdf",
    "text_files_to_pdfs",
    "text_files_to_single_pdf",
    "unique_path",
]
