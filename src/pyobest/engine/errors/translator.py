"""Turn Python errors into easy English.

The real Python message is always kept (``real``), with the real traceback of the
learner's code (``traceback``). Guesses are labeled "Possible cause" so the learner
knows they are hints, not facts, and every explanation ends with a diagnostic
question (``question``) that tells the learner what to look at.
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
ASK_YOURSELF = "Ask yourself"
# How the traceback names the learner's code (it is not a file on disk).
CODE_FILE = "<your code>"

GENERIC_VOCAB = {"item": "item", "items": "items", "container": "list"}
BELT_VOCAB = {"item": "crate", "items": "crates", "container": "belt"}


@dataclass
class Explanation:
    title: str
    friendly: str
    real: str
    line: int | None = None
    possible_cause: str | None = None
    question: str | None = None
    traceback: str = ""

    def as_text(self) -> str:
        parts = [self.title, self.friendly]
        if self.possible_cause:
            parts.append(f"{POSSIBLE_CAUSE}: {self.possible_cause}")
        if self.question:
            parts.append(f"{ASK_YOURSELF}: {self.question}")
        parts.append(f"Python says: {self.real}")
        if self.traceback:
            parts.append("")
            parts.append("The full traceback, as Python prints it (read it from the bottom):")
            parts.append(self.traceback)
        return "\n".join(p for p in parts if p or p == "")


def format_traceback(error: ErrorInfo, code: str) -> str:
    """The real traceback of the learner's code, laid out like Python prints it."""
    if not error.traceback:
        return ""
    lines = ["Traceback (most recent call last):"]
    source = code.splitlines()
    for line, function in error.traceback:
        if not line:
            lines.append(f"  [... {str(function).lstrip('+')} more calls like the ones above ...]")
            continue
        lines.append(f'  File "{CODE_FILE}", line {line}, in {function}')
        if 1 <= int(line) <= len(source) and source[int(line) - 1].strip():
            lines.append(f"    {source[int(line) - 1].strip()}")
    lines.append(f"{error.type}: {error.message}" if error.message else error.type)
    return "\n".join(lines)


def call_path(error: ErrorInfo) -> list[tuple[int, str]]:
    """(line, function) of the learner's frames, outermost first (without left-out parts)."""
    return [(int(line), str(fn)) for line, fn in error.traceback if line]


# The lab file names reach the handlers through the variables dict under this key
# (a name learner code can never use, because it is a dunder).
LAB_FILES_KEY = "__lab_files__"

# A question for every error type, used when a handler has no sharper one.
QUESTIONS = {
    "SyntaxError": "Which bracket, quote or colon on that line is missing or extra?",
    "IndentationError": "Do the spaces at the start of this line match the lines around it?",
    "NameError": "Where does this name get its value with =, and does that happen first?",
    "UnboundLocalError": "Do you want a new local name here, or the global one?",
    "IndexError": "How long is it really, and which position did you ask for?",
    "ValueError": "What exactly is inside the value you passed in?",
    "TypeError": "What type is each value on this line? The Variables tab shows them.",
    "AttributeError": "What type is the value before the dot, and does it have that?",
    "ZeroDivisionError": "Which value is 0 here, and where did it get that value?",
    "RecursionError": "When should the function stop calling itself?",
    "KeyError": "Which keys does the dictionary really have at this moment?",
    "RuntimeError": "Is the loop changing the same collection it goes through?",
    "Timeout": "What makes the loop stop, and does that ever happen?",
    "FileNotFoundError": "Which files does the lab really have, and is the name spelled "
    "exactly the same?",
    "ImportError": "Which names does that module really have?",
    "AssertionError": "Is the test wrong, or is the code it tests wrong?",
}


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
    files: list[str] | None = None,
) -> Explanation:
    words = {**GENERIC_VOCAB, **(vocab or {})}
    variables = final_variables or {}
    if files is not None:
        variables = {**variables, LAB_FILES_KEY: sorted(files)}
    real = f"{error.type}: {error.message}" if error.message else error.type
    where = f" on line {error.line}" if error.line else ""
    handler = _HANDLERS.get(error.type)
    if handler is not None:
        exp = handler(error, code, variables, words)
        exp.real = real
        exp.line = error.line
        exp.traceback = format_traceback(error, code)
        if exp.question is None:
            exp.question = _deep_question(error) or QUESTIONS.get(error.type)
        return exp
    if error.kind in ("limit", "safety"):
        return Explanation("Pyobest stopped your code", error.message, real, error.line)
    return Explanation(
        f"Python stopped with a {error.type}{where}.",
        "Read the line it points to and check each part.",
        real,
        error.line,
        question=_deep_question(error) or "Which value on that line is not what you expected?",
        traceback=format_traceback(error, code),
    )


def _deep_question(error: ErrorInfo) -> str | None:
    """For an error inside a function: was the value wrong already when it came in?"""
    path = call_path(error)
    if len(path) < 2:
        return None
    caller_line, _ = path[-2]
    _, function = path[-1]
    return (
        f"The error happened inside {function}(), which was called on line {caller_line}. "
        "Was the value already wrong when it came in, or did the function make it wrong?"
    )


# ----- functions in the learner's code ---------------------------------------------------
def _functions(code: str) -> dict[str, ast.FunctionDef]:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return {}
    return {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}


def _has_return_value(fn: ast.FunctionDef) -> bool:
    return any(isinstance(n, ast.Return) and n.value is not None for n in ast.walk(fn))


def _assigns(fn: ast.FunctionDef, name: str) -> int | None:
    """First line inside ``fn`` that gives ``name`` a value (=, +=, for ... in)."""
    lines = []
    for node in ast.walk(fn):
        targets: list[ast.AST] = []
        if isinstance(node, ast.Assign):
            targets = list(node.targets)
        elif isinstance(node, (ast.AugAssign, ast.AnnAssign, ast.For)):
            targets = [node.target]
        for target in targets:
            if any(isinstance(t, ast.Name) and t.id == name for t in ast.walk(target)):
                lines.append(target.lineno if isinstance(target, ast.expr) else 0)
    return min(lines) if lines else None


def _function_at(code: str, line: int | None) -> ast.FunctionDef | None:
    if line is None:
        return None
    inside = [
        fn for fn in _functions(code).values() if fn.lineno <= line <= (fn.end_lineno or fn.lineno)
    ]
    return max(inside, key=lambda fn: fn.lineno) if inside else None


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
    elif "non-default argument follows default argument" in msg:
        cause = (
            'Parameters with a default value (color="silver") must come after the ones '
            "without a default in the def line."
        )
    question = None
    if re.search(r"[\[{].*\bfor\b.*\bif\b.*\belse\b", text):
        cause = (
            "In a comprehension, an if that skips items goes at the end and has no else: "
            "[x for x in items if x > 0]. An if/else that chooses between two values goes "
            "before for: [x if x > 0 else 0 for x in items]."
        )
        question = "Do you want to skip some items, or choose between two values for each one?"
    friendly = "Your code has a typing mistake, so it did not run at all."
    return Explanation(title, friendly, "", possible_cause=cause, question=question)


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
    for fn in _functions(code).values():
        params = [a.arg for a in fn.args.args + fn.args.kwonlyargs]
        local = missing in params or _assigns(fn, missing) is not None
        if local and _function_at(code, error.line) is not fn:
            return Explanation(
                f"'{missing}' only exists inside {fn.name}().",
                f"Names made inside a function are local: they disappear when {fn.name}() "
                "finishes, so the rest of the program can not see them.",
                "",
                possible_cause=f"Give the value back with return {missing}, and store "
                f"the result outside, for example result = {fn.name}(...).",
                question=f"Where outside {fn.name}() does the program get this value?",
            )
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


def _call_with(fn: ast.FunctionDef | None, name: str) -> str:
    """How the fixed call could look: recharge(energy, amount)."""
    if fn is None:
        return f"update({name})"
    params = [a.arg for a in fn.args.args if a.arg != name]
    return f"{fn.name}({', '.join([name, *params])})"


def _unbound(
    error: ErrorInfo, code: str, variables: dict[str, Any], _w: dict[str, str]
) -> Explanation:
    match = re.search(r"local variable '([^']+)'", error.message or "")
    name = match.group(1) if match else "?"
    fn = _function_at(code, error.line)
    where = f"{fn.name}()" if fn else "the function"
    assigned = _assigns(fn, name) if fn else None
    because = f" (line {assigned})" if assigned else ""
    outside = ""
    if name in variables:
        outside = f" Outside, the global {name} is {display(variables[name])}."
    return Explanation(
        f"Inside {where}, '{name}' is a local name that has no value yet.",
        f"{where} gives '{name}' a value with ={because}, so Python treats '{name}' as a "
        f"local name everywhere in {where}, even on the lines before. Reading it first "
        f"does not reach the global one.{outside}",
        "",
        possible_cause=f"To change the global value, pass it in as a parameter and return "
        f"the new value: {name} = {_call_with(fn, name)}. "
        f"(Writing global {name} on the first line of the function also works.)",
        question=f"Do you want a new local '{name}' inside {where}, or do you want to "
        "change the global one?",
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
    if "could not convert string to float" in msg:
        return Explanation(
            "float() could not turn that text into a number.",
            "float() only works on text that looks like a number, like '12.5'. Empty text "
            "and words such as 'n/a' are not numbers.",
            "",
            possible_cause="A header line or a missing value was read as data. Skip it, or "
            "catch ValueError and count it.",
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


def _arguments(msg: str, code: str) -> Explanation | None:
    """Wrong argument count or names: missing, too many, or an unknown keyword."""
    fn_match = re.match(r"(\w+)\(\)", msg)
    fname = fn_match.group(1) if fn_match else None
    fn = _functions(code).get(fname or "")
    params = [a.arg for a in fn.args.args + fn.args.kwonlyargs] if fn else []
    asks = f" The def line asks for: {', '.join(params) or 'nothing'}." if fn else ""
    question = "How many values does the def line ask for, and how many does the call give?"
    missing = re.search(r"missing (\d+) required (?:positional|keyword-only) arguments?: (.+)", msg)
    if missing and fname:
        names = missing.group(2).replace("'", "")
        return Explanation(
            f"{fname}() was called without a value for {names}.",
            f"Every parameter without a default needs a value in the call.{asks}",
            "",
            possible_cause=f"Add the missing value to the call, or give it a default value "
            f"in the def line ({names.split(',')[0].strip()}=...).",
            question=question,
        )
    many = re.search(r"takes (\d+) positional arguments? but (\d+) (?:was|were) given", msg)
    if many and fname:
        return Explanation(
            f"{fname}() got {many.group(2)} values, but it takes {many.group(1)}.",
            f"Each value in the call fills one parameter, in order.{asks}",
            "",
            possible_cause="One value too many in the call, or a parameter missing from the "
            "def line.",
            question=question,
        )
    unknown = re.search(r"got an unexpected keyword argument '(\w+)'", msg)
    if unknown and fname:
        close = difflib.get_close_matches(unknown.group(1), params, n=1, cutoff=0.6)
        return Explanation(
            f"{fname}() has no parameter called '{unknown.group(1)}'.",
            f"A keyword argument must use a name from the def line.{asks}",
            "",
            possible_cause=f"Did you mean {close[0]}=...?" if close else "Check the spelling.",
            question="Which names does the def line use for its parameters?",
        )
    return None


def _type(error: ErrorInfo, code: str, _v: dict[str, Any], _w: dict[str, str]) -> Explanation:
    msg = error.message or ""
    title = "Two values of different kinds were mixed."
    friendly = "Check the type of each value on this line. The Variables tab shows the types."
    cause = None
    question = None
    functions = _functions(code)
    no_return = sorted(n for n, fn in functions.items() if not _has_return_value(fn))
    method = _method_mistake(msg, code, _line_text(code, error.line))
    if method is not None:
        return method
    args = _arguments(msg, code) if "argument" in msg else None
    if args is not None:
        return args
    if "'function'" in msg or "'builtin_function_or_method'" in msg:
        title = "You used a function itself, not its result."
        cause = (
            "A function's name without round brackets is the machine, not what it makes. "
            "Call it to get its result, for example double(5) instead of double."
        )
        question = "Did you mean the function's result? Then call it with ( )."
    elif "NoneType" in msg and no_return:
        title = "You used None as if it were a value."
        named = ", ".join(f"{n}()" for n in no_return)
        cause = (
            f"A function without a return line gives back None, and {named} has none. "
            "print() only shows a value; return gives it back to the caller."
        )
        question = "What does the function give back: did it return the value, or only print it?"
    elif "NoneType" in msg:
        title = "You used None as if it were a value."
        cause = _NONE_HINT
    elif "can only concatenate str" in msg or "must be str, not" in msg:
        cause = (
            "You put text and a number together with +. To add numbers, turn the text "
            "into a number with int(); to join text, turn the number into text with str()."
        )
    elif "unsupported operand type" in msg and "'int'" in msg and "'str'" in msg:
        cause = (
            "A number and a text were combined. Text that looks like a number, such as "
            "'12', is still text: turn it into a number with int() first."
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
    elif "is not iterable" in msg and "unpack" not in msg:
        title = "This value can not be used in a loop."
        cause = (
            "for ... in needs a list, text or another collection. A number is one single "
            "value, so there is nothing to go through."
        )
    elif "cannot unpack" in msg:
        title = "Python could not unpack this value into names."
        cause = (
            "a, b = value needs a value with exactly that many parts, such as a pair. "
            "Check what the loop or the call really gives you."
        )
    elif "not callable" in msg:
        cause = "Round brackets ( ) call a function. Use [ ] to get an item from a list."
    return Explanation(title, friendly, "", possible_cause=cause, question=question)


def _classes(code: str) -> dict[str, ast.ClassDef]:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return {}
    return {n.name: n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}


def _class_members(cls: ast.ClassDef) -> tuple[list[str], list[str]]:
    """(attributes set as self.x = ..., method names) of a class in the learner's code."""
    attrs: list[str] = []
    methods = [f.name for f in cls.body if isinstance(f, ast.FunctionDef)]
    for node in ast.walk(cls):
        if isinstance(node, (ast.Assign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if (
                    isinstance(target, ast.Attribute)
                    and isinstance(target.value, ast.Name)
                    and target.value.id == "self"
                    and target.attr not in attrs
                ):
                    attrs.append(target.attr)
    return attrs, methods


def _method_mistake(msg: str, code: str, line_text: str = "") -> Explanation | None:
    """Forgetting self, calling a method on the class, or missing values for __init__."""
    match = re.match(r"(\w+)\.(\w+)\(\)", msg)
    if not match:
        return None
    cls_name, method = match.groups()
    cls = _classes(code).get(cls_name)
    if cls is None:
        return None
    fn = next((n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == method), None)
    params = [a.arg for a in fn.args.args] if fn else []
    if method == "__init__":
        wanted = ", ".join(p for p in params[1:]) or "nothing"
        missing = re.search(r"missing \d+ required positional arguments?: (.+)", msg)
        many = re.search(r"takes (\d+) positional arguments? but (\d+) were given", msg)
        if params and params[0] != "self":
            return _no_self(cls_name, method)
        if missing:
            title = (
                f"Making a {cls_name} needs a value for {missing.group(1).replace(chr(39), '')}."
            )
        elif many:
            title = f"Making a {cls_name} got too many values."
        else:
            return None
        return Explanation(
            title,
            f"{cls_name}(...) passes its values to __init__, which asks for: {wanted}. "
            "self is filled in by Python.",
            "",
            possible_cause=f"Give one value for each of: {wanted}, for example "
            f"{cls_name}({', '.join(repr(p) for p in params[1:])}).",
            question="How many values does __init__ ask for after self?",
        )
    if fn is not None and (not params or params[0] != "self"):
        return _no_self(cls_name, method)
    called_on_class = re.search(rf"\b{cls_name}\.{method}\(", line_text) is not None
    if "missing 1 required positional argument: 'self'" in msg or called_on_class:
        return Explanation(
            f"{method}() was called on the class {cls_name}, not on one {cls_name}.",
            f"A method works on one object: Python fills in self with the object before "
            f"the dot. {cls_name}.{method}() has no object to fill in.",
            "",
            possible_cause=f"Make an object first, for example bolt = {cls_name}(...), and call "
            f"bolt.{method}().",
            question=f"Which {cls_name} should {method}() work on?",
        )
    return None


def _no_self(cls_name: str, method: str) -> Explanation:
    return Explanation(
        f"{method}() is a method of {cls_name}, but its def line has no self.",
        "When you call bolt.method(), Python passes the object itself as the first value, "
        "so every method needs self as its first parameter.",
        "",
        possible_cause=f"Write def {method}(self, ...): with self first.",
        question="Which parameter receives the object the method was called on?",
    )


def _attribute(
    error: ErrorInfo, code: str, variables: dict[str, Any], _w: dict[str, str]
) -> Explanation:
    msg = error.message or ""
    if "NoneType" in msg:
        return Explanation("You used None as if it were a list.", "", "", possible_cause=_NONE_HINT)
    match = re.search(r"'(\w+)' object has no attribute '([^']+)'", msg)
    if not match:
        return Explanation(
            "This value does not have that attribute.",
            "Check the spelling of the method and the type of the value.",
            "",
        )
    type_name, attr = match.groups()
    classes = _classes(code)
    owners = [name for name, cls in classes.items() if attr in sum(_class_members(cls), [])]
    if type_name in ("list", "dict", "tuple", "set") and owners:
        return Explanation(
            f"A {type_name} has no '.{attr}': {attr} belongs to each {owners[0]} inside it.",
            f"The method lives on the objects, not on the {type_name} that holds them.",
            "",
            possible_cause=f"Call it on each item, for example: for robot in fleet: robot.{attr}()",
            question=f"Is the value before the dot one {owners[0]}, or the whole {type_name}?",
        )
    cls = classes.get(type_name)
    parents = [b.id for b in (cls.bases if cls is not None else []) if isinstance(b, ast.Name)]
    for parent in parents:
        if parent in classes and attr in _class_members(classes[parent])[0]:
            return Explanation(
                f"A {type_name} has no attribute '{attr}'.",
                f"{parent}.__init__ sets self.{attr}, but {type_name} has its own __init__, "
                f"which replaces the parent's, so that code never runs for a {type_name}.",
                "",
                possible_cause=f"Call super().__init__(...) at the start of "
                f"{type_name}.__init__, so {parent} sets up its attributes first.",
                question=f"Does {type_name}.__init__ let {parent} do its part?",
            )
    if cls is not None:
        attrs, methods = _class_members(cls)
        close = difflib.get_close_matches(attr, attrs + methods, n=1, cutoff=0.6)
        have = ", ".join(attrs + [m + "()" for m in methods if not m.startswith("__")])
        return Explanation(
            f"A {type_name} has no attribute '{attr}'.",
            f"{type_name} objects have: {have or 'no attributes yet'}.",
            "",
            possible_cause=f"Did you mean '{close[0]}'?"
            if close
            else f"The attribute is never set with self.{attr} = ... in __init__.",
            question="Where does the class give this attribute its value?",
        )
    return Explanation(
        f"A {type_name} does not have '.{attr}'.",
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


def _subscript_name(text: str) -> str | None:
    tree = _parse_line(text)
    if tree is None:
        return None
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
            return node.value.id
    return None


def _key(error: ErrorInfo, code: str, variables: dict[str, Any], _w: dict[str, str]) -> Explanation:
    raw = error.message or ""
    try:
        key = ast.literal_eval(raw)
    except (ValueError, SyntaxError):
        key = raw
    found = _key_target(_line_text(code, error.line), variables, key)
    if found is None:
        where = _subscript_name(_line_text(code, error.line))
        return Explanation(
            f"There is no key {raw} in {where or 'that dictionary'}.",
            "Keys must match exactly, capital letters included.",
            "",
            possible_cause="A spelling or capital-letter mistake in the key, here or in the "
            "line that passed it in.",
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


# ----- files and imports (Zone 4) ------------------------------------------------------------
def _file_not_found(
    error: ErrorInfo, code: str, variables: dict[str, Any], _w: dict[str, str]
) -> Explanation:
    match = re.search(r"No such file or directory: '([^']*)'", error.message or "")
    name = match.group(1) if match else "?"
    files = [str(f) for f in variables.get(LAB_FILES_KEY, [])]
    close = difflib.get_close_matches(name, files, n=1, cutoff=0.5)
    have = ", ".join(repr(f) for f in files) if files else "no files yet"
    cause = (
        f"Did you mean {close[0]!r}? File names must match exactly."
        if close
        else "The name may be misspelled, or the file is made later in the program."
    )
    return Explanation(
        f"There is no lab file called {name!r}.",
        f"open() in reading mode needs a file that exists. The lab has: {have}.",
        "",
        possible_cause=cause,
    )


def _import(error: ErrorInfo, code: str, _v: dict[str, Any], _w: dict[str, str]) -> Explanation:
    msg = error.message or ""
    match = re.search(r"cannot import name '([^']+)' from '([^']+)'", msg)
    if not match:
        return Explanation(
            "Python could not import that.",
            "Check the module name and the names after import.",
            "",
        )
    name, module = match.group(1), match.group(2)
    public = _module_names(module)
    close = difflib.get_close_matches(name, public, n=3, cutoff=0.5)
    cause = (
        f"Did you mean {', '.join(close)}?"
        if close
        else f"Look up which tools {module} has; '{name}' is not one of them."
    )
    return Explanation(
        f"The module {module} has no '{name}'.",
        f"from {module} import ... only works with names the module really has.",
        "",
        possible_cause=cause,
    )


def _module_names(module: str) -> list[str]:
    """Public names of an allowed standard-library module (read in the app, never learner code)."""
    from pyobest.engine.sandbox.safety import ALLOWED_MODULES

    if module.split(".")[0] not in ALLOWED_MODULES:
        return []
    import importlib

    try:
        mod = importlib.import_module(module)
    except ImportError:
        return []
    return [n for n in dir(mod) if not n.startswith("_")]


def _assertion(error: ErrorInfo, code: str, _v: dict[str, Any], _w: dict[str, str]) -> Explanation:
    from pyobest.engine.evaluator.checks import describe_assertion

    detail = error.assertion
    where = f" on line {error.line}" if error.line else ""
    if not detail:
        return Explanation(
            f"An assertion failed{where}.",
            "assert stops the program when its condition is False.",
            "",
        )
    return Explanation(
        f"An assertion failed{where}: assert {detail.get('text', '')}",
        describe_assertion(detail).replace(f"assert {detail.get('text', '')} failed", "It failed"),
        "",
        possible_cause="Either the code gives a different value than the test expects, or "
        "the test expects the wrong value. Work the expected value out by hand.",
    )


_HANDLERS = {
    "SyntaxError": _syntax,
    "IndentationError": _syntax,
    "TabError": _syntax,
    "NameError": _name,
    "UnboundLocalError": _unbound,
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
    "FileNotFoundError": _file_not_found,
    "ImportError": _import,
    "AssertionError": _assertion,
}
