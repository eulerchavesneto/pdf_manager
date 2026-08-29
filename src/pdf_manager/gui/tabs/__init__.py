"""The notebook pages, in the order the window presents them."""

from __future__ import annotations

from .base import Tab
from .convert import ConvertTab
from .cut import CutTab
from .insert import InsertTab
from .join import JoinTab
from .reorder import ReorderTab
from .split import SplitTab
from .text import TextTab

#: Instantiated left to right by :class:`~pdf_manager.gui.app.Application`.
TAB_CLASSES: tuple[type[Tab], ...] = (
    JoinTab,
    CutTab,
    SplitTab,
    ReorderTab,
    ConvertTab,
    TextTab,
    InsertTab,
)

__all__ = [
    "TAB_CLASSES",
    "ConvertTab",
    "CutTab",
    "InsertTab",
    "JoinTab",
    "ReorderTab",
    "SplitTab",
    "Tab",
    "TextTab",
]
