"""Extract a selection of pages into a new PDF."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk

from ...core.pages import extract_pages
from ..widgets import PathChooser
from .base import Tab

DEFAULT_OUTPUT = "Extracted.pdf"


class CutTab(Tab):
    title = "Extract Pages"
    heading = "Extract Pages"

    def build(self) -> None:
        settings = self.context.settings
        self.source = tk.StringVar()
        self.selection = tk.StringVar()
        self.output = tk.StringVar(value=settings.output_path(DEFAULT_OUTPUT))

        PathChooser(
            self,
            label="Source PDF",
            variable=self.source,
            mode="open_file",
            dialog_title="Select the PDF to extract from",
            on_change=self._on_source_chosen,
        ).pack(fill=tk.X, pady=5)

        pages_frame = ttk.LabelFrame(self, text="Pages to extract")
        pages_frame.pack(fill=tk.X, pady=5)
        ttk.Entry(pages_frame, textvariable=self.selection).pack(fill=tk.X, pady=(0, 4))
        ttk.Label(
            pages_frame,
            text=(
                "Examples: 1-5, 7, 9-12 · the order you type is kept, so 3,1 "
                "produces a PDF with page 3 before page 1."
            ),
            style="Hint.TLabel",
            wraplength=760,
            justify=tk.LEFT,
        ).pack(anchor=tk.W)

        PathChooser(
            self,
            label="Output file",
            variable=self.output,
            mode="save_file",
            dialog_title="Save extracted PDF as",
            default_name=DEFAULT_OUTPUT,
            on_change=settings.remember_output,
        ).pack(fill=tk.X, pady=5)

        self.add_primary_button("Extract Pages", self.execute)

    def _on_source_chosen(self, path: Path) -> None:
        if self.unlock(path):
            self.show_page_count(path)

    def execute(self) -> None:
        source = self.source.get()
        output = self.output.get()
        selection = self.selection.get()
        password = self.context.passwords.get(source) if source else None

        self.context.run(
            lambda reporter: extract_pages(
                source, output, selection, password=password, reporter=reporter
            ),
            describe_success=lambda path: f"Pages extracted to:\n{path}",
            title="Extract Pages",
        )
