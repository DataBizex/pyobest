"""Cargo Grid and Locker Wall scenes, driven by real runs through the replay controller."""

from __future__ import annotations

import pytest

from pyobest.engine.sandbox import RunRequest, run_code
from pyobest.ui.screens.workspace import Workspace
from pyobest.ui.stage.grid import GridStage
from pyobest.ui.stage.lockers import LockerStage


def loaded(qtbot, scene: str, code: str, setup: str = "") -> Workspace:
    ws = Workspace("", scene)
    qtbot.addWidget(ws)
    ws.show()
    result = run_code(RunRequest(code=code, setup_code=setup))
    assert result.ok, result.error
    ws.show_result(result)
    ws.replay.pause()
    return ws


def step_to_line(ws: Workspace, line: int) -> None:
    """Move the replay to the step recorded for a source line."""
    ws.replay.index = 0
    ws.replay._show_instant()
    while ws.replay.current_line() != line:
        assert ws.replay.step_forward(), f"line {line} never ran"


# ----- Cargo Grid ------------------------------------------------------------------------
GRID_CODE = (
    "grid = [['red', 'blue', 'red'], ['blue', 'red', 'red']]\ngrid[1][2] = 'gold'\ntotal = 0\n"
)


def test_grid_draws_rows_and_columns_and_marks_the_changed_cell(qtbot):
    ws = loaded(qtbot, "cargo_grid", GRID_CODE)
    grid = ws.grid
    assert ws.scene_view is grid and grid.isVisibleTo(ws)
    assert not ws.stage.isVisibleTo(ws) and not ws.vault.isVisibleTo(ws)
    step_to_line(ws, 2)
    assert grid.grids["grid"] == [["'red'", "'blue'", "'red'"], ["'blue'", "'red'", "'gold'"]]
    assert grid.changed_cells == {("grid", 1, 2)}
    assert grid.caption  # the step's events are described
    ws.replay.step_back()  # replay controls: back to line 1, nothing marked as changed
    assert grid.grids["grid"][1][2] == "'red'"
    assert grid.changed_cells == set()
    ws.replay.jump_to_end()
    assert grid.others == {"total": "0"}


def test_grid_draws_tuples_as_sealed_boxes(qtbot):
    code = (
        "ships = ['Atlas', 'Borea']\n"
        "docks = ['D1', 'D2']\n"
        "pairs = list(zip(ships, docks))\n"
        "dock = ('A', 7)\n"
    )
    ws = loaded(qtbot, "cargo_grid", code)
    ws.replay.jump_to_end()
    assert ws.grid.sealed["pairs"] == [["'Atlas'", "'D1'"], ["'Borea'", "'D2'"]]
    assert ws.grid.sealed["dock"] == [["'A'", "7"]]
    assert ws.grid.grids["ships"] == [["'Atlas'", "'Borea'"]]


# ----- Locker Wall -----------------------------------------------------------------------
LOCKER_CODE = (
    "samples = {'S1': 'Lab B', 'S2': 'Lab C'}\n"
    "samples['S3'] = 'Lab A'\n"
    "samples['S1'] = 'Lab C'\n"
    "del samples['S2']\n"
    "backup = samples\n"
    "ids = {'S1', 'S3', 'S1'}\n"
)


def test_lockers_mark_new_changed_and_removed_keys(qtbot):
    ws = loaded(qtbot, "locker_wall", LOCKER_CODE)
    lockers = ws.lockers
    assert ws.scene_view is lockers and lockers.isVisibleTo(ws)
    step_to_line(ws, 2)
    assert lockers.walls["samples"] == {"'S1'": "'Lab B'", "'S2'": "'Lab C'", "'S3'": "'Lab A'"}
    assert lockers.changed_keys == {("samples", "'S3'")}
    step_to_line(ws, 3)
    assert lockers.changed_keys == {("samples", "'S1'")}
    step_to_line(ws, 4)
    assert lockers.removed == {"samples": ["'S2'"]}
    assert "'S2'" not in lockers.walls["samples"]


def test_lockers_show_shared_dicts_and_sets(qtbot):
    ws = loaded(qtbot, "locker_wall", LOCKER_CODE)
    ws.replay.jump_to_end()
    lockers = ws.lockers
    assert lockers.labels["samples"].startswith("samples = backup")
    assert lockers.labels["samples"].endswith("(shared)")
    assert lockers.pools["ids"] == ["'S1'", "'S3'"]  # a set keeps no duplicates


# ----- shared behavior ---------------------------------------------------------------------
@pytest.mark.parametrize("scene", ["cargo_grid", "locker_wall"])
def test_reduced_motion_hides_the_scene_and_keeps_the_text_panel(qtbot, scene):
    ws = loaded(qtbot, scene, LOCKER_CODE if scene == "locker_wall" else GRID_CODE)
    ws.set_reduced_motion(True)
    assert not ws.scene_view.isVisibleTo(ws)
    assert ws.motion_off.isVisibleTo(ws)
    ws.replay.jump_to_end()
    assert ws.variables.rows()


@pytest.mark.parametrize(
    ("scene", "cls", "method"),
    [("cargo_grid", GridStage, "_grid"), ("locker_wall", LockerStage, "_wall")],
)
def test_a_drawing_failure_falls_back_to_the_text_panel(qtbot, monkeypatch, scene, cls, method):
    def broken(self, *args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(cls, method, broken)
    ws = loaded(qtbot, scene, LOCKER_CODE if scene == "locker_wall" else GRID_CODE)
    ws.replay.jump_to_end()
    assert ws.scene_view.disabled
    assert not ws.scene_view.isVisibleTo(ws)
    assert ws.stage_off.isVisibleTo(ws)
    assert ws.variables.rows()  # the lesson goes on with the exact values


@pytest.mark.parametrize("cls", [GridStage, LockerStage])
def test_empty_scene_before_a_run(qtbot, cls):
    scene = cls()
    qtbot.addWidget(scene)
    scene.reset("Loading the starting values…")
    assert scene.empty_text == "Loading the starting values…"
    assert not scene.disabled


def test_grid_cells_named_after_a_color_use_that_color():
    from pyobest.ui.stage.grid import NAMED_COLORS, _cell_color

    assert _cell_color("'red'") == NAMED_COLORS["red"]
    assert _cell_color("'blue'") == NAMED_COLORS["blue"]
    assert _cell_color("'box'") not in (NAMED_COLORS["red"], NAMED_COLORS["blue"])


def test_scene_caption_has_its_own_line(qtbot):
    ws = loaded(qtbot, "cargo_grid", "dock = ('A', 7)\ndock = (dock[0], 8)\n")
    ws.replay.jump_to_end()
    items = [i for i in ws.grid.scene().items() if hasattr(i, "text")]
    caption = [i for i in items if i.text().startswith("Line 2")]
    title = [i for i in items if i.text() == "Cargo grid"]
    assert caption and title
    assert caption[0].pos().x() == title[0].pos().x()  # under the title, not beside it
    assert ws.grid.scene().sceneRect().contains(caption[0].sceneBoundingRect().topLeft())
