"""The tkinter front end.

A thin shell over :mod:`pdf_manager.core`: it collects inputs, hands work to a
background thread, and renders the outcome. No PDF logic lives here.
"""

from __future__ import annotations

from .app import Application, run

__all__ = ["Application", "run"]
