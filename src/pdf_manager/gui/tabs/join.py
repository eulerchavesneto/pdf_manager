"""Merge several PDFs into one, optionally interleaving their pages."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from ...core.merge import merge_pdfs
from ..widgets import PDF_FILETYPES, PathChooser, ReorderableList
from .base import Tab

DEFAULT_OUTPUT = "Merged.pdf"


class JoinTab(Tab):
    title = "Merge PDFs"
    heading = "Merge PDFs"

    def build(self) -> None:
        settings = self.context.settings
        self.output = tk.StringVar(value=settings.output_path(DEFAULT_OUTPUT))
        self.interleave = tk.BooleanVar(value=False)

        files_frame = ttk.LabelFrame(self, text="PDF files (this order defines the result)")
        files_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        ttk.Button(files_frame, text="Add PDFs...", command=self.add_files).pack(
            anchor=tk.W, pady=(0, 5))
        self.files = ReorderableList(files_frame, on_change=self._update_count)
        self.files.pack(fill=tk.BOTH, expand=True)

        options = ttk.LabelFrame(self, text="Merge options")
        options.pack(fill=tk.X, pady=5)
        ttk.Checkbutton(
            options,
            text="Interleave pages (page 1 of each file, then page 2 of each...)",
            variable=self.interleave,
        ).pack(anchor=tk.W)
        ttk.Label(
            options,
            text="Useful for reassembling a double-sided scan made as two passes.",
            style="Hint.TLabel",
        ).pack(anchor=tk.W, padx=(20, 0))

        PathChooser(
            self,
            label="Output file",
            variable=self.output,
            mode="save_file",
            dialog_title="Save merged PDF as",
            default_name=DEFAULT_OUTPUT,
            on_change=settings.remember_output,
        ).pack(fill=tk.X, pady=5)

        self.add_primary_button("Merge PDFs", self.execute)

    def add_files(self) -> None:
        chosen = filedialog.askopenfilenames(
            title="Select PDF files",
            filetypes=PDF_FILETYPES,
            initialdir=self.context.settings.last_input_dir,
        )
        added = 0
        for path in chosen:
            if not self.unlock(path):
                continue
            if self.files.append(path, Path(path).name):
                added += 1

        if added:
            self.context.set_status(f"{added} file(s) added.")

    def _update_count(self) -> None:
        self.context.set_status(f"{len(self.files)} file(s) in the list.")

    def execute(self) -> None:
        inputs = self.files.values
        output = self.output.get()
        interleave = self.interleave.get()
        passwords = self.context.passwords.as_map(inputs)

        self.context.run(
            lambda reporter: merge_pdfs(
                inputs, output, interleave=interleave, passwords=passwords, reporter=reporter
            ),
            describe_success=lambda path: f"{len(inputs)} files merged into:\n{path}",
            title="Merge PDFs",
        )
