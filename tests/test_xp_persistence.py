"""XP earned in a level must reach the SQLite progress store as soon as it is earned.

Regression test: XP used to be written only when a level was fully completed, so the
Progress page showed 0 XP while the level header already showed the XP earned.
"""

import pytest

from pyobest.data.progress import ProgressStore
from pyobest.services.level_session import XP_CHALLENGE, XP_PREDICT
from pyobest.ui.main_window import MainWindow

RUN_TIMEOUT = 20_000


@pytest.fixture
def store(tmp_path):
    s = ProgressStore(tmp_path / "progress.db")
    yield s


@pytest.fixture
def window(qtbot, store):
    w = MainWindow(store)
    qtbot.addWidget(w)
    w.show()
    yield w
    if w.level_screen is not None:
        w.level_screen.shutdown()


def wait_idle(qtbot, screen):
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)


def play_level(qtbot, window, level_id, base_xp):
    """Play a level through the real UI flow, checking the stored total at every step."""
    store = window.store
    screen = window.open_level(level_id)
    for _ in screen.level.lesson_cards:
        screen.lesson.next_btn.click()
    assert screen.phase == "predict"

    screen.predict.choose(screen.level.predict.answer)
    assert screen.session.xp == XP_PREDICT
    # Predict XP is saved right away, before any challenge is played.
    assert store.total_xp() == base_xp + XP_PREDICT
    # The level header shows the same XP the store now holds.
    assert screen.header.xp.text() == f"★ {XP_PREDICT} XP"

    screen.predict.continue_btn.click()
    assert screen.phase == "observe"
    screen.next_step()
    assert screen.phase == "challenge"

    for n, ch in enumerate(screen.level.challenges, start=1):
        wait_idle(qtbot, screen)
        screen.workspace.editor.set_code(ch.solutions[0])
        screen.run_current()
        wait_idle(qtbot, screen)
        assert screen.last_grade is not None and screen.last_grade.passed, (level_id, ch.id)
        expected = base_xp + XP_PREDICT + n * XP_CHALLENGE
        assert store.total_xp() == expected, (level_id, ch.id)
        screen.next_step()

    assert screen.phase == "real_python"
    screen.real_python.continue_btn.click()
    assert screen.phase == "result"
    level_xp = XP_PREDICT + len(screen.level.challenges) * XP_CHALLENGE
    assert store.level_status(level_id)["best_xp"] == level_xp
    assert store.level_status(level_id)["completed"] == 1
    screen.result_page.back_to_levels.emit()
    assert window.level_screen is None
    return base_xp + level_xp


def test_xp_is_saved_as_it_is_earned_and_accumulates(qtbot, window, store, tmp_path):
    assert store.total_xp() == 0
    total = 0
    for level_id in ("L02", "L08", "L09"):
        total = play_level(qtbot, window, level_id, total)
        window.navigate("progress")
        assert window.progress_page.summary.text().endswith(f"{total} XP in total")
    assert total == 3 * (XP_PREDICT + 3 * XP_CHALLENGE)

    # The total is committed to disk: a fresh connection sees the same number.
    fresh = ProgressStore(tmp_path / "progress.db")
    assert fresh.total_xp() == total
    fresh.close()


def test_xp_from_an_unfinished_level_is_kept(qtbot, window, store):
    screen = window.open_level("L02")
    for _ in screen.level.lesson_cards:
        screen.lesson.next_btn.click()
    screen.predict.choose(screen.level.predict.answer)
    screen.predict.continue_btn.click()
    screen.next_step()
    wait_idle(qtbot, screen)
    screen.workspace.editor.set_code(screen.current_challenge.solutions[0])
    screen.run_current()
    wait_idle(qtbot, screen)
    assert screen.session.xp == XP_PREDICT + XP_CHALLENGE

    # Leave the level half way through (switch to the Progress page).
    window.navigate("progress")
    assert store.total_xp() == XP_PREDICT + XP_CHALLENGE
    assert window.progress_page.summary.text().endswith(f"{XP_PREDICT + XP_CHALLENGE} XP in total")
    status = store.level_status("L02")
    assert status is not None and status["completed"] == 0


def test_replaying_a_level_keeps_the_best_xp(qtbot, window, store):
    total = play_level(qtbot, window, "L02", 0)
    # Replaying a finished level does not count its XP twice.
    screen = window.open_level("L02")
    for _ in screen.level.lesson_cards:
        screen.lesson.next_btn.click()
    screen.predict.choose(screen.level.predict.answer)
    assert store.total_xp() == total
    assert store.level_status("L02")["completed"] == 1


def test_play_again_lets_predict_be_answered_again(qtbot, window, store):
    play_level(qtbot, window, "L02", 0)
    screen = window.open_level("L02")
    screen.restart()  # same path as the "Play again" button
    screen.predict.choose(0 if screen.level.predict.answer else 1)  # first a wrong answer
    screen.restart()
    assert all(btn.isEnabled() for btn in screen.predict.option_buttons)
    assert not screen.predict.continue_btn.isEnabled()
    screen.predict.choose(screen.level.predict.answer)
    assert screen.session.xp == XP_PREDICT
