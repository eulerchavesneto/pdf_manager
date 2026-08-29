"""PDF Manager — an offline desktop toolkit for everyday PDF work.

The package is split in two halves that never reach into each other:

``pdf_manager.core``
    Pure functions over files. No tkinter, no dialogs, fully testable.
``pdf_manager.gui``
    A tkinter shell that collects inputs, runs core operations on a worker
    thread, and reports back.
"""

from __future__ import annotations

__version__ = "2.1.0"
__all__ = ["__version__"]
