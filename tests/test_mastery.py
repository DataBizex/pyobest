"""Mastery states (Not yet, Developing, Demonstrated, Retained) and completion marks."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta

import pytest

from pyobest.content.loader import all_levels
from pyobest.data.progress import (
    DEMONSTRATED,
    DEVELOPING,
    MASTERY_LABELS,
    NOT_YET,
    RETAINED,
    ProgressStore,
)
from pyobest.ui.main_window import MainWindow

RUN_TIMEOUT = 20_000
START = datetime(2026, 11, 1, 9, 0, tzinfo=UTC)


class Clock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def store(tmp_path):
    s = ProgressStore(tmp_path / "progress.db")
    s.clock = Clock()
    yield s
    s.close()


def test_not_yet_then_developing_after_a_passed_challenge(store):
    assert store.mastery("L04") == NOT_YET
    store.record_attempt("L04", "fill", passed=False)
    assert store.mastery("L04") == NOT_YET  # a failed run is not progress yet
    store.record_attempt("L04", "fill", passed=True)
    assert store.mastery("L04") == DEVELOPING


def test_completion_with_a_solution_viewed_is_developing_and_keeps_its_mark(store):
    store.record_level("L05", completed=True, solution_viewed=True, xp=100)
    status = store.level_status("L05")
    assert status["completed"] == 1 and status["solution_viewed"] == 1
    assert store.mastery("L05") == DEVELOPING


def test_clean_completion_is_demonstrated(store):
    store.record_level("L06", completed=True, solution_viewed=True, xp=100)
    store.clock.now += timedelta(minutes=10)
    store.record_level("L06", completed=True, solution_viewed=False, xp=100)
    assert store.mastery("L06") == DEMONSTRATED
    assert store.level_status("L06")["solution_viewed"] == 0


def test_viewing_a_solution_later_never_removes_completion_or_mastery(store):
    store.record_level("L07", completed=True, solution_viewed=False, xp=100)
    assert store.mastery("L07") == DEMONSTRATED
    # Replay, look at the full solution, finish again.
    store.record_level("L07", completed=False, solution_viewed=True, xp=40)
    store.record_level("L07", completed=True, solution_viewed=True, xp=100)
    status = store.level_status("L07")
    assert status["completed"] == 1
    assert status["solution_viewed"] == 0  # the earlier clean completion still counts
    assert store.mastery("L07") == DEMONSTRATED


def _complete(store, review, level_id, viewed=False):
    from pyobest.content.loader import load_level

    store.record_level(level_id, completed=True, solution_viewed=viewed, xp=100)
    review.level_progress(load_level(level_id), True, viewed)


def test_retained_needs_a_clean_completion_a_day_later(store):
    """A clean replay once the level's concepts are due counts as their review."""
    from pyobest.services.review import ReviewService

    review = ReviewService(store)
    _complete(store, review, "L08")
    store.clock.now += timedelta(hours=23)
    _complete(store, review, "L08")
    assert store.mastery("L08") == DEMONSTRATED  # too soon to count as retained
    store.clock.now += timedelta(hours=2)
    _complete(store, review, "L08", viewed=True)
    assert store.mastery("L08") == DEMONSTRATED  # a day later, but with the solution
    _complete(store, review, "L08")
    assert store.mastery("L08") == RETAINED
    # Retained stays, even after a later look at a solution.
    store.clock.now += timedelta(days=3)
    _complete(store, review, "L08", viewed=True)
    assert store.mastery("L08") == RETAINED
    assert store.level_status("L08")["completed"] == 1


def test_a_record_alone_never_makes_a_level_retained(store):
    """Retained only comes from a later review, not from saving a completion."""
    store.record_level("L08", completed=True, solution_viewed=False, xp=100)
    store.clock.now += timedelta(days=5)
    store.record_level("L08", completed=True, solution_viewed=False, xp=100)
    assert store.mastery("L08") == DEMONSTRATED


def test_reset_progress_goes_back_to_not_yet(store):
    store.record_attempt("L09", "fill", passed=True)
    store.record_level("L09", completed=True, solution_viewed=False, xp=100)
    store.reset_progress()
    assert store.mastery("L09") == NOT_YET


def test_old_progress_files_get_the_new_columns(tmp_path):
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        "CREATE TABLE level_progress (level_id TEXT PRIMARY KEY, completed INTEGER NOT NULL "
        "DEFAULT 0, solution_viewed INTEGER NOT NULL DEFAULT 0, best_xp INTEGER NOT NULL "
        "DEFAULT 0, completed_at TEXT);"
        "INSERT INTO level_progress VALUES ('L02', 1, 0, 100, '2026-10-01T10:00:00+00:00');"
    )
    conn.commit()
    conn.close()
    store = ProgressStore(path)
    assert store.level_status("L02")["best_xp"] == 100
    assert store.mastery("L02") == DEVELOPING  # completed before mastery was recorded
    store.record_level("L02", completed=True, solution_viewed=False, xp=100)
    assert store.mastery("L02") == DEMONSTRATED
    store.close()


def test_labels_always_have_an_icon_and_a_word():
    for state, text in MASTERY_LABELS.items():
        icon, word = text.split(" ", 1)
        assert icon and word, state


# ----- through the real level screen ------------------------------------------------------
def _play(qtbot, window, level_id: str, view_solution: bool) -> None:
    screen = window.open_level(level_id)
    screen.start_challenges()
    for ch in screen.level.challenges:
        qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
        if view_solution:
            for _ in range(4):
                screen.give_hint()
        screen.workspace.editor.set_code(ch.solutions[0])
        screen.run_current()
        qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
        assert screen.last_grade.passed
        screen.next_step()
    screen.real_python.continue_btn.click()
    assert screen.phase == "result"


def test_marks_and_mastery_update_on_every_screen(qtbot, tmp_path):
    store = ProgressStore(tmp_path / "p.db")
    clock = Clock()
    store.clock = clock
    w = MainWindow(store)
    qtbot.addWidget(w)
    for level in all_levels():
        assert w.learn.status_text(level.id) == "○ Not yet"

    _play(qtbot, w, "L04", view_solution=True)
    assert w.learn.status_text("L04") == "✔ Completed (solution viewed)   ◐ Developing"
    assert w.level_screen.header.mastery.text().endswith("◐ Developing")

    clock.now += timedelta(hours=1)
    _play(qtbot, w, "L04", view_solution=False)
    assert w.learn.status_text("L04") == "✔ Completed   ● Demonstrated"
    assert w.level_screen.header.mastery.text().endswith("● Demonstrated")

    clock.now += timedelta(days=2)
    _play(qtbot, w, "L04", view_solution=True)  # a look at the solution keeps everything
    assert w.learn.status_text("L04") == "✔ Completed   ● Demonstrated"
    _play(qtbot, w, "L04", view_solution=False)
    assert w.learn.status_text("L04") == "✔ Completed   ★ Retained"
    w.level_screen.shutdown()

    w.navigate("progress")
    table = w.progress_page.table
    rows = {table.item(r, 0).text(): r for r in range(table.rowCount())}
    r = rows["4. Text Lab"]
    assert table.horizontalHeaderItem(2).text() == "Mastery"
    assert table.item(r, 1).text() == "✔ Completed"
    assert table.item(r, 2).text() == "★ Retained"
    assert table.item(rows["5. BOSS: Type Glitch"], 2).text() == "○ Not yet"
