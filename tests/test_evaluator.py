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


def test_required_syntax_if_elif_else_and_for():
    code = (
        "score = 70\n"
        "if score >= 90:\n    grade = 'gold'\n"
        "elif score >= 70:\n    grade = 'silver'\n"
        "else:\n    grade = 'bronze'\n"
        "total = 0\nfor n in range(3):\n    total = total + n\n"
    )
    ev = check(
        code,
        [
            {"type": "var_equals", "name": "grade", "value": "silver"},
            {"type": "required_syntax", "syntax": ["if", "elif", "else", "for", "compare"]},
        ],
        setup="",
    )
    assert ev.passed


def test_required_syntax_reports_what_is_missing():
    ev = check(
        "grade = 'silver'\n",
        [
            {"type": "var_equals", "name": "grade", "value": "silver"},
            {"type": "required_syntax", "syntax": ["if"]},
        ],
        setup="",
        success_text="Right grade!",
    )
    assert ev.goal_passed and not ev.concept_passed
    assert ev.summary == "Right grade! Now try it with an if statement, the tool from this lesson."
    ev = check("x = 1\n", [{"type": "required_syntax", "syntax": ["for", "while"]}], setup="")
    assert "a for loop and a while loop" in ev.failed_messages[0]


def test_required_syntax_check_validates_in_level_models():
    import pytest
    from pydantic import ValidationError

    from pyobest.content.models import Check

    assert Check(type="required_syntax", syntax=["for"]).syntax == ["for"]
    with pytest.raises(ValidationError):
        Check(type="required_syntax")
    with pytest.raises(ValidationError):
        Check(type="required_syntax", syntax=["loop"])


def test_output_feedback_quotes_what_was_printed():
    from pyobest.engine.evaluator.checks import describe_output

    spec = [{"type": "stdout_contains", "text": "Score: 100\n", "message": "Show Score: 100."}]
    ev = check('print("Pixel is ready")\nprint("Score:", 10)\n', spec, setup="")
    assert ev.summary == (
        "Not yet. Show Score: 100. Your program printed 'Pixel is ready' and 'Score: 10'."
    )
    ev = check("x = 1\n", spec, setup="")
    assert ev.summary == "Not yet. Show Score: 100. Your program printed nothing."
    assert describe_output("a\n") == "Your program printed 'a'."
    assert describe_output("a\nb\nc\nd\ne\n") == (
        "Your program printed 'a', 'b', 'c' and 2 more lines."
    )
    assert describe_output("x" * 100).endswith("…'.")


def test_several_missing_tools_read_as_plural():
    ev = check(
        "crates.pop(1)\n",
        [{"type": "required_methods", "methods": ["remove", "sort"]}],
    )
    assert ev.failed_messages == [
        "Now try it with remove() and sort(), the tools from this lesson."
    ]


def test_required_syntax_for_text_logic_and_loops():
    code = (
        "word = 'SAMPLE'\n"
        "first = word[0:3]\n"
        "letter = word[0]\n"
        "label = f'{first}!'\n"
        "ok = len(word) > 3 and not word == 'x' or False\n"
        "n = 0\n"
        "while True:\n"
        "    n = n + 1\n"
        "    if n < 2:\n"
        "        continue\n"
        "    break\n"
    )
    names = ["slice", "index", "fstring", "and", "or", "not", "while", "break", "continue"]
    ev = check(code, [{"type": "required_syntax", "syntax": names}], setup="")
    assert ev.passed, ev.failed_messages
    ev = check(
        "x = 'abc'\n", [{"type": "required_syntax", "syntax": ["slice", "fstring"]}], setup=""
    )
    assert ev.failed_messages == [
        'Now try it with a slice such as text[0:3] and an f-string such as f"{name}", '
        "the tools from this lesson."
    ]


def test_var_equals_compares_tuples_and_sets():
    spec_t = [{"type": "var_equals", "name": "dock", "value": ["A", 8], "value_type": "tuple"}]
    assert check("dock = ('A', 8)\n", spec_t, setup="").passed
    ev = check("dock = ['A', 8]\n", spec_t, setup="")
    assert ev.failed_messages == ["'dock' should be ('A', 8), but it is ['A', 8]."]
    spec_s = [{"type": "var_equals", "name": "both", "value": ["S7", "S2"], "value_type": "set"}]
    assert check("both = {'S2', 'S7'}\n", spec_s, setup="").passed
    ev = check("both = ['S2', 'S7']\n", spec_s, setup="")
    assert ev.failed_messages == ["'both' should be {'S2', 'S7'}, but it is ['S2', 'S7']."]
