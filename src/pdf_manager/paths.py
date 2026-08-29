"""Where the application keeps its settings and log file.

Deliberately dependency-free: the startup path needs these locations to set up
logging *before* it verifies that pypdf and friends are installed, so this module
must not pull in anything heavier than the standard library.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DIRECTORY_NAME = "pdf-manager"


def config_directory() -> Path:
    """The per-user configuration directory for the current platform."""
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData/Roaming")
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / APP_DIRECTORY_NAME


def settings_path() -> Path:
    return config_directory() / "settings.json"


def log_path() -> Path:
    return config_directory() / "pdf-manager.log"
