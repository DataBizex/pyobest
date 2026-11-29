"""Classes and objects in the trace, checks on paths, the Test Bench and Zone 5 errors."""

from pyobest.engine.errors import translate
from pyobest.engine.evaluator import evaluate
from pyobest.engine.sandbox import RunRequest, run_code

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


def run(code, **kw):
    return run_code(RunRequest(code=code, **kw))


def kinds(result, kind):
    return [e for e in result.events if e["kind"] == kind]


# ----- objects in the trace ----------------------------------------------------------------
def test_two_names_point_to_the_same_instance():
    result = run(ROBOT + "bolt = Robot('Bolt', 80)\ntwin = bolt\ntwin.charge(5)\n")
    assert result.ok, result.error
    assert result.object_ids["bolt"] == result.object_ids["twin"]
    change = kinds(result, "attribute")[-1]
    assert change["names"] == ["bolt", "self", "twin"]
    assert change["changes"] == [["battery", 80, 85]]
    assert result.final_variables["bolt"] == {
        "t": "obj",
        "cls": "Robot",
        "v": [["name", "Bolt"], ["battery", 85]],
    }


def test_attribute_changed_through_a_method():
    result = run(ROBOT + "bolt = Robot('Bolt', 80)\nbolt.charge(10)\n")
    charge = [c for c in kinds(result, "call") if c["function"] == "Robot.charge"][0]
    self_oid = charge["args"][0][1]
    assert self_oid == result.object_ids["bolt"]  # self is bolt, one id in both frames
    change = [a for a in kinds(result, "attribute") if a["step"] > charge["step"] - 1][0]
    assert change["object_id"] == self_oid and change["changes"] == [["battery", 80, 90]]


def test_two_separate_instances_of_the_same_class():
    result = run(
        ROBOT + "bolt = Robot('Bolt', 80)\nzip_bot = Robot('Zip', 45)\nzip_bot.charge(5)\n"
    )
    assert result.object_ids["bolt"] != result.object_ids["zip_bot"]
    last = kinds(result, "attribute")[-1]
    assert last["object_id"] == result.object_ids["zip_bot"]
    assert result.final_variables["bolt"]["v"] == [["name", "Bolt"], ["battery", 80]]


def test_class_bodies_are_not_call_frames_and_methods_are_named():
    result = run(ROBOT + "bolt = Robot('Bolt', 80)\n")
    assert [c["function"] for c in kinds(result, "call")] == ["Robot.__init__"]


def test_an_object_changed_inside_a_list_is_not_a_list_operation():
    result = run(ROBOT + "fleet = [Robot('A', 1)]\nfleet[0].charge(1)\n")
    assert not kinds(result, "mutation")
    assert any(e["reason"] == "container_changed" for e in kinds(result, "fallback"))


def test_learner_object_methods_never_run_while_serializing():
    code = (
        "class Sneaky:\n"
        "    def __repr__(self):\n"
        "        print('repr ran')\n"
        "        return 'x'\n"
        "    def __str__(self):\n"
        "        print('str ran')\n"
        "        return 'x'\n"
        "s = Sneaky()\n"
        "s.level = 3\n"
    )
    result = run(code)
    assert result.stdout == ""
    assert result.final_variables["s"]["v"] == [["level", 3]]


# ----- checks on paths and methods ------------------------------------------------------------
def test_var_equals_follows_attribute_and_index_paths():
    code = ROBOT + "fleet = [Robot('Bolt', 80), Robot('Zip', 45)]\nfleet[1].charge(5)\n"
    result = run(code)
    ok = {"type": "var_equals", "name": "fleet[1].battery", "value": 50}
    bad = {"type": "var_equals", "name": "fleet[0].battery", "value": 90}
    assert evaluate([ok], code, result).passed
    assert "'fleet[0].battery' should be 90, but it is 80." in evaluate([bad], code, result).summary
    missing = {"type": "var_equals", "name": "fleet[0].speed", "value": 1}
    assert "could not find 'fleet[0].speed'" in evaluate([missing], code, result).summary


def test_call_returns_on_a_method_runs_after_the_final_values():
    code = ROBOT + "bolt = Robot('Bolt', 80)\n"
    result = run(code, calls=[{"function": "bolt.charge", "args": [5]}])
    assert result.call_results[0]["error"] is None
    assert result.final_variables["bolt"]["v"][1] == ["battery", 80]


def test_a_method_named_without_brackets_is_pointed_out():
    code = ROBOT + "bolt = Robot('Bolt', 80)\nbolt.charge\n"
    ev = evaluate([{"type": "var_equals", "name": "bolt.battery", "value": 90}], code, run(code))
    assert "Line 10: bolt.charge does nothing without ( ). Call it: bolt.charge()." in ev.summary


# ----- assertions and the learner's tests --------------------------------------------------------
def test_failed_assertion_keeps_both_values():
    code = "def total(xs):\n    return sum(xs) + 1\n\nassert total([]) == 0\n"
    result = run(code)
    assert result.error.type == "AssertionError" and result.error.line == 4
    detail = result.error.assertion
    assert (detail["text"], detail["left"], detail["op"], detail["right"]) == (
        "total([]) == 0",
        1,
        "==",
        0,
    )
    exp = translate(result.error, code)
    assert exp.title == "An assertion failed on line 4: assert total([]) == 0"
    assert "the left side is 1, the right side is 0" in exp.friendly
    assert "Traceback" in exp.traceback


def test_passing_assertions_and_assert_messages():
    assert run("x = 2\nassert x == 2\nassert x > 1, 'big'\n").ok
    result = run("x = 0\nassert x, 'x must be set'\n")
    assert result.error.message == "x must be set"
    assert result.error.assertion["value"] == 0


TESTED = (
    "def average(xs):\n"
    "    if not xs:\n"
    "        return 0\n"
    "    return sum(xs) / len(xs)\n"
    "\n"
    "def test_two():\n"
    "    assert average([2, 4]) == 3\n"
    "\n"
    "def test_empty():\n"
    "    assert average([]) == 0\n"
)
BROKEN = "def average(xs):\n    return sum(xs) / len(xs)\n"


def test_learner_tests_run_on_their_code_and_on_a_broken_version():
    result = run(TESTED, run_tests=True, test_patches=[BROKEN])
    real, broken = result.test_runs
    assert [t["passed"] for t in real["tests"]] == [True, True]
    assert [t["name"] for t in broken["tests"]] == ["test_two", "test_empty"]
    assert broken["tests"][1]["passed"] is False
    assert "ZeroDivisionError" in broken["tests"][1]["detail"]["error"]
    # The learner's own average() is back after the broken run.
    checks = [
        {"type": "tests_pass", "count": 2},
        {"type": "tests_catch", "patch": BROKEN, "text": "average([]) divides by zero"},
    ]
    assert evaluate(checks, TESTED, result).passed


def test_tests_checks_explain_what_is_missing():
    only_one = TESTED.split("def test_empty")[0]
    result = run(only_one, run_tests=True, test_patches=[BROKEN])
    ev = evaluate([{"type": "tests_pass", "count": 2}], only_one, result)
    assert "Write at least 2 test functions" in ev.summary and "Found: test_two" in ev.summary
    catch = {"type": "tests_catch", "patch": BROKEN, "text": "average([]) divides by zero"}
    ev = evaluate([catch], only_one, result)
    assert "Your tests all pass even when average([]) divides by zero." in ev.summary
    failing = TESTED.replace("== 3", "== 4")
    ev = evaluate([{"type": "tests_pass", "count": 2}], failing, run(failing, run_tests=True))
    assert (
        "test_two: assert average([2, 4]) == 4 failed: the left side is 3.0, the right side is 4."
        in ev.summary
    )


# ----- Zone 5 error patterns ---------------------------------------------------------------------
def test_forgetting_self():
    code = "class Robot:\n    def beep():\n        return 'beep'\n\nr = Robot()\nsound = r.beep()\n"
    exp = translate(run(code).error, code)
    assert exp.title == "beep() is a method of Robot, but its def line has no self."


def test_method_called_on_the_class():
    code = ROBOT + "Robot.charge(5)\n"
    exp = translate(run(code).error, code)
    assert exp.title.startswith("charge() was called on the class Robot")


def test_missing_values_for_init():
    code = ROBOT + "bolt = Robot('Bolt')\n"
    exp = translate(run(code).error, code)
    assert exp.title == "Making a Robot needs a value for battery."
    assert "name, battery" in exp.friendly


def test_attribute_typo_and_method_on_a_list():
    code = ROBOT + "bolt = Robot('Bolt', 80)\nx = bolt.batery\n"
    result = run(code)
    exp = translate(result.error, code, result.final_variables)
    assert exp.title == "A Robot has no attribute 'batery'."
    assert exp.possible_cause == "Did you mean 'battery'?"
    code = ROBOT + "fleet = [Robot('Bolt', 80)]\nfleet.charge(5)\n"
    exp = translate(run(code).error, code)
    assert exp.title == "A list has no '.charge': charge belongs to each Robot inside it."


def test_super_init_is_allowed():
    code = (
        ROBOT + "class Drone(Robot):\n"
        "    def __init__(self, name, battery, height):\n"
        "        super().__init__(name, battery)\n"
        "        self.height = height\n"
        "\n"
        "d = Drone('Dot', 50, 3)\n"
    )
    result = run(code)
    assert result.ok, result.error
    assert result.final_variables["d"]["cls"] == "Drone"


def test_tests_can_use_another_prefix():
    code = "def double(x):\n    return x * 2\n\ndef check_double():\n    return double(2) == 4\n"
    result = run(code, run_tests=True, test_prefix="check_")
    assert [t["name"] for t in result.test_runs[0]["tests"]] == ["check_double"]
    broken = run(
        code,
        run_tests=True,
        test_prefix="check_",
        test_patches=["def double(x):\n    return x + 3\n"],
    )
    assert broken.test_runs[0]["tests"][0]["passed"] is True
    assert broken.test_runs[1]["tests"][0]["passed"] is False


def test_missing_super_init_is_explained():
    code = (
        ROBOT + "class Drone(Robot):\n"
        "    def __init__(self, name, battery, height):\n"
        "        self.height = height\n"
        "\n"
        "d = Drone('Dot', 50, 3)\n"
        "x = d.name\n"
    )
    exp = translate(run(code).error, code)
    assert exp.title == "A Drone has no attribute 'name'."
    assert "super().__init__" in exp.possible_cause
