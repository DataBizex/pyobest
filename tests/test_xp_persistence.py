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
    window.open_level(level_id)
    total = play_open_level(qtbot, window, base_xp)
    window.level_screen.result_page.back_to_levels.emit()
    assert window.level_screen is None
    return total


def play_open_level(qtbot, window, base_xp):
    """Play the level that is open from its first card to its result screen."""
    store = window.store
    screen = window.level_screen
    level_id = screen.level.id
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


def test_every_level_in_order_is_reachable_and_completable(qtbot, window, store):
    """A learner starts at Level 1 and only uses the Next level button.

    Every level runs through the real worker process; XP is checked after every
    step, and the Progress page, Learn cards and mastery agree at the end.
    """
    from pyobest.content.loader import all_levels
    from pyobest.data.progress import DEMONSTRATED

    window.navigate("learn")
    window.learn.level_buttons["L01"].click()
    seen, total = [], 0
    while True:
        screen = window.level_screen
        assert screen is not None
        seen.append(screen.level.number)
        total = play_open_level(qtbot, window, total)
        next_btn = screen.result_page.next_btn
        assert next_btn.isVisibleTo(screen.result_page)
        if next_btn.text() == "What you can do now ▶":
            break  # the last core level leads to the completion screen
        assert next_btn.text().startswith("Next level:")
        next_btn.click()
        assert window.level_screen is not screen

    count = len(all_levels())
    assert seen == list(range(1, count + 1))
    per_level = XP_PREDICT + 3 * XP_CHALLENGE
    assert total == store.total_xp() == count * per_level
    next_btn.click()
    assert window.learn_stack.currentWidget() is window.completion
    assert window.completion.summary.text().startswith(
        f"{count} of {count} core levels completed, {count * per_level} XP."
    )
    window.completion.back_to_levels.emit()
    window.navigate("progress")
    assert window.progress_page.summary.text().endswith(f"{count * per_level} XP in total")
    table = window.progress_page.table
    assert table.rowCount() == count
    for r in range(count):
        assert table.item(r, 1).text() == "✔ Completed"
        assert table.item(r, 2).text() == "● Demonstrated"
        assert table.item(r, 3).text() == str(per_level)
    for level in all_levels():
        assert store.mastery(level.id) == DEMONSTRATED
        assert window.learn.status_text(level.id) == "✔ Completed   ● Demonstrated"
