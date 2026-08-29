"""Reorder, reverse, or de-interleave the pages of a single PDF."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk

from ...core.documents import page_count
from ...core.errors import PdfManagerError
from ...core.pages import reorder_pages
from ..widgets import PathChooser, ReorderableList
from .base import Tab

DEFAULT_OUTPUT = "Reordered.pdf"


class ReorderTab(Tab):
    title = "Reorder Pages"
    heading = "Reorder Pages"

    def build(self) -> None:
        settings = self.context.settings
        self.source = tk.StringVar()
        self.output = tk.StringVar(value=settings.output_path(DEFAULT_OUTPUT))

        PathChooser(
            self,
            label="Source PDF",
            variable=self.source,
            mode="open_file",
            dialog_title="Select the PDF to reorder",
            on_change=self._on_source_chosen,
        ).pack(fill=tk.X, pady=5)

        pages_frame = ttk.LabelFrame(self, text="Page order")
        pages_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        ttk.Label(
            pages_frame,
            text="Select a page and use the buttons to move it.",
            style="Hint.TLabel",
        ).pack(anchor=tk.W, pady=(0, 4))

        self.pages = ReorderableList(
            pages_frame,
            allow_remove=False,
            allow_clear=False,
            extra_buttons=(
                ("Reverse", self.reverse),
                ("Split Odd/Even", self.deinterleave),
                ("Restore Original", self.restore),
            ),
        )
        self.pages.pack(fill=tk.BOTH, expand=True)

        PathChooser(
            self,
            label="Output file",
            variable=self.output,
            mode="save_file",
            dialog_title="Save reordered PDF as",
            default_name=DEFAULT_OUTPUT,
            on_change=settings.remember_output,
        ).pack(fill=tk.X, pady=5)

        self.add_primary_button("Apply New Order", self.execute)

    # -- loading ------------------------------------------------------------

    def _on_source_chosen(self, path: Path) -> None:
        if not self.unlock(path):
            return
        self.load_pages(path)

    def load_pages(self, path: str | Path) -> None:
        """Fill the list with one row per page of the chosen document."""
        try:
            total = page_count(path, self.context.passwords.get(path))
        except PdfManagerError as error:
            self.pages.clear()
            self.context.set_status(str(error))
            return

        self._apply_order(list(range(total)))
        self.context.set_status(f"{Path(path).name} — {total} page(s) loaded.")

    def _apply_order(self, order: list[int]) -> None:
        self.pages.replace([(index, f"Page {index + 1}") for index in order])

    # -- rearrangements -----------------------------------------------------

    def reverse(self) -> None:
        if not len(self.pages):
            return
        self._apply_order(list(reversed(self.pages.values)))
        self.context.set_status("Order reversed.")

    def deinterleave(self) -> None:
        """Split the current sequence into its odd and even positions.

        This undoes an interleaved duplex scan: with pages currently running
        front, back, front, back..., it groups every front first and every back
        after them.
        """
        if not len(self.pages):
            return
        current = self.pages.values
        self._apply_order(current[0::2] + current[1::2])
        self.context.set_status("Pages split: odd positions first, then even.")

    def restore(self) -> None:
        if not len(self.pages):
            return
        self._apply_order(sorted(self.pages.values))
        self.context.set_status("Original order restored.")

    # -- run ----------------------------------------------------------------

    def execute(self) -> None:
        source = self.source.get()
        output = self.output.get()
        order = self.pages.values
        password = self.context.passwords.get(source) if source else None

        self.context.run(
            lambda reporter: reorder_pages(
                source, output, order, password=password, reporter=reporter
            ),
            describe_success=lambda path: f"{len(order)} pages written to:\n{path}",
            title="Reorder Pages",
        )
