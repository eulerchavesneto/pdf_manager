"""Smoke tests for the tkinter layer.

These build the real window rather than mocking it, which is what catches a tab
that fails to construct — the kind of break that is invisible to the core tests
but makes the application unusable. They are skipped where no display is
available, so a headless CI run stays green.
"""

from __future__ import annotations

import threading
import time

import pytest

from conftest import make_pdf, page_marker, read_markers

tkinter = pytest.importorskip("tkinter")


@pytest.fixture
def root():
    """A hidden Tk root, or a skip when no display is available."""
    try:
        window = tkinter.Tk()
    except tkinter.TclError as error:  # pragma: no cover - depends on environment
        pytest.skip(f"sem display disponível: {error}")

    window.withdraw()
    try:
        yield window
    finally:
        window.destroy()


def pump(window, seconds: float = 2.0, until=None) -> None:
    """Run the Tk event loop until ``until`` holds or the deadline passes."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        window.update()
        if until is not None and until():
            return
        time.sleep(0.01)


class TestSettings:
    def test_defaults_apply_when_the_file_is_missing(self, tmp_path, monkeypatch):
        from pdf_manager.gui import settings as settings_module

        monkeypatch.setattr(
            settings_module, "settings_path", lambda: tmp_path / "ausente.json")
        assert settings_module.Settings.load().geometry

    def test_a_corrupt_file_never_stops_startup(self, tmp_path, monkeypatch):
        from pdf_manager.gui import settings as settings_module

        broken = tmp_path / "settings.json"
        broken.write_text("{ isto nao e json", encoding="utf-8")
        monkeypatch.setattr(settings_module, "settings_path", lambda: broken)

        assert settings_module.Settings.load().geometry

    def test_round_trips_through_disk(self, tmp_path, monkeypatch):
        from pdf_manager.gui import settings as settings_module

        destination = tmp_path / "settings.json"
        monkeypatch.setattr(settings_module, "settings_path", lambda: destination)

        original = settings_module.Settings(geometry="1024x768")
        original.save()

        assert settings_module.Settings.load().geometry == "1024x768"

    def test_ignores_unknown_keys_from_a_future_version(self, tmp_path, monkeypatch):
        from pdf_manager.gui import settings as settings_module

        destination = tmp_path / "settings.json"
        destination.write_text('{"geometry": "800x600", "algo_novo": 1}', encoding="utf-8")
        monkeypatch.setattr(settings_module, "settings_path", lambda: destination)

        assert settings_module.Settings.load().geometry == "800x600"


class TestWindow:
    def test_builds_every_tab(self, root, tmp_path, monkeypatch):
        from pdf_manager.gui import settings as settings_module
        from pdf_manager.gui.app import Application
        from pdf_manager.gui.tabs import TAB_CLASSES

        monkeypatch.setattr(
            settings_module, "settings_path", lambda: tmp_path / "settings.json")

        application = Application(root)

        assert len(application.tabs) == len(TAB_CLASSES)
        assert [type(tab) for tab in application.tabs] == list(TAB_CLASSES)

    def test_every_tab_registers_an_action_button(self, root, tmp_path, monkeypatch):
        from pdf_manager.gui import settings as settings_module
        from pdf_manager.gui.app import Application

        monkeypatch.setattr(
            settings_module, "settings_path", lambda: tmp_path / "settings.json")

        application = Application(root)
        for tab in application.tabs:
            assert tab._primary is not None, f"{type(tab).__name__} sem botão principal"

    def test_busy_state_disables_the_actions(self, root, tmp_path, monkeypatch):
        from pdf_manager.gui import settings as settings_module
        from pdf_manager.gui.app import Application

        monkeypatch.setattr(
            settings_module, "settings_path", lambda: tmp_path / "settings.json")

        application = Application(root)
        application._on_busy_changed(True)

        # Guards against the double-click that used to start a second run.
        assert all("disabled" in tab._primary.state() for tab in application.tabs)

        application._on_busy_changed(False)
        assert all("disabled" not in tab._primary.state() for tab in application.tabs)


class TestTaskRunner:
    def test_delivers_a_result_to_the_main_thread(self, root):
        from pdf_manager.gui.worker import TaskRunner

        received: list[object] = []
        runner = TaskRunner(root, on_progress=lambda _progress: None)
        runner.submit(
            lambda reporter: "pronto",
            on_success=received.append,
            on_failure=lambda error: received.append(error),
        )

        pump(root, until=lambda: bool(received))
        assert received == ["pronto"]

    def test_forwards_progress_updates(self, root):
        from pdf_manager.gui.worker import TaskRunner

        updates: list[str] = []
        done: list[object] = []

        def operation(reporter):
            for step in range(3):
                reporter.report(f"passo {step}", step, 3)
            return "fim"

        runner = TaskRunner(root, on_progress=lambda p: updates.append(p.message))
        runner.submit(operation, on_success=done.append, on_failure=done.append)

        pump(root, until=lambda: bool(done))
        assert updates == ["passo 0", "passo 1", "passo 2"]

    def test_reports_a_failure_instead_of_raising(self, root):
        from pdf_manager.gui.worker import TaskRunner

        failures: list[BaseException] = []

        def explode(reporter):
            raise ValueError("falhou")

        runner = TaskRunner(root, on_progress=lambda _p: None)
        runner.submit(explode, on_success=lambda _r: None, on_failure=failures.append)

        pump(root, until=lambda: bool(failures))
        assert isinstance(failures[0], ValueError)

    def test_refuses_a_second_task_while_busy(self, root):
        from pdf_manager.gui.worker import TaskRunner

        release = threading.Event()
        done: list[object] = []

        runner = TaskRunner(root, on_progress=lambda _p: None)
        runner.submit(
            lambda reporter: release.wait(2),
            on_success=done.append,
            on_failure=done.append,
        )

        assert runner.submit(
            lambda reporter: "segundo",
            on_success=done.append,
            on_failure=done.append,
        ) is False

        release.set()
        pump(root, until=lambda: bool(done))

    def test_runs_a_real_operation_end_to_end(self, root, tmp_path):
        from pdf_manager.core.merge import merge_pdfs
        from pdf_manager.gui.worker import TaskRunner

        first = make_pdf(tmp_path / "a.pdf", pages=2)
        second = make_pdf(tmp_path / "b.pdf", pages=1)
        output = tmp_path / "merged.pdf"
        results: list[object] = []

        runner = TaskRunner(root, on_progress=lambda _p: None)
        runner.submit(
            lambda reporter: merge_pdfs([first, second], output, reporter=reporter),
            on_success=results.append,
            on_failure=results.append,
        )

        pump(root, until=lambda: bool(results))

        assert results == [output]
        assert read_markers(output) == [page_marker(1), page_marker(2), page_marker(1)]
