"""Every level can be played end to end through the real level screen."""

import subprocess
import sys

import pytest

from pyobest.content.loader import all_levels
from pyobest.content.real_python import make_script
from pyobest.data.progress import ProgressStore
from pyobest.ui.main_window import MainWindow

RUN_TIMEOUT = 20_000
LEVEL_IDS = [lv.id for lv in all_levels()]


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


@pytest.mark.parametrize("level_id", LEVEL_IDS)
def test_level_plays_end_to_end(qtbot, window, level_id):
    screen = window.open_level(level_id)
    level = screen.level
    assert window.learn.level_buttons[level_id].isEnabled()

    for _ in level.lesson_cards:
        screen.lesson.next_btn.click()
    assert screen.phase == "predict"
    wrong = 0 if level.predict.answer else 1
    screen.predict.choose(wrong)
    assert screen.predict.feedback.status == "info"  # locked in, compared after the replay
    screen.predict.continue_btn.click()

    assert screen.phase == "observe"
    screen.run_current()
    wait_idle(qtbot, screen)
    assert screen.workspace.next_btn.isEnabled()
    # Friendly, never a failure screen: the guess is compared with what the run showed.
    assert screen.workspace.feedback.status == "warning"
    assert f"You predicted {chr(65 + wrong)}" in screen.workspace.feedback.text()
    assert screen.workspace.replay.total > 1
    screen.workspace.replay.pause()
    screen.workspace.next_btn.click()

    for ch in level.challenges:
        assert screen.phase == "challenge" and screen.current_challenge.id == ch.id
        wait_idle(qtbot, screen)
        # A planted wrong attempt fails with friendly feedback and the level goes on.
        if ch.wrong_attempts:
            screen.workspace.editor.set_code(ch.wrong_attempts[-1].code)
            screen.run_current()
            wait_idle(qtbot, screen)
            assert not screen.workspace.next_btn.isEnabled()
            assert screen.workspace.feedback.status in ("error", "warning")
            assert screen.workspace.feedback.text()
        # Byte's four hint steps: clue, where to look, partial code, full solution.
        expected = [ch.hints.clue, ch.hints.pointer, ch.hints.partial, ch.hints.solution]
        for step, text in enumerate(expected, start=1):
            screen.give_hint()
            assert screen.session.current.hint_level == step
            assert screen.workspace.hint_box.isVisibleTo(screen.workspace)
            assert text in screen.workspace.hint_box.text()
            assert screen.session.current.solution_viewed == (step == 4)
        screen.workspace.use_hint_btn.click()
        assert screen.workspace.editor.code() == ch.hints.solution
        screen.run_current()
        wait_idle(qtbot, screen)
        assert screen.last_grade is not None and screen.last_grade.passed, (level_id, ch.id)
        assert screen.workspace.feedback.status == "success"
        # Replay controls work on the run.
        replay = screen.workspace.replay
        replay.pause()
        replay.jump_to_end()
        end = replay.index
        replay.step_back()
        assert replay.index == max(end - 1, 0)
        screen.next_step()

    assert screen.phase == "real_python"
    assert screen.real_python.script.code().strip()
    screen.real_python.continue_btn.click()
    assert screen.phase == "result"
    status = window.store.level_status(level_id)
    assert status["completed"] == 1 and status["solution_viewed"] == 1


@pytest.mark.parametrize("level_id", LEVEL_IDS)
def test_real_python_script_runs_for_every_level(tmp_path, level_id):
    level = next(lv for lv in all_levels() if lv.id == level_id)
    ch = level.challenges[-1]
    script = make_script(level, ch, ch.solutions[0])
    path = tmp_path / "script.py"
    path.write_text(script, encoding="utf-8")
    # A person typing the challenge's answers (Level 5 reads them with input()).
    typed = "".join(f"{answer}\n" for answer in ch.inputs)
    out = subprocess.run(
        [sys.executable, str(path)],
        capture_output=True,
        text=True,
        timeout=20,
        input=typed,
        cwd=tmp_path,  # lab files the script makes stay in the test folder
    )
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip()
    if ch.inputs:
        assert f"type {', then '.join(ch.inputs)}." in script


def test_l07_belt_shows_start_crates_and_a_new_list(qtbot, window):
    screen = window.open_level("L07")
    assert not screen.workspace.use_vault
    screen.start_challenges()
    wait_idle(qtbot, screen)  # starting belt from the challenge setup
    assert screen.workspace.stage.values == ["coal", "wood", "iron", "gold"]
    screen.session.challenge_index = 2  # Write: the list is made from nothing
    screen.show_challenge()
    screen.workspace.editor.set_code(screen.current_challenge.solutions[0])
    screen.run_current()
    wait_idle(qtbot, screen)
    assert screen.last_grade.passed
    screen.workspace.replay.pause()
    screen.workspace.replay.jump_to_end()
    assert screen.workspace.stage.values == ["A", "B", "C", "D", "E"]


def test_levels_chain_in_curriculum_order_with_next_level(qtbot, window):
    from pyobest.ui.screens.learn_screen import PLANNED

    # Every first-release level has content: no "coming soon" cards are left.
    available = sorted(lv.number for lv in all_levels())
    assert sorted(PLANNED) == list(range(1, 31))
    assert set(available) <= set(PLANNED)
    assert available == list(range(1, len(available) + 1))  # no gaps from Level 1 on
    core_buttons = {lid for lid in window.learn.level_buttons if lid.startswith("L")}
    assert {lv.id for lv in all_levels()} == core_buttons

    window.learn.level_buttons["L01"].click()
    seen = []
    while True:
        screen = window.level_screen
        assert screen is not None
        seen.append(screen.level.number)
        screen.show_result()
        next_btn = screen.result_page.next_btn
        if next_btn.text() == "What you can do now ▶":
            break  # Level 30 leads to the completion screen, not to an optional lesson
        next_btn.click()
        assert window.level_screen is not screen
    assert seen == available
