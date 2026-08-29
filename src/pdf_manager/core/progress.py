"""Progress reporting and cooperative cancellation for long operations.

The core never touches a UI toolkit. Instead every long-running function accepts
an optional :class:`ProgressReporter`, which bundles a plain callback with a
cancel flag. The GUI supplies one backed by a queue; tests supply one that
records calls, or none at all.
"""

from __future__ import annotations

import threading
from collections.abc import Callable

from .errors import OperationCancelled

#: Called as ``callback(message, current, total)`` with ``current`` 0-based and
#: ``total`` the number of steps (0 when the total is not known up front).
ProgressCallback = Callable[[str, int, int], None]


class ProgressReporter:
    """Carries progress updates outward and cancellation requests inward."""

    def __init__(
        self,
        callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> None:
        self._callback = callback
        self._cancel_event = cancel_event

    def report(self, message: str, current: int = 0, total: int = 0) -> None:
        """Publish a progress update, first aborting if cancellation was asked.

        Checking here means callers get cancellation for free at every point
        where they already report progress.
        """
        self.raise_if_cancelled()
        if self._callback is not None:
            self._callback(message, current, total)

    @property
    def cancelled(self) -> bool:
        return self._cancel_event is not None and self._cancel_event.is_set()

    def raise_if_cancelled(self) -> None:
        if self.cancelled:
            raise OperationCancelled

    @staticmethod
    def null() -> ProgressReporter:
        """A reporter that discards updates and never cancels."""
        return ProgressReporter()


def resolve(reporter: ProgressReporter | None) -> ProgressReporter:
    """Return ``reporter`` or a no-op one, so call sites need no None checks."""
    return reporter if reporter is not None else ProgressReporter.null()
