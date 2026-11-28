"""Memory Vault styles (letter boxes, gate lights) and the boss banner."""

from __future__ import annotations

import pytest

from pyobest.content.loader import load_level
from pyobest.engine.sandbox import RunRequest, run_code
from pyobest.ui.screens.level_screen import LevelScreen
from pyobest.ui.stage.vault import MAX_LETTERS, VaultStage

RUN_TIMEOUT = 20_000


def last_snapshot(code: str) -> tuple[dict, dict]:
    result = run_code(RunRequest(code=code))
    assert result.ok, result.error
    return result.snapshots[-1], result.object_ids


def test_letter_boxes_draw_one_cell_per_letter(qtbot):
    vault = VaultStage(style="letters")
    qtbot.addWidget(vault)
    long_text = "x" * (MAX_LETTERS + 1)
    snap, ids = last_snapshot(f"code = 'SAMPLE'\nlong = '{long_text}'\nsize = 6\n")
    vault.show_snapshot(snap)
    assert vault.letters[ids["code"]] == list("SAMPLE")
    assert ids["long"] not in vault.letters  # too long: drawn as plain text
    assert ids["size"] not in vault.letters  # not a string
    assert vault.boxes[ids["code"]] == "'SAMPLE'"  # the text panel value is unchanged


def test_plain_vault_draws_no_letter_cells(qtbot):
    vault = VaultStage()
    qtbot.addWidget(vault)
    snap, _ = last_snapshot("code = 'SAMPLE'\n")
    vault.show_snapshot(snap)
    assert vault.letters == {}


def test_gate_lights_show_on_and_off_with_words(qtbot):
    vault = VaultStage(style="lights")
    qtbot.addWidget(vault)
    snap, ids = last_snapshot("energy = 70\nopen_gate = energy > 50\nlocked = not open_gate\n")
    vault.show_snapshot(snap)
    assert vault.lights == {ids["open_gate"]: True, ids["locked"]: False}
    texts = [item.text() for item in vault.scene().items() if hasattr(item, "text")]
    assert "ON   True" in texts and "OFF  False" in texts


def test_boss_banner_counts_down_as_challenges_pass(qtbot):
    level = load_level("L09").model_copy(update={"boss": True})
    screen = LevelScreen(level)
    qtbot.addWidget(screen)
    screen.show()
    screen.start_challenges()
    banner = screen.workspace.boss_banner
    assert banner.isVisibleTo(screen.workspace)
    assert banner.text().endswith("(3 bugs left to fix)")
    for n, ch in enumerate(level.challenges, start=1):
        qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
        screen.workspace.editor.set_code(ch.solutions[0])
        screen.run_current()
        qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
        assert screen.last_grade.passed
        if n < 3:
            left = 3 - n
            assert banner.text().endswith(f"({left} bug{'s' if left > 1 else ''} left to fix)")
            screen.next_step()
    assert banner.text() == "✔  Boss: Glitch is defeated!"
    screen.shutdown()


@pytest.mark.parametrize("level_id", ["L01", "L09"])
def test_ordinary_levels_have_no_boss_banner(qtbot, level_id):
    screen = LevelScreen(load_level(level_id))
    qtbot.addWidget(screen)
    screen.show()
    screen.start_challenges()
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)
    assert not screen.workspace.boss_banner.isVisibleTo(screen.workspace)
    screen.shutdown()
