"""Running core operations off the Tk main thread.

tkinter is not thread-safe: every widget call must happen on the thread that
created the root window. The original code sidestepped that by pumping
``update_idletasks()`` inside its processing loops, which kept the label moving
but left the window unresponsive — and let a second click queue up a second run
of the same operation.

Here the operation runs on a worker thread and communicates only through a
:class:`queue.Queue`. The main thread drains that queue on a timer, so every
widget touch still happens where it must, the window stays responsive, and the
work can be cancelled.
"""

from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ..core.errors import OperationCancelled, PdfManagerError
from ..core.progress import ProgressReporter

logger = logging.getLogger(__name__)

#: How often the main thread checks for messages from the worker.
POLL_INTERVAL_MS = 60


@dataclass(frozen=True, slots=True)
class Progress:
    message: str
    current: int
    total: int


@dataclass(frozen=True, slots=True)
class Success:
    result: Any


@dataclass(frozen=True, slots=True)
class Failure:
    error: BaseException


Message = Progress | Success | Failure


class TaskRunner:
    """Runs one operation at a time in the background, reporting to the GUI.

    Only one task may be in flight; :meth:`submit` refuses while busy, which is
    what stops a double click from starting the same conversion twice.
    """

    def __init__(
        self,
        widget,
        *,
        on_progress: Callable[[Progress], None],
        on_state_change: Callable[[bool], None] | None = None,
    ) -> None:
        self._widget = widget
        self._on_progress = on_progress
        self._on_state_change = on_state_change
        self._queue: queue.Queue[Message] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._cancel = threading.Event()
        self._polling = False
        self._on_success: Callable[[Any], None] = lambda _result: None
        self._on_failure: Callable[[BaseException], None] = lambda _error: None

    @property
    def busy(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def submit(
        self,
        operation: Callable[[ProgressReporter], Any],
        *,
        on_success: Callable[[Any], None],
        on_failure: Callable[[BaseException], None],
    ) -> bool:
        """Start ``operation`` in the background.

        Returns:
            False if a task is already running, in which case nothing starts.
        """
        if self.busy:
            return False

        self._cancel.clear()
        self._on_success = on_success
        self._on_failure = on_failure

        reporter = ProgressReporter(
            callback=lambda message, current, total: self._queue.put(
                Progress(message, current, total)
            ),
            cancel_event=self._cancel,
        )

        self._thread = threading.Thread(
            target=self._run, args=(operation, reporter), daemon=True
        )
        self._thread.start()
        self._notify_state(True)
        self._start_polling()
        return True

    def cancel(self) -> None:
        """Ask the running operation to stop at its next progress checkpoint."""
        self._cancel.set()

    def _run(
        self, operation: Callable[[ProgressReporter], Any], reporter: ProgressReporter
    ) -> None:
        """Worker-thread entry point. Must never touch a widget."""
        try:
            self._queue.put(Success(operation(reporter)))
        except BaseException as error:  # noqa: BLE001 - forwarded to the GUI thread
            self._queue.put(Failure(error))

    def _start_polling(self) -> None:
        if not self._polling:
            self._polling = True
            self._widget.after(POLL_INTERVAL_MS, self._drain)

    def _drain(self) -> None:
        """Deliver everything the worker has queued. Runs on the main thread."""
        finished = False

        while True:
            try:
                message = self._queue.get_nowait()
            except queue.Empty:
                break

            if isinstance(message, Progress):
                self._on_progress(message)
                continue

            finished = True
            # A callback that raises must not kill the polling loop, or the GUI
            # would stay stuck in its "working" state forever.
            try:
                if isinstance(message, Success):
                    self._on_success(message.result)
                else:
                    self._deliver_failure(message.error)
            except Exception:
                logger.exception("Falha ao processar o resultado da operação.")

        if finished:
            self._polling = False
            self._notify_state(False)
        else:
            self._widget.after(POLL_INTERVAL_MS, self._drain)

    def _deliver_failure(self, error: BaseException) -> None:
        if isinstance(error, OperationCancelled):
            logger.info("Operação cancelada pelo usuário.")
        elif isinstance(error, PdfManagerError):
            # Anticipated and already carrying a user-facing message.
            logger.info("Operação recusada: %s", error)
        else:
            logger.exception("Erro inesperado durante a operação.", exc_info=error)
        self._on_failure(error)

    def _notify_state(self, running: bool) -> None:
        if self._on_state_change is not None:
            self._on_state_change(running)
