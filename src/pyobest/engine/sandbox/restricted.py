"""Restricted builtins for learner code."""

from __future__ import annotations

import builtins
import importlib
import types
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
    "repr",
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
    "OSError",
    "FileNotFoundError",
    "FileExistsError",
    "super",
    "property",
]


# Public names that would let learner code reach arbitrary attributes by name, which
# skips the safety scan (for example string.Formatter().get_field("0.__class__", ...)).
HIDDEN_MODULE_ATTRS: dict[str, frozenset[str]] = {
    "string": frozenset({"Formatter"}),
}

# Modules the standard library imports by itself while learner code runs (for example
# datetime.strftime() imports time). Learner source can never import them: the safety
# scan only allows ALLOWED_MODULES in import statements.
LIBRARY_INTERNAL_MODULES = frozenset({"time", "_strptime"})

NO_INPUT_MESSAGE = "input() is not used in this challenge."
INPUT_USED_UP_MESSAGE = "input() was called, but there are no more input values."


def safe_module_view(module: types.ModuleType) -> types.ModuleType:
    """A copy of an allowed module with only its public, non-module attributes.

    Real modules carry references to other modules (``statistics.sys``,
    ``json.codecs``), and ``sys.modules`` leads to everything else. Learner code only
    ever sees these views, never the real module objects.
    """
    view = types.ModuleType(module.__name__, module.__doc__)
    hidden = HIDDEN_MODULE_ATTRS.get(module.__name__, frozenset())
    for name in dir(module):
        if name.startswith("_") or name in hidden:
            continue
        try:
            value = getattr(module, name)
        except AttributeError:
            continue
        if isinstance(value, types.ModuleType):
            continue
        setattr(view, name, value)
    return view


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


def make_builtins(output: OutputBuffer, inputs: list[str], files: Any = None) -> dict[str, Any]:
    safe: dict[str, Any] = {name: getattr(builtins, name) for name in SAFE_BUILTIN_NAMES}
    pending = list(inputs)
    gives_input = bool(inputs)
    views: dict[str, types.ModuleType] = {}

    def view_of(name: str) -> types.ModuleType:
        if name not in views:
            views[name] = safe_module_view(importlib.import_module(name))
        return views[name]

    def attach_submodule(full: str) -> None:
        # "import json.decoder" binds "json", so json must carry a "decoder" view.
        parts = full.split(".")
        for i in range(1, len(parts)):
            parent, child = ".".join(parts[:i]), ".".join(parts[: i + 1])
            setattr(view_of(parent), parts[i], view_of(child))

    def safe_print(*args: Any, sep: str | None = " ", end: str | None = "\n", **_: Any) -> None:
        sep = " " if sep is None else sep
        end = "\n" if end is None else end
        output.write(_to_text(sep).join(_to_text(a) for a in args) + _to_text(end))

    def safe_input(prompt: Any = "") -> str:
        if not pending:
            raise EOFError(INPUT_USED_UP_MESSAGE if gives_input else NO_INPUT_MESSAGE)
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
        if level != 0 or root not in ALLOWED_MODULES | LIBRARY_INTERNAL_MODULES:
            allowed = ", ".join(sorted(ALLOWED_MODULES))
            raise ImportError(f"The module '{name}' is not available. You can import: {allowed}.")
        importlib.import_module(name)  # real import, but the learner gets a view
        attach_submodule(name)
        if fromlist:
            view = view_of(name)
            for item in fromlist:
                sub_name = f"{name}.{item}"
                if not hasattr(view, item) and _is_submodule(sub_name):
                    attach_submodule(sub_name)
            return view
        return view_of(root)

    safe["print"] = safe_print
    safe["input"] = safe_input
    if files is not None:
        safe["open"] = files.open
    safe["__import__"] = safe_import
    safe["ImportError"] = ImportError
    safe["ModuleNotFoundError"] = ModuleNotFoundError
    safe["__build_class__"] = builtins.__build_class__
    return safe


def _is_submodule(name: str) -> bool:
    """True when ``name`` is a real submodule (``collections.abc``), not an attribute."""
    import importlib.util

    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False
