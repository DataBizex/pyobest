"""The optional starting-point check for learners who know some Python already."""

from __future__ import annotations

import pytest

from pyobest.content.loader import all_levels, extra_levels, load_start_check
from pyobest.data.progress import ProgressStore
from pyobest.data.settings import set_start_level, start_level
from pyobest.engine.sandbox import RunRequest, run_code
from pyobest.ui.main_window import MainWindow
from pyobest.ui.screens.start_check import start_from


def test_check_answers_match_real_output():
    check = load_start_check()
    assert 3 <= len(check.questions) <= 6  # a few questions, not an exam
    numbers = {lv.number for lv in all_levels()}
    for q in check.questions:
        assert q.opens in numbers
        p = q.predict
        result = run_code(RunRequest(code=p.code, setup_code=p.setup))
        assert result.ok, (q.opens, result.error)
        assert p.options[p.answer] in result.stdout, q.opens
        wrong = [o for i, o in enumerate(p.options) if i != p.answer]
        assert all(o.strip() != result.stdout.strip() for o in wrong), q.opens


def test_start_comes_from_the_leading_right_answers():
    check = load_start_check()
    opens = [q.opens for q in check.questions]
    assert start_from(check, []) == 1
    assert start_from(check, [False, True, True]) == 1
    assert start_from(check, [True]) == opens[0]
    assert start_from(check, [True, True, False, True]) == opens[1]
    assert start_from(check, [True] * len(opens)) == opens[-1]


def test_start_level_only_moves_forward(tmp_path):
    store = ProgressStore(tmp_path / "p.db")
    assert start_level(store) == 1
    set_start_level(store, 11)
    set_start_level(store, 6)  # nothing opened is ever locked again
    assert start_level(store) == 11
    store.reset_progress()
    assert start_level(store) == 11
    store.close()


@pytest.fixture
def window(qtbot, tmp_path):
    w = MainWindow(ProgressStore(tmp_path / "progress.db"))
    qtbot.addWidget(w)
    w.show()
    yield w
    if w.level_screen is not None:
        w.level_screen.shutdown()


def test_beginner_can_skip_the_check(window):
    window.show_welcome()
    window.welcome.show_card(2)
    assert window.welcome.check_btn.isVisible()
    screen = window.show_start_check("Ada")
    screen.skip_btn.click()
    assert window.level_screen.level.id == "L01"
    assert start_level(window.store) == 1
    assert not any(window.learn.is_opened_by_check(lv.id) for lv in all_levels())


def test_experienced_learner_starts_further_on_without_completions(window):
    window.show_welcome()
    window.welcome.show_card(2)
    window.welcome.nickname.setText("Grace")
    window.welcome.check_btn.click()
    screen = window.start_check
    assert window.pages.currentWidget() is screen
    check = screen.check
    for i in range(2):  # two right answers, then a miss
        screen.choose(check.questions[i].predict.answer)
        if i == 0:
            screen.next_btn.click()
    wrong = 0 if check.questions[2].predict.answer else 1
    screen.next_btn.click()
    screen.choose(wrong)
    assert screen.start_btn.isVisible()
    expected = check.questions[1].opens
    assert f"Level {expected}" in screen.start_btn.text()
    screen.start_btn.click()

    store = window.store
    assert store.get_nickname() == "Grace"
    assert start_level(store) == expected
    assert window.level_screen.level.number == expected
    assert store.completed_ids() == set()  # opened, never marked complete
    for level in all_levels():
        assert window.learn.is_opened_by_check(level.id) == (level.number < expected)
        assert window.learn.level_buttons[level.id].isEnabled()
    window.close_level()
    window.navigate("home")
    assert window.home.continue_btn.text().startswith(f"Continue: Level {expected},")
    assert window.home.rank_title.text() == "★ New Bot"  # ranks count completions only


def test_check_opens_projects_before_the_start(window):
    set_start_level(window.store, 26)
    window.refresh_marks()
    for project in (lv for lv in extra_levels() if lv.kind == "project"):
        assert window.learn.level_buttons[project.id].isEnabled() == (project.after < 26)
    # Completing a level later clears its "opened by the check" note.
    window.store.record_level("L03", True, False, 100)
    window.refresh_marks()
    assert not window.learn.is_opened_by_check("L03")
    assert window.learn.is_opened_by_check("L04")
