"""Insert another PDF's pages, or blank pages, into a document."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk

from ...core.documents import page_count
from ...core.errors import PdfManagerError
from ...core.pages import insert_pages
from ..widgets import PathChooser
from .base import Tab


class InsertTab(Tab):
    title = "Inserir Páginas"
    heading = "Inserir Páginas"

    def build(self) -> None:
        settings = self.context.settings
        self.target = tk.StringVar()
        self.source = tk.StringVar()
        self.mode = tk.StringVar(value="pdf")
        self.position = tk.IntVar(value=0)
        self.blank_count = tk.IntVar(value=1)
        self.output = tk.StringVar(value=settings.output_path("PDF_com_Paginas_Inseridas.pdf"))

        PathChooser(
            self,
            label="PDF de Destino",
            variable=self.target,
            mode="open_file",
            dialog_title="Selecionar PDF de destino",
            on_change=self._on_target_chosen,
        ).pack(fill=tk.X, pady=5)

        source_frame = ttk.LabelFrame(self, text="Páginas a Inserir")
        source_frame.pack(fill=tk.X, pady=5)

        ttk.Radiobutton(source_frame, text="Páginas de outro PDF", value="pdf",
                        variable=self.mode, command=self._sync_mode).pack(anchor=tk.W)
        self._source_chooser = PathChooser(
            source_frame,
            label="PDF de Origem",
            variable=self.source,
            mode="open_file",
            dialog_title="Selecionar PDF de origem",
            on_change=self._on_source_chosen,
        )
        self._source_chooser.pack(fill=tk.X, padx=(20, 0), pady=(0, 5))

        ttk.Radiobutton(source_frame, text="Páginas em branco", value="blank",
                        variable=self.mode, command=self._sync_mode).pack(anchor=tk.W)
        blank_row = ttk.Frame(source_frame)
        blank_row.pack(fill=tk.X, padx=(20, 0), pady=(2, 5))
        ttk.Label(blank_row, text="Quantidade:").pack(side=tk.LEFT, padx=(0, 5))
        self._blank_spin = ttk.Spinbox(blank_row, from_=1, to=100, width=5,
                                       textvariable=self.blank_count, state="readonly")
        self._blank_spin.pack(side=tk.LEFT)
        ttk.Label(blank_row, text="(o tamanho copia o da página vizinha)",
                  style="Hint.TLabel").pack(side=tk.LEFT, padx=8)

        position_frame = ttk.LabelFrame(self, text="Posição")
        position_frame.pack(fill=tk.X, pady=5)
        ttk.Label(position_frame, text="Inserir após a página:").pack(side=tk.LEFT, padx=(0, 8))
        self._position_spin = ttk.Spinbox(position_frame, from_=0, to=9999, width=6,
                                          textvariable=self.position, state="readonly")
        self._position_spin.pack(side=tk.LEFT)
        ttk.Label(position_frame, text="(0 insere no início do documento)",
                  style="Hint.TLabel").pack(side=tk.LEFT, padx=10)

        PathChooser(
            self,
            label="Arquivo de Saída",
            variable=self.output,
            mode="save_file",
            dialog_title="Salvar PDF resultante como",
            default_name="PDF_com_Paginas_Inseridas.pdf",
            on_change=settings.remember_output,
        ).pack(fill=tk.X, pady=5)

        self.add_primary_button("Inserir Páginas", self.execute)
        self._sync_mode()

    def _sync_mode(self) -> None:
        """Enable only the controls belonging to the selected insertion mode."""
        inserting_pdf = self.mode.get() == "pdf"
        for child in self._source_chooser.winfo_children():
            child.configure(state="normal" if inserting_pdf else "disabled")
        self._blank_spin.configure(state="readonly" if not inserting_pdf else "disabled")

    def _on_target_chosen(self, path: Path) -> None:
        if not self.unlock(path):
            return
        try:
            total = page_count(path, self.context.passwords.get(path))
        except PdfManagerError as error:
            self.context.set_status(str(error))
            return

        # Bound the spinbox to the document so an out-of-range position cannot be
        # dialled in at all.
        self._position_spin.configure(to=total)
        if self.position.get() > total:
            self.position.set(total)
        self.context.set_status(f"{path.name} — {total} página(s).")

    def _on_source_chosen(self, path: Path) -> None:
        if self.unlock(path):
            self.show_page_count(path)

    def execute(self) -> None:
        target = self.target.get()
        output = self.output.get()
        position = self.position.get()
        inserting_pdf = self.mode.get() == "pdf"
        source = self.source.get() if inserting_pdf else None
        blank_count = self.blank_count.get()
        vault = self.context.passwords

        self.context.run(
            lambda reporter: insert_pages(
                target,
                output,
                position,
                source=source,
                blank_pages=blank_count,
                target_password=vault.get(target) if target else None,
                source_password=vault.get(source) if source else None,
                reporter=reporter,
            ),
            describe_success=lambda path: f"Páginas inseridas em:\n{path}",
            title="Inserir Páginas",
        )
