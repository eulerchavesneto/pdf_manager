# Changelog

## 2.1.0

### Changed

- The application is now entirely in English. Every window title, tab, label,
  button, hint, dialog, status message, error, and log line was translated, as
  were the fixtures and assertions in the test suite. Default output filenames
  follow (`Merged.pdf`, `Extracted.pdf`, `Reordered.pdf`, `WithInsertedPages.pdf`,
  `CombinedText.pdf`), as does the naming of exported page images
  (`<name>_page_01.jpg`) and the `lang` attribute and page headings of exported
  HTML.

## 2.0.0

A full rewrite of the internals. Every feature of 1.x is preserved; the way the
application is built underneath is entirely different.

### Fixed

- **Inserting a blank page at the front crashed.** `add_blank_page()` inherits
  its size from the last page already in the writer, and at position 0 there is
  none — so adding a cover raised `PageSizeNotDefinedError`. Blank pages now copy
  the dimensions of the page they follow.
- **A source file could be destroyed by using it as the destination.** Pages are
  read lazily, so writing over a file still being read truncated it. Inputs and
  outputs are now compared (resolved, so two paths to one file are caught) and
  the operation is refused.
- **HTML export contained a literal `{base_name}`** — a missing f-string prefix
  put the placeholder itself into every exported title.
- **Text conversion silently corrupted non-Latin-1 characters.** reportlab's
  built-in Type 1 fonts substitute rather than fail, so `日本語` was written as
  `III`. A real TrueType font is now resolved from the system.
- **Splits with matching names overwrote each other**, while still reporting that
  every file had been created. Names are now disambiguated.
- **Filenames derived from bookmark titles could be empty, overlong, or reserved**
  (`CON`, `PRN`), producing hidden files, silent collisions, or an `OSError`.
- **Typing into a spinbox could kill an action silently.** `IntVar.get()` was read
  outside the `try`, so a `TclError` escaped with no dialog at all.
- **Encrypted PDFs surfaced as a generic failure.** The application now asks for
  the password when the file is chosen.
- **Outline import aborted entirely on one unresolvable bookmark**, and assumed
  bookmarks arrive in page order — nested entries that point backwards produced
  inverted ranges that were silently clamped to a single page.
- **Importing an outline discarded hand-built ranges without asking.**
- **DOCX export collapsed each page into one paragraph**, because Word does not
  honour `\n` inside one.
- **The same operation could be started twice** by clicking during a run.
- **Unknown export formats failed silently** — the `if`/`elif` chain had no `else`.

### Changed

- Migrated from **PyPDF2 to pypdf**. PyPDF2 was discontinued in 2022, before
  Python 3.12; `PdfMerger` no longer exists in current releases.
- **Removed the startup `pip install`.** It failed outright on system-managed
  interpreters (PEP 668), discarded pip's error output, and opened a dialog
  before any Tk root existed, leaving a stray empty window. Missing dependencies
  are now named, with the command that installs them.
- **Long operations run on a worker thread.** The window stays responsive and a
  Cancel button stops the job at the next checkpoint.
- **Writes are atomic** — a temporary file is moved into place only once complete.
- **Page selections keep the order typed.** `3,1` yields page 3 first;
  previously the parser sorted and deduplicated silently.
- **Errors go through a logger** with full tracebacks, to a rotating file, rather
  than `print()` to a console that may not exist.
- Window size and recently used folders persist between sessions.
- Dropped the unused Pillow dependency.

### Added

- A test suite of 224 tests covering the core end to end, plus smoke tests that
  build the real window.
- Typed errors that separate user mistakes from bugs.
- Insertion of multiple blank pages at once, and a "restore original order"
  action on the reorder tab.
- Packaging via `pyproject.toml`, with a `pdf-manager` entry point.

## 1.x

Single-file Tkinter application built on PyPDF2.
