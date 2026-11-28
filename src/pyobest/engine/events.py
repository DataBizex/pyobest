"""Versioned event format produced by the tracer.

Schema version "4". Every event is a plain dict with a ``kind`` key and the
``step`` and ``line`` it belongs to. Step numbers start at 1; a step is one executed
learner line; after a function returns, the caller's line gets a new step, where the
return value arrives.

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
               reasons: ``trace_limit`` (too many steps), ``call_depth`` (calls nested
               too deep to trace), ``container_changed`` (a non-list container changed)
- ``call``      {step, line, function, frame_id, depth, args, caller_line}
               ``args`` is a list of [name, object_id, value] for the parameters
- ``return``    {step, line, function, frame_id, depth, object_id, value, type_name}
               ``line`` is the caller's line the value goes back to
- ``local``     {step, line, frame_id, function, name, object_id, previous_object_id,
                 value, type_name}  (a name inside a function now points somewhere new)

- ``file``      {step, line, name, text, created}  (a virtual lab file was written)

- ``attribute`` {step, line, object_id, names, class_name, changes}
               ``changes`` is a list of [attribute, before, after] (None = not there)

Schema "4" added ``attribute`` events (an instance of a learner class changed) and the
"obj" encoding of instances. Function frames of methods are named Class.method.

Schema "3" added ``file`` events and two snapshot fields: ``files`` ({name: text} of the
virtual lab files, when there are any) and ``tools`` (names bound to imported modules
and library functions, for example ["math", "mean (statistics)"]).

Schema "2" added ``call``, ``return`` and ``local`` and the ``frames`` of snapshots:
[{frame_id, function, depth, line, locals: {name: object_id}}], at most 8 frames
(the first 2 and the last 6) with ``hidden_frames`` counting the rest.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

SCHEMA_VERSION = "4"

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


@dataclass
class CallEvent:
    step: int
    line: int
    function: str
    frame_id: str
    depth: int
    args: list[list[Any]]
    caller_line: int
    kind: str = "call"


@dataclass
class ReturnEvent:
    step: int
    line: int
    function: str
    frame_id: str
    depth: int
    object_id: str
    value: Any
    type_name: str
    kind: str = "return"


@dataclass
class LocalEvent:
    step: int
    line: int
    frame_id: str
    function: str
    name: str
    object_id: str | None
    previous_object_id: str | None
    value: Any
    type_name: str
    kind: str = "local"


@dataclass
class FileEvent:
    step: int
    line: int
    name: str
    text: str
    created: bool
    kind: str = "file"


@dataclass
class AttributeEvent:
    step: int
    line: int
    object_id: str
    names: list[str]
    class_name: str
    changes: list[list[Any]]
    kind: str = "attribute"


Event = (
    AttributeEvent
    | FileEvent
    | StepEvent
    | BindingEvent
    | MutationEvent
    | OutputEvent
    | ExceptionEvent
    | FallbackEvent
    | CallEvent
    | ReturnEvent
    | LocalEvent
)


def to_dict(event: Event) -> dict[str, Any]:
    return asdict(event)


def events_by_step(events: list[dict[str, Any]]) -> dict[int, list[dict[str, Any]]]:
    grouped: dict[int, list[dict[str, Any]]] = {}
    for ev in events:
        grouped.setdefault(int(ev["step"]), []).append(ev)
    return grouped


def changed_steps(events: list[dict[str, Any]]) -> list[int]:
    """Steps that contain something worth showing (used by "skip to changes")."""
    interesting = {
        "binding",
        "mutation",
        "output",
        "exception",
        "fallback",
        "call",
        "return",
        "local",
        "file",
        "attribute",
    }
    return sorted({int(e["step"]) for e in events if e["kind"] in interesting})
