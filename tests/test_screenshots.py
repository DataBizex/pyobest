"""Screenshots of the main screens for the README.

Normally the images go to a temporary folder (the test still checks every screen
renders). To refresh docs/screenshots/, run with the real Windows platform:

    set PYOBEST_SCREENSHOTS=1
    set QT_QPA_PLATFORM=windows
    .venv\\Scripts\\python -m pytest tests/test_screenshots.py
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from pyobest.data.progress import ProgressStore
from pyobest.data.settings import mark_onboarding_done
from pyobest.ui.main_window import MainWindow

DOCS = Path(__file__).resolve().parents[1] / "docs" / "screenshots"
RUN_TIMEOUT = 20_000


@pytest.fixture
def out_dir(tmp_path):
    if os.environ.get("PYOBEST_SCREENSHOTS") == "1":
        DOCS.mkdir(parents=True, exist_ok=True)
        return DOCS
    return tmp_path


def settle(qtbot, ms: int = 400) -> None:
    qtbot.wait(ms)
    QApplication.processEvents()


def snap(qtbot, window, folder: Path, name: str) -> Path:
    settle(qtbot)
    path = folder / f"{name}.png"
    assert window.grab().save(str(path)), path
    assert path.stat().st_size > 10_000, f"{name} looks empty"
    return path


def run_solution(qtbot, screen, index: int) -> None:
    screen.session.challenge_index = index
    screen.show_challenge()
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
    screen.workspace.editor.set_code(screen.current_challenge.solutions[0])
    screen.run_current()
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
    assert screen.last_grade.passed
    screen.workspace.replay.jump_to_end()


def test_capture_main_screens(qtbot, tmp_path, out_dir):
    store = ProgressStore(tmp_path / "progress.db")
    mark_onboarding_done(store)
    store.set_nickname("Ada")
    w = MainWindow(store)
    qtbot.addWidget(w)
    w.resize(1360, 860)
    w.show()
    taken = []

    w.navigate("home")
    taken.append(snap(qtbot, w, out_dir, "01_home"))

    screen = w.open_level("L01")
    screen.session.challenge_index = 0
    screen.show_challenge()
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
    taken.append(snap(qtbot, w, out_dir, "02_level1"))

    screen = w.open_level("L02")
    run_solution(qtbot, screen, 1)  # Glitch's swap trap, fixed
    taken.append(snap(qtbot, w, out_dir, "03_level2_after_run"))

    screen = w.open_level("L09")
    run_solution(qtbot, screen, 0)
    settle(qtbot, 1500)  # let the last crate animation finish
    screen.workspace.replay.jump_to_end()
    taken.append(snap(qtbot, w, out_dir, "04_level9_after_run"))
    screen.shutdown()
    w.close_level()

    screen = w.open_level("L04")
    run_solution(qtbot, screen, 1)  # Glitch's silent shout, fixed
    taken.append(snap(qtbot, w, out_dir, "07_level4_after_run"))

    screen = w.open_level("L05")
    run_solution(qtbot, screen, 2)  # grade the crate with if / elif / else
    screen.workspace.tabs.setCurrentWidget(screen.workspace.output)
    taken.append(snap(qtbot, w, out_dir, "08_level5_after_run"))

    screen = w.open_level("L06")
    run_solution(qtbot, screen, 1)  # the loop adds 1 to 10
    taken.append(snap(qtbot, w, out_dir, "09_level6_after_run"))
    screen.shutdown()
    w.close_level()

    store.record_level("L01", True, False, 100)
    store.record_level("L02", True, False, 100)
    store.record_level("L09", False, False, 40)
    w.navigate("progress")
    taken.append(snap(qtbot, w, out_dir, "05_progress"))

    w.navigate("settings")
    taken.append(snap(qtbot, w, out_dir, "06_settings"))

    assert sorted(p.name for p in taken) == [
        "01_home.png",
        "02_level1.png",
        "03_level2_after_run.png",
        "04_level9_after_run.png",
        "05_progress.png",
        "06_settings.png",
        "07_level4_after_run.png",
        "08_level5_after_run.png",
        "09_level6_after_run.png",
    ]
