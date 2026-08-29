"""Turning arbitrary text (PDF bookmark titles, user input) into safe filenames.

Bookmark titles are the hostile input here: they routinely contain slashes,
newlines, hundreds of characters, or nothing usable at all, and two chapters may
well share a title. Everything in this module exists to make sure such a title
can never escape its directory, collide silently, or produce a name the
filesystem rejects.
"""

from __future__ import annotations

import re
from pathlib import Path

#: Control codes, including the newlines bookmark titles carry. Replaced by a
#: space rather than deleted, so "line one\nline two" does not become one word.
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")

#: Characters forbidden on Windows, plus the POSIX path separator. These are
#: dropped outright: "1/2" reads better as "12" than as "1 2".
_ILLEGAL = re.compile(r'[\\/*?:"<>|]')

#: Device names Windows reserves regardless of extension.
_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

#: Leaves room for a " (99)" disambiguating suffix and the ".pdf" extension
#: inside the common 255-byte limit for a single path component.
MAX_STEM_LENGTH = 200

FALLBACK_NAME = "sem_titulo"


def sanitize_filename(name: str, *, fallback: str = FALLBACK_NAME) -> str:
    """Return a filename stem that is safe on Windows, macOS, and Linux.

    Collapses whitespace, strips illegal and control characters, truncates to
    :data:`MAX_STEM_LENGTH`, and guarantees a non-empty result that is neither a
    Windows reserved device name nor a name the filesystem would silently alter.

    >>> sanitize_filename("Cap. 1/2: Introdução\\n")
    'Cap. 12 Introdução'
    >>> sanitize_filename("???")
    'sem_titulo'
    >>> sanitize_filename("CON")
    'CON_'
    """
    cleaned = _ILLEGAL.sub("", _CONTROL.sub(" ", name))
    # Any run of whitespace then becomes a single space.
    cleaned = " ".join(cleaned.split())

    # A leading dot would hide the file on Unix; trailing dots and spaces are
    # silently dropped by Windows, which would turn distinct names into one.
    cleaned = cleaned.strip(". ")

    if len(cleaned) > MAX_STEM_LENGTH:
        cleaned = cleaned[:MAX_STEM_LENGTH].rstrip(". ")

    if not cleaned:
        return fallback

    # Reserved names are matched case-insensitively and ignoring any extension.
    if cleaned.split(".")[0].upper() in _RESERVED:
        cleaned += "_"

    return cleaned


def unique_path(
    directory: Path, stem: str, suffix: str, *, taken: set[Path] | None = None
) -> Path:
    """Return a path inside ``directory`` that no existing or planned file uses.

    ``taken`` lets a caller reserve paths chosen earlier in the same batch, which
    is what stops two bookmarks with the same title from overwriting each other
    before either has been written to disk.
    """
    directory = Path(directory)
    reserved = taken if taken is not None else set()

    candidate = directory / f"{stem}{suffix}"
    if not candidate.exists() and candidate not in reserved:
        return candidate

    for counter in range(2, 1000):
        candidate = directory / f"{stem} ({counter}){suffix}"
        if not candidate.exists() and candidate not in reserved:
            return candidate

    raise FileExistsError(f"Não foi possível gerar um nome livre para '{stem}{suffix}'.")
