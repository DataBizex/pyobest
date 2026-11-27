"""Restricted builtins for learner code."""

from __future__ import annotations

import builtins
import importlib
from collections.abc import Callable
from typing import Any

from pyobest.engine.sandbox.safety import ALLOWED_MODULES

SAFE_BUILTIN_NAMES = [
    "abs",
    "all",
    "any",
    "ascii",
    "bin",
    "bool",
    "callable",
    "chr",
    "dict",
    "divmod",
    "enumerate",
    "filter",
    "float",
    "format",
    "frozenset",
    "hash",
    "hex",
    "int",
    "isinstance",
    "issubclass",
    "iter",
    "len",
    "list",
    "map",
    "max",
    "min",
    "next",
    "oct",
    "ord",
    "pow",
    "range",
    "reversed",
    "round",
    "set",
    "slice",
    "sorted",
    "str",
    "sum",
    "tuple",
    "type",
    "zip",
    "object",
    "id",
    "True",
    "False",
    "None",
    "NotImplemented",
    "Ellipsis",
    "ArithmeticError",
    "AssertionError",
    "AttributeError",
    "BaseException",
    "EOFError",
    "Exception",
    "IndexError",
    "KeyError",
    "LookupError",
    "NameError",
    "NotImplementedError",
    "OverflowError",
    "RecursionError",
    "RuntimeError",
    "StopIteration",
    "TypeError",
    "ValueError",
    "ZeroDivisionError",
    "UnboundLocalError",
    "MemoryError",
]


class OutputLimitError(BaseException):
    """Raised when learner code prints more than the output limit."""


class OutputBuffer:
    def __init__(self, limit: int, on_write: Callable[[str], None] | None = None) -> None:
        self.limit = limit
        self.parts: list[str] = []
        self.size = 0
        self.truncated = False
        self.on_write = on_write

    def write(self, text: str) -> None:
        if self.truncated:
            raise OutputLimitError
        room = self.limit - self.size
        if len(text) > room:
            text = text[:room]
            self.truncated = True
        self.parts.append(text)
        self.size += len(text)
        if self.on_write and text:
            self.on_write(text)
        if self.truncated:
            raise OutputLimitError

    def getvalue(self) -> str:
        return "".join(self.parts)


def _to_text(value: Any) -> str:
    # print() needs str(); this runs only inside the isolated worker process.
    return value if type(value) is str else str(value)


def make_builtins(output: OutputBuffer, inputs: list[str]) -> dict[str, Any]:
    safe: dict[str, Any] = {name: getattr(builtins, name) for name in SAFE_BUILTIN_NAMES}
    pending = list(inputs)

    def safe_print(*args: Any, sep: str | None = " ", end: str | None = "\n", **_: Any) -> None:
        sep = " " if sep is None else sep
        end = "\n" if end is None else end
        output.write(_to_text(sep).join(_to_text(a) for a in args) + _to_text(end))

    def safe_input(prompt: Any = "") -> str:
        if not pending:
            raise EOFError("input() was called, but there are no more input values.")
        value = pending.pop(0)
        output.write(_to_text(prompt) + value + "\n")
        return value

    def safe_import(
        name: str,
        globals: Any = None,  # noqa: A002
        locals: Any = None,  # noqa: A002
        fromlist: Any = (),
        level: int = 0,
    ) -> Any:
        root = name.split(".")[0]
        if level != 0 or root not in ALLOWED_MODULES:
            allowed = ", ".join(sorted(ALLOWED_MODULES))
            raise ImportError(f"The module '{name}' is not available. You can import: {allowed}.")
        module = importlib.import_module(name)
        if fromlist:
            return module
        return importlib.import_module(root)

    safe["print"] = safe_print
    safe["input"] = safe_input
    safe["__import__"] = safe_import
    safe["ImportError"] = ImportError
    safe["ModuleNotFoundError"] = ModuleNotFoundError
    safe["__build_class__"] = builtins.__build_class__
    return safe
