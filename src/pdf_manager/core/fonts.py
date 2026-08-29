"""Locating and registering Unicode-capable fonts for text-to-PDF conversion.

reportlab's built-in Helvetica, Times, and Courier are Type 1 fonts limited to
Latin-1. Given anything outside that range they neither fail nor warn — they
quietly substitute, so ``日本語`` lands in the PDF as ``III``. Silent corruption
is worse than an error, so this module resolves each family to a real TrueType
font instead and, for the characters even that font lacks, substitutes a visible
marker.

Resolution walks the platform's font directories and falls back to the Bitstream
Vera faces that ship inside reportlab itself, which are always present.
"""

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import reportlab
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

logger = logging.getLogger(__name__)

#: Shown in place of a character the chosen font cannot draw.
MISSING_GLYPH = "\ufffd"

_REPORTLAB_FONTS = Path(reportlab.__file__).parent / "fonts"

#: Per family, candidate (regular, bold) filename pairs in order of preference.
#: DejaVu comes first for its coverage, then the common platform faces.
_CANDIDATES: dict[str, tuple[tuple[str, str], ...]] = {
    "sans": (
        ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
        ("Arial Unicode.ttf", "Arial Unicode.ttf"),
        ("LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf"),
        ("Arial.ttf", "Arial Bold.ttf"),
        ("arial.ttf", "arialbd.ttf"),
        ("Vera.ttf", "VeraBd.ttf"),
    ),
    "serif": (
        ("DejaVuSerif.ttf", "DejaVuSerif-Bold.ttf"),
        ("LiberationSerif-Regular.ttf", "LiberationSerif-Bold.ttf"),
        ("Times New Roman.ttf", "Times New Roman Bold.ttf"),
        ("times.ttf", "timesbd.ttf"),
        ("Georgia.ttf", "Georgia Bold.ttf"),
    ),
    "mono": (
        ("DejaVuSansMono.ttf", "DejaVuSansMono-Bold.ttf"),
        ("LiberationMono-Regular.ttf", "LiberationMono-Bold.ttf"),
        ("Courier New.ttf", "Courier New Bold.ttf"),
        ("cour.ttf", "courbd.ttf"),
    ),
}

#: User-facing family names, in the order the UI offers them.
FAMILY_LABELS: dict[str, str] = {
    "sans": "Sans",
    "serif": "Serif",
    "mono": "Mono",
}


@dataclass(frozen=True, slots=True)
class FontPair:
    """Names of the registered regular and bold faces of one family."""

    regular: str
    bold: str


def _search_directories() -> list[Path]:
    """Font directories for the current platform, most specific first."""
    home = Path.home()
    if sys.platform == "darwin":
        directories = [
            home / "Library/Fonts",
            Path("/Library/Fonts"),
            Path("/System/Library/Fonts"),
            Path("/System/Library/Fonts/Supplemental"),
        ]
    elif sys.platform.startswith("win"):
        windows = Path(r"C:\Windows\Fonts")
        directories = [home / "AppData/Local/Microsoft/Windows/Fonts", windows]
    else:
        directories = [
            home / ".fonts",
            home / ".local/share/fonts",
            Path("/usr/share/fonts"),
            Path("/usr/local/share/fonts"),
        ]
    directories.append(_REPORTLAB_FONTS)
    return [directory for directory in directories if directory.is_dir()]


@lru_cache(maxsize=1)
def _font_index() -> dict[str, Path]:
    """Map lowercased font filenames to their location, built once per run.

    Linux keeps fonts in nested per-family directories, so a plain listing is not
    enough; the recursive walk is done a single time and cached.
    """
    index: dict[str, Path] = {}
    for directory in _search_directories():
        try:
            for path in directory.rglob("*.ttf"):
                index.setdefault(path.name.lower(), path)
        except OSError:  # unreadable directory, nothing we can do about it
            logger.debug("Diretório de fontes ilegível: %s", directory, exc_info=True)
    return index


def _register(path: Path, name: str) -> str:
    """Register ``path`` under ``name`` once, returning the name."""
    try:
        pdfmetrics.getFont(name)
    except KeyError:
        pdfmetrics.registerFont(TTFont(name, str(path)))
    return name


@lru_cache(maxsize=len(_CANDIDATES))
def resolve_family(family: str) -> FontPair:
    """Register and return the best available faces for ``family``.

    Falls back through the candidate list and finally to reportlab's bundled Vera
    sans, so this never fails and never returns a Latin-1-only Type 1 font.
    """
    index = _font_index()

    for regular_file, bold_file in _CANDIDATES.get(family, ()):
        regular_path = index.get(regular_file.lower())
        if regular_path is None:
            continue

        regular = _register(regular_path, f"{family}-regular")
        # A missing bold is not worth rejecting an otherwise good face for;
        # reuse the regular weight and let headings simply not stand out.
        bold_path = index.get(bold_file.lower(), regular_path)
        bold = _register(bold_path, f"{family}-bold")
        return FontPair(regular=regular, bold=bold)

    logger.warning("Nenhuma fonte encontrada para '%s'; usando Vera.", family)
    return FontPair(
        regular=_register(_REPORTLAB_FONTS / "Vera.ttf", "fallback-regular"),
        bold=_register(_REPORTLAB_FONTS / "VeraBd.ttf", "fallback-bold"),
    )


def substitute_missing(text: str, font_name: str) -> str:
    """Replace characters ``font_name`` cannot draw with :data:`MISSING_GLYPH`.

    Without this, an unsupported character is rendered as an invisible blank and
    the user has no way to tell the text was altered.
    """
    try:
        face = pdfmetrics.getFont(font_name).face
        char_to_glyph = face.charToGlyph
    except (KeyError, AttributeError):
        # A Type 1 core font has no glyph map; nothing to check against.
        return text

    if all(ord(character) in char_to_glyph for character in text):
        return text

    return "".join(
        character if ord(character) in char_to_glyph else MISSING_GLYPH
        for character in text
    )
