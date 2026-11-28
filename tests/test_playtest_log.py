"""Opt-in, local-only playtest log."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest
from PySide6.QtWidgets import QFileDialog

from pyobest.data.progress import ProgressStore
from pyobest.data.settings import load_settings
from pyobest.services import playtest
from pyobest.services.playtest import PlaytestLog, export_logs, session_files
from pyobest.ui.main_window import MainWindow

RUN_TIMEOUT = 20_000


class FakeClock:
    def __init__(self) -> None:
        self.now = 1_800_000_000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def window(qtbot, tmp_path):
    w = MainWindow(ProgressStore(tmp_path / "progress.db"))
    qtbot.addWidget(w)
    w.show()
    yield w
    if w.level_screen is not None:
        w.level_screen.shutdown()


def idle(qtbot, screen):
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)


def test_off_by_default_and_nothing_is_written(qtbot, window, tmp_path):
    assert load_settings(window.store).playtest_log is False
    assert not window.settings.playtest_log.isChecked()
    screen = window.open_level("L01")
    screen.start_challenges()
    idle(qtbot, screen)
    screen.give_hint()
    assert window.playtest is None
    assert session_files(tmp_path) == []


def test_summary_counts_and_times(tmp_path):
    clock = FakeClock()
    log = PlaytestLog(tmp_path, clock)
    log.record("level_start", {"level": "L01"})
    log.record("predict", {"level": "L01", "correct": False})
    log.record("challenge_start", {"level": "L01", "challenge": "fill"})
    clock.now += 20
    log.record("run", {"level": "L01", "challenge": "fill", "error_type": "SyntaxError"})
    log.record("hint", {"level": "L01", "challenge": "fill", "hint_level": 1})
    clock.now += 25
    log.record("run", {"level": "L01", "challenge": "fill", "error_type": None, "passed": True})
    log.record("challenge_passed", {"level": "L01", "challenge": "fill"})
    log.record("challenge_start", {"level": "L01", "challenge": "fix"})
    for n in (1, 2, 3):
        log.record("hint", {"level": "L01", "challenge": "fix", "hint_level": n})
    assert (
        json.loads(log.path.read_text(encoding="utf-8"))["levels"]["L01"]["solution_viewed"]
        is False
    )  # partial code is not the solution
    log.record("hint", {"level": "L01", "challenge": "fix", "hint_level": 4})
    clock.now += 15
    log.record("level_complete", {"level": "L01", "xp": 100, "solution_viewed": True})

    saved = json.loads(log.path.read_text(encoding="utf-8"))
    level = saved["levels"]["L01"]
    assert level["runs"] == 2
    assert level["hints_used"] == 5
    assert level["error_types"] == {"SyntaxError": 1}
    assert level["solution_viewed"] is True
    assert level["predict_correct"] is False
    assert level["seconds_to_complete"] == 60.0
    assert level["started_at"] and level["completed_at"]
    fill = level["challenges"]["fill"]
    assert (fill["runs"], fill["hints_used"], fill["seconds"]) == (2, 1, 45.0)
    assert level["challenges"]["fix"]["solution_viewed"] is True
    assert [e["event"] for e in saved["events"]][:3] == [
        "level_start",
        "predict",
        "challenge_start",
    ]
    assert all("time" in e for e in saved["events"])
    # Internal timing fields are not written out.
    assert '"_started"' not in json.dumps(saved)


def test_recording_through_the_real_level_screen(qtbot, window, tmp_path):
    window.settings.playtest_log.setChecked(True)
    assert load_settings(window.store).playtest_log is True
    screen = window.open_level("L09")
    for _ in screen.level.lesson_cards:
        screen.lesson.next_btn.click()
    screen.predict.choose(screen.level.predict.answer)
    screen.start_challenges()
    idle(qtbot, screen)
    screen.workspace.editor.set_code("crates.pop(\n")  # a syntax error first
    screen.run_current()
    idle(qtbot, screen)
    screen.give_hint()
    screen.workspace.editor.set_code('crates.remove("junk")\ncrates.pop()\n')
    screen.run_current()
    idle(qtbot, screen)

    files = session_files(tmp_path)
    assert len(files) == 1
    data = json.loads(files[0].read_text(encoding="utf-8"))
    level = data["levels"]["L09"]
    assert level["predict_correct"] is True
    assert level["runs"] == 2 and level["hints_used"] == 1
    assert level["error_types"] == {"SyntaxError": 1}
    assert level["challenges"]["fill"]["passed_at"] is not None
    events = [e["event"] for e in data["events"]]
    assert events[0] == "level_start"
    assert "challenge_passed" in events
    # The learner's code is never stored.
    assert "junk" not in files[0].read_text(encoding="utf-8")


def test_turning_it_off_stops_recording(qtbot, window, tmp_path):
    window.settings.playtest_log.setChecked(True)
    window.open_level("L01")
    first = session_files(tmp_path)[0].read_text(encoding="utf-8")
    window.settings.playtest_log.setChecked(False)
    window.open_level("L02")
    assert session_files(tmp_path)[0].read_text(encoding="utf-8") == first


def test_export_button_writes_every_session(qtbot, window, tmp_path, monkeypatch):
    for _ in range(2):
        PlaytestLog(tmp_path).record("level_start", {"level": "L01"})
    target = tmp_path / "export" / "log.json"
    target.parent.mkdir()
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), "JSON files (*.json)")
    )
    window.settings.export_log_btn.click()
    exported = json.loads(target.read_text(encoding="utf-8"))
    assert exported["app"] == "Pyobest" and len(exported["sessions"]) == 2
    assert "Exported 2 session(s)" in window.settings.status.text()
    assert export_logs(tmp_path, tmp_path / "again.json") == 2


def test_no_network_code_in_the_playtest_log():
    tree = ast.parse(Path(playtest.__file__).read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    network = {"socket", "urllib", "http", "requests", "ssl", "ftplib", "smtplib", "PySide6"}
    assert not imported & network, imported
