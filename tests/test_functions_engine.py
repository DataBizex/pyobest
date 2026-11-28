"""Function checks (call_returns), learner tracebacks and the function mistake patterns."""

from pyobest.engine.errors import translate
from pyobest.engine.errors.translator import ASK_YOURSELF
from pyobest.engine.evaluator import evaluate
from pyobest.engine.sandbox import RunRequest, run_code


def run(code, calls=None, setup=""):
    return run_code(RunRequest(code=code, setup_code=setup, calls=calls or []))


def call(name, *args, **kwargs):
    return {"function": name, "args": list(args), "kwargs": kwargs}


def check(name, value, *args, **kwargs):
    spec = {"type": "call_returns", "name": name, "value": value, "args": list(args)}
    if kwargs:
        spec["kwargs"] = kwargs
    return spec


# ----- call_returns -----------------------------------------------------------------
def test_call_returns_passes_for_a_correct_function():
    code = "def double(x):\n    return x * 2\n"
    result = run(code, [call("double", 7)])
    assert result.call_results[0]["call"] == "double(7)"
    assert evaluate([check("double", 14, 7)], code, result).passed


def test_call_returns_quotes_none_and_what_was_printed():
    code = "def double(x):\n    print(x * 2)\n"
    result = run(code, [call("double", 7)])
    ev = evaluate([check("double", 14, 7)], code, result)
    assert not ev.passed
    assert "double(7) should give back 14, but it gives back None." in ev.summary
    assert "It printed '14' but gave back None" in ev.summary
    assert result.stdout == ""  # the checked call's printing is kept apart


def test_call_returns_reports_a_missing_function_and_errors():
    result = run("x = 1\n", [call("double", 7)])
    ev = evaluate([check("double", 14, 7)], "x = 1\n", result)
    assert "There is no function called double() yet" in ev.summary
    code = "def double(x):\n    return x * y\n"
    ev = evaluate([check("double", 14, 7)], code, run(code, [call("double", 7)]))
    assert "double(7) stopped with NameError" in ev.summary


def test_call_returns_with_keyword_arguments():
    code = "def make(name, color='red'):\n    return name + ' ' + color\n"
    result = run(code, [call("make", "Bo", color="blue")])
    assert result.call_results[0]["call"] == "make('Bo', color='blue')"
    assert evaluate([check("make", "Bo blue", "Bo", color="blue")], code, result).passed


def test_a_function_without_brackets_is_named_in_feedback():
    code = "def double(x):\n    return x * 2\n\nenergy = double\n"
    result = run(code)
    assert "energy" in result.functions
    ev = evaluate([{"type": "var_equals", "name": "energy", "value": 10}], code, result)
    assert "'energy' points to a function, not to its result" in ev.summary


# ----- tracebacks and translations ----------------------------------------------------
DEEP = (
    "def read(robots, name):\n"
    "    return robots[name]\n"
    "\n"
    "def report(robots):\n"
    "    return read(robots, 'Zip')\n"
    "\n"
    "fleet = {'Bolt': 80}\n"
    "report(fleet)\n"
)


def test_traceback_shows_the_learner_call_path():
    result = run(DEEP)
    assert result.error.traceback == [[8, "<module>"], [5, "report"], [2, "read"]]
    exp = translate(result.error, DEEP, result.final_variables)
    assert exp.traceback.splitlines() == [
        "Traceback (most recent call last):",
        '  File "<your code>", line 8, in <module>',
        "    report(fleet)",
        '  File "<your code>", line 5, in report',
        "    return read(robots, 'Zip')",
        '  File "<your code>", line 2, in read',
        "    return robots[name]",
        "KeyError: 'Zip'",
    ]
    assert "inside read(), which was called on line 5" in exp.question
    assert "The full traceback" in exp.as_text()


def test_recursion_traceback_is_shortened():
    code = "def down(n):\n    return down(n - 1)\n\ndown(5)\n"
    result = run(code)
    assert result.error.type == "RecursionError"
    assert len(result.error.traceback) <= 13
    exp = translate(result.error, code)
    assert "more calls like the ones above" in exp.traceback


def test_unbound_local_error_is_explained():
    code = "energy = 10\n\ndef boost():\n    energy = energy + 5\n\nboost()\n"
    result = run(code)
    assert result.error.type == "UnboundLocalError"
    exp = translate(result.error, code, result.final_variables)
    assert exp.title == "Inside boost(), 'energy' is a local name that has no value yet."
    assert "Outside, the global energy is 10." in exp.friendly
    assert "energy = boost(energy)" in exp.possible_cause
    assert "global" in exp.question
    assert f"{ASK_YOURSELF}:" in exp.as_text()


def test_local_name_used_outside_its_function():
    code = "def make():\n    robot = 'Bo'\n\nmake()\nprint(robot)\n"
    result = run(code)
    exp = translate(result.error, code, result.final_variables)
    assert exp.title == "'robot' only exists inside make()."
    assert "return robot" in exp.possible_cause


def test_missing_argument_is_explained():
    code = "def make_robot(name, color):\n    return name\n\nr = make_robot('Bo')\n"
    exp = translate(run(code).error, code)
    assert exp.title == "make_robot() was called without a value for color."
    assert "name, color" in exp.friendly
    assert "How many values" in exp.question


def test_too_many_and_unknown_keyword_arguments():
    code = "def make(name):\n    return name\n\nr = make('Bo', 'red')\n"
    assert translate(run(code).error, code).title == "make() got 2 values, but it takes 1."
    code = "def make(name, color='red'):\n    return name\n\nr = make('Bo', colour='blue')\n"
    exp = translate(run(code).error, code)
    assert exp.title == "make() has no parameter called 'colour'."
    assert exp.possible_cause == "Did you mean color=...?"


def test_missing_return_and_missing_brackets():
    code = "def double(x):\n    print(x * 2)\n\ntotal = double(5) + 1\n"
    exp = translate(run(code).error, code)
    assert "double() has none" in exp.possible_cause
    code = "def double(x):\n    return x * 2\n\ntotal = double + 1\n"
    exp = translate(run(code).error, code)
    assert exp.title == "You used a function itself, not its result."


def test_misplaced_if_else_in_a_comprehension():
    code = "levels = [1, -2]\nsafe = [x for x in levels if x > 0 else 0]\n"
    exp = translate(run(code).error, code)
    assert "goes before for" in exp.possible_cause
    assert "skip some items" in exp.question


def test_tuple_list_and_docstring_checks():
    code = "robots = sorted([('Zip', 45), ('Rex', 20)], key=lambda r: r[1])\n"
    result = run(code)
    spec = {"type": "var_equals", "name": "robots", "value_type": "tuple_list"}
    assert evaluate([{**spec, "value": [["Rex", 20], ["Zip", 45]]}], code, result).passed
    assert not evaluate([{**spec, "value": [["Zip", 45], ["Rex", 20]]}], code, result).passed
    documented = 'def f():\n    """Give back 1."""\n    return 1\n'
    plain = "def f():\n    return 1\n"
    check_doc = [{"type": "required_syntax", "syntax": ["docstring"]}]
    assert evaluate(check_doc, documented, run(documented)).passed
    ev = evaluate(check_doc, plain, run(plain))
    assert ev.goal_passed and not ev.concept_passed


def test_error_texts_use_the_learners_own_names():
    code = (
        "energy = 40\n\ndef recharge(amount):\n"
        "    energy = energy + amount\n    return energy\n\nenergy = recharge(25)\n"
    )
    exp = translate(run(code).error, code, {"energy": 40})
    assert "energy = recharge(energy, amount)" in exp.possible_cause
    code = "def get(robots, name):\n    return robots[name]\n\nget({'Zip': 4}, 'Zap')\n"
    assert translate(run(code).error, code).title == "There is no key 'Zap' in robots."
    code = "def add(a, b):\n    return a + b\n\nx = add(1, '2')\n"
    assert "Text that looks like a number" in translate(run(code).error, code).possible_cause
    code = "def charge(b):\n    return b + 50\n\nlevel = charge\n"
    result = run(code)
    ev = evaluate([{"type": "var_equals", "name": "level", "value": 80}], code, result)
    assert "for example charge(...)" in ev.summary
