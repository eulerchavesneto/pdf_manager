"""Application logging.

The original reported failures with ``print()``, which loses the traceback and
writes to a console that does not exist when the app is launched by double-click.
Here every unexpected error lands, with its stack, in a rotating file the user
can attach to a bug report.
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from .paths import log_path

LOG_FORMAT = "%(asctime)s %(levelname)-8s %(name)s: %(message)s"
MAX_BYTES = 512 * 1024
BACKUP_COUNT = 2


def configure(level: int = logging.INFO) -> Path | None:
    """Install the console and rotating-file handlers.

    Returns:
        The log file path, or None when it could not be opened — an unwritable
        log directory is not a reason to refuse to start.
    """
    root = logging.getLogger()
    root.setLevel(level)
    formatter = logging.Formatter(LOG_FORMAT)

    console = logging.StreamHandler(sys.stderr)
    console.setFormatter(formatter)
    root.addHandler(console)

    destination = log_path()
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            destination, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8"
        )
    except OSError:
        root.warning("Não foi possível abrir o arquivo de log em %s.", destination)
        return None

    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)
    return destination
