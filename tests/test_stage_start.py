"""Before the first run, the stage shows what the learner starts with."""

import pytest

from pyobest.data.progress import ProgressStore
from pyobest.ui.main_window import MainWindow
from pyobest.ui.screens.workspace import BELT_EMPTY, LOADING_START, RUN_HINT, START_HINT
from pyobest.ui.stage.vault import VAULT_EMPTY

RUN_TIMEOUT = 20_000


@pytest.fixture
def window(qtbot, tmp_path):
    w = MainWindow(ProgressStore(tmp_path / "progress.db"))
    qtbot.addWidget(w)
    w.show()
    yield w
    if w.level_screen is not None:
        w.level_screen.shutdown()


def open_challenge(qtbot, window, level_id, index):
    screen = window.open_level(level_id)
    screen.session.challenge_index = index
    screen.show_challenge()
    return screen


def idle(qtbot, screen):
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)


def test_vault_shows_setup_values_before_any_run(qtbot, window):
    screen = open_challenge(qtbot, window, "L03", 0)  # setup: ore = 17
    ws = screen.workspace
    assert ws.vault.empty_text == LOADING_START  # honest while the values load
    # Pressing Run while the values load explains the short wait.
    screen.run_current()
    assert "starting values" in ws.feedback.text()
    idle(qtbot, screen)
    assert set(ws.vault.tags) == {"ore"}
    assert ws.vault.boxes[ws.vault.tags["ore"]] == "17"
    assert ws.stage_hint.text() == START_HINT
    assert ws.stage_hint.isVisibleTo(ws)
    assert [r[0] for r in ws.variables.rows()] == ["ore"]
    # After a run the hint makes room for the result.
    ws.editor.set_code(screen.current_challenge.solutions[0])
    screen.run_current()
    idle(qtbot, screen)
    assert not ws.stage_hint.isVisibleTo(ws)


def test_belt_shows_starting_crates_before_any_run(qtbot, window):
    screen = open_challenge(qtbot, window, "L09", 0)
    idle(qtbot, screen)
    assert screen.workspace.stage.values == ["box", "junk", "box", "bomb"]
    assert screen.workspace.stage_hint.text() == START_HINT


def test_empty_belt_says_what_will_happen(qtbot, window):
    screen = open_challenge(qtbot, window, "L07", 2)  # Write: no setup
    idle(qtbot, screen)
    ws = screen.workspace
    assert ws.stage.values == []
    assert ws.stage._caption.text() == BELT_EMPTY
    assert ws.stage_hint.text() == RUN_HINT


def test_empty_vault_never_asks_to_run_some_code(qtbot, window):
    screen = open_challenge(qtbot, window, "L01", 0)  # print only, no setup
    idle(qtbot, screen)
    ws = screen.workspace
    assert ws.vault.empty_text == VAULT_EMPTY
    assert "Run some code" not in ws.vault.empty_text
    assert ws.stage_hint.text() == RUN_HINT
    assert ws.stage_hint.isVisibleTo(ws)
