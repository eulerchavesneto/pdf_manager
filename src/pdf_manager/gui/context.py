"""The shared services every tab needs, handed to it at construction.

Keeping this in one small object means a tab never reaches back into the
application window, and a tab can be read (or replaced) without tracing what else
it touches.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from tkinter import messagebox, simpledialog
from typing import Any

from ..core.documents import page_count
from ..core.errors import EncryptedPdfError, OperationCancelled, PdfManagerError
from ..core.progress import ProgressReporter
from .settings import Settings
from .worker import TaskRunner

#: How many times the user may retype a password before we give up.
PASSWORD_ATTEMPTS = 3


class PasswordVault:
    """Collects and remembers passwords for encrypted PDFs.

    Prompting happens here, on the main thread, at the moment a file is chosen —
    never from inside a worker thread, where a dialog would be a thread-safety
    violation. Operations then receive the password as a plain argument.
    """

    def __init__(self, parent: tk.Misc) -> None:
        self._parent = parent
        self._passwords: dict[str, str] = {}

    def get(self, path: str | Path) -> str | None:
        return self._passwords.get(self._key(path))

    def as_map(self, paths) -> dict[str, str]:
        """Passwords for ``paths``, keyed by the exact string the caller uses."""
        return {
            str(path): password
            for path in paths
            if (password := self.get(path)) is not None
        }

    def unlock(self, path: str | Path) -> bool:
        """Ensure ``path`` can be read, asking for a password if it is protected.

        Returns:
            True when the file is readable. False when it is encrypted and the
            user cancelled or exhausted their attempts.
        """
        key = self._key(path)
        name = Path(path).name

        for attempt in range(PASSWORD_ATTEMPTS):
            try:
                page_count(path, self._passwords.get(key))
            except EncryptedPdfError:
                prompt = (
                    f"O arquivo '{name}' está protegido.\nDigite a senha:"
                    if attempt == 0
                    else f"Senha incorreta. Tente novamente "
                    f"({attempt + 1}/{PASSWORD_ATTEMPTS}):"
                )
                password = simpledialog.askstring(
                    "PDF protegido", prompt, show="•", parent=self._parent
                )
                if password is None:
                    return False
                self._passwords[key] = password
                continue
            except PdfManagerError:
                # Not an encryption problem; let the caller surface it normally.
                return True
            else:
                return True

        messagebox.showerror(
            "PDF protegido",
            f"Não foi possível abrir '{name}' com as senhas informadas.",
            parent=self._parent,
        )
        return False

    @staticmethod
    def _key(path: str | Path) -> str:
        return str(Path(path).expanduser().resolve())


@dataclass(slots=True)
class AppContext:
    """Services a tab may use."""

    root: tk.Tk
    settings: Settings
    passwords: PasswordVault
    runner: TaskRunner
    set_status: Callable[[str], None]

    def run(
        self,
        operation: Callable[[ProgressReporter], Any],
        *,
        describe_success: Callable[[Any], str],
        title: str,
        on_result: Callable[[Any], None] | None = None,
    ) -> None:
        """Run ``operation`` in the background with the standard reporting.

        Success shows a summary dialog; an anticipated failure shows its own
        message; anything unexpected is logged with a traceback and reported as
        such, so a real bug is never disguised as a bad PDF.

        Args:
            on_result: Applied to the result on the main thread before the
                success dialog, for operations that feed something back into the
                interface rather than only writing files.
        """
        if self.runner.busy:
            messagebox.showinfo(
                "Operação em andamento",
                "Aguarde a conclusão da operação atual.",
                parent=self.root,
            )
            return

        def on_success(result: Any) -> None:
            if on_result is not None:
                on_result(result)
            self.set_status("Concluído.")
            messagebox.showinfo(title, describe_success(result), parent=self.root)

        def on_failure(error: BaseException) -> None:
            if isinstance(error, OperationCancelled):
                self.set_status("Operação cancelada.")
                return
            if isinstance(error, PdfManagerError):
                self.set_status("A operação não pôde ser concluída.")
                messagebox.showwarning(title, str(error), parent=self.root)
                return

            self.set_status("Erro inesperado. Veja o log para detalhes.")
            messagebox.showerror(
                title,
                f"Ocorreu um erro inesperado:\n\n{type(error).__name__}: {error}",
                parent=self.root,
            )

        self.set_status("Processando...")
        self.runner.submit(operation, on_success=on_success, on_failure=on_failure)
