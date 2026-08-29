"""Split one PDF into several, by hand-written ranges or from its outline."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

from ...core.documents import open_pdf
from ...core.naming import sanitize_filename
from ...core.outline import outline_to_splits, read_outline
from ...core.pages import SplitDefinition, split_pdf
from ..widgets import PathChooser
from .base import Tab


class SplitDefinitionDialog(simpledialog.Dialog):
    """Asks for one split's filename and page range."""

    def __init__(
        self, parent: tk.Misc, title: str, initial: SplitDefinition | None = None
    ) -> None:
        self._initial = initial
        self.result: SplitDefinition | None = None
        super().__init__(parent, title)

    def body(self, master: tk.Misc) -> tk.Widget:
        ttk.Label(master, text="Nome do arquivo (sem .pdf):").grid(
            row=0, column=0, sticky=tk.W, padx=5, pady=(5, 2))
        self._name = ttk.Entry(master, width=46)
        self._name.grid(row=1, column=0, sticky=tk.EW, padx=5, pady=(0, 8))

        ttk.Label(master, text="Intervalo de páginas (ex: 1-10, 15):").grid(
            row=2, column=0, sticky=tk.W, padx=5, pady=(0, 2))
        self._pages = ttk.Entry(master, width=46)
        self._pages.grid(row=3, column=0, sticky=tk.EW, padx=5, pady=(0, 5))

        if self._initial is not None:
            self._name.insert(0, self._initial.name)
            self._pages.insert(0, self._initial.pages)

        return self._name

    def validate(self) -> bool:
        if not self._name.get().strip():
            messagebox.showwarning(
                "Campo obrigatório", "Informe o nome do arquivo.", parent=self)
            return False
        if not self._pages.get().strip():
            messagebox.showwarning(
                "Campo obrigatório", "Informe o intervalo de páginas.", parent=self)
            return False
        return True

    def apply(self) -> None:
        typed = self._name.get().strip()
        safe = sanitize_filename(typed)
        if safe != typed:
            # The original silently rewrote the name; saying so avoids the user
            # hunting for a file that was never created under the name they typed.
            messagebox.showinfo(
                "Nome ajustado",
                f"O nome foi ajustado para ser válido como arquivo:\n\n{safe}",
                parent=self.master,
            )
        self.result = SplitDefinition(name=safe, pages=self._pages.get().strip())


class SplitTab(Tab):
    title = "Dividir PDF"
    heading = "Dividir PDF em Vários Arquivos"

    def build(self) -> None:
        settings = self.context.settings
        self.source = tk.StringVar()
        self.output_folder = tk.StringVar(value=settings.last_output_dir)
        self.import_level = tk.IntVar(value=0)
        self.definitions: list[SplitDefinition] = []

        PathChooser(
            self,
            label="Arquivo PDF de Origem",
            variable=self.source,
            mode="open_file",
            dialog_title="Selecionar PDF para dividir",
            on_change=self._on_source_chosen,
        ).pack(fill=tk.X, pady=5)

        table_frame = ttk.LabelFrame(self, text="Definições de Divisão")
        table_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        self.tree = ttk.Treeview(
            table_frame, columns=("name", "pages"), show="headings", height=8,
            selectmode="browse")
        self.tree.heading("name", text="Nome do Arquivo de Saída")
        self.tree.heading("pages", text="Intervalo de Páginas")
        self.tree.column("name", width=420, anchor=tk.W)
        self.tree.column("pages", width=170, anchor=tk.W)
        self.tree.bind("<Double-1>", lambda _event: self.edit_definition())

        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        controls = ttk.Frame(self)
        controls.pack(fill=tk.X, pady=5)
        ttk.Button(controls, text="Adicionar...", command=self.add_definition).pack(
            side=tk.LEFT, padx=2)
        ttk.Button(controls, text="Editar...", command=self.edit_definition).pack(
            side=tk.LEFT, padx=2)
        ttk.Button(controls, text="Remover", command=self.remove_definition).pack(
            side=tk.LEFT, padx=2)
        ttk.Button(controls, text="Limpar Tudo", command=self.clear_definitions).pack(
            side=tk.LEFT, padx=2)

        import_frame = ttk.LabelFrame(self, text="Importar do Sumário (bookmarks)")
        import_frame.pack(fill=tk.X, pady=5)
        ttk.Button(import_frame, text="Importar", command=self.import_outline).pack(
            side=tk.LEFT, padx=(0, 10))
        ttk.Label(import_frame, text="Até o nível (0 = todos):").pack(side=tk.LEFT)
        ttk.Spinbox(
            import_frame, from_=0, to=10, width=4, textvariable=self.import_level,
            state="readonly",
        ).pack(side=tk.LEFT, padx=5)

        PathChooser(
            self,
            label="Pasta de Saída",
            variable=self.output_folder,
            mode="directory",
            dialog_title="Selecionar pasta para os arquivos divididos",
            on_change=settings.remember_output,
        ).pack(fill=tk.X, pady=5)

        self.add_primary_button("Dividir PDF", self.execute)

    # -- source -------------------------------------------------------------

    def _on_source_chosen(self, path: Path) -> None:
        if self.unlock(path):
            self.show_page_count(path)

    # -- definition table ---------------------------------------------------

    def _selected_index(self) -> int | None:
        """The highlighted row, or None.

        Uses ``selection()`` rather than ``focus()``: the two can disagree after a
        click followed by arrow keys, and acting on the focused row would edit
        something other than what the user sees highlighted.
        """
        selection = self.tree.selection()
        if not selection:
            return None
        return self.tree.index(selection[0])

    def _refresh(self) -> None:
        self.tree.delete(*self.tree.get_children())
        for definition in self.definitions:
            self.tree.insert("", tk.END, values=(definition.name, definition.pages))
        self.context.set_status(f"{len(self.definitions)} divisão(ões) definida(s).")

    def add_definition(self) -> None:
        dialog = SplitDefinitionDialog(self.context.root, "Adicionar Divisão")
        if dialog.result is not None:
            self.definitions.append(dialog.result)
            self._refresh()

    def edit_definition(self) -> None:
        index = self._selected_index()
        if index is None:
            messagebox.showinfo("Nenhuma seleção", "Selecione uma divisão para editar.",
                                parent=self.context.root)
            return

        dialog = SplitDefinitionDialog(
            self.context.root, "Editar Divisão", self.definitions[index])
        if dialog.result is not None:
            self.definitions[index] = dialog.result
            self._refresh()

    def remove_definition(self) -> None:
        index = self._selected_index()
        if index is None:
            messagebox.showinfo("Nenhuma seleção", "Selecione uma divisão para remover.",
                                parent=self.context.root)
            return
        del self.definitions[index]
        self._refresh()

    def clear_definitions(self) -> None:
        if not self.definitions:
            return
        if self._confirm_discard():
            self.definitions.clear()
            self._refresh()

    def _confirm_discard(self) -> bool:
        return messagebox.askyesno(
            "Descartar definições",
            f"Isso apaga as {len(self.definitions)} divisão(ões) da lista. Continuar?",
            parent=self.context.root,
        )

    # -- outline import -----------------------------------------------------

    def import_outline(self) -> None:
        source = self.source.get()
        if not source:
            messagebox.showinfo("Selecione um PDF", "Escolha primeiro o arquivo de origem.",
                                parent=self.context.root)
            return

        # Importing replaces the table, so anything already there is confirmed
        # first — the original discarded hand-built ranges without asking.
        if self.definitions and not self._confirm_discard():
            return

        level = self.import_level.get()
        password = self.context.passwords.get(source)

        def operation(reporter):
            reporter.report("Lendo sumário", 0, 1)
            with open_pdf(source, password) as reader:
                bookmarks = read_outline(reader, max_level=level)
                return outline_to_splits(bookmarks, len(reader.pages))

        def apply(definitions: list[SplitDefinition]) -> None:
            self.definitions = definitions
            self._refresh()

        self.context.run(
            operation,
            on_result=apply,
            describe_success=lambda definitions: (
                f"{len(definitions)} divisão(ões) importada(s) do sumário."
                if definitions
                else (
                    "Este PDF não tem bookmarks utilizáveis para o nível escolhido.\n\n"
                    "Tente o nível 0 (todos) ou defina os intervalos manualmente."
                )
            ),
            title="Importar do Sumário",
        )

    # -- run ----------------------------------------------------------------

    def execute(self) -> None:
        source = self.source.get()
        folder = self.output_folder.get()
        definitions = list(self.definitions)
        password = self.context.passwords.get(source) if source else None

        self.context.run(
            lambda reporter: split_pdf(
                source, folder, definitions, password=password, reporter=reporter
            ),
            describe_success=lambda paths: (
                f"{len(paths)} arquivo(s) criado(s) em:\n{folder}"
            ),
            title="Dividir PDF",
        )
