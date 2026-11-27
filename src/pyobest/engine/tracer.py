"""Line tracer for learner code.

Runs inside the worker process. ``sys.settrace`` is active only for frames whose
code was compiled with the filename ``<learner>``. After each learner line the
tracer snapshots the watched variables, gives every value a stable run-local ID
(``obj_1``, ``obj_2``, ...; never memory addresses), and emits events
(see ``events.py``).
"""

from __future__ import annotations

import ast
import difflib
import json
import sys
import types
from collections.abc import Callable
from typing import Any

from pyobest.engine import events as ev
from pyobest.engine.sandbox.serialize import encode, safe_type_name

LEARNER_FILENAME = "<learner>"

_SKIP_TYPES = (types.ModuleType, types.FunctionType, types.BuiltinFunctionType, type)


def line_methods(source: str) -> dict[int, list[tuple[str, str]]]:
    """Map line number -> [(receiver_name, operation)] for list operations on that line.

    Operations are the list methods in ``events.LIST_METHODS`` plus ``del``
    (``del name[i]``) and ``setitem`` (``name[i] = x``).
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    found: dict[int, list[tuple[str, str]]] = {}

    def add(line: int, name: str, op: str) -> None:
        found.setdefault(line, []).append((name, op))

    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.attr in ev.LIST_METHODS
        ):
            add(node.lineno, node.func.value.id, node.func.attr)
        elif isinstance(node, ast.Delete):
            for target in node.targets:
                if isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name):
                    add(node.lineno, target.value.id, "del")
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name):
                    add(node.lineno, target.value.id, "setitem")
        elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name):
            add(node.lineno, node.target.id, "extend")
    for ops in found.values():
        ops.sort(
            key=lambda item: ev.LIST_METHODS.index(item[1]) if item[1] in ev.LIST_METHODS else 99
        )
    return found


def _key(item: Any) -> str:
    return json.dumps(item, sort_keys=True)


def diff_list(before: list[Any], after: list[Any]) -> list[list[Any]]:
    matcher = difflib.SequenceMatcher(a=[_key(x) for x in before], b=[_key(x) for x in after])
    return [list(op) for op in matcher.get_opcodes() if op[0] != "equal"]


def infer_operation(before: list[Any], after: list[Any], changes: list[list[Any]]) -> str:
    """Best guess at the list operation when the source line does not say."""
    if not after and before:
        return "clear"
    if len(after) == len(before) and sorted(map(_key, after)) == sorted(map(_key, before)):
        if after == list(reversed(before)):
            return "reverse"
        return "sort" if _is_sorted(after) else "reorder"
    if len(changes) == 1:
        tag, i1, i2, j1, j2 = changes[0]
        if tag == "insert":
            if i1 == len(before):
                return "append" if j2 - j1 == 1 else "extend"
            return "insert"
        if tag == "delete":
            return "pop" if i2 - i1 == 1 else "del"
        if tag == "replace" and i2 - i1 == j2 - j1:
            return "setitem"
    return "change"


def _is_sorted(items: list[Any]) -> bool:
    try:
        return all(items[i] <= items[i + 1] for i in range(len(items) - 1))
    except TypeError:
        return False


def _return_value(operation: str, before: list[Any], changes: list[list[Any]]) -> Any:
    if operation == "pop" and len(changes) == 1 and changes[0][0] == "delete":
        _, i1, i2, _, _ = changes[0]
        if i2 - i1 == 1:
            return before[i1]
    return None


class Tracer:
    def __init__(
        self,
        namespace: dict[str, Any],
        source: str,
        watch: list[str] | None = None,
        max_steps: int = 2000,
    ) -> None:
        self.namespace = namespace
        self.watch = watch
        self.max_steps = max_steps
        self.methods = line_methods(source)
        self.events: list[dict[str, Any]] = []
        self.snapshots: list[dict[str, Any]] = []
        self.step = 0
        self.current_line: int | None = None
        self.stopped = False
        # id(obj) -> (obj, object_id). Strong references keep ids from being reused.
        self._ids: dict[int, tuple[Any, str]] = {}
        self._bindings: dict[str, str] = {}
        self._values: dict[str, Any] = {}  # object_id -> encoded value
        self._types: dict[str, str] = {}
        self._baseline_done = False
        self._pending_output: list[str] = []

    # ----- ids -----------------------------------------------------------------
    def object_id(self, obj: Any) -> str:
        entry = self._ids.get(id(obj))
        if entry is not None and entry[0] is obj:
            return entry[1]
        new_id = f"obj_{len(self._ids) + 1}"
        self._ids[id(obj)] = (obj, new_id)
        return new_id

    # ----- snapshots -----------------------------------------------------------
    def _visible_names(self) -> list[str]:
        names = []
        for name, value in list(self.namespace.items()):
            if name.startswith("_"):
                continue
            if self.watch is not None and name not in self.watch:
                continue
            if isinstance(value, _SKIP_TYPES):
                continue
            names.append(name)
        return names

    def baseline(self) -> None:
        """Record the state left by setup code, without emitting events."""
        for name in self._visible_names():
            obj = self.namespace[name]
            oid = self.object_id(obj)
            self._bindings[name] = oid
            self._values[oid] = encode(obj)
            self._types[oid] = safe_type_name(obj)
        self._baseline_done = True

    def initial_snapshot(self) -> dict[str, Any]:
        return self._snapshot_dict(0, 0)

    def _snapshot_dict(self, step: int, line: int) -> dict[str, Any]:
        return {
            "step": step,
            "line": line,
            "bindings": dict(self._bindings),
            "objects": {
                oid: {"type": self._types[oid], "value": self._values[oid]}
                for oid in sorted(set(self._bindings.values()), key=_id_order)
            },
        }

    def record_step(self, line: int) -> None:
        """Finish step ``self.step`` (the execution of ``line``)."""
        step = self.step
        self.events.append(ev.to_dict(ev.StepEvent(step, line)))
        old_bindings = self._bindings
        new_bindings: dict[str, str] = {}
        for name in self._visible_names():
            new_bindings[name] = self.object_id(self.namespace[name])

        # Mutations: every object we have seen before (even if no longer bound).
        tracked = set(old_bindings.values()) | set(new_bindings.values())
        for _obj_key, (obj, oid) in list(self._ids.items()):
            if oid not in tracked or oid not in self._values:
                continue
            before = self._values[oid]
            after = encode(obj)
            if after != before:
                self._emit_mutation(step, line, oid, obj, before, after, old_bindings)
                self._values[oid] = after

        for name, oid in new_bindings.items():
            obj = self.namespace[name]
            if oid not in self._values:
                self._values[oid] = encode(obj)
                self._types[oid] = safe_type_name(obj)
            prev = old_bindings.get(name)
            if prev != oid:
                self.events.append(
                    ev.to_dict(
                        ev.BindingEvent(
                            step, line, name, oid, prev, self._values[oid], self._types[oid]
                        )
                    )
                )
        for name, prev in old_bindings.items():
            if name not in new_bindings:
                self.events.append(
                    ev.to_dict(ev.BindingEvent(step, line, name, None, prev, None, "unbound"))
                )
        self._bindings = new_bindings
        if self._pending_output:
            text = "".join(self._pending_output)
            self._pending_output = []
            self.events.append(ev.to_dict(ev.OutputEvent(step, line, text)))
        self.snapshots.append(self._snapshot_dict(step, line))

    def _emit_mutation(
        self,
        step: int,
        line: int,
        oid: str,
        obj: Any,
        before: Any,
        after: Any,
        old_bindings: dict[str, str],
    ) -> None:
        names = sorted(n for n, o in old_bindings.items() if o == oid)
        if type(obj) is not list or not isinstance(before, list):
            self.events.append(ev.to_dict(ev.FallbackEvent(step, line, "container_changed", oid)))
            return
        changes = diff_list(before, after)
        candidates = [op for (name, op) in self.methods.get(line, []) if name in names]
        if len(set(candidates)) == 1:
            operation, confidence = candidates[0], ev.EXACT
        else:
            operation, confidence = infer_operation(before, after, changes), ev.INFERRED
        self.events.append(
            ev.to_dict(
                ev.MutationEvent(
                    step=step,
                    line=line,
                    object_id=oid,
                    names=names,
                    operation=operation,
                    before=before,
                    after=after,
                    return_value=_return_value(operation, before, changes),
                    confidence=confidence,
                    changes=changes,
                )
            )
        )

    # ----- output / exceptions --------------------------------------------------
    def record_output(self, text: str) -> None:
        if self.stopped or self.current_line is None:
            return
        self._pending_output.append(text)

    def record_exception(self, type_name: str, message: str, line: int | None) -> None:
        if self.current_line is not None and not self.stopped:
            self.record_step(self.current_line)
            self.current_line = None
        self.events.append(
            ev.to_dict(ev.ExceptionEvent(max(self.step, 1), line or 0, type_name, message))
        )

    def finish(self) -> None:
        if self.current_line is not None and not self.stopped:
            self.record_step(self.current_line)
            self.current_line = None

    # ----- sys.settrace hooks ---------------------------------------------------
    def _on_line(self, line: int) -> None:
        if self.stopped:
            return
        if self.current_line is not None:
            self.record_step(self.current_line)
        if self.step >= self.max_steps:
            self.stopped = True
            self.events.append(ev.to_dict(ev.FallbackEvent(self.step, line, "trace_limit")))
            sys.settrace(None)
            return
        self.step += 1
        self.current_line = line

    def global_trace(
        self, frame: types.FrameType, event: str, arg: Any
    ) -> Callable[..., Any] | None:
        if self.stopped or frame.f_code.co_filename != LEARNER_FILENAME:
            return None
        return self.local_trace

    def local_trace(
        self, frame: types.FrameType, event: str, arg: Any
    ) -> Callable[..., Any] | None:
        if self.stopped:
            return None
        if event == "line":
            self._on_line(frame.f_lineno)
        return self.local_trace

    def install(self) -> None:
        sys.settrace(self.global_trace)

    def uninstall(self) -> None:
        sys.settrace(None)

    @property
    def final_bindings(self) -> dict[str, str]:
        return dict(self._bindings)


def _id_order(oid: str) -> int:
    try:
        return int(oid.split("_", 1)[1])
    except (IndexError, ValueError):
        return 0
