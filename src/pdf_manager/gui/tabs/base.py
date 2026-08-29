"""Common scaffolding for the notebook tabs."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import ttk
from typing import ClassVar

from ..context import AppContext
from ..widgets import section_title


class Tab(ttk.Frame):
    """Base class for one page of the notebook.

    Subclasses implement :meth:`build`. The primary action button is registered
    through :meth:`add_primary_button` so the window can disable every tab's
    action while a background operation is running.
    """

    title: ClassVar[str] = ""
    heading: ClassVar[str] = ""

    def __init__(self, parent: tk.Misc, context: AppContext) -> None:
        super().__init__(parent, padding=12)
        self.context = context
        self._primary: ttk.Button | None = None

        if self.heading:
            section_title(self, self.heading)
        self.build()

    def build(self) -> None:  # pragma: no cover - implemented by subclasses
        raise NotImplementedError

    def add_primary_button(self, text: str, command: Callable[[], None]) -> ttk.Button:
        """Add the tab's main action button at the bottom of the page."""
        button = ttk.Button(self, text=text, command=command, style="Accent.TButton")
        button.pack(pady=(12, 0))
        self._primary = button
        return button

    def set_busy(self, busy: bool) -> None:
        """Enable or disable the action button while work is in flight."""
        if self._primary is not None:
            self._primary.state(["disabled"] if busy else ["!disabled"])

    # -- helpers shared by several tabs -------------------------------------

    def unlock(self, path: str | Path) -> bool:
        """Prompt for a password if needed; report the page count on success."""
        if not self.context.passwords.unlock(path):
            self.context.set_status(f"'{Path(path).name}' permanece bloqueado.")
            return False
        self.context.settings.remember_input(path)
        return True

    def show_page_count(self, path: str | Path) -> None:
        """Put "<file> (N páginas)" in the status bar, quietly ignoring failures."""
        from ...core.documents import page_count
        from ...core.errors import PdfManagerError

        try:
            pages = page_count(path, self.context.passwords.get(path))
        except PdfManagerError as error:
            self.context.set_status(str(error))
            return
        self.context.set_status(f"{Path(path).name} — {pages} página(s).")
