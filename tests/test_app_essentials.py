"""About dialog, single-source version, application log and the data folder link."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from PySide6.QtGui import QDesktopServices

import pyobest
from pyobest.data.progress import ProgressStore
from pyobest.engine.sandbox import ErrorInfo, RunResult
from pyobest.services import applog
from pyobest.services.run_service import RunService
from pyobest.ui.about import AboutDialog
from pyobest.ui.main_window import MainWindow

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def logfile(tmp_path):
    path = applog.setup_logging(tmp_path / "logs")
    yield path
    applog.stop_logging()


def read(path: Path) -> str:
    for handler in applog.log.handlers:
        handler.flush()
    return path.read_text(encoding="utf-8")


def test_version_has_a_single_source():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert "version" not in project
    assert project["dynamic"] == ["version"]
    setup = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]
    assert setup["setuptools"]["dynamic"]["version"] == {"attr": "pyobest.__version__"}
    assert pyobest.__version__.count(".") == 2


def test_about_dialog_shows_name_and_version(qtbot):
    dialog = AboutDialog()
    qtbot.addWidget(dialog)
    assert dialog.name.text() == "Pyobest"
    assert dialog.version.text() == f"Version {pyobest.__version__}"


def test_settings_open_about_and_the_data_folder(qtbot, tmp_path, monkeypatch):
    w = MainWindow(ProgressStore(tmp_path / "data" / "progress.db"))
    qtbot.addWidget(w)
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url) or True)
    w.settings.open_folder_btn.click()
    assert Path(opened[0].toLocalFile()) == tmp_path / "data"
    assert str(tmp_path / "data") in w.settings.data_path.text()
    w.settings.about_btn.click()
    assert w.settings.about is not None and w.settings.about.isVisible()
    assert pyobest.__version__ in w.settings.about_btn.text()
    w.settings.about.close()


def test_log_file_is_in_the_data_folder_by_default(monkeypatch, tmp_path):
    monkeypatch.setenv("PYOBEST_DATA_DIR", str(tmp_path))
    assert applog.log_path() == tmp_path / "logs" / "pyobest.log"


def test_log_records_start_and_errors(logfile):
    assert "Pyobest" in read(logfile) and "started" in read(logfile)
    logging.getLogger("pyobest.ui").error("Something went wrong")
    assert "ERROR pyobest.ui: Something went wrong" in read(logfile)


def test_uncaught_exception_is_written_to_the_log(tmp_path):
    # A real crash in a separate process (pytest replaces sys.excepthook in this one).
    code = "\n".join(
        [
            "from pyobest.services.applog import setup_logging",
            "setup_logging()",
            "raise RuntimeError('boom in a slot')",
        ]
    )
    env = {**os.environ, "PYOBEST_DATA_DIR": str(tmp_path)}
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60, env=env
    )
    assert out.returncode != 0
    assert "boom in a slot" in out.stderr  # the normal traceback still appears
    text = (tmp_path / "logs" / "pyobest.log").read_text(encoding="utf-8")
    assert "CRITICAL pyobest: Uncaught error" in text
    assert "RuntimeError: boom in a slot" in text


def test_log_records_a_crashed_code_runner(qtbot, logfile):
    service = RunService()
    seen = []
    service.finished.connect(lambda tag, result: seen.append(result))
    service._on_done(RunResult(error=ErrorInfo("WorkerCrash", "stopped", None, "limit")))
    assert seen
    assert "Code runner problem: WorkerCrash" in read(logfile)


def test_learner_code_is_not_logged(qtbot, logfile, tmp_path):
    w = MainWindow(ProgressStore(tmp_path / "p.db"))
    qtbot.addWidget(w)
    screen = w.open_level("L09")
    screen.start_challenges()
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=20_000)
    screen.workspace.editor.set_code("secret_variable_name = 1\n")
    screen.run_current()
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=20_000)
    screen.shutdown()
    assert "secret_variable_name" not in read(logfile)
