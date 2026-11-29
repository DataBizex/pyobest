"""Machine Forge call-stack scene: frames, shared ids, return values, errors, fallback."""

from pyobest.engine.sandbox import RunRequest, run_code
from pyobest.ui.screens.workspace import Workspace
from pyobest.ui.stage.frames import MAIN, CallStackStage


def loaded(qtbot, code: str, scene: str = "machine_forge", ok: bool = True) -> Workspace:
    ws = Workspace("", scene)
    qtbot.addWidget(ws)
    ws.show()
    result = run_code(RunRequest(code=code))
    assert result.ok == ok, result.error
    ws.show_result(result)
    ws.replay.pause()
    return ws


def step_until(ws: Workspace, predicate) -> None:
    ws.replay.index = 0
    ws.replay._show_instant()
    while not predicate(ws.frames):
        assert ws.replay.step_forward(), "the scene never showed that"


def card(scene: CallStackStage, prefix: str) -> dict[str, str]:
    return next(values for title, values in scene.cards if title.startswith(prefix))


NESTED = (
    "def double(x):\n"
    "    return x * 2\n"
    "\n"
    "def quad(x):\n"
    "    y = double(x)\n"
    "    return double(y)\n"
    "\n"
    "result = quad(3)\n"
)


def test_machine_forge_uses_the_call_stack_scene(qtbot):
    ws = loaded(qtbot, NESTED)
    assert ws.scene_view is ws.frames
    assert ws.frames.isVisible() and not ws.stage.isVisible()
    assert ws.frames.TITLE.startswith("Machine Forge")


def test_nested_calls_draw_one_card_per_frame(qtbot):
    ws = loaded(qtbot, NESTED)
    step_until(ws, lambda s: len(s.cards) == 3)
    titles = [t for t, _ in ws.frames.cards]
    assert titles == [MAIN, "quad() #1", "double() #2"]
    assert card(ws.frames, "quad()") == {"x": "3"}
    assert card(ws.frames, "double()") == {"x": "3"}
    assert ws.frames.new_frame == "double"
    # Only containers are labeled shared; the int 3 is not.
    assert ("double() #2", "x") not in ws.frames.shared


def test_return_value_travels_back_to_the_caller(qtbot):
    ws = loaded(qtbot, NESTED)
    ws.frames.animate = True
    step_until(ws, lambda s: s.returned is not None)
    assert ws.frames.returned == ("double", "6")
    token = ws.frames.return_token
    assert token.text() == "↩ double() gave back 6"
    target = ws.frames.return_target
    ws.frames.finish_animation()
    assert abs(token.pos().y() - (target.y() + 3)) < 1  # the token ended on quad's card
    step_until(ws, lambda s: s.returned == ("quad", "12"))
    assert card(ws.frames, MAIN) == {"result": "12"}
    assert ("Main program", "result") in ws.frames.marked


def test_list_changed_inside_a_function_is_shared_in_both_frames(qtbot):
    code = (
        "def charge(batteries):\n    batteries.append(100)\n\nlevels = [40, 75]\ncharge(levels)\n"
    )
    ws = loaded(qtbot, code)
    step_until(ws, lambda s: ("charge() #1", "batteries") in s.marked and "100" in str(s.cards))
    assert card(ws.frames, "charge()") == {"batteries": "[40, 75, 100]"}
    assert card(ws.frames, MAIN) == {"levels": "[40, 75, 100]"}
    assert ws.frames.shared[("charge() #1", "batteries")] == ["levels"]
    assert ws.frames.shared[(MAIN, "levels")] == ["charge() batteries"]


def test_local_and_global_names_are_separate(qtbot):
    code = "energy = 10\n\ndef boost():\n    energy = 99\n    return energy\n\nnew = boost()\n"
    ws = loaded(qtbot, code)
    step_until(ws, lambda s: ("boost() #1", "energy") in s.marked and len(s.cards) == 2)
    assert card(ws.frames, MAIN) == {"energy": "10"}
    assert card(ws.frames, "boost()") == {"energy": "99"}
    assert ("boost() #1", "energy") not in ws.frames.shared


def test_deep_recursion_shows_a_count_of_hidden_frames(qtbot):
    code = "def down(n):\n    if n == 0:\n        return 0\n    return down(n - 1)\n\ndown(20)\n"
    ws = loaded(qtbot, code)
    step_until(ws, lambda s: s.hidden > 0)
    assert len(ws.frames.cards) == 1 + 8
    texts = [i.text() for i in ws.frames.scene().items() if hasattr(i, "text")]
    assert any("more calls are open here" in t for t in texts)
    rows = ws.variables.rows()
    assert rows[-1][0] == "…"


def test_error_two_calls_deep_marks_the_exception_path(qtbot):
    code = (
        "def read(robots, name):\n"
        "    return robots[name]\n"
        "\n"
        "def report(robots):\n"
        "    return read(robots, 'Zip')\n"
        "\n"
        "fleet = {'Bolt': 80}\n"
        "report(fleet)\n"
    )
    ws = loaded(qtbot, code, scene="console", ok=False)
    assert ws.frames.TITLE == "Lab console: exception path"
    ws.replay.jump_to_end()
    assert ws.frames.error_frame == "read"
    assert ws.frames.path == [MAIN, "report()", "read()"]


def test_variables_panel_lists_local_names(qtbot):
    ws = loaded(qtbot, NESTED)
    step_until(ws, lambda s: len(s.cards) == 3)
    names = [r[0].lstrip("◆ ") for r in ws.variables.rows()]
    assert "quad() › x" in names and "double() › x" in names


def test_reduced_motion_hides_the_scene_and_stops_the_animation(qtbot):
    ws = loaded(qtbot, NESTED)
    ws.set_reduced_motion(True)
    assert not ws.frames.isVisible() and ws.motion_off.isVisible()
    assert ws.frames.animate is False
    step_until(ws, lambda s: s.returned is not None)
    assert ws.frames._anim is None  # placed directly, no animation


def test_replay_controls_step_back_and_jump(qtbot):
    ws = loaded(qtbot, NESTED)
    step_until(ws, lambda s: len(s.cards) == 3)
    ws.replay.step_back()
    assert len(ws.frames.cards) == 2
    ws.replay.jump_to_end()
    assert [t for t, _ in ws.frames.cards] == [MAIN]


def test_drawing_failure_falls_back_to_the_variables_panel(qtbot, monkeypatch):
    ws = loaded(qtbot, NESTED)

    def broken(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(ws.frames, "draw", broken)
    ws.replay.jump_to_end()
    assert ws.frames.disabled
    assert not ws.frames.isVisible()
    assert ws.stage_off.isVisible()


# ----- Zone 4: Lab shelves, Lab toolbox, errors outside functions ---------------------------
def loaded_lab(qtbot, code: str, scene: str, files=None, ok: bool = True) -> Workspace:
    ws = Workspace("", scene)
    qtbot.addWidget(ws)
    ws.show()
    result = run_code(RunRequest(code=code, files=files or {}))
    assert result.ok == ok, result.error
    ws.show_result(result)
    ws.replay.pause()
    return ws


def test_lab_shelves_show_files_and_mark_the_one_written(qtbot):
    code = "with open('log.txt', 'w') as f:\n    f.write('S1 ok\\n')\nn = 1\n"
    ws = loaded_lab(qtbot, code, "lab_shelves", {"results.csv": "a,b\n1,2\n"})
    assert ws.frames.TITLE.startswith("Lab shelves")
    step_until(ws, lambda s: s.shelves.get("log.txt") == ["S1 ok"])
    assert "log.txt" in ws.frames.changed_files
    assert ws.frames.shelves["results.csv"] == ["a,b", "1,2"]
    assert ws.frames.shelves["log.txt"] == ["S1 ok"]
    assert "results.csv" not in ws.frames.changed_files


def test_lab_toolbox_lists_imported_tools(qtbot):
    ws = loaded_lab(
        qtbot, "import math\nfrom statistics import mean\nx = mean([2, 4])\n", "lab_toolbox"
    )
    ws.replay.jump_to_end()
    assert ws.frames.TITLE.startswith("Lab toolbox")
    assert ws.frames.tools == ["math", "mean (statistics)"]


def test_error_in_the_main_program_marks_the_main_card(qtbot):
    ws = loaded_lab(qtbot, "x = 1\nf = open('missing.txt')\n", "console", ok=False)
    ws.replay.jump_to_end()
    assert ws.frames.error_frame == MAIN


def test_variables_panel_lists_lab_files_in_full(qtbot):
    text = "".join(f"line {i}\n" for i in range(8))
    ws = loaded_lab(qtbot, "n = 1\n", "lab_shelves", {"long.txt": text})
    ws.replay.jump_to_end()
    rows = ws.variables.rows()
    assert ("📄 long.txt", "lab file", repr(text), "") in rows
    assert ws.frames.shelves["long.txt"][-1] == "… 4 more lines (see the Variables tab)"


def test_an_error_with_no_names_still_marks_the_main_program(qtbot):
    ws = loaded_lab(qtbot, "def f():\n    return 1\n\nassert f() == 2\n", "console", ok=False)
    ws.replay.jump_to_end()
    assert ws.frames.error_frame == MAIN
