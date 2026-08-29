"""The main window: notebook of tabs, status bar, and progress reporting."""

from __future__ import annotations

import logging
import tkinter as tk
from tkinter import messagebox, ttk

from .. import __version__
from .context import AppContext, PasswordVault
from .settings import Settings
from .tabs import TAB_CLASSES, Tab
from .worker import Progress, TaskRunner

logger = logging.getLogger(__name__)

WINDOW_TITLE = f"Gerenciador de PDFs {__version__}"
MINIMUM_SIZE = (820, 620)


class Application:
    """Owns the root window and wires the tabs to the background runner."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.settings = Settings.load()

        root.title(WINDOW_TITLE)
        root.geometry(self.settings.geometry)
        root.minsize(*MINIMUM_SIZE)
        root.protocol("WM_DELETE_WINDOW", self.close)

        self._configure_styles()

        self.status = tk.StringVar(value="Pronto.")
        self._build_status_bar()

        self.runner = TaskRunner(
            root,
            on_progress=self._on_progress,
            on_state_change=self._on_busy_changed,
        )
        self.context = AppContext(
            root=root,
            settings=self.settings,
            passwords=PasswordVault(root),
            runner=self.runner,
            set_status=self.set_status,
        )

        self.tabs: list[Tab] = []
        self._build_notebook()

    # -- construction -------------------------------------------------------

    def _configure_styles(self) -> None:
        style = ttk.Style()
        # "clam" is present on every platform and honours custom colours, unlike
        # the native aqua/vista themes which ignore most of them.
        if "clam" in style.theme_names():
            style.theme_use("clam")

        default_font = ("TkDefaultFont", 10)
        style.configure("TLabel", font=default_font, padding=2)
        style.configure("TButton", font=default_font, padding=5)
        style.configure("TCheckbutton", font=default_font)
        style.configure("TRadiobutton", font=default_font)
        style.configure("TLabelframe", padding=10)
        style.configure("TLabelframe.Label", font=("TkDefaultFont", 10, "bold"))
        style.configure("Title.TLabel", font=("TkDefaultFont", 16, "bold"))
        style.configure("Hint.TLabel", font=("TkDefaultFont", 9), foreground="#5a5a5a")
        style.configure("Accent.TButton", font=("TkDefaultFont", 11, "bold"), padding=(18, 9))

    def _build_status_bar(self) -> None:
        bar = ttk.Frame(self.root, padding=(8, 4))
        bar.pack(side=tk.BOTTOM, fill=tk.X)

        ttk.Label(bar, textvariable=self.status, anchor=tk.W).pack(
            side=tk.LEFT, fill=tk.X, expand=True)

        self.progress = ttk.Progressbar(bar, mode="determinate", length=190)
        self.progress.pack(side=tk.LEFT, padx=8)

        self.cancel_button = ttk.Button(bar, text="Cancelar", command=self.runner_cancel)
        self.cancel_button.pack(side=tk.RIGHT)
        self.cancel_button.state(["disabled"])

        ttk.Separator(self.root, orient=tk.HORIZONTAL).pack(side=tk.BOTTOM, fill=tk.X)

    def _build_notebook(self) -> None:
        container = ttk.Frame(self.root, padding=(10, 10, 10, 0))
        container.pack(fill=tk.BOTH, expand=True)

        notebook = ttk.Notebook(container)
        notebook.pack(fill=tk.BOTH, expand=True)

        for tab_class in TAB_CLASSES:
            tab = tab_class(notebook, self.context)
            notebook.add(tab, text=tab_class.title)
            self.tabs.append(tab)

    # -- runtime callbacks --------------------------------------------------

    def set_status(self, message: str) -> None:
        self.status.set(message)

    def _on_progress(self, progress: Progress) -> None:
        if progress.total > 0:
            self.progress.configure(mode="determinate", maximum=progress.total)
            self.progress["value"] = progress.current
            self.status.set(f"{progress.message} ({progress.current + 1}/{progress.total})")
        else:
            self.status.set(progress.message)

    def _on_busy_changed(self, busy: bool) -> None:
        """Lock the action buttons while an operation runs.

        This is what prevents a second click from starting the same job twice —
        the old code processed pending events mid-loop and happily did exactly
        that.
        """
        for tab in self.tabs:
            tab.set_busy(busy)
        self.cancel_button.state(["!disabled"] if busy else ["disabled"])
        if not busy:
            self.progress["value"] = 0

    def runner_cancel(self) -> None:
        self.set_status("Cancelando...")
        self.runner.cancel()

    # -- shutdown -----------------------------------------------------------

    def close(self) -> None:
        if self.runner.busy and not messagebox.askyesno(
            "Operação em andamento",
            "Uma operação ainda está sendo executada. Deseja sair mesmo assim?",
            parent=self.root,
        ):
            return

        self.runner.cancel()
        try:
            self.settings.geometry = self.root.winfo_geometry()
            self.settings.save()
        except tk.TclError:  # window already gone; nothing worth saving
            logger.debug("Não foi possível ler a geometria da janela.", exc_info=True)

        self.root.destroy()


def run() -> None:
    """Create the window and enter the tkinter main loop."""
    root = tk.Tk()
    Application(root)
    root.mainloop()
