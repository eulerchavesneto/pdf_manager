"""Small persisted preferences: window size and the folders last used.

Everything here is a convenience. A missing, unreadable, or corrupt settings file
is never an error — the defaults simply apply — because losing a remembered
folder must not stop the application from starting.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..paths import settings_path

logger = logging.getLogger(__name__)


@dataclass
class Settings:
    """User preferences that survive between runs."""

    geometry: str = "900x700"
    last_input_dir: str = field(default_factory=lambda: str(Path.home()))
    last_output_dir: str = field(default_factory=lambda: str(Path.home()))

    @classmethod
    def load(cls) -> Settings:
        path = settings_path()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return cls()
        except (OSError, json.JSONDecodeError):
            logger.warning("Configurações ilegíveis em %s; usando padrões.", path)
            return cls()

        known = {key: raw[key] for key in cls.__dataclass_fields__ if key in raw}
        return cls(**known)

    def save(self) -> None:
        path = settings_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        except OSError:
            logger.warning("Não foi possível salvar as configurações em %s.", path)

    def remember_input(self, path: str | Path) -> None:
        parent = Path(path).expanduser().parent
        if parent.is_dir():
            self.last_input_dir = str(parent)

    def remember_output(self, path: str | Path) -> None:
        candidate = Path(path).expanduser()
        directory = candidate if candidate.is_dir() else candidate.parent
        if directory.is_dir():
            self.last_output_dir = str(directory)

    def output_path(self, filename: str) -> str:
        """A default destination for ``filename`` inside the last output folder."""
        return str(Path(self.last_output_dir) / filename)
