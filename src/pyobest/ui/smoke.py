"""Scripted smoke test of the real window, used to check the frozen Windows build.

Two launches with the same data folder (never the learner's own folder):

``setup``   first launch: welcome shows, Home opens, Level 1 runs code and its replay
            plays, a Level 9 run animates crates on the belt, settings are changed, the
            playtest log is turned on and Level 1 is completed.
``verify``  second launch: no welcome, settings and progress are still there, and
            "Export playtest log" writes the saved session.

Each launch writes a JSON report (check name -> passed) and screenshots next to it,
and exits 0 only when every check passed.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

SMOKE_SETTINGS = {"text_size": "large", "volume": 30, "playtest_log": True}
TIMEOUT_S = 30.0


class Smoke:
    def __init__(self, report: Path) -> None:
        self.report = report
        self.shots = report.parent / "smoke-screens"
        self.shots.mkdir(parents=True, exist_ok=True)
        self.checks: dict[str, bool] = {}
        self.details: dict[str, Any] = {}

    def check(self, name: str, ok: bool, detail: Any = None) -> None:
        self.checks[name] = bool(ok)
        if detail is not None:
            self.details[name] = detail

    def save(self, phase: str) -> int:
        ok = bool(self.checks) and all(self.checks.values())
        data = {"phase": phase, "passed": ok, "checks": self.checks, "details": self.details}
        self.report.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        return 0 if ok else 1


def _pump(ms: int = 100) -> None:
    from PySide6.QtCore import QEventLoop, QTimer

    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def _wait(condition: Callable[[], bool], timeout: float = TIMEOUT_S) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return True
        _pump(50)
    return condition()


def _shot(window: Any, smoke: Smoke, name: str) -> None:
    _pump(300)
    window.grab().save(str(smoke.shots / f"{name}.png"))


def _run(screen: Any, code: str) -> bool:
    _wait(lambda: not screen.runner.busy)
    screen.workspace.editor.set_code(code)
    screen.run_current()
    return _wait(lambda: not screen.runner.busy)


def _setup(window: Any, smoke: Smoke) -> None:
    from pyobest.data.settings import load_settings

    smoke.check("welcome on first launch", window.pages.currentWidget() is window.welcome)
    window.welcome.skip_btn.click()
    smoke.check("home opens", window.pages.currentWidget() is window.home)
    smoke.check(
        "home shows the rank and Pixel",
        window.home.rank_title.text() == "★ New Bot" and window.home.pixel.form == 0,
        window.home.rank_title.text(),
    )
    _shot(window, smoke, "1_home")

    # Settings first, so the playtest log records the level.
    s = window.settings
    s.text_size.setCurrentIndex(s.text_size.findData(SMOKE_SETTINGS["text_size"]))
    s.volume.setValue(int(SMOKE_SETTINGS["volume"]))
    s.playtest_log.setChecked(bool(SMOKE_SETTINGS["playtest_log"]))
    saved = load_settings(window.store)
    smoke.check(
        "settings saved",
        (saved.text_size, saved.volume, saved.playtest_log) == ("large", 30, True),
        {"text_size": saved.text_size, "volume": saved.volume, "playtest": saved.playtest_log},
    )

    # Level 1: run code, watch the replay play.
    screen = window.open_level("L01")
    for _ in screen.level.lesson_cards:
        screen.lesson.next_btn.click()
    screen.predict.choose(screen.level.predict.answer)
    screen.predict.continue_btn.click()
    screen.next_step()  # skip Observe
    first = screen.current_challenge
    replay = screen.workspace.replay
    seen_playing: list[bool] = []
    replay.playing_changed.connect(lambda playing: seen_playing.append(playing))
    finished = _run(screen, first.solutions[0])
    output = screen.workspace.output.toPlainText()
    smoke.check(
        "level 1 runs code",
        finished and screen.last_grade is not None and screen.last_grade.passed,
        output,
    )
    smoke.check("level 1 output shown", "Hello, Pixel!" in output)
    played = _wait(lambda: replay.total > 0 and replay.index == replay.total and not replay.playing)
    smoke.check(
        "level 1 replay plays to the end",
        played and True in seen_playing,
        {"index": replay.index, "total": replay.total},
    )
    _shot(window, smoke, "2_level1_after_run")
    for ch in screen.level.challenges[1:]:
        screen.next_step()
        _run(screen, ch.solutions[0])
    screen.next_step()
    screen.real_python.continue_btn.click()
    smoke.check("level 1 completed", screen.phase == "result" and screen.session.completed)
    status = window.store.level_status("L01")
    smoke.check("progress saved", bool(status and status["completed"]), status)
    screen.result_page.back_to_levels.emit()

    # Level 9: crates move on the belt.
    screen = window.open_level("L09")
    screen.start_challenges()
    _wait(lambda: not screen.runner.busy)
    smoke.check(
        "belt shows starting crates",
        screen.workspace.stage.values == ["box", "junk", "box", "bomb"],
    )
    stage = screen.workspace.stage
    belt_replay = screen.workspace.replay
    _run(screen, screen.current_challenge.solutions[0])
    # Sample the stage while the replay plays: some frames must be mid-animation.
    animated: list[bool] = []
    end = time.monotonic() + 10
    while time.monotonic() < end:
        animated.append(stage.animating)
        done = belt_replay.total and belt_replay.index == belt_replay.total
        if done and not belt_replay.playing and not stage.animating:
            break
        _pump(30)
    smoke.check("belt animates", any(animated), {"frames_animating": sum(animated)})
    smoke.check("belt ends in the right state", stage.values == ["box", "box"], stage.values)
    _shot(window, smoke, "3_level9_after_run")
    screen.shutdown()
    window.close_level()


def _verify(window: Any, smoke: Smoke, data_dir: Path) -> None:
    from PySide6.QtWidgets import QApplication, QFileDialog

    from pyobest.data.settings import AppSettings, load_settings

    smoke.check("no welcome after the first launch", window.pages.currentWidget() is window.home)
    saved = load_settings(window.store)
    smoke.check(
        "settings persist after restart",
        (saved.text_size, saved.volume, saved.playtest_log) == ("large", 30, True),
    )
    app = QApplication.instance()
    font_size = app.font().pointSize() if isinstance(app, QApplication) else None
    smoke.check(
        "large text applied at start",
        font_size == AppSettings(text_size="large").ui_point_size,
        font_size,
    )
    smoke.check(
        "settings screen shows saved values",
        window.settings.text_size.currentData() == "large" and window.settings.volume.value() == 30,
    )
    status = window.store.level_status("L01")
    total = window.store.total_xp()
    smoke.check("progress persists after restart", bool(status and status["completed"]), status)
    smoke.check("XP persists after restart", total >= 100, total)
    window.navigate("progress")
    smoke.check(
        "progress page shows the XP",
        window.progress_page.summary.text().endswith(f"{total} XP in total"),
        window.progress_page.summary.text(),
    )
    smoke.check("learn card shows completion", "Completed" in window.learn.status_text("L01"))
    _shot(window, smoke, "4_progress_after_restart")

    target = data_dir / "exported_playtest_log.json"
    original = QFileDialog.getSaveFileName
    QFileDialog.getSaveFileName = staticmethod(  # type: ignore[method-assign]
        lambda *a, **k: (str(target), "JSON files (*.json)")
    )
    try:
        window.navigate("settings")
        window.settings.export_log_btn.click()
    finally:
        QFileDialog.getSaveFileName = original  # type: ignore[method-assign]
    exported: dict[str, Any] = {}
    if target.exists():
        exported = json.loads(target.read_text(encoding="utf-8"))
    sessions = exported.get("sessions", [])
    smoke.check(
        "playtest log export works",
        bool(sessions) and any("L01" in s.get("levels", {}) for s in sessions),
        {"sessions": len(sessions)},
    )
    _shot(window, smoke, "5_settings_after_restart")


def run_smoke_test(phase: str, report: Path | None, data_dir: Path | None) -> int:
    if report is None or data_dir is None:
        return 2
    report = report.resolve()
    data_dir = data_dir.resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    report.parent.mkdir(parents=True, exist_ok=True)
    # Never the learner's own data: everything goes to the given folder.
    os.environ["PYOBEST_DATA_DIR"] = str(data_dir)

    from pyobest.services.applog import setup_logging
    from pyobest.ui.app import create_app
    from pyobest.ui.main_window import MainWindow

    setup_logging()
    app = create_app([])
    window = MainWindow()
    window.resize(1360, 860)
    window.show()
    _pump(500)
    smoke = Smoke(report)
    try:
        if phase == "setup":
            _setup(window, smoke)
        else:
            _verify(window, smoke, data_dir)
    except Exception as exc:  # noqa: BLE001 - a crash is a failed check, with its reason
        import traceback

        smoke.check("no crash", False, traceback.format_exception(exc))
    smoke.check("app log written", (data_dir / "logs" / "pyobest.log").exists())
    code = smoke.save(phase)
    window.close()
    app.processEvents()
    return code
