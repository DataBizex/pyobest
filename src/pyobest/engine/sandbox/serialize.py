"""Safe serialization of learner values.

Only exact built-in types are walked (int, float, str, bool, None, list, tuple,
dict, set). No ``repr()``, ``str()`` or method of a learner object is ever called;
anything else becomes an opaque marker carrying its type name.

Encoding (JSON-safe):
- None, bool, int (abs < 2**53), finite float, str -> themselves (str cut at 500 chars)
- list -> JSON list
- tuple/set/dict -> {"t": "tuple"|"set"|"dict", "v": [...]}  (dict items as [k, v])
- big int / nan / inf -> {"t": "int"|"float", "r": text}
- truncated container -> last element {"t": "more", "n": hidden_count}
- too deep -> {"t": "deep"}
- an instance of a class the learner wrote -> {"t": "obj", "cls": "Robot",
  "v": [[attribute, value], ...]}: its attributes are read straight from the instance
  dictionary (object.__getattribute__), so no learner method, property or __repr__ runs
- exact datetime, date, timedelta -> {"t": "datetime", "r": "datetime(2026, 3, 14, 9, 0)"}
  (their own repr is C code of the exact standard type, never learner code)
- anything else -> {"t": "object", "type": name}
"""

from __future__ import annotations

import datetime as _dt
import json
import math
from typing import Any

MAX_ITEMS = 200
MAX_DEPTH = 4
MAX_STR = 500
_SAFE_INT = 2**53
_NAME_GETTER = type.__dict__["__name__"]


def safe_type_name(value: object) -> str:
    cls = type(value)
    if type(cls) is not type:  # custom metaclass: do not trust its attributes
        return "object"
    name = _NAME_GETTER.__get__(cls)
    return name if type(name) is str else "object"


def encode(value: Any, depth: int = 0) -> Any:
    t = type(value)
    if value is None or t is bool:
        return value
    if t is str:
        return value if len(value) <= MAX_STR else str.__getitem__(value, slice(0, MAX_STR))
    if t is int:
        if -_SAFE_INT < value < _SAFE_INT:
            return value
        digits = int(int.bit_length(value) * 0.30103) + 1
        return {"t": "int", "r": f"<int with about {digits} digits>"}
    if t is float:
        if math.isfinite(value):
            return value
        text = "nan" if value != value else ("inf" if value > 0 else "-inf")
        return {"t": "float", "r": text}
    if t in (list, tuple, set, dict, frozenset):
        if depth >= MAX_DEPTH:
            return {"t": "deep"}
        return _encode_container(value, t, depth)
    learner_class = _learner_class_name(t)
    if learner_class is not None:
        if depth >= MAX_DEPTH:
            return {"t": "deep"}
        return _encode_instance(value, learner_class, depth)
    if t in _TIME_TYPES:
        return {
            "t": "datetime",
            "r": type.__getattribute__(t, "__repr__")(value).replace("datetime.", "", 1),
        }
    return {"t": "object", "type": safe_type_name(value)}


_TIME_TYPES = (_dt.datetime, _dt.date, _dt.timedelta)
_TYPE_DICT = type.__dict__["__dict__"]
_LEARNER_MODULE = "__main__"


def _learner_class_name(cls: type) -> str | None:
    """The class name if ``cls`` was written in learner code (module "__main__")."""
    if type(cls) is not type:
        return None
    namespace = _TYPE_DICT.__get__(cls)
    if namespace.get("__module__") != _LEARNER_MODULE:
        return None
    name = _NAME_GETTER.__get__(cls)
    return name if type(name) is str else None


def _encode_instance(value: Any, class_name: str, depth: int) -> Any:
    try:
        attrs = object.__getattribute__(value, "__dict__")
    except AttributeError:
        return {"t": "object", "type": class_name}
    if type(attrs) is not dict:
        return {"t": "object", "type": class_name}
    items = []
    for i, (k, v) in enumerate(dict.items(attrs)):
        if i >= MAX_ITEMS:
            break
        if type(k) is str and not k.startswith("_"):
            items.append([k, encode(v, depth + 1)])
    return {"t": "obj", "cls": class_name, "v": items}


def _encode_container(value: Any, t: type, depth: int) -> Any:
    size = len(value)
    items: list[Any] = []
    if t is dict:
        for i, (k, v) in enumerate(dict.items(value)):
            if i >= MAX_ITEMS:
                break
            items.append([encode(k, depth + 1), encode(v, depth + 1)])
    else:
        for i, item in enumerate(value):
            if i >= MAX_ITEMS:
                break
            items.append(encode(item, depth + 1))
        if t in (set, frozenset):
            items.sort(key=lambda x: json.dumps(x, sort_keys=True))
    if size > MAX_ITEMS:
        items.append({"t": "more", "n": size - MAX_ITEMS})
    if t is list:
        return items
    names: dict[type, str] = {tuple: "tuple", set: "set", frozenset: "set", dict: "dict"}
    name = names[t]
    return {"t": name, "v": items}


class Opaque:
    """Stands in for values that could not be serialized."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Opaque) and other.data == self.data

    def __hash__(self) -> int:
        return hash(json.dumps(self.data, sort_keys=True))

    def __repr__(self) -> str:
        return display(self.data)


def decode(data: Any) -> Any:
    """Turn an encoded value back into a plain Python value (used by checks)."""
    if isinstance(data, list):
        return [decode(x) for x in data]
    if isinstance(data, dict):
        tag = data.get("t")
        if tag == "tuple":
            return tuple(decode(x) for x in data["v"])
        if tag == "set":
            out: set[Any] = set()
            for x in data["v"]:
                try:
                    out.add(decode(x))
                except TypeError:
                    pass
            return out
        if tag == "dict":
            result: dict[Any, Any] = {}
            for item in data["v"]:
                if isinstance(item, list):
                    try:
                        result[decode(item[0])] = decode(item[1])
                    except TypeError:
                        pass
            return result
        if tag == "float":
            return float(data["r"])
        return Opaque(data)
    return data


def display(data: Any) -> str:
    """Python-like text for an encoded value, without touching learner objects."""
    if isinstance(data, list):
        return "[" + ", ".join(display(x) for x in data) + "]"
    if isinstance(data, dict):
        tag = data.get("t")
        if tag == "tuple":
            inner = ", ".join(display(x) for x in data["v"])
            return f"({inner},)" if len(data["v"]) == 1 else f"({inner})"
        if tag == "set":
            if not data["v"]:
                return "set()"
            return "{" + ", ".join(display(x) for x in data["v"]) + "}"
        if tag == "dict":
            parts = []
            for item in data["v"]:
                if isinstance(item, dict):  # "more" marker
                    parts.append(display(item))
                else:
                    parts.append(f"{display(item[0])}: {display(item[1])}")
            return "{" + ", ".join(parts) + "}"
        if tag in ("int", "float", "datetime"):
            return str(data["r"])
        if tag == "obj":
            inner = ", ".join(f"{k}={display(v)}" for k, v in data.get("v", []))
            return f"{data.get('cls', 'object')}({inner})"
        if tag == "more":
            return f"... {data['n']} more"
        if tag == "deep":
            return "[...]"
        if tag == "object":
            return f"<{data.get('type', 'object')} object>"
        return "?"
    return repr(data)


def type_name_of_encoded(data: Any) -> str:
    if data is None:
        return "NoneType"
    if isinstance(data, bool):
        return "bool"
    if isinstance(data, int):
        return "int"
    if isinstance(data, float):
        return "float"
    if isinstance(data, str):
        return "str"
    if isinstance(data, list):
        return "list"
    if isinstance(data, dict):
        tag = data.get("t", "object")
        if tag == "obj":
            return str(data.get("cls", "object"))
        return str(data.get("type", "object")) if tag == "object" else str(tag)
    return "object"
