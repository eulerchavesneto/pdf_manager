"""Convert plain-text files into PDFs, separately or as one document."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from ...core.fonts import FAMILY_LABELS
from ...core.text_to_pdf import (
    PAGE_SIZES,
    TextStyle,
    text_files_to_pdfs,
    text_files_to_single_pdf,
)
from ..widgets import TXT_FILETYPES, PathChooser, ReorderableList
from .base import Tab

DEFAULT_OUTPUT = "CombinedText.pdf"


class TextTab(Tab):
    title = "Text to PDF"
    heading = "Text to PDF"

    def build(self) -> None:
        settings = self.context.settings
        self.combine = tk.BooleanVar(value=False)
        self.family = tk.StringVar(value="sans")
        self.font_size = tk.IntVar(value=12)
        self.page_size = tk.StringVar(value="letter")
        self.output_folder = tk.StringVar(value=settings.last_output_dir)
        self.output_file = tk.StringVar(value=settings.output_path(DEFAULT_OUTPUT))

        files_frame = ttk.LabelFrame(self, text="Text files")
        files_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        ttk.Button(files_frame, text="Add TXT files...", command=self.add_files).pack(
            anchor=tk.W, pady=(0, 5))
        self.files = ReorderableList(files_frame, height=8, on_change=self._update_count)
        self.files.pack(fill=tk.BOTH, expand=True)

        options = ttk.LabelFrame(self, text="Formatting")
        options.pack(fill=tk.X, pady=5)

        font_row = ttk.Frame(options)
        font_row.pack(fill=tk.X, pady=3)
        ttk.Label(font_row, text="Font:", width=18).pack(side=tk.LEFT)
        for family, label in FAMILY_LABELS.items():
            ttk.Radiobutton(font_row, text=label, value=family, variable=self.family).pack(
                side=tk.LEFT, padx=5)
        ttk.Label(font_row, text="Size:").pack(side=tk.LEFT, padx=(20, 5))
        ttk.Spinbox(font_row, from_=6, to=72, width=5, textvariable=self.font_size,
                    state="readonly").pack(side=tk.LEFT)

        page_row = ttk.Frame(options)
        page_row.pack(fill=tk.X, pady=3)
        ttk.Label(page_row, text="Page size:", width=18).pack(side=tk.LEFT)
        for size in PAGE_SIZES:
            ttk.Radiobutton(page_row, text=size.upper(), value=size,
                            variable=self.page_size).pack(side=tk.LEFT, padx=5)

        mode = ttk.LabelFrame(self, text="Output mode")
        mode.pack(fill=tk.X, pady=5)
        ttk.Radiobutton(mode, text="One PDF per text file", value=False, variable=self.combine,
                        command=self._sync_output_mode).pack(anchor=tk.W)
        ttk.Radiobutton(mode, text="Combine all into a single PDF", value=True,
                        variable=self.combine, command=self._sync_output_mode).pack(anchor=tk.W)

        # Both destinations live in one container so swapping between them cannot
        # push the action button off the bottom of the tab.
        self._output_container = ttk.Frame(self)
        self._output_container.pack(fill=tk.X, pady=5)
        self._folder_chooser = PathChooser(
            self._output_container,
            label="Output folder",
            variable=self.output_folder,
            mode="directory",
            dialog_title="Select the folder for the PDFs",
            on_change=settings.remember_output,
        )
        self._file_chooser = PathChooser(
            self._output_container,
            label="Combined PDF file",
            variable=self.output_file,
            mode="save_file",
            dialog_title="Save combined PDF as",
            default_name=DEFAULT_OUTPUT,
            on_change=settings.remember_output,
        )

        self.add_primary_button("Convert to PDF", self.execute)
        self._sync_output_mode()

    def _sync_output_mode(self) -> None:
        if self.combine.get():
            self._folder_chooser.pack_forget()
            self._file_chooser.pack(fill=tk.X)
        else:
            self._file_chooser.pack_forget()
            self._folder_chooser.pack(fill=tk.X)

    def add_files(self) -> None:
        chosen = filedialog.askopenfilenames(
            title="Select text files",
            filetypes=TXT_FILETYPES,
            initialdir=self.context.settings.last_input_dir,
        )
        added = 0
        for path in chosen:
            if self.files.append(path, Path(path).name):
                self.context.settings.remember_input(path)
                added += 1
        if added:
            self.context.set_status(f"{added} file(s) added.")

    def _update_count(self) -> None:
        self.context.set_status(f"{len(self.files)} text file(s) in the list.")

    def execute(self) -> None:
        inputs = self.files.values
        style = TextStyle(
            family=self.family.get(),
            size=self.font_size.get(),
            page_size=self.page_size.get(),
        )

        if self.combine.get():
            output = self.output_file.get()
            self.context.run(
                lambda reporter: text_files_to_single_pdf(
                    inputs, output, style=style, reporter=reporter),
                describe_success=lambda path: (
                    f"{len(inputs)} file(s) combined into:\n{path}"),
                title="Text to PDF",
            )
        else:
            folder = self.output_folder.get()
            self.context.run(
                lambda reporter: text_files_to_pdfs(
                    inputs, folder, style=style, reporter=reporter),
                describe_success=lambda paths: f"{len(paths)} PDF(s) created in:\n{folder}",
                title="Text to PDF",
            )
