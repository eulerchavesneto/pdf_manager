"""Merge several PDFs into one, optionally interleaving their pages."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from ...core.merge import merge_pdfs
from ..widgets import PDF_FILETYPES, PathChooser, ReorderableList
from .base import Tab


class JoinTab(Tab):
    title = "Juntar PDFs"
    heading = "Juntar PDFs"

    def build(self) -> None:
        settings = self.context.settings
        self.output = tk.StringVar(value=settings.output_path("PDFs_Combinados.pdf"))
        self.interleave = tk.BooleanVar(value=False)

        files_frame = ttk.LabelFrame(self, text="Arquivos PDF (a ordem define o resultado)")
        files_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        ttk.Button(files_frame, text="Adicionar PDFs...", command=self.add_files).pack(
            anchor=tk.W, pady=(0, 5))
        self.files = ReorderableList(files_frame, on_change=self._update_count)
        self.files.pack(fill=tk.BOTH, expand=True)

        options = ttk.LabelFrame(self, text="Opções de Mesclagem")
        options.pack(fill=tk.X, pady=5)
        ttk.Checkbutton(
            options,
            text="Intercalar páginas (pág. 1 de cada arquivo, depois pág. 2 de cada...)",
            variable=self.interleave,
        ).pack(anchor=tk.W)
        ttk.Label(
            options,
            text="Útil para remontar uma digitalização frente e verso feita em duas passadas.",
            style="Hint.TLabel",
        ).pack(anchor=tk.W, padx=(20, 0))

        PathChooser(
            self,
            label="Arquivo de Saída",
            variable=self.output,
            mode="save_file",
            dialog_title="Salvar PDF combinado como",
            default_name="PDFs_Combinados.pdf",
            on_change=settings.remember_output,
        ).pack(fill=tk.X, pady=5)

        self.add_primary_button("Juntar PDFs", self.execute)

    def add_files(self) -> None:
        chosen = filedialog.askopenfilenames(
            title="Selecionar arquivos PDF",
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
            self.context.set_status(f"{added} arquivo(s) adicionado(s).")

    def _update_count(self) -> None:
        self.context.set_status(f"{len(self.files)} arquivo(s) na lista.")

    def execute(self) -> None:
        inputs = self.files.values
        output = self.output.get()
        interleave = self.interleave.get()
        passwords = self.context.passwords.as_map(inputs)

        self.context.run(
            lambda reporter: merge_pdfs(
                inputs, output, interleave=interleave, passwords=passwords, reporter=reporter
            ),
            describe_success=lambda path: f"{len(inputs)} arquivos unidos em:\n{path}",
            title="Juntar PDFs",
        )
