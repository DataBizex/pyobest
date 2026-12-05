"""Spaced review: the schedule, the state changes, sessions and a time-travel run.

Time never really passes here: the store's clock is replaced, so days go by in
microseconds and every date is exact.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from pyobest.content.loader import all_levels, load_level
from pyobest.data.progress import DEMONSTRATED, RETAINED, ProgressStore
from pyobest.data.review import INTERVALS, RETRY_AFTER, ReviewSchedule
from pyobest.services.review import MAX_ITEMS, MIN_ITEMS, ReviewService, review_units
from pyobest.ui.main_window import MainWindow

START = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
RUN_TIMEOUT = 20_000


class Clock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        return self.now

    def travel(self, **delta: float) -> None:
        self.now += timedelta(**delta)


@pytest.fixture
def store(tmp_path):
    s = ProgressStore(tmp_path / "progress.db")
    s.clock = Clock()
    yield s
    s.close()


def complete(store, service, level_id, viewed=False, xp=100):
    """What the main window does when a level is finished."""
    store.record_level(level_id, completed=True, solution_viewed=viewed, xp=xp)
    service.level_progress(load_level(level_id), True, viewed)


def answer_all(items, right=True):
    for item in items:
        item.passed = right


# ----- the schedule -------------------------------------------------------------------------
def test_schedule_is_one_then_three_then_seven_days(store):
    schedule = ReviewSchedule(store)
    assert [i.days for i in INTERVALS] == [1, 3, 7]
    schedule.demonstrate("L07", ["LIST.LITERAL"])
    state = schedule.state("LIST.LITERAL")
    assert state.step == 0 and not state.retained
    assert state.due_at == START + timedelta(days=1)

    store.clock.travel(hours=23)
    assert schedule.record("LIST.LITERAL", True) is None  # not due yet: nothing moves
    assert schedule.state("LIST.LITERAL").step == 0

    store.clock.travel(hours=1)
    state = schedule.record("LIST.LITERAL", True)
    assert state.step == 1 and state.retained
    assert state.due_at == store.clock.now + timedelta(days=3)

    store.clock.travel(days=3)
    state = schedule.record("LIST.LITERAL", True)
    assert state.step == 2 and state.due_at == store.clock.now + timedelta(days=7)

    store.clock.travel(days=7)
    state = schedule.record("LIST.LITERAL", True)
    assert state.step == 3 and state.settled and state.due_at is None
    store.clock.travel(days=60)
    assert schedule.due() == []


def test_a_miss_brings_the_concept_back_sooner_and_keeps_retained(store):
    schedule = ReviewSchedule(store)
    schedule.demonstrate("L07", ["LIST.LITERAL"])
    store.clock.travel(days=1)
    schedule.record("LIST.LITERAL", True)  # retained, next in 3 days
    store.clock.travel(days=3)
    state = schedule.record("LIST.LITERAL", False)
    assert state.retained  # a miss never takes Retained away
    assert state.step == 0 and state.lapses == 1
    assert state.due_at == store.clock.now + RETRY_AFTER
    assert INTERVALS[0] > RETRY_AFTER  # sooner than any success would schedule it


def test_a_miss_before_retained_is_retried_after_half_a_day(store):
    schedule = ReviewSchedule(store)
    schedule.demonstrate("L07", ["LIST.LITERAL"])
    store.clock.travel(days=1)
    state = schedule.record("LIST.LITERAL", False)
    assert not state.retained and state.step == 0
    store.clock.travel(hours=11)
    assert schedule.due() == []
    store.clock.travel(hours=1)
    assert [s.concept_id for s in schedule.due()] == ["LIST.LITERAL"]


def test_demonstrating_again_keeps_the_place_on_the_schedule(store):
    schedule = ReviewSchedule(store)
    assert schedule.demonstrate("L07", ["A", "B"]) == ["A", "B"]
    store.clock.travel(days=1)
    schedule.record("A", True)
    assert schedule.demonstrate("L07", ["A", "B"]) == []
    assert schedule.state("A").step == 1


# ----- levels and review units ---------------------------------------------------------------
def test_every_core_level_has_review_units_and_fresh_questions():
    for level in all_levels():
        units = review_units(level)
        assert units and level.id not in units, level.id  # real concepts from the inventory
        assert level.review_questions, level.id
    assert review_units(load_level("P1")) == ["P1"]  # a project is one unit


def test_only_a_clean_completion_puts_a_level_on_the_schedule(store):
    service = ReviewService(store)
    complete(store, service, "L07", viewed=True)
    assert service.schedule.states() == []
    store.clock.travel(hours=1)
    complete(store, service, "L07")
    assert {s.concept_id for s in service.schedule.states()} == set(review_units(load_level("L07")))


def test_level_becomes_retained_only_after_every_concept_passes_a_review(store):
    service = ReviewService(store)
    complete(store, service, "L07")
    assert store.mastery("L07") == DEMONSTRATED
    store.clock.travel(days=1)
    items = service.build_session()
    l07 = [i for i in items if i.level.id == "L07"]
    assert l07 and all(i.counts for i in l07)
    answer_all(items)
    summary = service.finish(items)
    assert set(summary.newly_retained) == set(review_units(load_level("L07")))
    assert summary.retained_levels == ["L07"]
    assert store.mastery("L07") == RETAINED


def test_sync_schedules_levels_demonstrated_before_reviews_existed(store):
    store.record_level("L03", completed=True, solution_viewed=False, xp=100)
    service = ReviewService(store)
    assert service.schedule.states() == []
    service.sync()
    assert {s.concept_id for s in service.schedule.states()} == set(review_units(load_level("L03")))


# ----- sessions ------------------------------------------------------------------------------
def test_session_has_five_to_eight_items_from_due_levels(store):
    service = ReviewService(store)
    for level_id in ("L02", "L03", "L07", "L09"):
        complete(store, service, level_id)
    store.clock.travel(days=1, minutes=1)
    items = service.build_session()
    assert MIN_ITEMS <= len(items) <= MAX_ITEMS
    assert {i.kind for i in items} == {"predict", "fill", "fix"}
    assert {i.level.id for i in items} == {"L02", "L03", "L07", "L09"}  # every due level
    # The session opens with a fresh review question, not one already answered.
    assert items[0].predict in items[0].level.review_questions


def test_many_due_levels_still_mix_the_kinds(store):
    service = ReviewService(store)
    for level in all_levels()[:12]:
        complete(store, service, level.id)
    store.clock.travel(days=1, minutes=1)
    items = service.build_session()
    assert len(items) == MAX_ITEMS
    assert len({i.level.id for i in items}) == MAX_ITEMS  # one item from each of 8 levels
    kinds = [i.kind for i in items]
    assert {"predict", "fill", "fix"} <= set(kinds)
    assert kinds.count("predict") <= MAX_ITEMS // 2


def test_a_short_session_is_filled_up_with_extra_practice(store):
    service = ReviewService(store)
    complete(store, service, "L02")
    store.clock.travel(hours=12)
    complete(store, service, "L03")  # due 12 hours after L02
    store.clock.travel(hours=13)  # L02 is due, L03 not yet
    items = service.build_session()
    counted = [i for i in items if i.counts]
    practice = [i for i in items if not i.counts]
    assert {i.level.id for i in counted} == {"L02"}
    assert practice and {i.level.id for i in practice} == {"L03"}
    assert len(items) == MIN_ITEMS
    before = service.schedule.state(review_units(load_level("L03"))[0])
    answer_all(items, right=False)
    service.finish(items)
    assert service.schedule.state(before.concept_id) == before  # practice moves nothing


def test_nothing_due_means_no_session(store):
    service = ReviewService(store)
    assert service.build_session() == []
    complete(store, service, "L02")
    assert service.build_session() == []


def test_skipped_items_change_nothing_and_a_viewed_solution_is_a_miss(store):
    service = ReviewService(store)
    complete(store, service, "L09")
    store.clock.travel(days=1)
    items = service.build_session()
    summary = service.finish(items)  # everything skipped
    assert summary.passed == [] and summary.again == []
    assert len(service.due_units()) == len(review_units(load_level("L09")))

    items = service.build_session()
    answer_all(items)
    items[0].solution_viewed = True
    summary = service.finish(items)
    assert summary.passed == [] and len(summary.again) == len(review_units(load_level("L09")))
    assert store.mastery("L09") == DEMONSTRATED


def test_reviews_never_remove_completion_or_cost_xp(store):
    service = ReviewService(store)
    complete(store, service, "L08", xp=130)
    before = store.level_status("L08")
    store.clock.travel(days=1)
    items = service.build_session()
    answer_all(items, right=False)
    service.finish(items)
    after = store.level_status("L08")
    assert after["completed"] == 1 and after["best_xp"] == 130 == store.total_xp()
    assert after["demonstrated_at"] == before["demonstrated_at"]


def test_reset_progress_clears_the_schedule_and_predictions(store):
    service = ReviewService(store)
    complete(store, service, "L02")
    store.record_prediction("L02", 1, True)
    data = store.export_data()
    assert data["concept_reviews"] and data["predictions"]
    store.reset_progress()
    assert service.schedule.states() == [] and store.predictions() == []


# ----- time travel ---------------------------------------------------------------------------
def test_time_travel_from_demonstrated_to_retained_over_eleven_days(store):
    """Day 0 finish Level 7; review on day 1, miss on day 4, retry, then settle."""
    service = ReviewService(store)
    units = review_units(load_level("L07"))
    complete(store, service, "L07")
    assert store.mastery("L07") == DEMONSTRATED

    for hours in (1, 12, 23):  # same day: nothing to review yet
        store.clock.now = START + timedelta(hours=hours)
        assert service.build_session() == []

    store.clock.now = START + timedelta(days=1)  # day 1: first review, all right
    items = service.build_session()
    assert items and all(i.level.id == "L07" for i in items)
    answer_all(items)
    summary = service.finish(items)
    assert store.mastery("L07") == RETAINED
    assert set(summary.newly_retained) == set(units)
    assert summary.next_due == store.clock.now + timedelta(days=3)

    store.clock.now = START + timedelta(days=2)  # day 2: nothing due
    assert service.build_session() == []

    store.clock.now = START + timedelta(days=4)  # day 4: second review, a miss
    items = service.build_session()
    answer_all(items, right=False)
    summary = service.finish(items)
    assert {s.concept_id for s in summary.again} == set(units)
    assert store.mastery("L07") == RETAINED  # never lowered
    assert store.level_status("L07")["completed"] == 1

    store.clock.now = START + timedelta(days=4, hours=11)  # retry not due yet
    assert service.build_session() == []
    store.clock.now = START + timedelta(days=4, hours=12)  # half a day later: back
    items = service.build_session()
    answer_all(items)
    service.finish(items)
    for unit in units:
        assert service.schedule.state(unit).step == 1  # stepped back, then forward

    store.clock.now = START + timedelta(days=7, hours=12)
    answer_all(items := service.build_session())
    service.finish(items)
    store.clock.now = START + timedelta(days=14, hours=12)
    answer_all(items := service.build_session())
    service.finish(items)
    assert all(service.schedule.state(u).settled for u in units)
    store.clock.now = START + timedelta(days=120)
    assert service.build_session() == []


def test_a_clean_replay_once_due_counts_as_the_review(store):
    service = ReviewService(store)
    complete(store, service, "L04")
    store.clock.travel(hours=5)
    complete(store, service, "L04")  # an immediate replay is not a review
    assert store.mastery("L04") == DEMONSTRATED
    store.clock.travel(days=1)
    complete(store, service, "L04")
    assert store.mastery("L04") == RETAINED


# ----- the review screen ---------------------------------------------------------------------
@pytest.fixture
def window(qtbot, store):
    w = MainWindow(store)
    qtbot.addWidget(w)
    w.show()
    yield w
    w.review_screen.shutdown()
    if w.level_screen is not None:
        w.level_screen.shutdown()


def test_review_session_through_the_screen(qtbot, window, store):
    service = window.review
    complete(store, service, "L09")
    complete(store, service, "L08")
    window.refresh_marks()
    assert not window.home.review_btn.isEnabled()
    assert "Next review in 24 hours" in window.home.review_text.text()

    store.clock.travel(days=1)
    window.navigate("home")
    assert window.home.review_btn.isEnabled()
    screen = window.start_review()
    assert screen is not None and window.pages.currentWidget() is screen
    total = len(screen.items)
    assert MIN_ITEMS <= total <= MAX_ITEMS
    seen_kinds = set()
    while screen.summary is None:
        item = screen.item
        seen_kinds.add(item.kind)
        assert not screen.next_btn.isEnabled()
        if item.predict is not None:
            screen.page.choose(item.predict.answer)
        else:
            qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
            screen.workspace.editor.set_code(item.challenge.solutions[0])
            screen.run_current()
            qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
            assert screen.workspace.feedback.status == "success"
        assert screen.next_btn.isEnabled()
        screen.next_btn.click()
    assert seen_kinds == {"predict", "fill", "fix"}
    assert screen.summary.correct == total
    assert any("Retained" in line for line in screen.result_lines)
    assert store.mastery("L09") == RETAINED and store.mastery("L08") == RETAINED
    assert window.learn.status_text("L09").endswith("★ Retained")
    screen.next_btn.click()  # Back to Home
    assert window.pages.currentWidget() is window.home
    assert not window.home.review_btn.isEnabled()


def test_review_hints_are_free_but_a_full_solution_brings_it_back_sooner(qtbot, window, store):
    complete(store, window.review, "L09")
    store.clock.travel(days=1)
    screen = window.start_review()
    while screen.item.challenge is None:
        screen.page.choose(screen.item.predict.answer)
        screen.next_btn.click()
    for _ in range(4):
        screen.give_hint()
    assert screen.item.solution_viewed
    assert "nothing is lost" in screen.workspace.hint_box.text()
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
    screen.workspace.editor.set_code(screen.item.challenge.hints.solution)
    screen.run_current()
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
    summary = screen.finish()
    assert summary.again and store.mastery("L09") == DEMONSTRATED
    assert store.total_xp() == 100
