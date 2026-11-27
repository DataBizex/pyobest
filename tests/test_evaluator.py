from pyobest.engine.evaluator import evaluate
from pyobest.engine.sandbox import RunRequest, run_code
from pyobest.engine.sandbox.models import ErrorInfo, RunResult

SETUP = "crates = ['A', 'B', 'C']\n"


def check(code: str, checks: list[dict], setup: str = SETUP, **kw):
    result = run_code(RunRequest(code=code, setup_code=setup))
    return evaluate(checks, code, result, **kw)


def test_both_axes_pass():
    ev = check(
        "crates.remove('B')\n",
        [
            {"type": "var_equals", "name": "crates", "value": ["A", "C"]},
            {"type": "required_methods", "methods": ["remove"]},
        ],
        success_text="The belt is correct!",
    )
    assert ev.goal_passed and ev.concept_passed and ev.passed
    assert ev.summary == "The belt is correct!"


def test_goal_passes_but_concept_fails():
    ev = check(
        "crates.pop(1)\n",
        [
            {"type": "var_equals", "name": "crates", "value": ["A", "C"]},
            {"type": "required_methods", "methods": ["remove"]},
        ],
        success_text="The belt is correct!",
    )
    assert ev.goal_passed and not ev.concept_passed
    assert ev.summary == (
        "The belt is correct! Now try it with remove(), the tool from this lesson."
    )


def test_goal_fails_message_shows_values():
    ev = check("crates.pop()\n", [{"type": "var_equals", "name": "crates", "value": ["A"]}])
    assert not ev.goal_passed
    assert "['A']" in ev.summary and "['A', 'B']" in ev.summary


def test_stdout_contains():
    ev = check("print(len(crates))\n", [{"type": "stdout_contains", "text": "3"}])
    assert ev.passed


def test_forbidden_methods_and_max_lines():
    ev = check(
        "crates.sort()\ncrates.reverse()\n",
        [
            {"type": "forbidden_methods", "methods": ["sort"]},
            {"type": "max_lines", "count": 1},
        ],
    )
    assert ev.goal_passed and not ev.concept_passed
    assert len(ev.failed_messages) == 2
    assert "without sort()" in ev.failed_messages[0]


def test_no_reassign():
    checks = [{"type": "no_reassign", "name": "crates", "message": "Keep the same belt!"}]
    ev = check("crates = sorted(crates)\n", checks)
    assert not ev.concept_passed and ev.failed_messages == ["Keep the same belt!"]
    assert check("crates.sort()\n", checks).passed


def test_error_fails_both_axes():
    result = RunResult(error=ErrorInfo("NameError", "name 'x' is not defined", 1))
    ev = evaluate([{"type": "var_equals", "name": "x", "value": 1}], "x\n", result)
    assert not ev.goal_passed and not ev.concept_passed


def test_list_is_not_equal_to_tuple_or_bool_to_int():
    ev = check(
        "t = (1, 2)\nb = True\n",
        [
            {"type": "var_equals", "name": "t", "value": [1, 2]},
        ],
        setup="",
    )
    assert not ev.goal_passed
    ev = check("b = True\n", [{"type": "var_equals", "name": "b", "value": 1}], setup="")
    assert not ev.goal_passed
