"""Progress reporting and cooperative cancellation."""

from __future__ import annotations

import threading

import pytest

from conftest import make_pdf
from pdf_manager.core.errors import OperationCancelled
from pdf_manager.core.merge import merge_pdfs
from pdf_manager.core.progress import ProgressReporter, resolve


class TestReporter:
    def test_forwards_updates_to_the_callback(self):
        seen = []
        reporter = ProgressReporter(lambda message, current, total: seen.append(
            (message, current, total)))

        reporter.report("working", 1, 4)

        assert seen == [("working", 1, 4)]

    def test_a_reporter_without_a_callback_is_harmless(self):
        ProgressReporter().report("nobody is listening")

    def test_resolve_substitutes_a_no_op(self):
        assert isinstance(resolve(None), ProgressReporter)

    def test_raises_once_the_cancel_flag_is_set(self):
        event = threading.Event()
        reporter = ProgressReporter(cancel_event=event)

        reporter.report("still fine")
        event.set()

        with pytest.raises(OperationCancelled):
            reporter.report("not any more")

    def test_reports_its_cancelled_state(self):
        event = threading.Event()
        reporter = ProgressReporter(cancel_event=event)
        assert not reporter.cancelled
        event.set()
        assert reporter.cancelled


class TestCancellationDuringAnOperation:
    def test_stops_a_merge_in_flight(self, tmp_path):
        sources = [make_pdf(tmp_path / f"{n}.pdf", pages=2) for n in range(5)]
        output = tmp_path / "merged.pdf"
        event = threading.Event()

        def cancel_after_the_first_update(message, current, total):
            event.set()

        reporter = ProgressReporter(cancel_after_the_first_update, event)

        with pytest.raises(OperationCancelled):
            merge_pdfs(sources, output, reporter=reporter)

    def test_writes_no_output_when_cancelled(self, tmp_path):
        sources = [make_pdf(tmp_path / f"{n}.pdf", pages=2) for n in range(5)]
        output = tmp_path / "merged.pdf"
        event = threading.Event()
        reporter = ProgressReporter(lambda *_: event.set(), event)

        with pytest.raises(OperationCancelled):
            merge_pdfs(sources, output, reporter=reporter)

        assert not output.exists()
