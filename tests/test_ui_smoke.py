import pytest

from pyobest.ui.main_window import MainWindow
from pyobest.ui.stage.belt import BeltStage

RUN_TIMEOUT = 20_000


@pytest.fixture
def window(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.show()
    yield w
    if w.level_screen is not None:
        w.level_screen.shutdown()


def wait_idle(qtbot, screen):
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)


def test_window_opens_with_nav(window):
    assert window.windowTitle() == "Pyobest"
    assert set(window.nav_buttons) == {"home", "learn", "practice", "progress", "settings"}
    window.navigate("learn")
    assert "L09" in window.learn.level_buttons


def test_l09_loads_and_flows_to_fill(qtbot, window):
    screen = window.open_level("L09")
    assert screen.phase == "lesson"
    assert screen.level.title == "Crate Smasher"
    for _ in screen.level.lesson_cards:
        screen.lesson.next_btn.click()
    assert screen.phase == "predict"
    screen.predict.choose(screen.level.predict.answer)
    # The prediction is locked in first and compared with the run after the replay.
    assert screen.predict.feedback.status == "info"
    assert "Locked in" in screen.predict.feedback.text()
    screen.predict.continue_btn.click()
    assert screen.phase == "observe"
    screen.run_current()
    wait_idle(qtbot, screen)
    assert screen.workspace.next_btn.isEnabled()
    assert screen.workspace.feedback.status == "success"
    assert "the run agrees" in screen.workspace.feedback.text()
    screen.workspace.next_btn.click()
    assert screen.phase == "challenge"
    assert screen.current_challenge.kind == "fill"


def test_correct_fill_run_passes(qtbot, window):
    screen = window.open_level("L09")
    screen.start_challenges()
    wait_idle(qtbot, screen)  # starting belt
    # The starting belt is shown before any run.
    assert screen.workspace.stage.values == ["box", "junk", "box", "bomb"]
    screen.workspace.editor.set_code('crates.remove("junk")\ncrates.pop()\n')
    screen.workspace.run_btn.click()
    wait_idle(qtbot, screen)
    assert screen.last_grade is not None and screen.last_grade.passed
    assert screen.workspace.feedback.status == "success"
    assert screen.workspace.next_btn.isEnabled()
    assert screen.session.xp == 30
    # Jumping to the end of the replay shows the final belt in text and on stage.
    screen.workspace.replay.jump_to_end()
    rows = screen.workspace.variables.rows()
    assert any("['box', 'box']" in row[2] for row in rows)
    assert screen.workspace.stage.values == ["box", "box"]


def test_blank_template_is_not_run(qtbot, window):
    screen = window.open_level("L09")
    screen.start_challenges()
    wait_idle(qtbot, screen)
    screen.run_current()
    assert not screen.runner.busy
    assert screen.workspace.feedback.status == "warning"


def test_replay_step_and_back(qtbot, window):
    screen = window.open_level("L09")
    screen.start_challenges()
    wait_idle(qtbot, screen)
    screen.workspace.editor.set_code('crates.remove("junk")\ncrates.pop()\n')
    screen.run_current()
    wait_idle(qtbot, screen)
    replay = screen.workspace.replay
    replay.pause()
    replay.index = 0
    replay.step_back()
    assert replay.index == 0
    assert replay.step_forward()
    assert replay.index == 1
    assert screen.workspace.editor.exec_line == 1
    replay.step_back()
    assert replay.index == 0
    replay.skip_to_next_change()
    assert replay.index == 1


def test_animation_failure_falls_back_to_text(qtbot, window, monkeypatch):
    def broken(self, plan):
        raise RuntimeError("boom")

    monkeypatch.setattr(BeltStage, "_build", broken)
    screen = window.open_level("L09")
    screen.start_challenges()
    wait_idle(qtbot, screen)
    screen.workspace.editor.set_code('crates.remove("junk")\ncrates.pop()\n')
    screen.run_current()
    wait_idle(qtbot, screen)
    replay = screen.workspace.replay
    replay.pause()
    replay.step_forward()
    assert screen.workspace.stage_off.isVisibleTo(screen.workspace)
    assert not screen.workspace.stage.isVisibleTo(screen.workspace)
    # The lesson continues: grading and the variables panel still work.
    assert screen.last_grade.passed
    replay.jump_to_end()
    assert any("['box', 'box']" in row[2] for row in screen.workspace.variables.rows())


def test_hints_and_solution_viewed(qtbot, window):
    screen = window.open_level("L09")
    screen.start_challenges()
    wait_idle(qtbot, screen)
    for _ in range(3):
        screen.give_hint()
    assert not screen.session.current.solution_viewed
    assert screen.workspace.hint_btn.text() == "? Next hint (4 of 4)"
    screen.give_hint()
    assert screen.session.current.solution_viewed
    assert screen.workspace.use_hint_btn.isVisibleTo(screen.workspace)
    screen.workspace.use_hint_btn.click()
    assert screen.workspace.editor.code() == screen.current_challenge.hints.solution


def test_attempts_and_completion_are_saved(qtbot, window):
    screen = window.open_level("L09")
    screen.start_challenges()
    for ch in screen.level.challenges:
        wait_idle(qtbot, screen)
        screen.workspace.editor.set_code(ch.solutions[0])
        screen.run_current()
        wait_idle(qtbot, screen)
        assert screen.last_grade.passed
        screen.next_step()
    assert screen.phase == "real_python"
    screen.real_python.continue_btn.click()
    assert screen.phase == "result"
    status = window.store.level_status("L09")
    assert status["completed"] == 1 and status["solution_viewed"] == 0
    assert window.store.attempt_count("L09") >= 3
    window.navigate("progress")
    assert "Completed" in window.progress_page.table.item(0, 1).text() or any(
        "Completed" in (window.progress_page.table.item(r, 1).text())
        for r in range(window.progress_page.table.rowCount())
    )


def test_l08_shared_list_shows_one_id(qtbot, window):
    screen = window.open_level("L08")
    screen.start_challenges()
    assert screen.session.advance_challenge()
    screen.show_challenge()
    wait_idle(qtbot, screen)
    assert screen.current_challenge.kind == "fix"
    screen.run_current()  # Glitch's buggy starter
    wait_idle(qtbot, screen)
    assert not screen.last_grade.passed
    screen.workspace.replay.jump_to_end()
    rows = {r[0].lstrip("◆ "): r for r in screen.workspace.variables.rows()}
    assert rows["backup"][3] == rows["crates"][3]
    assert "shared" in rows["backup"][3]


def test_memory_vault_shows_tags_and_shared_box(qtbot, window):
    screen = window.open_level("L02")
    assert screen.workspace.use_vault
    screen.show_observe()
    screen.run_current()
    wait_idle(qtbot, screen)
    screen.workspace.replay.pause()
    screen.workspace.replay.jump_to_end()
    vault = screen.workspace.vault
    assert vault.isVisibleTo(screen.workspace)
    assert not screen.workspace.stage.isVisibleTo(screen.workspace)
    assert set(vault.tags) == {"coins", "bonus"}
    assert vault.boxes[vault.tags["bonus"]] == "8"
    assert vault.boxes[vault.tags["coins"]] == "0"


def test_learn_screen_scrolls_instead_of_growing_the_window(qtbot, window):
    window.resize(1360, 860)
    window.navigate("learn")
    qtbot.wait(50)
    assert window.height() <= 900
    assert window.learn.scroll.widget().sizeHint().height() > window.learn.scroll.height()
