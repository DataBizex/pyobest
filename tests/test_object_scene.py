"""Blueprint Hall object scene: instances, name tags, attribute changes, method frames."""

from pyobest.engine.sandbox import RunRequest, run_code
from pyobest.ui.screens.workspace import Workspace

ROBOT = (
    "class Robot:\n"
    "    def __init__(self, name, battery):\n"
    "        self.name = name\n"
    "        self.battery = battery\n"
    "\n"
    "    def charge(self, amount):\n"
    "        self.battery = self.battery + amount\n"
    "\n"
)


def loaded(qtbot, code: str, scene: str = "blueprint_hall") -> Workspace:
    ws = Workspace("", scene)
    qtbot.addWidget(ws)
    ws.show()
    result = run_code(RunRequest(code=code))
    assert result.ok, result.error
    ws.show_result(result)
    ws.replay.pause()
    return ws


def step_until(ws: Workspace, predicate) -> None:
    ws.replay.index = 0
    ws.replay._show_instant()
    while not predicate(ws.objects):
        assert ws.replay.step_forward(), "the scene never showed that"


def by_tag(scene, name):
    return next(i for i in scene.instances.values() if name in i["tags"])


def test_blueprint_hall_uses_the_object_scene(qtbot):
    ws = loaded(qtbot, ROBOT + "bolt = Robot('Bolt', 80)\n")
    assert ws.scene_view is ws.objects
    assert ws.objects.isVisible() and not ws.frames.isVisible()
    ws.replay.jump_to_end()
    assert by_tag(ws.objects, "bolt") == {
        "cls": "Robot",
        "attrs": {"name": "'Bolt'", "battery": "80"},
        "tags": ["bolt"],
    }


def test_two_names_point_to_one_instance(qtbot):
    ws = loaded(qtbot, ROBOT + "bolt = Robot('Bolt', 80)\ntwin = bolt\n")
    ws.replay.jump_to_end()
    assert len(ws.objects.instances) == 1
    assert by_tag(ws.objects, "bolt")["tags"] == ["bolt", "twin"]
    texts = [i.text() for i in ws.objects.scene().items() if hasattr(i, "text")]
    assert "(shared)" in texts


def test_two_separate_instances_get_two_boxes(qtbot):
    ws = loaded(qtbot, ROBOT + "bolt = Robot('Bolt', 80)\nzip_bot = Robot('Zip', 45)\n")
    ws.replay.jump_to_end()
    assert len(ws.objects.instances) == 2
    assert by_tag(ws.objects, "zip_bot")["attrs"]["battery"] == "45"


def test_attribute_changed_through_a_method_is_marked_and_self_is_shared(qtbot):
    ws = loaded(qtbot, ROBOT + "bolt = Robot('Bolt', 80)\nbolt.charge(10)\n")
    step_until(
        ws,
        lambda s: (
            any(a == "battery" for _, a in s.changed_attrs)
            and any(t.startswith("Robot.charge()") for t, _ in s.cards)
        ),
    )
    assert by_tag(ws.objects, "bolt")["attrs"]["battery"] == "90"
    method = next(t for t, _ in ws.objects.cards if t.startswith("Robot.charge()"))
    assert ws.objects.shared[(method, "self")] == ["bolt"]


def test_new_attributes_in_init_are_marked_new(qtbot):
    ws = loaded(qtbot, ROBOT + "bolt = Robot('Bolt', 80)\n")
    step_until(ws, lambda s: s.new_attrs)
    # Inside __init__ the instance is only bound to self: it gets a box tagged with that.
    building = by_tag(ws.objects, "__init__() self")
    assert building["cls"] == "Robot" and "name" in building["attrs"]
    assert any(t.startswith("Robot.__init__()") for t, _ in ws.objects.cards)


def test_a_list_of_instances_is_drawn_with_its_items(qtbot):
    ws = loaded(qtbot, ROBOT + "fleet = [Robot('A', 1), Robot('B', 2)]\nfleet[0].charge(4)\n")
    ws.replay.jump_to_end()
    assert ws.objects.collections["fleet"] == [
        "Robot(name='A', battery=5)",
        "Robot(name='B', battery=2)",
    ]


def test_other_values_are_listed_and_reduced_motion_hides_the_scene(qtbot):
    ws = loaded(qtbot, ROBOT + "bolt = Robot('Bolt', 80)\nlimit = 100\n")
    ws.replay.jump_to_end()
    assert ws.objects.plain_values == {"limit": "100"}
    texts = [i.text() for i in ws.objects.scene().items() if hasattr(i, "text")]
    assert "Other values" not in texts  # listed once, in the Other names card
    ws.set_reduced_motion(True)
    assert not ws.objects.isVisible() and ws.objects.animate is False


def test_drawing_failure_falls_back_to_the_variables_panel(qtbot, monkeypatch):
    ws = loaded(qtbot, ROBOT + "bolt = Robot('Bolt', 80)\n")

    def broken(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(ws.objects, "_instance", broken)
    ws.replay.jump_to_end()
    assert ws.objects.disabled and ws.stage_off.isVisible()
