"""Level checks and the two-axis evaluation result.

``goal_passed``: did the program produce the right result?
``concept_passed``: did it use the idea the lesson is about?

Check specs are plain dicts (they come from level JSON):

- ``{"type": "var_equals", "name": "crates", "value": [...]}``           goal axis
- ``{"type": "stdout_contains", "text": "..."}``                         goal axis
- ``{"type": "required_methods", "methods": ["remove"]}``                concept axis
- ``{"type": "forbidden_methods", "methods": ["sort"]}``                 concept axis
- ``{"type": "max_lines", "count": 3}``                                  concept axis
- ``{"type": "no_reassign", "name": "crates"}``                          concept axis
- ``{"type": "required_syntax", "syntax": ["if", "for"]}``              concept axis
- ``{"type": "file_contains", "file": "out.txt", "text": "..."}``         goal axis
- ``{"type": "file_equals", "file": "summary.json", "value": {...}}``      goal axis
  (text value: exact text; any other value: the file is read as JSON)
- ``{"type": "call_returns", "name": "double", "args": [7], "value": 14}``  goal axis
- ``{"type": "call_raises", "name": "parse", "args": ["x"], "text": "ValueError"}``  goal axis
- ``{"type": "tests_pass", "count": 3}``  goal axis: at least 3 test_ functions, all passing
- ``{"type": "tests_catch", "patch": "def average(x): ...", "text": "..."}``  goal axis:
  at least one of the learner's tests fails when the patch replaces their code
  (the worker calls the learner's function after the program; see RunRequest.calls)

Every spec may add ``"message"`` (feedback when it fails) and ``"axis"``.
"""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, field
from typing import Any

from pyobest.engine.sandbox.models import RunResult, call_text
from pyobest.engine.sandbox.serialize import decode, display, encode

GOAL = "goal"
CONCEPT = "concept"

DEFAULT_AXIS = {
    "var_equals": GOAL,
    "stdout_contains": GOAL,
    "required_methods": CONCEPT,
    "forbidden_methods": CONCEPT,
    "max_lines": CONCEPT,
    "no_reassign": CONCEPT,
    "required_syntax": CONCEPT,
    "call_returns": GOAL,
    "call_raises": GOAL,
    "tests_pass": GOAL,
    "tests_catch": GOAL,
    "file_contains": GOAL,
    "file_equals": GOAL,
}

# Statement kinds a level can ask for, with the words used in feedback.
SYNTAX_NAMES = {
    "if": "an if statement",
    "elif": "elif",
    "else": "else",
    "for": "a for loop",
    "while": "a while loop",
    "compare": "a comparison such as == or <",
    "and": "and",
    "or": "or",
    "not": "not",
    "slice": "a slice such as text[0:3]",
    "index": "an index such as text[0]",
    "fstring": 'an f-string such as f"{name}"',
    "break": "break",
    "continue": "continue",
    "def": "a function of your own (def)",
    "return": "return",
    "lambda": "a lambda",
    "comprehension": "a comprehension such as [x * 2 for x in items]",
    "global": "global",
    "docstring": 'a docstring (a """text""" line right under def)',
    "try": "try and except",
    "except_named": "except with the name of the error, such as except ValueError:",
    "raise": "raise",
    "finally": "finally",
    "with": "with open(...) as f:",
    "import": "import",
    "class": "a class of your own",
    "assert": "assert",
}


@dataclass
class CheckOutcome:
    type: str
    axis: str
    passed: bool
    message: str


@dataclass
class Evaluation:
    goal_passed: bool
    concept_passed: bool
    summary: str
    outcomes: list[CheckOutcome] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.goal_passed and self.concept_passed

    @property
    def failed_messages(self) -> list[str]:
        return [o.message for o in self.outcomes if not o.passed]


def _method_calls(tree: ast.AST) -> set[str]:
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            found.add(node.func.attr)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            found.add(node.func.id)
        elif isinstance(node, ast.Delete):
            found.add("del")
    return found


def _assigned_names(tree: ast.AST) -> set[str]:
    names: set[str] = set()

    def collect(target: ast.AST) -> None:
        if isinstance(target, ast.Name):
            names.add(target.id)
        elif isinstance(target, (ast.Tuple, ast.List)):
            for elt in target.elts:
                collect(elt)
        elif isinstance(target, ast.Starred):
            collect(target.value)

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                collect(t)
        elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)):
            collect(node.target)
    return names


def _syntax_used(tree: ast.AST) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.If):
            found.add("if")
            if len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If):
                found.add("elif")
            elif node.orelse:
                found.add("else")
        elif isinstance(node, ast.For):
            found.add("for")
        elif isinstance(node, ast.While):
            found.add("while")
        elif isinstance(node, ast.Compare):
            found.add("compare")
        elif isinstance(node, ast.BoolOp):
            found.add("and" if isinstance(node.op, ast.And) else "or")
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            found.add("not")
        elif isinstance(node, ast.Subscript):
            found.add("slice" if isinstance(node.slice, ast.Slice) else "index")
        elif isinstance(node, ast.JoinedStr):
            found.add("fstring")
        elif isinstance(node, ast.Break):
            found.add("break")
        elif isinstance(node, ast.Continue):
            found.add("continue")
        elif isinstance(node, ast.FunctionDef):
            found.add("def")
            first = node.body[0] if node.body else None
            if (
                isinstance(first, ast.Expr)
                and isinstance(first.value, ast.Constant)
                and isinstance(first.value.value, str)
            ):
                found.add("docstring")
        elif isinstance(node, ast.Return):
            found.add("return")
        elif isinstance(node, ast.Lambda):
            found.add("lambda")
        elif isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            found.add("comprehension")
        elif isinstance(node, ast.Global):
            found.add("global")
        elif isinstance(node, ast.Try):
            found.add("try")
            if node.finalbody:
                found.add("finally")
        elif isinstance(node, ast.Raise):
            found.add("raise")
        elif isinstance(node, ast.With):
            found.add("with")
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            found.add("import")
        elif isinstance(node, ast.ClassDef):
            found.add("class")
        elif isinstance(node, ast.Assert):
            found.add("assert")
    # An else block holding only an if reads the same as elif in the AST; both count.
    handlers = [h for n in ast.walk(tree) if isinstance(n, ast.Try) for h in n.handlers]
    if handlers and all(h.type is not None for h in handlers):
        found.add("except_named")
    return found


def _fmt_syntax(names: list[str]) -> str:
    parts = [SYNTAX_NAMES.get(n, n) for n in names]
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def _tool_words(missing: list[str]) -> str:
    return "the tools from this lesson" if len(missing) > 1 else "the tool from this lesson"


MAX_SHOWN_LINES = 3
MAX_SHOWN_CHARS = 60


def describe_output(stdout: str) -> str:
    """Say what a program printed, quoting its real lines (shortened when long)."""
    text = stdout.rstrip("\n")
    if not text.strip():
        return "Your program printed nothing."
    lines = text.split("\n")
    shown = []
    for line in lines[:MAX_SHOWN_LINES]:
        if len(line) > MAX_SHOWN_CHARS:
            line = line[: MAX_SHOWN_CHARS - 1] + "…"
        shown.append(f"'{line}'")
    more = len(lines) - len(shown)
    if more:
        tail = f"{more} more line" + ("s" if more > 1 else "")
        listed = ", ".join(shown) + f" and {tail}"
    elif len(shown) == 1:
        listed = shown[0]
    else:
        listed = ", ".join(shown[:-1]) + " and " + shown[-1]
    return f"Your program printed {listed}."


def code_lines(code: str) -> int:
    count = 0
    for raw in code.splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            count += 1
    return count


def _fmt_methods(methods: list[str]) -> str:
    parts = [m if m == "del" else f"{m}()" for m in methods]
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def run_check(
    spec: dict[str, Any], code: str, tree: ast.AST | None, result: RunResult
) -> CheckOutcome:
    kind = spec["type"]
    axis = spec.get("axis", DEFAULT_AXIS.get(kind, GOAL))
    custom = spec.get("message")

    def outcome(passed: bool, default: str) -> CheckOutcome:
        return CheckOutcome(kind, axis, passed, "" if passed else (custom or default))

    if kind == "var_equals":
        name = spec["name"]
        expected = _expected(spec)
        if _is_path(name):
            found, actual_encoded = _follow(name, result.final_variables)
            if not found:
                return outcome(False, f"I could not find '{name}' at the end.")
            return outcome(
                _equal(decode(actual_encoded), expected),
                f"'{name}' should be {display(encode(expected))}, but it is "
                f"{display(actual_encoded)}.",
            )
        if name not in result.final_variables:
            if name in result.functions:
                others = [f for f in result.functions if f != name]
                example = f"{others[0]}(...)" if others else f"{name}(...)"
                return outcome(
                    False,
                    f"'{name}' points to a function, not to its result. Call the function "
                    f"with round brackets, for example {example}, and store what it gives back.",
                )
            return outcome(False, f"I could not find a variable called '{name}' at the end.")
        actual_encoded = result.final_variables[name]
        actual = decode(actual_encoded)
        ok = _equal(actual, expected)
        return outcome(
            ok,
            f"'{name}' should be {display(encode(expected))}, but it is {display(actual_encoded)}.",
        )
    if kind == "call_returns":
        return _call_outcome(spec, result, outcome)
    if kind == "call_raises":
        return _raises_outcome(spec, result, outcome)
    if kind == "tests_pass":
        return _tests_pass(spec, result, outcome)
    if kind == "tests_catch":
        return _tests_catch(spec, result, outcome)
    if kind in ("file_contains", "file_equals"):
        return _file_outcome(spec, result, outcome)
    if kind == "stdout_contains":
        text = spec["text"]
        passed = text in result.stdout
        if passed:
            return outcome(True, "")
        base = custom or f"The output should contain {text!r}."
        # Quote what the program really printed, like var_equals quotes the real value.
        return CheckOutcome(kind, axis, False, f"{base} {describe_output(result.stdout)}")
    if tree is None:
        return outcome(False, "The code could not be read.")
    if kind == "required_methods":
        used = _method_calls(tree)
        missing = [m for m in spec["methods"] if m not in used]
        return outcome(
            not missing, f"Now try it with {_fmt_methods(missing)}, {_tool_words(missing)}."
        )
    if kind == "forbidden_methods":
        used = _method_calls(tree)
        bad = [m for m in spec["methods"] if m in used]
        return outcome(not bad, f"This time, solve it without {_fmt_methods(bad)}.")
    if kind == "max_lines":
        limit = int(spec["count"])
        n = code_lines(code)
        return outcome(n <= limit, f"Try to do it in {limit} lines or fewer (you used {n}).")
    if kind == "required_syntax":
        used = _syntax_used(tree)
        missing = [s for s in spec["syntax"] if s not in used]
        return outcome(
            not missing, f"Now try it with {_fmt_syntax(missing)}, {_tool_words(missing)}."
        )
    if kind == "no_reassign":
        name = spec["name"]
        return outcome(
            name not in _assigned_names(tree),
            f"Change '{name}' in place. Do not write '{name} = ...' in this challenge.",
        )
    raise ValueError(f"Unknown check type: {kind}")


def _file_outcome(spec: dict[str, Any], result: RunResult, outcome: Any) -> CheckOutcome:
    name = spec["file"]
    if name not in result.files:
        made = ", ".join(repr(n) for n in sorted(result.files)) or "none"
        return outcome(False, f"There is no file called {name!r} yet. Lab files now: {made}.")
    text = result.files[name].replace("\r\n", "\n")
    if spec["type"] == "file_contains":
        wanted = spec["text"]
        first = text.splitlines()[0] if text.strip() else "(empty)"
        return outcome(
            wanted in text,
            f"{name!r} should contain {wanted!r}. It starts with {first!r}.",
        )
    expected = spec.get("value")
    if isinstance(expected, str):
        ok = text.rstrip("\n") == expected.rstrip("\n")
        return outcome(ok, f"{name!r} should hold {expected!r}, but it holds {text!r}.")
    try:
        actual = json.loads(text)
    except ValueError:
        return outcome(False, f"{name!r} should hold JSON, but it holds {text[:60]!r}.")
    return outcome(
        _equal(actual, expected),
        f"{name!r} should hold {json.dumps(expected)}, but it holds {json.dumps(actual)}.",
    )


def _raises_outcome(spec: dict[str, Any], result: RunResult, outcome: Any) -> CheckOutcome:
    name = spec["name"]
    wanted = spec["text"]
    text = call_text(name, spec.get("args"), spec.get("kwargs"))
    entry = next((e for e in result.call_results if e.get("call") == text), None)
    if entry is None or entry.get("error") == "missing":
        return outcome(
            False, f"There is no function called {name}() yet. Make it with def {name}(...):"
        )
    error = str(entry.get("error") or "")
    if not error:
        return outcome(
            False,
            f"{text} should raise {wanted}, but it gives back {display(entry.get('value'))}.",
        )
    return outcome(
        error.split(":")[0] == wanted, f"{text} should raise {wanted}, but it raised {error}."
    )


_PATH_PART = re.compile(r"\.(\w+)|\[(-?\d+)\]|\[[\"']([^\"']*)[\"']\]")


def _is_path(name: str) -> bool:
    return "." in name or "[" in name


def _follow(path: str, variables: dict[str, Any]) -> tuple[bool, Any]:
    """Walk an encoded value: bolt.battery, fleet[0].name, stock['bolts']."""
    head = re.match(r"\w+", path)
    if head is None or head.group(0) not in variables:
        return False, None
    value = variables[head.group(0)]
    rest = path[head.end() :]
    for match in _PATH_PART.finditer(rest):
        attr, index, key = match.groups()
        if attr is not None:
            if not (isinstance(value, dict) and value.get("t") == "obj"):
                return False, None
            attrs = dict(value.get("v", []))
            if attr not in attrs:
                return False, None
            value = attrs[attr]
        elif index is not None:
            items = value if isinstance(value, list) else None
            if isinstance(value, dict) and value.get("t") == "tuple":
                items = value.get("v")
            if items is None or not -len(items) <= int(index) < len(items):
                return False, None
            value = items[int(index)]
        else:
            if not (isinstance(value, dict) and value.get("t") == "dict"):
                return False, None
            pairs = {k: v for k, v in value.get("v", []) if isinstance(k, str)}
            if key not in pairs:
                return False, None
            value = pairs[key]
    return True, value


def describe_assertion(detail: dict[str, Any]) -> str:
    """'assert total([]) == 0 failed: the left side is 6, the right side is 0.'"""
    text = detail.get("text") or "the assertion"
    if "op" in detail:
        why = (
            f"the left side is {display(detail.get('left'))}, "
            f"the right side is {display(detail.get('right'))}"
        )
    elif "value" in detail:
        why = f"it is {display(detail.get('value'))}"
    else:
        why = "it was not true"
    message = f" (message: {detail['message']})" if detail.get("message") else ""
    return f"assert {text} failed{message}: {why}."


def describe_test(test: dict[str, Any]) -> str:
    detail = test.get("detail") or {}
    if detail.get("returned") is False:
        return f"{test['name']} gave back False."
    if "error" in detail:
        return f"{test['name']} stopped with {detail['error']}."
    return f"{test['name']}: {describe_assertion(detail)}"


def _tests_pass(spec: dict[str, Any], result: RunResult, outcome: Any) -> CheckOutcome:
    run = next((r for r in result.test_runs if not r.get("patch")), None)
    tests = list(run["tests"]) if run else []
    wanted = int(spec.get("count") or 1)
    prefix = spec.get("name") or "test_"
    if len(tests) < wanted:
        names = ", ".join(t["name"] for t in tests) or "none yet"
        return outcome(
            False,
            f"Write at least {wanted} test functions (names that start with {prefix}). "
            f"Found: {names}.",
        )
    failed = [t for t in tests if not t["passed"]]
    if failed:
        return outcome(False, describe_test(failed[0]))
    return outcome(True, "")


def _tests_catch(spec: dict[str, Any], result: RunResult, outcome: Any) -> CheckOutcome:
    run = next((r for r in result.test_runs if r.get("patch") == spec["patch"]), None)
    caught = bool(run) and any(not t["passed"] for t in run["tests"]) if run else False
    return outcome(
        caught,
        f"Your tests all pass even when {spec['text']}. Add a test that would notice.",
    )


def _expected(spec: dict[str, Any]) -> Any:
    """The expected value; JSON has no tuples or sets, so a check can say which it means."""
    expected: Any = spec.get("value")
    kind = spec.get("value_type")
    if kind == "tuple":
        return tuple(expected)
    if kind == "set":
        return set(expected)
    if kind == "tuple_list":
        return [tuple(item) for item in expected]
    return expected


def _call_outcome(spec: dict[str, Any], result: RunResult, outcome: Any) -> CheckOutcome:
    name = spec["name"]
    text = call_text(name, spec.get("args"), spec.get("kwargs"))
    expected = _expected(spec)
    entry = next((e for e in result.call_results if e.get("call") == text), None)
    if entry is None or entry.get("error") == "missing":
        return outcome(
            False, f"There is no function called {name}() yet. Make it with def {name}(...):"
        )
    if entry.get("error"):
        return outcome(False, f"{text} stopped with {entry['error']}.")
    actual_encoded = entry.get("value")
    ok = _equal(decode(actual_encoded), expected)
    message = (
        f"{text} should give back {display(encode(expected))}, "
        f"but it gives back {display(actual_encoded)}."
    )
    if actual_encoded is None and expected is not None:
        printed = str(entry.get("printed") or "").strip()
        if printed:
            message += (
                f" It printed {printed.splitlines()[0]!r} but gave back None: "
                "use return to give the value back."
            )
        else:
            message += " A function without a return line gives back None."
    return outcome(ok, message)


def _equal(actual: Any, expected: Any) -> bool:
    if isinstance(expected, tuple):
        return (
            isinstance(actual, tuple)
            and len(actual) == len(expected)
            and all(_equal(a, e) for a, e in zip(actual, expected))
        )
    if isinstance(expected, set):
        return isinstance(actual, (set, frozenset)) and set(actual) == expected
    if isinstance(expected, list) and isinstance(actual, (list, tuple)):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(_equal(a, e) for a, e in zip(actual, expected))
        )
    if isinstance(expected, bool) or isinstance(actual, bool):
        return type(actual) is type(expected) and actual == expected
    return bool(actual == expected)


def evaluate(
    checks: list[dict[str, Any]],
    code: str,
    result: RunResult,
    success_text: str = "Correct!",
) -> Evaluation:
    try:
        tree: ast.AST | None = ast.parse(code)
    except SyntaxError:
        tree = None

    if not result.ok:
        return Evaluation(
            goal_passed=False,
            concept_passed=False,
            summary="Your code stopped with a problem. Look at the Errors tab for help.",
        )

    outcomes = [run_check(spec, code, tree, result) for spec in checks]
    goal_fails = [o for o in outcomes if o.axis == GOAL and not o.passed]
    concept_fails = [o for o in outcomes if o.axis == CONCEPT and not o.passed]
    goal_ok = not goal_fails
    concept_ok = not concept_fails
    if goal_ok and concept_ok:
        summary = success_text
    elif goal_ok:
        summary = f"{success_text} {concept_fails[0].message}"
    else:
        summary = f"Not yet. {goal_fails[0].message}"
        uncalled = _uncalled_method(tree)
        if uncalled:
            summary += f" {uncalled}"
    return Evaluation(goal_ok, concept_ok, summary, outcomes)


def _uncalled_method(tree: ast.AST | None) -> str:
    """'Line 7: bolt.charge does nothing without ( ).' for a method named but not called."""
    if tree is None:
        return ""
    methods = {
        f.name
        for cls in ast.walk(tree)
        if isinstance(cls, ast.ClassDef)
        for f in cls.body
        if isinstance(f, ast.FunctionDef)
    }
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Attribute)
            and node.value.attr in methods
        ):
            text = ast.unparse(node.value)
            return f"Line {node.lineno}: {text} does nothing without ( ). Call it: {text}()."
    return ""
