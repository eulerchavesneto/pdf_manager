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


class ReorderTab(Tab):
    title = "Reorganizar PDF"
    heading = "Reorganizar Páginas"

    def build(self) -> None:
        settings = self.context.settings
        self.source = tk.StringVar()
        self.output = tk.StringVar(value=settings.output_path("PDF_Reorganizado.pdf"))

        PathChooser(
            self,
            label="Arquivo PDF de Origem",
            variable=self.source,
            mode="open_file",
            dialog_title="Selecionar PDF para reorganizar",
            on_change=self._on_source_chosen,
        ).pack(fill=tk.X, pady=5)

        pages_frame = ttk.LabelFrame(self, text="Ordem das Páginas")
        pages_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        ttk.Label(
            pages_frame,
            text="Selecione uma página e use os botões para movê-la.",
            style="Hint.TLabel",
        ).pack(anchor=tk.W, pady=(0, 4))

        self.pages = ReorderableList(
            pages_frame,
            allow_remove=False,
            allow_clear=False,
            extra_buttons=(
                ("Inverter Ordem", self.reverse),
                ("Separar Ímpares/Pares", self.deinterleave),
                ("Restaurar Original", self.restore),
            ),
        )
        self.pages.pack(fill=tk.BOTH, expand=True)

        PathChooser(
            self,
            label="Arquivo de Saída",
            variable=self.output,
            mode="save_file",
            dialog_title="Salvar PDF reorganizado como",
            default_name="PDF_Reorganizado.pdf",
            on_change=settings.remember_output,
        ).pack(fill=tk.X, pady=5)

        self.add_primary_button("Aplicar Reorganização", self.execute)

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
        self.context.set_status(f"{Path(path).name} — {total} página(s) carregada(s).")

    def _apply_order(self, order: list[int]) -> None:
        self.pages.replace([(index, f"Página {index + 1}") for index in order])

    # -- rearrangements -----------------------------------------------------

    def reverse(self) -> None:
        if not len(self.pages):
            return
        self._apply_order(list(reversed(self.pages.values)))
        self.context.set_status("Ordem invertida.")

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
        self.context.set_status("Páginas separadas: posições ímpares, depois pares.")

    def restore(self) -> None:
        if not len(self.pages):
            return
        self._apply_order(sorted(self.pages.values))
        self.context.set_status("Ordem original restaurada.")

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
            describe_success=lambda path: f"{len(order)} páginas gravadas em:\n{path}",
            title="Reorganizar PDF",
        )
