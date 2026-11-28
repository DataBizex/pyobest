"""Turn Python errors into easy English.

The real Python message is always kept (``real``). Guesses are labeled
"Possible cause" so the learner knows they are hints, not facts.
"""

from __future__ import annotations

import ast
import difflib
import re
from dataclasses import dataclass
from typing import Any

from pyobest.engine.sandbox.models import ErrorInfo
from pyobest.engine.sandbox.restricted import NO_INPUT_MESSAGE, SAFE_BUILTIN_NAMES
from pyobest.engine.sandbox.serialize import decode, display

POSSIBLE_CAUSE = "Possible cause"

GENERIC_VOCAB = {"item": "item", "items": "items", "container": "list"}
BELT_VOCAB = {"item": "crate", "items": "crates", "container": "belt"}


@dataclass
class Explanation:
    title: str
    friendly: str
    real: str
    line: int | None = None
    possible_cause: str | None = None

    def as_text(self) -> str:
        parts = [self.title, self.friendly]
        if self.possible_cause:
            parts.append(f"{POSSIBLE_CAUSE}: {self.possible_cause}")
        parts.append(f"Python says: {self.real}")
        return "\n".join(p for p in parts if p)


def _line_text(code: str, line: int | None) -> str:
    lines = code.splitlines()
    if line is None or not 1 <= line <= len(lines):
        return ""
    return lines[line - 1]


def _parse_line(text: str) -> ast.AST | None:
    line = text.strip()
    try:
        return ast.parse(line)
    except SyntaxError:
        pass
    if line.endswith(":"):
        # A block header (for, if, while, ...) on its own needs a body to parse.
        try:
            return ast.parse(line + " pass")
        except SyntaxError:
            return None
    return None


def translate(
    error: ErrorInfo,
    code: str,
    final_variables: dict[str, Any] | None = None,
    vocab: dict[str, str] | None = None,
) -> Explanation:
    words = {**GENERIC_VOCAB, **(vocab or {})}
    variables = final_variables or {}
    real = f"{error.type}: {error.message}" if error.message else error.type
    where = f" on line {error.line}" if error.line else ""
    handler = _HANDLERS.get(error.type)
    if handler is not None:
        exp = handler(error, code, variables, words)
        exp.real = real
        exp.line = error.line
        return exp
    if error.kind in ("limit", "safety"):
        return Explanation("Pyobest stopped your code", error.message, real, error.line)
    return Explanation(
        f"Python stopped with a {error.type}{where}.",
        "Read the line it points to and check each part.",
        real,
        error.line,
    )


# ----- SyntaxError ----------------------------------------------------------------
def _syntax(error: ErrorInfo, code: str, _v: dict[str, Any], _w: dict[str, str]) -> Explanation:
    msg = error.message or ""
    text = _line_text(code, error.line)
    title = (
        f"Python could not read line {error.line}."
        if error.line
        else "Python could not read your code."
    )
    cause = None
    if "was never closed" in msg or "unexpected EOF" in msg:
        cause = "A bracket ( [ { or a quote was opened but not closed."
    elif "unmatched" in msg:
        cause = "There is a closing bracket without a matching opening bracket."
    elif "expected ':'" in msg:
        cause = "Lines that start a block (if, for, while, def) must end with a colon ':'."
    elif "unterminated string" in msg:
        cause = "A text value is missing its closing quote."
    elif "indent" in msg.lower():
        cause = "The spaces at the start of the line do not match. Use 4 spaces for each level."
    elif re.match(r"\s*(if|elif|while)\b.*[^=!<>]=[^=]", text):
        cause = "To compare two values use == (two equals signs). One = stores a value."
    elif "Perhaps you forgot a comma" in msg:
        cause = "Items in a list need commas between them."
    friendly = "Your code has a typing mistake, so it did not run at all."
    return Explanation(title, friendly, "", possible_cause=cause)


# ----- NameError ------------------------------------------------------------------
def _known_names(code: str, variables: dict[str, Any]) -> list[str]:
    names = set(variables) | set(SAFE_BUILTIN_NAMES) | {"print", "input"}
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return sorted(names)
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.arg):
            names.add(node.arg)
    return sorted(names)


def _name(
    error: ErrorInfo, code: str, variables: dict[str, Any], _w: dict[str, str]
) -> Explanation:
    match = re.search(r"name '([^']+)' is not defined", error.message or "")
    missing = match.group(1) if match else "?"
    candidates = [n for n in _known_names(code, variables) if n != missing]
    close = difflib.get_close_matches(missing, candidates, n=1, cutoff=0.6)
    cause = (
        f"Did you mean '{close[0]}'?"
        if close
        else ("The name may be misspelled, or it is used before it gets a value.")
    )
    return Explanation(
        f"Python does not know the name '{missing}'.",
        "A name must get a value (with =) before you use it. Capital letters matter.",
        "",
        possible_cause=cause,
    )


# ----- IndexError -----------------------------------------------------------------
def _index_target(text: str, variables: dict[str, Any]) -> tuple[str, int, list[Any] | str] | None:
    tree = _parse_line(text)
    if tree is None:
        return None
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
            name = node.value.id
            value = decode(variables.get(name)) if name in variables else None
            if not isinstance(value, (list, str)):
                continue
            index = _int_value(node.slice, variables)
            if index is not None and not -len(value) <= index < len(value):
                return name, index, value
    return None


def _int_value(node: ast.AST, variables: dict[str, Any]) -> int | None:
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return int(node.value)
    if (
        isinstance(node, ast.UnaryOp)
        and isinstance(node.op, ast.USub)
        and isinstance(node.operand, ast.Constant)
        and type(node.operand.value) is int
    ):
        return -int(node.operand.value)
    if isinstance(node, ast.Name) and type(variables.get(node.id)) is int:
        return int(variables[node.id])
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "len"
        and len(node.args) == 1
        and isinstance(node.args[0], ast.Name)
    ):
        # len(word) or len(crates): the length of the learner's real value.
        value = decode(variables.get(node.args[0].id))
        if isinstance(value, (list, str)):
            return len(value)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
        left = _int_value(node.left, variables)
        right = _int_value(node.right, variables)
        if left is not None and right is not None:
            return left + right if isinstance(node.op, ast.Add) else left - right
    return None


def _count(n: int, w: dict[str, str]) -> str:
    return f"{n} {w['item'] if n == 1 else w['items']}"


def _index(
    error: ErrorInfo, code: str, variables: dict[str, Any], w: dict[str, str]
) -> Explanation:
    msg = error.message or ""
    text = _line_text(code, error.line)
    if "pop from empty list" in msg:
        return Explanation(
            f"You tried to pop() a {w['item']}, but the {w['container']} is empty.",
            f"pop() needs at least one {w['item']}. Check len() first.",
            "",
        )
    if "pop index out of range" in msg:
        return Explanation(
            "pop() got a position that does not exist.",
            f"Positions start at 0. The last {w['item']} is at len(...) - 1.",
            "",
        )
    found = _index_target(text, variables)
    if found:
        _target, index, value = found
        n = len(value)
        if n == 0:
            friendly = f"You asked for {w['item']} {index}, but the {w['container']} is empty."
        elif index >= 0:
            friendly = (
                f"You asked for {w['item']} {index}, but the {w['container']} has "
                f"{_count(n, w)} (numbers 0 to {n - 1})."
            )
        else:
            friendly = (
                f"You asked for {w['item']} {index}, but the {w['container']} has only "
                f"{_count(n, w)}, so the smallest negative number is {-n}."
            )
        return Explanation(
            f"That position is outside the {w['container']}.",
            friendly,
            "",
            possible_cause="Positions start at 0, so the last one is the length minus 1.",
        )
    return Explanation(
        f"That position is outside the {w['container']}.",
        f"Positions start at 0, so the last {w['item']} is at the length minus 1. "
        "The Variables tab shows how long it really is.",
        "",
    )


# ----- ValueError -----------------------------------------------------------------
def _value(
    error: ErrorInfo, code: str, variables: dict[str, Any], w: dict[str, str]
) -> Explanation:
    msg = error.message or ""
    if "x not in list" in msg or "not in list" in msg:
        target, missing = _remove_call(_line_text(code, error.line))
        contents = ""
        if target and target in variables:
            contents = f" Right now it holds {display(variables[target])}."
        what = f" {display(missing)}" if missing is not None else ""
        return Explanation(
            f"remove() looked for{what}, but it is not on the {w['container']}.",
            f"remove() needs a value that is in the list.{contents}",
            "",
            possible_cause="Check the spelling and capital letters, or use 'in' to test first.",
        )
    if "invalid literal for int()" in msg:
        return Explanation(
            "int() could not turn that text into a number.",
            "int() only works on text that looks like a whole number, like '42'.",
            "",
        )
    return Explanation(
        "A value had the right type but a wrong content.",
        "Check the value you passed to the function on this line.",
        "",
    )


def _remove_call(text: str) -> tuple[str | None, Any]:
    tree = _parse_line(text)
    if tree is None:
        return None, None
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "remove"
        ):
            target = node.func.value.id if isinstance(node.func.value, ast.Name) else None
            arg = node.args[0] if node.args else None
            value = arg.value if isinstance(arg, ast.Constant) else None
            return target, value
    return None, None


# ----- TypeError / AttributeError -------------------------------------------------------
_NONE_HINT = (
    "A variable holds None. Methods like sort(), reverse() and append() change the list "
    "itself and give back None, so do not write 'x = x.sort()'."
)


def _type(error: ErrorInfo, code: str, _v: dict[str, Any], _w: dict[str, str]) -> Explanation:
    msg = error.message or ""
    title = "Two values of different kinds were mixed."
    friendly = "Check the type of each value on this line. The Variables tab shows the types."
    cause = None
    if "NoneType" in msg:
        title = "You used None as if it were a value."
        cause = _NONE_HINT
    elif "can only concatenate str" in msg or "must be str, not" in msg:
        cause = (
            "You put text and a number together with +. To add numbers, turn the text "
            "into a number with int(); to join text, turn the number into text with str()."
        )
    elif "unsupported operand type" in msg:
        cause = "This operator does not work for these two types."
    elif "argument" in msg and any(
        w in msg for w in ("positional", "required", "expected", "takes")
    ):
        title = "A function got the wrong number of values."
        cause = "Count the values in the brackets and compare with what the function expects."
    elif "not supported between instances" in msg:
        cause = "sort() and < can not compare different kinds, such as numbers and text."
    elif "'set' object is not subscriptable" in msg:
        cause = (
            "A set has no positions, so it can not use [ ]. To check whether a value is "
            'in it, use in, for example "red" in tags.'
        )
    elif "not subscriptable" in msg:
        cause = "Only lists, text and similar values can use [ ]."
    elif "'tuple' object does not support item assignment" in msg:
        cause = (
            "A tuple is sealed: its items can not be changed. Make a new tuple with the "
            "values you want instead."
        )
    elif "not callable" in msg:
        cause = "Round brackets ( ) call a function. Use [ ] to get an item from a list."
    return Explanation(title, friendly, "", possible_cause=cause)


def _attribute(error: ErrorInfo, code: str, _v: dict[str, Any], _w: dict[str, str]) -> Explanation:
    msg = error.message or ""
    if "NoneType" in msg:
        return Explanation("You used None as if it were a list.", "", "", possible_cause=_NONE_HINT)
    match = re.search(r"has no attribute '([^']+)'", msg)
    attr = match.group(1) if match else "?"
    return Explanation(
        f"This value does not have '.{attr}'.",
        "Check the spelling of the method and the type of the value.",
        "",
    )


def _zero(error: ErrorInfo, code: str, _v: dict[str, Any], _w: dict[str, str]) -> Explanation:
    return Explanation("You divided by zero.", "No number can be divided by 0.", "")


def _recursion(error: ErrorInfo, code: str, _v: dict[str, Any], _w: dict[str, str]) -> Explanation:
    return Explanation(
        "A function kept calling itself and never stopped.",
        "Every function that calls itself needs a stop condition.",
        "",
    )


# ----- limits, input and the worker ---------------------------------------------------
def _timeout(error: ErrorInfo, code: str, _v: dict[str, Any], _w: dict[str, str]) -> Explanation:
    return Explanation(
        "Your code took too long, so Pyobest stopped it.",
        error.message or "It was still running after the time limit.",
        "",
        possible_cause="A loop that never ends. Check that the loop's condition can "
        "become False, or that the loop reaches a break.",
    )


def _output(error: ErrorInfo, code: str, _v: dict[str, Any], _w: dict[str, str]) -> Explanation:
    return Explanation(
        "Your code printed too much, so Pyobest stopped it.",
        (error.message or "It printed more than the output limit.")
        + " The Output tab shows the first part.",
        "",
        possible_cause="A print() inside a loop that never ends.",
    )


def _memory(error: ErrorInfo, code: str, _v: dict[str, Any], _w: dict[str, str]) -> Explanation:
    detail = error.message if error.type == "MemoryLimit" and error.message else ""
    return Explanation(
        "Your code used too much memory, so Pyobest stopped it.",
        detail or "Python could not get enough memory for a value your code made.",
        "",
        possible_cause="A list or a text that keeps growing in a loop, or a very large "
        "size such as [0] * 1000000000.",
    )


def _crash(error: ErrorInfo, code: str, _v: dict[str, Any], _w: dict[str, str]) -> Explanation:
    return Explanation(
        "The code runner stopped unexpectedly.",
        "Your code is still in the editor. Press Run to try again. If it keeps happening, "
        "your code may use too much memory.",
        "",
    )


def _eof(error: ErrorInfo, code: str, _v: dict[str, Any], _w: dict[str, str]) -> Explanation:
    if NO_INPUT_MESSAGE in (error.message or ""):
        return Explanation(
            "This challenge does not use input().",
            "Nobody can type an answer while your code runs here. Put the value straight "
            'into your code instead, for example name = "Pixel".',
            "",
        )
    return Explanation(
        "Your code asked for more input than this challenge gives.",
        "Count your input() calls: this challenge only provides a fixed number of answers.",
        "",
    )


def _safety(error: ErrorInfo, code: str, _v: dict[str, Any], _w: dict[str, str]) -> Explanation:
    return Explanation(
        "Pyobest does not allow this in exercises.",
        error.message or "This part of Python is turned off in learning exercises.",
        "",
    )


# ----- KeyError and changing a dict while looping -------------------------------------------
def _key_target(
    text: str, variables: dict[str, Any], key: Any
) -> tuple[str, dict[Any, Any]] | None:
    tree = _parse_line(text)
    if tree is None:
        return None
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
            value = decode(variables.get(node.value.id)) if node.value.id in variables else None
            if isinstance(value, dict) and key not in value:
                return node.value.id, value
    return None


def _key(error: ErrorInfo, code: str, variables: dict[str, Any], _w: dict[str, str]) -> Explanation:
    raw = error.message or ""
    try:
        key = ast.literal_eval(raw)
    except (ValueError, SyntaxError):
        key = raw
    found = _key_target(_line_text(code, error.line), variables, key)
    if found is None:
        return Explanation(
            f"There is no key {raw} in that dictionary.",
            "Keys must match exactly, capital letters included.",
            "",
        )
    name, value = found
    keys = ", ".join(repr(k) for k in list(value)[:8]) or "no keys yet"
    return Explanation(
        f"There is no key {key!r} in {name}.",
        f"Keys must match exactly, capital letters included. {name} has: {keys}.",
        "",
        possible_cause=f"A spelling or capital-letter mistake, or the key was never added "
        f"with {name}[key] = value.",
    )


def _runtime(error: ErrorInfo, code: str, _v: dict[str, Any], _w: dict[str, str]) -> Explanation:
    msg = error.message or ""
    if "changed size during iteration" in msg:
        kind = "set" if msg.startswith("Set") else "dictionary"
        return Explanation(
            f"The {kind} changed size while a loop was going through it.",
            f"Inside a loop over a {kind}, do not add or remove items. Changing the value "
            "of a key that is already there is fine; adding or removing keys is not.",
            "",
            possible_cause="Loop over a copy instead (for key in stock.copy():), or collect "
            "the keys in a list first and remove them after the loop.",
        )
    return Explanation(
        "Python stopped with a RuntimeError.",
        "Read the line it points to and check each part.",
        "",
    )


_HANDLERS = {
    "SyntaxError": _syntax,
    "IndentationError": _syntax,
    "TabError": _syntax,
    "NameError": _name,
    "UnboundLocalError": _name,
    "IndexError": _index,
    "ValueError": _value,
    "TypeError": _type,
    "AttributeError": _attribute,
    "ZeroDivisionError": _zero,
    "RecursionError": _recursion,
    "KeyError": _key,
    "RuntimeError": _runtime,
    "Timeout": _timeout,
    "OutputLimit": _output,
    "MemoryLimit": _memory,
    "MemoryError": _memory,
    "WorkerCrash": _crash,
    "WorkerError": _crash,
    "EOFError": _eof,
    "SafetyError": _safety,
}
