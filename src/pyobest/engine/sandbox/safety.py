"""Static safety scan run on learner code before it is executed.

This is a first line of defense with friendly messages. The real boundary is the
separate worker process with restricted builtins, resource limits and (on
Windows) a Job Object.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass

ALLOWED_MODULES = frozenset(
    {
        "math",
        "random",
        "statistics",
        "string",
        "collections",
        "itertools",
        "json",
        "csv",
        "datetime",
    }
)

# open() is not here: learner code gets the virtual lab files (vfs.py) instead.
FORBIDDEN_NAMES = frozenset(
    {
        "exec",
        "eval",
        "compile",
        "__import__",
        "globals",
        "locals",
        "vars",
        "dir",
        "getattr",
        "setattr",
        "delattr",
        "breakpoint",
        "help",
        "memoryview",
        "exit",
        "quit",
    }
)

# Attributes that lead from ordinary objects to frames, code or globals.
FORBIDDEN_ATTRS = frozenset(
    {
        "gi_frame",
        "gi_code",
        "gi_yieldfrom",
        "cr_frame",
        "cr_code",
        "cr_await",
        "ag_frame",
        "ag_code",
        "f_globals",
        "f_locals",
        "f_builtins",
        "f_back",
        "f_code",
        "tb_frame",
        "tb_next",
        "func_globals",
        "mro",
        "format_map",
    }
)

# Special methods a class may call on itself or its parent (super().__init__(...)).
# They are ordinary methods: none of them leads to frames, code or globals.
ALLOWED_DUNDER_ATTRS = frozenset({"__init__", "__str__", "__repr__", "__eq__", "__len__"})

# "{x.attr}" style replacement fields in format strings reach attributes at run time.
_FORMAT_ATTR = re.compile(r"\{[^{}:!]*[.\[][^{}]*\}")


@dataclass
class Violation:
    message: str
    line: int | None


def _is_dunder(name: str) -> bool:
    return name.startswith("__") and name.endswith("__")


class _Scanner(ast.NodeVisitor):
    def __init__(self) -> None:
        self.violations: list[Violation] = []

    def _add(self, node: ast.AST, message: str) -> None:
        self.violations.append(Violation(message, getattr(node, "lineno", None)))

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr in ALLOWED_DUNDER_ATTRS:
            pass
        elif node.attr.startswith("_"):
            self._add(
                node,
                f"'.{node.attr}' is not allowed here. "
                "Names that start with an underscore are locked in Pyobest.",
            )
        elif node.attr in FORBIDDEN_ATTRS:
            self._add(node, f"'.{node.attr}' is not allowed in Pyobest.")
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if _is_dunder(node.id):
            self._add(node, f"'{node.id}' is not allowed in Pyobest.")
        elif node.id in FORBIDDEN_NAMES:
            self._add(node, f"'{node.id}()' is not available in Pyobest.")
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            root = alias.name.split(".")[0]
            if root not in ALLOWED_MODULES:
                self._add(node, _import_message(alias.name))
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        root = (node.module or "").split(".")[0]
        if node.level or root not in ALLOWED_MODULES:
            self._add(node, _import_message(node.module or "."))
        for alias in node.names:
            if alias.name.startswith("_"):
                self._add(node, f"Importing '{alias.name}' is not allowed.")
        self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, str) and _FORMAT_ATTR.search(node.value):
            self._add(node, "Format fields like '{x.name}' are not allowed in Pyobest.")


def _import_message(name: str) -> str:
    allowed = ", ".join(sorted(ALLOWED_MODULES))
    return f"The module '{name}' is not available in Pyobest. You can import: {allowed}."


def scan(tree: ast.AST) -> list[Violation]:
    scanner = _Scanner()
    scanner.visit(tree)
    return scanner.violations
