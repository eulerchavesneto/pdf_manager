"""Export a PDF as images, a Word document, or HTML."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk

from ...core.convert import OutputFormat, convert_pdf
from ..widgets import PathChooser
from .base import Tab

DPI_CHOICES = (72, 150, 300, 600)

FORMAT_LABELS = {
    OutputFormat.JPG: "JPG",
    OutputFormat.PNG: "PNG",
    OutputFormat.DOCX: "DOCX",
    OutputFormat.HTML: "HTML",
}


class ConvertTab(Tab):
    title = "Convert PDF"
    heading = "Convert PDF"

    def build(self) -> None:
        settings = self.context.settings
        self.source = tk.StringVar()
        self.output_folder = tk.StringVar(value=settings.last_output_dir)
        self.output_format = tk.StringVar(value=OutputFormat.JPG.value)
        self.dpi = tk.IntVar(value=300)

        PathChooser(
            self,
            label="Source PDF",
            variable=self.source,
            mode="open_file",
            dialog_title="Select the PDF to convert",
            on_change=self._on_source_chosen,
        ).pack(fill=tk.X, pady=5)

        options = ttk.LabelFrame(self, text="Conversion options")
        options.pack(fill=tk.X, pady=5)

        format_row = ttk.Frame(options)
        format_row.pack(fill=tk.X, pady=4)
        ttk.Label(format_row, text="Format:", width=22).pack(side=tk.LEFT)
        for fmt, label in FORMAT_LABELS.items():
            ttk.Radiobutton(
                format_row, text=label, value=fmt.value, variable=self.output_format,
                command=self._sync_dpi_state,
            ).pack(side=tk.LEFT, padx=5)

        dpi_row = ttk.Frame(options)
        dpi_row.pack(fill=tk.X, pady=4)
        ttk.Label(dpi_row, text="Resolution (DPI):", width=22).pack(side=tk.LEFT)
        self._dpi_buttons = [
            ttk.Radiobutton(dpi_row, text=str(value), value=value, variable=self.dpi)
            for value in DPI_CHOICES
        ]
        for button in self._dpi_buttons:
            button.pack(side=tk.LEFT, padx=5)

        self._dpi_hint = ttk.Label(
            options,
            text="Resolution applies to JPG and PNG only. DOCX and HTML export extracted text.",
            style="Hint.TLabel",
        )
        self._dpi_hint.pack(anchor=tk.W, pady=(2, 0))

        PathChooser(
            self,
            label="Output folder",
            variable=self.output_folder,
            mode="directory",
            dialog_title="Select the folder for converted files",
            on_change=settings.remember_output,
        ).pack(fill=tk.X, pady=5)

        self.add_primary_button("Convert PDF", self.execute)
        self._sync_dpi_state()

    def _sync_dpi_state(self) -> None:
        """Grey out the DPI choice for the text-based formats it cannot affect."""
        image = OutputFormat(self.output_format.get()).is_image
        for button in self._dpi_buttons:
            button.state(["!disabled"] if image else ["disabled"])

    def _on_source_chosen(self, path: Path) -> None:
        if self.unlock(path):
            self.show_page_count(path)

    def execute(self) -> None:
        source = self.source.get()
        folder = self.output_folder.get()
        fmt = self.output_format.get()
        dpi = self.dpi.get()
        password = self.context.passwords.get(source) if source else None

        self.context.run(
            lambda reporter: convert_pdf(
                source, folder, fmt, dpi=dpi, password=password, reporter=reporter
            ),
            describe_success=lambda paths: f"{len(paths)} file(s) created in:\n{folder}",
            title="Convert PDF",
        )
