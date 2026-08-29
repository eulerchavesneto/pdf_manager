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
        ttk.Label(master, text="File name (without .pdf):").grid(
            row=0, column=0, sticky=tk.W, padx=5, pady=(5, 2))
        self._name = ttk.Entry(master, width=46)
        self._name.grid(row=1, column=0, sticky=tk.EW, padx=5, pady=(0, 8))

        ttk.Label(master, text="Page range (e.g. 1-10, 15):").grid(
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
                "Required field", "Enter the file name.", parent=self)
            return False
        if not self._pages.get().strip():
            messagebox.showwarning(
                "Required field", "Enter the page range.", parent=self)
            return False
        return True

    def apply(self) -> None:
        typed = self._name.get().strip()
        safe = sanitize_filename(typed)
        if safe != typed:
            # The original silently rewrote the name; saying so avoids the user
            # hunting for a file that was never created under the name they typed.
            messagebox.showinfo(
                "Name adjusted",
                f"The name was adjusted to be valid as a file name:\n\n{safe}",
                parent=self.master,
            )
        self.result = SplitDefinition(name=safe, pages=self._pages.get().strip())


class SplitTab(Tab):
    title = "Split PDF"
    heading = "Split PDF into Several Files"

    def build(self) -> None:
        settings = self.context.settings
        self.source = tk.StringVar()
        self.output_folder = tk.StringVar(value=settings.last_output_dir)
        self.import_level = tk.IntVar(value=0)
        self.definitions: list[SplitDefinition] = []

        PathChooser(
            self,
            label="Source PDF",
            variable=self.source,
            mode="open_file",
            dialog_title="Select the PDF to split",
            on_change=self._on_source_chosen,
        ).pack(fill=tk.X, pady=5)

        table_frame = ttk.LabelFrame(self, text="Split definitions")
        table_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        self.tree = ttk.Treeview(
            table_frame, columns=("name", "pages"), show="headings", height=8,
            selectmode="browse")
        self.tree.heading("name", text="Output file name")
        self.tree.heading("pages", text="Page range")
        self.tree.column("name", width=420, anchor=tk.W)
        self.tree.column("pages", width=170, anchor=tk.W)
        self.tree.bind("<Double-1>", lambda _event: self.edit_definition())

        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        controls = ttk.Frame(self)
        controls.pack(fill=tk.X, pady=5)
        ttk.Button(controls, text="Add...", command=self.add_definition).pack(
            side=tk.LEFT, padx=2)
        ttk.Button(controls, text="Edit...", command=self.edit_definition).pack(
            side=tk.LEFT, padx=2)
        ttk.Button(controls, text="Remove", command=self.remove_definition).pack(
            side=tk.LEFT, padx=2)
        ttk.Button(controls, text="Clear All", command=self.clear_definitions).pack(
            side=tk.LEFT, padx=2)

        import_frame = ttk.LabelFrame(self, text="Import from outline (bookmarks)")
        import_frame.pack(fill=tk.X, pady=5)
        ttk.Button(import_frame, text="Import", command=self.import_outline).pack(
            side=tk.LEFT, padx=(0, 10))
        ttk.Label(import_frame, text="Up to level (0 = all):").pack(side=tk.LEFT)
        ttk.Spinbox(
            import_frame, from_=0, to=10, width=4, textvariable=self.import_level,
            state="readonly",
        ).pack(side=tk.LEFT, padx=5)

        PathChooser(
            self,
            label="Output folder",
            variable=self.output_folder,
            mode="directory",
            dialog_title="Select the folder for the split files",
            on_change=settings.remember_output,
        ).pack(fill=tk.X, pady=5)

        self.add_primary_button("Split PDF", self.execute)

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
        self.context.set_status(f"{len(self.definitions)} split(s) defined.")

    def add_definition(self) -> None:
        dialog = SplitDefinitionDialog(self.context.root, "Add Split")
        if dialog.result is not None:
            self.definitions.append(dialog.result)
            self._refresh()

    def edit_definition(self) -> None:
        index = self._selected_index()
        if index is None:
            messagebox.showinfo("Nothing selected", "Select a split to edit.",
                                parent=self.context.root)
            return

        dialog = SplitDefinitionDialog(
            self.context.root, "Edit Split", self.definitions[index])
        if dialog.result is not None:
            self.definitions[index] = dialog.result
            self._refresh()

    def remove_definition(self) -> None:
        index = self._selected_index()
        if index is None:
            messagebox.showinfo("Nothing selected", "Select a split to remove.",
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
            "Discard definitions",
            f"This clears the {len(self.definitions)} split(s) in the list. Continue?",
            parent=self.context.root,
        )

    # -- outline import -----------------------------------------------------

    def import_outline(self) -> None:
        source = self.source.get()
        if not source:
            messagebox.showinfo("Select a PDF", "Choose the source file first.",
                                parent=self.context.root)
            return

        # Importing replaces the table, so anything already there is confirmed
        # first — the original discarded hand-built ranges without asking.
        if self.definitions and not self._confirm_discard():
            return

        level = self.import_level.get()
        password = self.context.passwords.get(source)

        def operation(reporter):
            reporter.report("Reading the outline", 0, 1)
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
                f"{len(definitions)} split(s) imported from the outline."
                if definitions
                else (
                    "This PDF has no usable bookmarks at the chosen level.\n\n"
                    "Try level 0 (all), or define the ranges by hand."
                )
            ),
            title="Import from Outline",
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
                f"{len(paths)} file(s) created in:\n{folder}"
            ),
            title="Split PDF",
        )
