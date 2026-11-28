"""Learner code that misbehaves: friendly, accurate messages and a UI that never freezes.

Every case runs through the real level screen and the real worker process.
"""

from __future__ import annotations

import threading
import time

import psutil
import pytest
from PySide6.QtCore import QTimer

from pyobest.data.progress import ProgressStore
from pyobest.engine.sandbox import RunRequest, run_code
from pyobest.ui.main_window import MainWindow

RUN_TIMEOUT = 30_000
L09_FILL = 'crates.remove("junk")\ncrates.pop()\n'


@pytest.fixture
def screen(qtbot, tmp_path):
    w = MainWindow(ProgressStore(tmp_path / "progress.db"))
    qtbot.addWidget(w)
    w.show()
    s = w.open_level("L09")
    s.start_challenges()
    qtbot.waitUntil(lambda: not s.runner.busy, timeout=RUN_TIMEOUT)
    yield s
    s.shutdown()


def run_and_check_responsive(qtbot, screen, code: str) -> None:
    """Run code; while it runs, the Qt event loop must keep handling timers."""
    ticks: list[float] = []
    timer = QTimer()
    timer.timeout.connect(lambda: ticks.append(time.monotonic()))
    timer.start(50)
    screen.workspace.editor.set_code(code)
    started = time.monotonic()
    screen.run_current()
    assert screen.runner.busy
    assert not screen.workspace.run_btn.isEnabled()  # no second run while one is going
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
    elapsed = time.monotonic() - started
    timer.stop()
    # Runs that end almost at once (a syntax error never starts a worker) leave no
    # time for ticks; every longer run must have kept the event loop going.
    if elapsed > 0.5:
        assert len(ticks) >= int(elapsed / 0.05) // 3, "the UI froze during the run"
    assert screen.workspace.run_btn.isEnabled()


def assert_can_run_again(qtbot, screen) -> None:
    screen.workspace.editor.set_code(L09_FILL)
    screen.run_current()
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
    assert screen.last_grade.passed
    assert screen.workspace.feedback.status == "success"


def feedback(screen) -> str:
    return screen.workspace.feedback.text()


def errors_tab(screen) -> str:
    return screen.workspace.errors.toPlainText()


def test_infinite_loop_times_out_with_a_friendly_message(qtbot, screen):
    run_and_check_responsive(qtbot, screen, "while True:\n    pass\n")
    assert screen.workspace.feedback.status == "error"
    assert "took too long" in feedback(screen)
    assert "loop that never ends" in errors_tab(screen)
    assert "3 seconds" in errors_tab(screen)
    assert_can_run_again(qtbot, screen)


def test_huge_output_is_cut_with_a_clear_notice(qtbot, screen):
    run_and_check_responsive(qtbot, screen, "while True:\n    print('crate')\n")
    out = screen.workspace.output.toPlainText()
    assert out.endswith("[Output was cut at 10,000 characters.]")
    assert "printed too much" in feedback(screen)
    assert_can_run_again(qtbot, screen)


def test_input_in_a_challenge_without_input_is_explained(qtbot, screen):
    run_and_check_responsive(qtbot, screen, 'name = input("Your name? ")\n')
    assert "does not use input()" in feedback(screen)
    assert "Python says: EOFError" in errors_tab(screen)
    assert_can_run_again(qtbot, screen)


def test_input_with_planned_answers_still_works():
    result = run_code(RunRequest(code="a = input()\nb = input()\n", inputs=["1"]))
    from pyobest.engine.errors import translate

    exp = translate(result.error, "a = input()\nb = input()\n", {})
    assert exp.title == "Your code asked for more input than this challenge gives."


def test_syntax_error_marks_the_line_and_explains(qtbot, screen):
    run_and_check_responsive(qtbot, screen, 'crates.remove("junk"\ncrates.pop()\n')
    assert screen.workspace.editor.error_line == 1
    text = errors_tab(screen)
    assert "Python could not read line 1." in text
    assert "typing mistake" in text
    assert "Python says: SyntaxError" in text  # the real error stays visible
    assert screen.workspace.feedback.status == "error"
    assert_can_run_again(qtbot, screen)
    assert screen.workspace.editor.error_line is None


def _kill_worker_soon(delay: float = 1.0) -> threading.Thread:
    """Kill the worker process from outside, like a crash or Task Manager would."""

    def kill() -> None:
        time.sleep(delay)
        me = psutil.Process()
        for child in me.children(recursive=True):
            try:
                if "multiprocessing" in " ".join(child.cmdline()):
                    child.kill()
            except psutil.Error:
                pass

    thread = threading.Thread(target=kill, daemon=True)
    thread.start()
    return thread


def test_killed_worker_is_reported_and_the_app_recovers(qtbot, screen):
    killer = _kill_worker_soon()
    run_and_check_responsive(qtbot, screen, "while True:\n    pass\n")
    killer.join()
    assert "stopped unexpectedly" in feedback(screen)
    assert "Press Run to try again" in errors_tab(screen)
    assert not screen.last_grade.result.timed_out
    assert_can_run_again(qtbot, screen)


def test_killed_worker_in_the_engine():
    killer = _kill_worker_soon(0.8)
    result = run_code(RunRequest(code="while True:\n    pass\n", time_limit_s=10))
    killer.join()
    assert result.error is not None and result.error.type == "WorkerCrash"
    assert not result.timed_out and not result.memory_exceeded
    assert result.duration_ms < 8000
    assert run_code(RunRequest(code="x = 1\n")).ok


def test_deep_recursion_is_explained(qtbot, screen):
    run_and_check_responsive(qtbot, screen, "def smash(n):\n    return smash(n + 1)\nsmash(0)\n")
    assert "kept calling itself" in feedback(screen)
    assert screen.workspace.editor.error_line == 2
    assert_can_run_again(qtbot, screen)


@pytest.mark.parametrize(
    "code",
    [
        "crates = [0] * (10 ** 10)\n",  # one huge request: MemoryError at once
        "data = []\nwhile True:\n    data.append('x' * 1000000)\n",  # grows until stopped
    ],
)
def test_memory_hungry_code_is_stopped(qtbot, screen, code):
    run_and_check_responsive(qtbot, screen, code)
    assert "used too much memory" in feedback(screen)
    assert "keeps growing" in errors_tab(screen)
    assert_can_run_again(qtbot, screen)
