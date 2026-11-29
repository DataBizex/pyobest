"""Assertion details and the learner's own test functions (Test Bench).

Before learner code is compiled, every ``assert`` is rewritten so that its comparison
goes through a recorder: ``assert total(xs) == 0`` becomes
``assert __pyobest_compare__(total(xs), "==", 0, <line>, <text>)``. Python still raises
the real AssertionError with the learner's message and the real traceback; the recorder
only remembers the values of both sides when the comparison fails, so feedback can say
which assertion failed and with which values. The rewrite keeps every line number. The
helper's name is a dunder, so learner code (checked by the safety scan before the
rewrite) can never call it.

After the program, the worker can run the learner's test functions (every function
whose name starts with ``test_``): once against the learner's code, and once more for
each "broken version" a check provides, to see whether the tests notice the bug.
"""

from __future__ import annotations

import ast
import operator
from collections.abc import Callable
from typing import Any

from pyobest.engine.sandbox.serialize import encode, safe_type_name

COMPARE_HELPER = "__pyobest_compare__"
TRUTH_HELPER = "__pyobest_truth__"

_OPS: dict[type, tuple[str, Callable[[Any, Any], Any]]] = {
    ast.Eq: ("==", operator.eq),
    ast.NotEq: ("!=", operator.ne),
    ast.Lt: ("<", operator.lt),
    ast.LtE: ("<=", operator.le),
    ast.Gt: (">", operator.gt),
    ast.GtE: (">=", operator.ge),
    ast.In: ("in", lambda a, b: a in b),
    ast.NotIn: ("not in", lambda a, b: a not in b),
    ast.Is: ("is", operator.is_),
    ast.IsNot: ("is not", operator.is_not),
}
_BY_SYMBOL = {symbol: fn for symbol, fn in _OPS.values()}


class AssertRecorder:
    """Remembers the values of the last assertion that failed."""

    def __init__(self) -> None:
        self.last: dict[str, Any] | None = None

    def compare(self, left: Any, op: str, right: Any, line: int, text: str) -> Any:
        result = _BY_SYMBOL[op](left, right)
        if not result:
            self.last = {
                "line": line,
                "text": text,
                "op": op,
                "left": encode(left),
                "left_type": safe_type_name(left),
                "right": encode(right),
                "right_type": safe_type_name(right),
            }
        return result

    def truth(self, value: Any, line: int, text: str) -> Any:
        if not value:
            self.last = {"line": line, "text": text, "value": encode(value)}
        return value

    def builtins(self) -> dict[str, Any]:
        return {COMPARE_HELPER: self.compare, TRUTH_HELPER: self.truth}


class _AssertRewriter(ast.NodeTransformer):
    def __init__(self, source: str) -> None:
        self.source = source

    def visit_Assert(self, node: ast.Assert) -> ast.Assert:
        text = ast.get_source_segment(self.source, node.test) or ""
        line = ast.Constant(node.lineno)
        test = node.test
        if isinstance(test, ast.Compare) and len(test.ops) == 1 and type(test.ops[0]) in _OPS:
            symbol = _OPS[type(test.ops[0])][0]
            call = ast.Call(
                ast.Name(COMPARE_HELPER, ast.Load()),
                [test.left, ast.Constant(symbol), test.comparators[0], line, ast.Constant(text)],
                [],
            )
        else:
            call = ast.Call(
                ast.Name(TRUTH_HELPER, ast.Load()), [test, line, ast.Constant(text)], []
            )
        node.test = ast.copy_location(call, test)
        return node


def rewrite_asserts(tree: ast.Module, source: str) -> ast.Module:
    """``tree`` with every assert sending its values to the recorder (same line numbers)."""
    new = _AssertRewriter(source).visit(tree)
    return ast.fix_missing_locations(new)


def learner_tests(
    namespace: dict[str, Any], is_learner: Callable[[Any], bool], prefix: str = "test_"
) -> list[str]:
    """The learner's test functions (names starting with ``prefix``), in definition order."""
    return [
        name
        for name, value in list(namespace.items())
        if name.startswith(prefix) and is_learner(value)
    ]
