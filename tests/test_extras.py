"""Optional lessons, practical projects and the completion screen after Level 30."""

import subprocess
import sys

import pytest

from feature_scan import features
from pyobest.content.loader import all_levels, extra_levels
from pyobest.content.real_python import make_script
from pyobest.data.progress import ProgressStore
from pyobest.services.grading import grade
from pyobest.ui.main_window import MainWindow

RUN_TIMEOUT = 20_000
EXTRAS = extra_levels()
EXTRA_IDS = [lv.id for lv in EXTRAS]
# Features only the optional lessons teach (the core path never needs them).
OPTIONAL_FEATURES = {"X1": {"inherit"}, "X2": {"dunder_special", "property"}}


@pytest.fixture
def window(qtbot, tmp_path):
    w = MainWindow(ProgressStore(tmp_path / "progress.db"))
    qtbot.addWidget(w)
    w.show()
    yield w
    if w.level_screen is not None:
        w.level_screen.shutdown()


def wait_idle(qtbot, screen):
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)


def core_id(number: int) -> str:
    return next(lv.id for lv in all_levels() if lv.number == number)


# ----- content rules ------------------------------------------------------------------------
def test_extras_exist_as_the_curriculum_lists_them():
    titles = {(lv.kind, lv.title, lv.after) for lv in EXTRAS}
    assert titles == {
        ("optional", "Robot Families", 28),
        ("optional", "Robot Manners", 28),
        ("project", "Sensor Log Check", 20),
        ("project", "Lab Data Cleaner", 25),
        ("project", "Expense Tracker", 25),
        ("project", "Survey Summarizer", 30),
    }


def test_extras_follow_the_authoring_rules():
    for level in EXTRAS:
        assert level.predict.code and len(level.real_python_tip) > 80, level.id
        kinds = [c.kind for c in level.challenges]
        if level.kind == "optional":
            assert kinds == ["fill", "fix", "write"], level.id
        else:
            assert len(kinds) >= 3 and set(kinds) == {"write"}, level.id
            assert [c.carry_code for c in level.challenges] == [False] + [True] * (len(kinds) - 1)
        for ch in level.challenges:
            steps = [ch.hints.clue, ch.hints.pointer, ch.hints.partial, ch.hints.solution]
            assert all(s.strip() for s in steps) and len(set(steps)) == 4, (level.id, ch.id)
            assert len(ch.wrong_attempts) >= 2, (level.id, ch.id)
            if ch.kind == "write":
                assert len(ch.solutions) >= 2, (level.id, ch.id)


def test_extras_meet_no_error_type_their_level_has_not_taught():
    known: dict[int, set[str]] = {}
    seen: set[str] = set()
    for level in all_levels():
        for ch in level.challenges:
            for attempt in ch.wrong_attempts:
                g = grade(level, ch, attempt.code)
                if g.result is not None and g.result.error is not None:
                    seen.add(g.result.error.type)
        known[level.number] = set(seen)
    for level in EXTRAS:
        for ch in level.challenges:
            for attempt in ch.wrong_attempts:
                g = grade(level, ch, attempt.code)
                if g.result is not None and g.result.error is not None:
                    assert g.result.error.type in known[level.after], (level.id, ch.id)


def test_extras_use_only_concepts_taught_by_their_level():
    from test_levels import INTRODUCED

    for level in EXTRAS:
        shown = [c.code for c in level.lesson_cards] + [level.predict.setup, level.predict.code]
        for ch in level.challenges:
            shown += [ch.setup, ch.starter, ch.hints.partial, ch.hints.solution]
        used = set().union(*(features(code) for code in shown)) & set(INTRODUCED)
        allowed = OPTIONAL_FEATURES.get(level.id, set())
        early = sorted(f for f in used if INTRODUCED[f] > level.after and f not in allowed)
        assert early == [], (level.id, early)


@pytest.mark.parametrize("level_id", EXTRA_IDS)
def test_exported_script_runs_as_plain_python(tmp_path, level_id):
    level = next(lv for lv in EXTRAS if lv.id == level_id)
    ch = level.challenges[-1]
    path = tmp_path / "project.py"
    path.write_text(make_script(level, ch, ch.solutions[0]), encoding="utf-8")
    out = subprocess.run(
        [sys.executable, str(path)], capture_output=True, text=True, timeout=20, cwd=tmp_path
    )
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip()


# ----- in the app -----------------------------------------------------------------------------
def test_learn_lists_optional_lessons_and_locked_projects(window):
    assert window.learn.level_buttons["X1"].isEnabled()  # optional: never locked
    assert not window.learn.level_buttons["P1"].isEnabled()  # project: locked until Level 20
    assert window.learn.locks["P1"].isVisibleTo(window.learn)
    window.store.record_level(core_id(20), True, False, 100)
    window.refresh_marks()
    assert window.learn.level_buttons["P1"].isEnabled()
    assert not window.learn.locks["P1"].isVisibleTo(window.learn)
    assert not window.learn.level_buttons["P4"].isEnabled()


def test_optional_lessons_never_join_the_core_path(window):
    ids = [lv.id for lv in all_levels()]
    assert not set(EXTRA_IDS) & set(ids)
    assert window.next_level_after(core_id(28)).id == core_id(29)
    assert window.next_level_after("X1") is None


@pytest.mark.parametrize("level_id", EXTRA_IDS)
def test_extra_plays_end_to_end(qtbot, window, level_id):
    level = next(lv for lv in EXTRAS if lv.id == level_id)
    screen = window.open_level(level_id)
    assert screen.header.topic.text().startswith(
        "Optional lesson:" if level.kind == "optional" else "Project:"
    )
    for _ in level.lesson_cards:
        screen.lesson.next_btn.click()
    screen.predict.choose(level.predict.answer)
    screen.predict.continue_btn.click()
    screen.run_current()
    wait_idle(qtbot, screen)
    screen.workspace.replay.pause()
    screen.workspace.next_btn.click()
    for i, ch in enumerate(level.challenges):
        assert screen.current_challenge.id == ch.id
        wait_idle(qtbot, screen)
        if ch.carry_code:
            # A project stage starts from the learner's own code of the stage before.
            before = level.challenges[i - 1].solutions[0]
            assert screen.workspace.editor.code() == before
        screen.workspace.editor.set_code(ch.solutions[0])
        screen.run_current()
        wait_idle(qtbot, screen)
        assert screen.last_grade is not None and screen.last_grade.passed, (level_id, ch.id)
        screen.next_step()
    assert screen.phase == "real_python"
    screen.real_python.continue_btn.click()
    assert window.store.level_status(level_id)["completed"] == 1


def test_completion_screen_after_level_30(qtbot, window):
    final = all_levels()[-1]
    screen = window.open_level(final.id)
    assert screen.result_page.next_btn.text() == "What you can do now ▶"
    window.store.record_level(final.id, True, False, 100)
    screen.result_page.next_level.emit()
    page = window.completion
    assert window.learn_stack.currentWidget() is page
    assert set(page.sections) == {"Python foundations", "Selected intermediate skills"}
    assert "1 of 30 core levels completed" in page.summary.text()
    page.back_to_levels.emit()
    assert window.learn_stack.currentWidget() is window.learn
