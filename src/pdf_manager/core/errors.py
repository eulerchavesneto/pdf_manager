"""Typed errors raised by the core layer.

Every failure the core can anticipate is expressed as one of these, so the GUI
can tell a user mistake (recoverable, show a message) apart from a genuine bug
(unexpected, log a traceback) instead of funnelling everything through a bare
``except Exception``.
"""

from __future__ import annotations

from pathlib import Path


class PdfManagerError(Exception):
    """Base class for every anticipated failure.

    Its ``str()`` is written to be shown directly to a user.
    """


class InvalidInputError(PdfManagerError):
    """A required input is missing, empty, or points at something unusable."""


class PageRangeError(PdfManagerError):
    """A page range string could not be parsed or falls outside the document."""


class EncryptedPdfError(PdfManagerError):
    """The PDF is encrypted and no usable password was supplied."""

    def __init__(self, path: Path, *, wrong_password: bool = False) -> None:
        self.path = Path(path)
        self.wrong_password = wrong_password
        detail = "the password is incorrect" if wrong_password else "it is password protected"
        super().__init__(f"Cannot open '{self.path.name}' because {detail}.")


class SamePathError(PdfManagerError):
    """The output path is also one of the inputs, which would destroy it."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        super().__init__(
            f"'{self.path.name}' is both an input and the destination. Choose a "
            f"different destination so the original is not overwritten."
        )


class OperationCancelled(PdfManagerError):
    """The caller asked, through a cancel token, to stop early."""

    def __init__(self) -> None:
        super().__init__("Operation cancelled.")
