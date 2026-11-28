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

# Snapshots keep at most this many function frames: the first 2 and the last 6, so deep
# recursion stays small. ``hidden_frames`` counts the ones left out.
MAX_SNAPSHOT_FRAMES = 8
# Snapshots and file events keep at most this much of each virtual lab file.
SNAPSHOT_FILE_CHARS = 2000
FRAMES_KEPT_AT_START = 2


_CO_OPTIMIZED = 0x0001  # set for function bodies, not for modules or class bodies


def is_function_frame(frame: types.FrameType) -> bool:
    """A named learner function or method (not the module, a class body, a lambda or a
    comprehension)."""
    code = frame.f_code
    return (
        code.co_filename == LEARNER_FILENAME
        and not code.co_name.startswith("<")
        and bool(code.co_flags & _CO_OPTIMIZED)
    )


def function_name(code: types.CodeType) -> str:
    """double, or Robot.charge for a method (nested helper functions keep their own name)."""
    qualname = getattr(code, "co_qualname", code.co_name)
    return code.co_name if "<locals>" in qualname else qualname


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
        files: dict[str, str] | None = None,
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
        # Function frames in call order: (frame, frame_id).
        self._stack: list[tuple[types.FrameType, str]] = []
        self._frame_count = 0
        self._raising: set[int] = set()  # id(frame) of frames an exception is leaving
        self._exception_snapshot = False
        # frame_id -> {name: object_id} as last recorded (for ``local`` events).
        self._locals: dict[str, dict[str, str]] = {}
        # The virtual lab files (the live dict the file store writes into).
        self._files = files if files is not None else {}
        self._files_seen: dict[str, str] = dict(self._files)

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
        frames = self._frame_records(line)
        used = set(self._bindings.values())
        for record in frames:
            used |= set(record["locals"].values())
        snapshot: dict[str, Any] = {
            "step": step,
            "line": line,
            "bindings": dict(self._bindings),
            "objects": {
                oid: {"type": self._types[oid], "value": self._values[oid]}
                for oid in sorted(used, key=_id_order)
            },
        }
        if self._files:
            snapshot["files"] = {
                name: text[:SNAPSHOT_FILE_CHARS] for name, text in sorted(self._files.items())
            }
        tools = self._tools()
        if tools:
            snapshot["tools"] = tools
        if self._stack:
            snapshot["frames"] = frames
            hidden = len(self._stack) - len(frames)
            if hidden:
                snapshot["hidden_frames"] = hidden
        return snapshot

    def _tools(self) -> list[str]:
        """Names bound to imported modules and library functions (the lab toolbox)."""
        tools = []
        for name, value in list(self.namespace.items()):
            if name.startswith("_"):
                continue
            if isinstance(value, types.ModuleType):
                tools.append(name)
            elif isinstance(value, (types.BuiltinFunctionType, types.FunctionType, type)):
                module = getattr(value, "__module__", None)
                code = getattr(value, "__code__", None)
                learner = code is not None and code.co_filename == LEARNER_FILENAME
                if type(module) is str and not learner and module not in ("builtins", "__main__"):
                    tools.append(f"{name} ({module.split('.')[0].lstrip('_')})")
        return tools

    def _file_events(self, step: int, line: int) -> None:
        for name, text in sorted(self._files.items()):
            before = self._files_seen.get(name)
            if before != text:
                self.events.append(
                    ev.to_dict(
                        ev.FileEvent(step, line, name, text[:SNAPSHOT_FILE_CHARS], before is None)
                    )
                )
        self._files_seen = dict(self._files)

    # ----- function frames ---------------------------------------------------------
    def _frame_locals(self, frame: types.FrameType) -> dict[str, str]:
        names: dict[str, str] = {}
        for name, value in list(frame.f_locals.items()):
            if name.startswith("_") or isinstance(value, _SKIP_TYPES):
                continue
            oid = self.object_id(value)
            if oid not in self._values:
                self._values[oid] = encode(value)
                self._types[oid] = safe_type_name(value)
            names[name] = oid
        return names

    def _frame_records(self, line: int) -> list[dict[str, Any]]:
        """The frames to show, trimmed for deep recursion (see MAX_SNAPSHOT_FRAMES).

        The innermost frame is on the step's line; the others wait on their call line.
        """
        top = len(self._stack)
        stack = list(enumerate(self._stack, start=1))
        if len(stack) > MAX_SNAPSHOT_FRAMES:
            tail = MAX_SNAPSHOT_FRAMES - FRAMES_KEPT_AT_START
            stack = stack[:FRAMES_KEPT_AT_START] + stack[-tail:]
        return [
            {
                "frame_id": fid,
                "function": function_name(frame.f_code),
                "depth": depth,
                "line": line if depth == top else frame.f_lineno,
                "locals": dict(self._locals.get(fid, {})),
            }
            for depth, (frame, fid) in stack
        ]

    def _update_locals(self, step: int, line: int) -> set[str]:
        """Refresh every frame's locals, emit ``local`` events, return their object ids."""
        oids: set[str] = set()
        for frame, fid in self._stack:
            current = self._frame_locals(frame)
            before = self._locals.get(fid, {})
            for name, oid in current.items():
                if before.get(name) != oid and fid in self._locals:
                    self.events.append(
                        ev.to_dict(
                            ev.LocalEvent(
                                step,
                                line,
                                fid,
                                function_name(frame.f_code),
                                name,
                                oid,
                                before.get(name),
                                self._values[oid],
                                self._types[oid],
                            )
                        )
                    )
            self._locals[fid] = current
            oids |= set(current.values())
        return oids

    def _begin_step(self, line: int) -> bool:
        if self.step >= self.max_steps:
            self.stopped = True
            self.events.append(ev.to_dict(ev.FallbackEvent(self.step, line, "trace_limit")))
            sys.settrace(None)
            return False
        self.step += 1
        self.current_line = line
        return True

    def _enter(self, frame: types.FrameType) -> None:
        if self.current_line is not None:
            self.record_step(self.current_line)
            self.current_line = None
        self._frame_count += 1
        fid = f"frame_{self._frame_count}"
        self._stack.append((frame, fid))
        code = frame.f_code
        count = code.co_argcount + code.co_kwonlyargcount
        args = []
        for name in code.co_varnames[:count]:
            if name in frame.f_locals:
                value = frame.f_locals[name]
                oid = self.object_id(value)
                if oid not in self._values:
                    self._values[oid] = encode(value)
                    self._types[oid] = safe_type_name(value)
                args.append([name, oid, self._values[oid]])
        self._locals[fid] = {name: oid for name, oid, _value in args}
        caller = frame.f_back
        caller_line = caller.f_lineno if caller is not None else 0
        self.events.append(
            ev.to_dict(
                ev.CallEvent(
                    self.step + 1,
                    frame.f_lineno,
                    function_name(code),
                    fid,
                    len(self._stack),
                    args,
                    caller_line,
                )
            )
        )

    def _leave(self, frame: types.FrameType, value: Any) -> None:
        raising = id(frame) in self._raising
        if not raising and self.current_line is not None:
            self.record_step(self.current_line)  # the last line, with the frame still shown
            self.current_line = None
        _frame, fid = self._stack.pop()
        self._raising.discard(id(frame))
        depth = len(self._stack) + 1
        self._locals.pop(fid, None)
        if raising:
            return  # an exception is leaving this frame: no value comes back
        caller = frame.f_back
        learner_caller = caller is not None and caller.f_code.co_filename == LEARNER_FILENAME
        caller_line = caller.f_lineno if learner_caller and caller is not None else 0
        oid = self.object_id(value)
        if oid not in self._values:
            self._values[oid] = encode(value)
            self._types[oid] = safe_type_name(value)
        self.events.append(
            ev.to_dict(
                ev.ReturnEvent(
                    self.step + 1,
                    caller_line,
                    function_name(frame.f_code),
                    fid,
                    depth,
                    oid,
                    self._values[oid],
                    self._types[oid],
                )
            )
        )
        if caller_line:
            self._begin_step(caller_line)  # back in the caller, where the value arrives

    def record_step(self, line: int) -> None:
        """Finish step ``self.step`` (the execution of ``line``)."""
        step = self.step
        self.events.append(ev.to_dict(ev.StepEvent(step, line)))
        old_bindings = self._bindings
        new_bindings: dict[str, str] = {}
        for name in self._visible_names():
            new_bindings[name] = self.object_id(self.namespace[name])

        # Mutations: every object we have seen before (even if no longer bound), including
        # the ones only a function frame can see.
        local_oids = self._update_locals(step, line)
        tracked = set(old_bindings.values()) | set(new_bindings.values()) | local_oids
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
        self._file_events(step, line)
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
        seen = {n for n, o in old_bindings.items() if o == oid}
        for frame_locals in self._locals.values():
            seen |= {n for n, o in frame_locals.items() if o == oid}
        names = sorted(seen)
        if isinstance(after, dict) and after.get("t") == "obj":
            self._emit_attributes(step, line, oid, names, before, after)
            return
        if type(obj) is list and isinstance(before, list) and _only_items_changed(before, after):
            # An object inside the list changed (fleet[0].battery = 90), not the list.
            self.events.append(ev.to_dict(ev.FallbackEvent(step, line, "container_changed", oid)))
            return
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

    def _emit_attributes(
        self, step: int, line: int, oid: str, names: list[str], before: Any, after: Any
    ) -> None:
        old = dict(before.get("v", [])) if isinstance(before, dict) else {}
        new = dict(after.get("v", []))
        changes = [
            [attr, old.get(attr), new.get(attr)]
            for attr in list(new) + [a for a in old if a not in new]
            if old.get(attr) != new.get(attr) or (attr in old) != (attr in new)
        ]
        self.events.append(
            ev.to_dict(
                ev.AttributeEvent(step, line, oid, names, str(after.get("cls", "")), changes)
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
        self._begin_step(line)

    def global_trace(
        self, frame: types.FrameType, event: str, arg: Any
    ) -> Callable[..., Any] | None:
        if self.stopped or frame.f_code.co_filename != LEARNER_FILENAME:
            return None
        if event == "call" and is_function_frame(frame):
            try:
                self._enter(frame)
            except RecursionError:
                # The learner's code is about to run out of depth; stop the replay here so
                # Python reports the error on the learner's own line, not inside the tracer.
                self._stop_too_deep(frame.f_lineno)
                return None
        return self.local_trace

    def _stop_too_deep(self, line: int) -> None:
        self.stopped = True
        sys.settrace(None)
        self.events.append(ev.to_dict(ev.FallbackEvent(self.step, line, "call_depth")))

    def local_trace(
        self, frame: types.FrameType, event: str, arg: Any
    ) -> Callable[..., Any] | None:
        if self.stopped:
            return None
        try:
            self._local_event(frame, event, arg)
        except RecursionError:
            self._stop_too_deep(frame.f_lineno)
            return None
        return self.local_trace

    def _local_event(self, frame: types.FrameType, event: str, arg: Any) -> None:
        if event == "line":
            if self._raising:
                self._raising.discard(id(frame))  # an exception was handled here
            self._exception_snapshot = False
            self._on_line(frame.f_lineno)
        elif event == "exception" and self._stack:
            self._raising.add(id(frame))
            if not self._exception_snapshot and self.current_line is not None:
                # Keep the frames as they are when the error happens (the exception path).
                self.record_step(self.current_line)
                self.current_line = None
                self._exception_snapshot = True
        elif event == "return" and self._stack and self._stack[-1][0] is frame:
            self._leave(frame, arg)

    def install(self) -> None:
        sys.settrace(self.global_trace)

    def uninstall(self) -> None:
        sys.settrace(None)

    @property
    def final_bindings(self) -> dict[str, str]:
        return dict(self._bindings)


def _only_items_changed(before: list[Any], after: list[Any]) -> bool:
    """Same length, and every item that differs is an instance in both versions."""
    if len(before) != len(after):
        return False
    changed = [(b, a) for b, a in zip(before, after) if b != a]
    return bool(changed) and all(
        isinstance(b, dict) and isinstance(a, dict) and b.get("t") == a.get("t") == "obj"
        for b, a in changed
    )


def _id_order(oid: str) -> int:
    try:
        return int(oid.split("_", 1)[1])
    except (IndexError, ValueError):
        return 0
