"""Turn recorded events into crate motions for the conveyor-belt stage.

This module has no Qt code. The stage only plays what the plan says, and the plan
is built only from recorded events and snapshots, so the animation can never show
something the text panel does not.
"""

from __future__ import annotations

import difflib
import json
from dataclasses import dataclass, field
from typing import Any

LEAVE_STYLE = {
    "pop": "burst",
    "del": "burst",
    "remove": "scan_fade",
    "clear": "slide_off",
}
ENTER_STYLE = {"append": "drop", "extend": "drop", "insert": "drop"}
REORDER_OPS = {"reverse", "sort", "reorder"}


@dataclass
class BeltPlan:
    """How the belt changes during one step."""

    operation: str
    before: list[Any] | None
    after: list[Any] | None
    # (old_index, new_index) for crates that stay on the belt
    moves: list[tuple[int, int]] = field(default_factory=list)
    # (old_index, style) for crates that leave: burst, scan_fade, slide_off, fade
    leaving: list[tuple[int, str]] = field(default_factory=list)
    # (new_index, style) for crates that arrive: drop, fade_in
    entering: list[tuple[int, str]] = field(default_factory=list)
    # True when the change is not understood: fade everything (never blocks)
    fade_all: bool = False
    # Text shown on the stage when the name no longer holds a list (e.g. "None")
    label: str | None = None
    return_value: Any = None
    confidence: str = "exact"
    # A second phase played after this one (e.g. sort, then the name moves to None)
    then: BeltPlan | None = None


def _key(x: Any) -> str:
    return json.dumps(x, sort_keys=True)


def value_at(snapshot: dict[str, Any] | None, name: str) -> tuple[bool, Any]:
    """Return (bound, encoded_value) of ``name`` in a snapshot."""
    if not snapshot:
        return False, None
    oid = snapshot.get("bindings", {}).get(name)
    if oid is None:
        return False, None
    obj = snapshot.get("objects", {}).get(oid)
    return True, (obj or {}).get("value")


def object_id_at(snapshot: dict[str, Any] | None, name: str) -> str | None:
    if not snapshot:
        return None
    oid = snapshot.get("bindings", {}).get(name)
    return str(oid) if oid is not None else None


def match_reorder(before: list[Any], after: list[Any], operation: str) -> list[tuple[int, int]]:
    if operation == "reverse" and after == list(reversed(before)):
        n = len(before)
        return [(i, n - 1 - i) for i in range(n)]
    used: set[int] = set()
    moves = []
    keys = [_key(x) for x in before]
    for j, item in enumerate(after):
        k = _key(item)
        for i, bk in enumerate(keys):
            if i not in used and bk == k:
                used.add(i)
                moves.append((i, j))
                break
    return moves


def plan_list_change(
    before: list[Any], after: list[Any], operation: str, confidence: str = "exact"
) -> BeltPlan:
    plan = BeltPlan(operation, before, after, confidence=confidence)
    same_items = sorted(map(_key, before)) == sorted(map(_key, after))
    if operation in REORDER_OPS and same_items:
        plan.moves = match_reorder(before, after, operation)
        return plan
    leave = LEAVE_STYLE.get(operation, "fade")
    enter = ENTER_STYLE.get(operation, "fade_in")
    matcher = difflib.SequenceMatcher(a=[_key(x) for x in before], b=[_key(x) for x in after])
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            plan.moves += [(i1 + k, j1 + k) for k in range(i2 - i1)]
        else:
            plan.leaving += [(i, leave if tag == "delete" else "fade") for i in range(i1, i2)]
            plan.entering += [(j, enter if tag == "insert" else "fade_in") for j in range(j1, j2)]
    if operation in ("change", "multiple"):
        # Unknown change: keep it simple and fade.
        plan.fade_all = True
    return plan


def plan_step(
    events: list[dict[str, Any]],
    name: str,
    prev_snapshot: dict[str, Any] | None,
    snapshot: dict[str, Any] | None,
) -> BeltPlan | None:
    """Plan the belt change for ``name`` during one step, or None if it did not change."""
    prev_bound, prev_value = value_at(prev_snapshot, name)
    bound, value = value_at(snapshot, name)
    prev_oid = object_id_at(prev_snapshot, name)
    oid = object_id_at(snapshot, name)
    prev_list = prev_value if isinstance(prev_value, list) else None
    new_list = value if isinstance(value, list) else None

    mutation = None
    for ev in events:
        if ev.get("kind") == "mutation" and ev.get("object_id") == prev_oid:
            mutation = ev

    if prev_oid == oid and prev_bound == bound:
        if mutation is None or prev_list is None or new_list is None:
            return None
        plan = plan_list_change(
            prev_list, new_list, str(mutation["operation"]), str(mutation["confidence"])
        )
        plan.return_value = mutation.get("return_value")
        return plan

    # The name now points somewhere else (or was created / deleted).
    label = None
    if bound and new_list is None:
        from pyobest.engine.sandbox.serialize import display

        label = f"{name} = {display(value)}"
    elif not bound:
        label = f"{name} is gone"
    if prev_list is None and new_list is not None:
        plan = BeltPlan("create", None, new_list)
        plan.entering = [(j, "drop") for j in range(len(new_list))]
        return plan
    if prev_list is not None and new_list is None:
        before = prev_list
        first: BeltPlan | None = None
        if mutation is not None and isinstance(mutation.get("after"), list):
            before = mutation["after"]
            first = plan_list_change(
                prev_list, before, str(mutation["operation"]), str(mutation["confidence"])
            )
            first.return_value = mutation.get("return_value")
        gone = BeltPlan("rebind", before, None, label=label)
        gone.leaving = [(i, "fade") for i in range(len(before))]
        if first is not None:
            first.then = gone
            return first
        return gone
    if prev_list is not None and new_list is not None:
        plan = BeltPlan("rebind", prev_list, new_list, fade_all=True)
        plan.leaving = [(i, "fade") for i in range(len(prev_list))]
        plan.entering = [(j, "fade_in") for j in range(len(new_list))]
        return plan
    if label and prev_bound != bound:
        return BeltPlan("rebind", None, None, label=label)
    return None


def describe_step(events: list[dict[str, Any]]) -> list[str]:
    """Plain English lines for the Explanation tab."""
    from pyobest.engine.sandbox.serialize import display

    lines: list[str] = []
    for ev in events:
        kind = ev.get("kind")
        line = ev.get("line")
        if kind == "binding":
            if ev["object_id"] is None:
                lines.append(f"Line {line}: the name '{ev['name']}' was deleted.")
            elif ev["previous_object_id"] is None:
                lines.append(
                    f"Line {line}: new name '{ev['name']}' points to {display(ev['value'])} "
                    f"({ev['type_name']}, {ev['object_id']})."
                )
            else:
                lines.append(
                    f"Line {line}: '{ev['name']}' now points to {display(ev['value'])} "
                    f"({ev['object_id']}, was {ev['previous_object_id']})."
                )
        elif kind == "mutation":
            names = ", ".join(ev.get("names") or [ev["object_id"]])
            guess = "" if ev["confidence"] == "exact" else " (best guess)"
            text = (
                f"Line {line}: {ev['operation']}(){guess} changed {names} "
                f"from {display(ev['before'])} to {display(ev['after'])}."
            )
            if ev["operation"] == "pop":
                text += f" It gave back {display(ev['return_value'])}."
            elif ev["operation"] in ("sort", "reverse", "remove", "clear", "append", "insert"):
                text += " It gave back None."
            lines.append(text)
        elif kind == "call":
            args = ", ".join(f"{a[0]}={display(a[2])}" for a in ev.get("args") or [])
            lines.append(
                f"Line {ev['caller_line']}: called {ev['function']}({args}). A new frame "
                f"opens with its own local names."
            )
        elif kind == "return":
            value = display(ev["value"])
            text = f"{ev['function']}() gave back {value}"
            if ev["line"]:
                text += f" to line {ev['line']}"
            text += ". Its frame and local names are gone."
            if ev["value"] is None:
                text += " (A function without return gives back None.)"
            lines.append(text)
        elif kind == "local":
            lines.append(
                f"Line {line}: inside {ev['function']}(), the local name '{ev['name']}' "
                f"points to {display(ev['value'])} ({ev['object_id']})."
            )
        elif kind == "attribute":
            who = (ev.get("names") or [ev["object_id"]])[0]
            parts = []
            for attr, before, after in ev.get("changes") or []:
                if before is None:
                    parts.append(f"{who}.{attr} is new: {display(after)}")
                else:
                    parts.append(f"{who}.{attr} changed from {display(before)} to {display(after)}")
            if parts:
                lines.append(f"Line {line}: " + "; ".join(parts) + ".")
        elif kind == "file":
            verb = "created" if ev.get("created") else "changed"
            count = len(str(ev.get("text", "")).splitlines())
            lines.append(
                f"Line {line}: the lab file {ev['name']!r} was {verb}; it now has "
                f"{count} line{'s' if count != 1 else ''}."
            )
        elif kind == "output":
            lines.append(f"Line {line}: printed {ev['text'].rstrip()!r}.")
        elif kind == "exception":
            lines.append(f"Line {line}: Python stopped with {ev['type']}.")
        elif kind == "fallback":
            if ev.get("reason") == "trace_limit":
                lines.append("The replay stops here: the program ran too many steps to show.")
            elif ev.get("reason") == "call_depth":
                lines.append(
                    "The replay stops here: the function called itself too many times to show."
                )
            else:
                lines.append(f"Line {line}: something changed that the stage can not draw.")
    return lines
