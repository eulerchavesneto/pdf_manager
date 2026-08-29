"""Entry point: ``python -m pdf_manager``.

Dependencies are verified but never installed. The previous version shelled out
to ``pip`` on startup, which fails outright on a system-managed interpreter
(PEP 668), discarded pip's own error output, and popped a dialog before a Tk root
existed — leaving a stray empty window on screen. Reporting precisely what is
missing, and the one command that fixes it, is both safer and more useful.
"""

from __future__ import annotations

import importlib.util
import logging
import sys
import textwrap

from . import __version__, logging_setup

logger = logging.getLogger(__name__)

#: Importable module name → the distribution that provides it. PyMuPDF is probed
#: under its modern name first: an unrelated package named ``fitz`` exists on
#: PyPI, so finding that module alone proves nothing.
REQUIREMENTS: dict[str, str] = {
    "pypdf": "pypdf",
    "pymupdf": "PyMuPDF",
    "docx": "python-docx",
    "reportlab": "reportlab",
}


def missing_dependencies() -> list[str]:
    """Return the distributions that need installing, in requirements order."""
    missing = []
    for module, distribution in REQUIREMENTS.items():
        if importlib.util.find_spec(module) is None:
            missing.append(distribution)
    return missing


def _installation_message(missing: list[str]) -> str:
    packages = " ".join(missing)
    return textwrap.dedent(
        f"""\
        Faltam dependências para executar o Gerenciador de PDFs:

            {", ".join(missing)}

        Instale-as no ambiente virtual do projeto:

            python -m venv .venv
            source .venv/bin/activate      (Windows: .venv\\Scripts\\activate)
            pip install {packages}

        Ou, de uma vez:

            pip install -r requirements.txt
        """
    )


def report_missing(missing: list[str]) -> None:
    """Explain what is missing on the console and, if possible, in a dialog."""
    message = _installation_message(missing)
    print(message, file=sys.stderr)

    try:
        import tkinter as tk
        from tkinter import messagebox
    except ImportError:
        return

    # Own the root window explicitly and hide it, so the dialog never leaves an
    # empty frame behind the way an implicitly created one does.
    root = tk.Tk()
    root.withdraw()
    try:
        messagebox.showerror("Dependências ausentes", message)
    finally:
        root.destroy()


def main() -> int:
    """Start the application. Returns the process exit code."""
    destination = logging_setup.configure()
    logger.info("Gerenciador de PDFs %s iniciando (log: %s).", __version__, destination)

    missing = missing_dependencies()
    if missing:
        logger.error("Dependências ausentes: %s", ", ".join(missing))
        report_missing(missing)
        return 1

    try:
        from .gui import run
    except ImportError:
        logger.exception("Falha ao carregar a interface gráfica.")
        print(
            "Não foi possível carregar a interface gráfica. Verifique se o Python "
            "foi instalado com suporte a Tk (tkinter).",
            file=sys.stderr,
        )
        return 1

    run()
    logger.info("Encerrado.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
