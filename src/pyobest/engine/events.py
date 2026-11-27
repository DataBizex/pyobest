"""Versioned event format produced by the tracer.

Schema version "1". Every event is a plain dict with a ``kind`` key and the
``step`` and ``line`` it belongs to. Step numbers start at 1; step ``n`` is the
n-th executed learner line.

Kinds:
- ``step``      {step, line}
- ``binding``   {step, line, name, object_id, previous_object_id, value, type_name}
               (object_id is None when a name is deleted)
- ``mutation``  {step, line, object_id, names, operation, before, after,
                 return_value, confidence ("exact" or "inferred"), changes}
               ``changes`` are difflib opcodes: [tag, i1, i2, j1, j2]
- ``output``    {step, line, text}
- ``exception`` {step, line, type, message}
- ``fallback``  {step, line, reason, object_id}
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

SCHEMA_VERSION = "1"

LIST_METHODS = (
    "append",
    "insert",
    "extend",
    "pop",
    "remove",
    "clear",
    "reverse",
    "sort",
)

EXACT = "exact"
INFERRED = "inferred"


@dataclass
class StepEvent:
    step: int
    line: int
    kind: str = "step"


@dataclass
class BindingEvent:
    step: int
    line: int
    name: str
    object_id: str | None
    previous_object_id: str | None
    value: Any
    type_name: str
    kind: str = "binding"


@dataclass
class MutationEvent:
    step: int
    line: int
    object_id: str
    names: list[str]
    operation: str
    before: Any
    after: Any
    return_value: Any
    confidence: str
    changes: list[list[Any]] = field(default_factory=list)
    kind: str = "mutation"


@dataclass
class OutputEvent:
    step: int
    line: int
    text: str
    kind: str = "output"


@dataclass
class ExceptionEvent:
    step: int
    line: int
    type: str
    message: str
    kind: str = "exception"


@dataclass
class FallbackEvent:
    step: int
    line: int
    reason: str
    object_id: str | None = None
    kind: str = "fallback"


Event = StepEvent | BindingEvent | MutationEvent | OutputEvent | ExceptionEvent | FallbackEvent


def to_dict(event: Event) -> dict[str, Any]:
    return asdict(event)


def events_by_step(events: list[dict[str, Any]]) -> dict[int, list[dict[str, Any]]]:
    grouped: dict[int, list[dict[str, Any]]] = {}
    for ev in events:
        grouped.setdefault(int(ev["step"]), []).append(ev)
    return grouped


def changed_steps(events: list[dict[str, Any]]) -> list[int]:
    """Steps that contain something worth showing (used by "skip to changes")."""
    interesting = {"binding", "mutation", "output", "exception", "fallback"}
    return sorted({int(e["step"]) for e in events if e["kind"] in interesting})
