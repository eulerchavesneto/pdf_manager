"""Extract a selection of pages into a new PDF."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk

from ...core.pages import extract_pages
from ..widgets import PathChooser
from .base import Tab


class CutTab(Tab):
    title = "Cortar PDF"
    heading = "Cortar PDF"

    def build(self) -> None:
        settings = self.context.settings
        self.source = tk.StringVar()
        self.selection = tk.StringVar()
        self.output = tk.StringVar(value=settings.output_path("PDF_Cortado.pdf"))

        PathChooser(
            self,
            label="Arquivo PDF de Origem",
            variable=self.source,
            mode="open_file",
            dialog_title="Selecionar PDF para cortar",
            on_change=self._on_source_chosen,
        ).pack(fill=tk.X, pady=5)

        pages_frame = ttk.LabelFrame(self, text="Páginas a Extrair")
        pages_frame.pack(fill=tk.X, pady=5)
        ttk.Entry(pages_frame, textvariable=self.selection).pack(fill=tk.X, pady=(0, 4))
        ttk.Label(
            pages_frame,
            text=(
                "Exemplos: 1-5, 7, 9-12 · a ordem digitada é respeitada, então 3,1 "
                "gera um PDF com a página 3 antes da 1."
            ),
            style="Hint.TLabel",
            wraplength=760,
            justify=tk.LEFT,
        ).pack(anchor=tk.W)

        PathChooser(
            self,
            label="Arquivo de Saída",
            variable=self.output,
            mode="save_file",
            dialog_title="Salvar PDF cortado como",
            default_name="PDF_Cortado.pdf",
            on_change=settings.remember_output,
        ).pack(fill=tk.X, pady=5)

        self.add_primary_button("Cortar PDF", self.execute)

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
            describe_success=lambda path: f"Páginas extraídas para:\n{path}",
            title="Cortar PDF",
        )
