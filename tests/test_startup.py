"""The startup path: dependency checking, logging, and configuration paths."""

from __future__ import annotations

import logging

import pytest

from pdf_manager import __main__ as entry
from pdf_manager import logging_setup, paths


class TestDependencyCheck:
    def test_reports_nothing_missing_in_a_working_environment(self):
        assert entry.missing_dependencies() == []

    def test_detects_a_missing_distribution(self, monkeypatch):
        monkeypatch.setattr(entry.importlib.util, "find_spec", lambda name: None)
        assert set(entry.missing_dependencies()) == set(entry.REQUIREMENTS.values())

    def test_probes_pymupdf_under_its_modern_name(self):
        # An unrelated package named "fitz" exists on PyPI, so finding that
        # module alone would not prove PyMuPDF is installed.
        assert "pymupdf" in entry.REQUIREMENTS
        assert entry.REQUIREMENTS["pymupdf"] == "PyMuPDF"

    def test_never_shells_out_to_pip(self, monkeypatch):
        # The old startup ran `pip install`, which fails outright on a
        # system-managed interpreter and hid pip's own error output.
        import subprocess

        def forbidden(*args, **kwargs):  # pragma: no cover - must not be reached
            raise AssertionError("a inicialização não pode chamar o pip")

        monkeypatch.setattr(subprocess, "check_call", forbidden)
        monkeypatch.setattr(subprocess, "run", forbidden)
        entry.missing_dependencies()

    def test_message_names_every_missing_package(self):
        message = entry._installation_message(["pypdf", "reportlab"])
        assert "pypdf" in message
        assert "reportlab" in message

    def test_message_offers_a_command_to_run(self):
        message = entry._installation_message(["pypdf"])
        assert "pip install" in message
        assert "requirements.txt" in message

    def test_main_exits_nonzero_when_dependencies_are_missing(self, monkeypatch):
        monkeypatch.setattr(entry, "missing_dependencies", lambda: ["pypdf"])
        monkeypatch.setattr(entry, "report_missing", lambda missing: None)
        monkeypatch.setattr(logging_setup, "configure", lambda level=logging.INFO: None)

        assert entry.main() == 1

    def test_main_does_not_open_a_window_when_dependencies_are_missing(self, monkeypatch):
        started = []
        monkeypatch.setattr(entry, "missing_dependencies", lambda: ["pypdf"])
        monkeypatch.setattr(entry, "report_missing", lambda missing: None)
        monkeypatch.setattr(logging_setup, "configure", lambda level=logging.INFO: None)

        import pdf_manager.gui as gui_package

        monkeypatch.setattr(gui_package, "run", lambda: started.append(True))
        entry.main()

        assert started == []


class TestPaths:
    def test_settings_and_log_share_a_directory(self):
        assert paths.settings_path().parent == paths.log_path().parent

    def test_directory_carries_the_application_name(self):
        assert paths.APP_DIRECTORY_NAME in str(paths.config_directory())

    def test_paths_are_absolute(self):
        assert paths.settings_path().is_absolute()
        assert paths.log_path().is_absolute()


class TestLogging:
    def test_writes_messages_to_the_file(self, tmp_path, monkeypatch):
        destination = tmp_path / "app.log"
        monkeypatch.setattr(logging_setup, "log_path", lambda: destination)

        root = logging.getLogger()
        original = list(root.handlers)
        try:
            root.handlers.clear()
            assert logging_setup.configure() == destination
            logging.getLogger("teste").warning("mensagem de verificação")
            logging.shutdown()
            assert "mensagem de verificação" in destination.read_text(encoding="utf-8")
        finally:
            root.handlers[:] = original

    def test_records_the_traceback_of_an_unexpected_error(self, tmp_path, monkeypatch):
        # print() lost the stack; a bug report needs the whole thing.
        destination = tmp_path / "app.log"
        monkeypatch.setattr(logging_setup, "log_path", lambda: destination)

        root = logging.getLogger()
        original = list(root.handlers)
        try:
            root.handlers.clear()
            logging_setup.configure()
            try:
                raise ValueError("falha de exemplo")
            except ValueError:
                logging.getLogger("teste").exception("erro inesperado")
            logging.shutdown()

            content = destination.read_text(encoding="utf-8")
            assert "Traceback" in content
            assert "falha de exemplo" in content
        finally:
            root.handlers[:] = original

    def test_an_unwritable_location_does_not_stop_startup(self, tmp_path, monkeypatch):
        blocked = tmp_path / "arquivo"
        blocked.write_text("", encoding="utf-8")
        monkeypatch.setattr(logging_setup, "log_path", lambda: blocked / "sub" / "app.log")

        root = logging.getLogger()
        original = list(root.handlers)
        try:
            root.handlers.clear()
            assert logging_setup.configure() is None
        finally:
            root.handlers[:] = original


@pytest.mark.parametrize("platform", ["darwin", "win32", "linux"])
def test_config_directory_resolves_on_every_platform(monkeypatch, platform):
    monkeypatch.setattr(paths.sys, "platform", platform)
    assert paths.APP_DIRECTORY_NAME in str(paths.config_directory())
