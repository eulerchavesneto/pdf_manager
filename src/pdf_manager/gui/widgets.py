"""Reusable widgets shared by the tabs.

The original file grew three nearly identical "build a labelled path row"
functions and eight one-line file-picker methods. Both collapse into the two
widgets here, which every tab composes instead of restating the layout.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from tkinter import filedialog, ttk
from typing import Any, ClassVar, Literal

PathMode = Literal["open_file", "save_file", "directory"]

PDF_FILETYPES = [("Arquivos PDF", "*.pdf"), ("Todos os arquivos", "*.*")]
TXT_FILETYPES = [("Arquivos de Texto", "*.txt"), ("Todos os arquivos", "*.*")]


class PathChooser(ttk.LabelFrame):
    """A labelled entry plus a browse button, bound to a :class:`tk.StringVar`."""

    _BUTTON_TEXT: ClassVar[dict[PathMode, str]] = {
        "open_file": "Selecionar Arquivo...",
        "save_file": "Salvar Como...",
        "directory": "Selecionar Pasta...",
    }

    def __init__(
        self,
        parent: tk.Misc,
        *,
        label: str,
        variable: tk.StringVar,
        mode: PathMode,
        dialog_title: str,
        filetypes: Sequence[tuple[str, str]] | None = None,
        default_name: str = "",
        on_change: Callable[[Path], None] | None = None,
    ) -> None:
        super().__init__(parent, text=label)
        self.variable = variable
        self._mode = mode
        self._dialog_title = dialog_title
        self._filetypes = list(filetypes or PDF_FILETYPES)
        self._default_name = default_name
        self._on_change = on_change

        entry = ttk.Entry(self, textvariable=variable)
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        ttk.Button(self, text=self._BUTTON_TEXT[mode], command=self.browse).pack(side=tk.RIGHT)

    def browse(self) -> None:
        """Open the platform dialog and store the chosen path."""
        chosen = self._ask()
        if not chosen:
            return

        self.variable.set(chosen)
        if self._on_change is not None:
            self._on_change(Path(chosen))

    def _ask(self) -> str:
        current = Path(self.variable.get()).expanduser() if self.variable.get() else None
        initial_dir = str(current.parent) if current and current.parent.is_dir() else None

        if self._mode == "directory":
            return filedialog.askdirectory(title=self._dialog_title, initialdir=initial_dir)
        if self._mode == "open_file":
            return filedialog.askopenfilename(
                title=self._dialog_title, filetypes=self._filetypes, initialdir=initial_dir
            )
        return filedialog.asksaveasfilename(
            title=self._dialog_title,
            filetypes=self._filetypes,
            initialfile=self._default_name or (current.name if current else ""),
            initialdir=initial_dir,
            defaultextension=".pdf",
        )


class ReorderableList(ttk.Frame):
    """A listbox whose visible order mirrors an underlying list of values.

    Each row pairs a display label with an opaque value — a file path for the
    merge tabs, a page index for the reorder tab — so the tabs never have to keep
    a parallel list in step with the widget by hand.
    """

    def __init__(
        self,
        parent: tk.Misc,
        *,
        height: int = 10,
        allow_remove: bool = True,
        allow_clear: bool = True,
        on_change: Callable[[], None] | None = None,
        extra_buttons: Iterable[tuple[str, Callable[[], None]]] = (),
    ) -> None:
        super().__init__(parent)
        self._values: list[Any] = []
        self._on_change = on_change

        list_frame = ttk.Frame(self)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 5))

        self._listbox = tk.Listbox(list_frame, selectmode=tk.SINGLE, height=height,
                                   activestyle="dotbox", exportselection=False)
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self._listbox.yview)
        self._listbox.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        controls = ttk.Frame(self)
        controls.pack(fill=tk.X)
        ttk.Button(controls, text="↑ Mover para Cima", command=lambda: self.move(-1)).pack(
            side=tk.LEFT, padx=2)
        ttk.Button(controls, text="↓ Mover para Baixo", command=lambda: self.move(1)).pack(
            side=tk.LEFT, padx=2)
        if allow_remove:
            ttk.Button(controls, text="Remover", command=self.remove_selected).pack(
                side=tk.LEFT, padx=2)
        if allow_clear:
            ttk.Button(controls, text="Limpar Tudo", command=self.clear).pack(
                side=tk.LEFT, padx=2)
        for text, command in extra_buttons:
            ttk.Button(controls, text=text, command=command).pack(side=tk.LEFT, padx=2)

    @property
    def values(self) -> list[Any]:
        """The current values, in display order."""
        return list(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def append(self, value: Any, label: str) -> bool:
        """Add a row unless ``value`` is already present. Returns whether it was added."""
        if value in self._values:
            return False
        self._values.append(value)
        self._listbox.insert(tk.END, label)
        self._changed()
        return True

    def replace(self, pairs: Sequence[tuple[Any, str]]) -> None:
        """Replace every row at once."""
        self._listbox.delete(0, tk.END)
        self._values = [value for value, _ in pairs]
        for _, label in pairs:
            self._listbox.insert(tk.END, label)
        self._changed()

    def clear(self) -> None:
        self._listbox.delete(0, tk.END)
        self._values.clear()
        self._changed()

    def remove_selected(self) -> None:
        index = self.selected_index()
        if index is None:
            return
        self._listbox.delete(index)
        self._values.pop(index)
        self._changed()

    def move(self, offset: int) -> None:
        """Move the selected row by ``offset`` places, keeping it selected."""
        index = self.selected_index()
        if index is None:
            return

        target = index + offset
        if not 0 <= target < len(self._values):
            return

        self._values[index], self._values[target] = self._values[target], self._values[index]
        label = self._listbox.get(index)
        self._listbox.delete(index)
        self._listbox.insert(target, label)
        self._listbox.selection_clear(0, tk.END)
        self._listbox.selection_set(target)
        self._listbox.activate(target)
        self._listbox.see(target)
        self._changed()

    def selected_index(self) -> int | None:
        selection = self._listbox.curselection()
        return int(selection[0]) if selection else None

    def _changed(self) -> None:
        if self._on_change is not None:
            self._on_change()


def section_title(parent: tk.Misc, text: str) -> ttk.Label:
    """The heading every tab puts at the top of its page."""
    label = ttk.Label(parent, text=text, style="Title.TLabel")
    label.pack(pady=(0, 10), anchor=tk.W)
    return label
