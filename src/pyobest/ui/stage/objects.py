"""Blueprint Hall scene: instances as boxes of attributes, with name tags pointing to them.

A subclass of the call-stack scene (frames.py), so method calls are drawn exactly like
function calls: one card per open call, where ``self`` is labeled as shared with the
name tag of the instance it works on. Only the main program's card is different: every
instance of a learner class bound to a name is a box with its class, object id and
attributes, and the names that point to it are tags on its left, in the Memory Vault
style ("bolt", "twin" and "(shared)" when two names point to one box). A list of
instances (a fleet) is a box with one row per item. Other values are listed in a small
"Other names" card. Attributes changed in this step (``attribute`` events) are marked
"◆", new ones "◆ new"; an item of a list that changed is marked too. Everything comes
from the recorded snapshot and the step's events; anything else falls back to text.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QRectF
from PySide6.QtGui import QBrush, QColor, QPen

from pyobest.core import theme
from pyobest.engine.sandbox.serialize import display
from pyobest.ui.fonts import code_font, ui_font
from pyobest.ui.stage.frames import CallStackStage
from pyobest.ui.stage.snapshot_scene import short

TAG_W = 130.0
BOX_X = TAG_W + 24
BOX_W = 330.0
ROW_H = 22.0
MAX_ATTRS = 10
MAX_ITEMS = 8


def is_instance(value: Any) -> bool:
    return isinstance(value, dict) and value.get("t") == "obj"


class ObjectStage(CallStackStage):
    TITLE = "Blueprint Hall: objects and name tags"

    def _begin(self) -> None:
        super()._begin()
        # object id -> {"cls": class name, "attrs": {attribute: value text}, "tags": [names]}
        self.instances: dict[str, dict[str, Any]] = {}
        self.changed_attrs: set[tuple[str, str]] = set()
        self.new_attrs: set[tuple[str, str]] = set()
        self.collections: dict[str, list[str]] = {}  # name -> item texts (lists of objects)
        self.plain_values: dict[str, str] = {}

    def _draw_main(
        self,
        status: str,
        rows: dict[str, str],
        snapshot: dict[str, Any],
        places: dict[str, list[str]],
        marked: set[str],
        color: str,
        events: list[dict[str, Any]],
    ) -> QRectF:
        objects = dict(snapshot.get("objects", {}))
        changes: dict[str, list[list[Any]]] = {}
        for e in events:
            if e.get("kind") == "attribute":
                changes.setdefault(str(e["object_id"]), []).extend(e.get("changes") or [])
        touched = {
            str(e.get("object_id")) for e in events if e.get("kind") in ("fallback", "mutation")
        }
        groups: dict[str, list[str]] = {}
        for name, oid in rows.items():
            groups.setdefault(oid, []).append(name)
        top = self.y
        self._text(status, 0, self.y, ui_font(10), color)
        self.y += 24
        plain: dict[str, str] = {}
        # Instances only a function frame can see yet (self inside __init__) get a box too,
        # tagged with where they live, so the object can be watched while it is built.
        for frame in snapshot.get("frames", []):
            method = str(frame.get("function", "")).split(".")[-1]
            for local, oid in dict(frame.get("locals", {})).items():
                value = objects.get(str(oid), {}).get("value")
                if is_instance(value) and str(oid) not in groups:
                    groups.setdefault(str(oid), []).append(f"{method}() {local}")
        for oid, names in groups.items():
            value = objects.get(oid, {}).get("value")
            if is_instance(value):
                self._instance(oid, names, value, changes.get(oid, []))
            elif isinstance(value, list) and value and all(is_instance(v) for v in value):
                self._collection(oid, names, value, oid in touched)
            else:
                for name in names:
                    plain[name] = oid
        if plain:
            self.plain_values = {
                name: display(objects.get(oid, {}).get("value")) for name, oid in plain.items()
            }
            self._card(
                "Other names",
                "",
                plain,
                snapshot,
                places,
                0,
                {n for n in plain if n in marked},
                theme.PURPLE,
            )
        return QRectF(0, top, BOX_X + BOX_W, max(self.y - top, 30))

    # ----- one instance -----------------------------------------------------------------
    def _instance(
        self, oid: str, names: list[str], value: dict[str, Any], changes: list[list[Any]]
    ) -> None:
        attrs = [(str(k), v) for k, v in value.get("v", [])]
        cls = str(value.get("cls", "object"))
        changed = {str(c[0]) for c in changes}
        new = {str(c[0]) for c in changes if c[1] is None}
        self.instances[oid] = {
            "cls": cls,
            "attrs": {k: display(v) for k, v in attrs},
            "tags": list(names),
        }
        top = self.y
        rows = attrs[:MAX_ATTRS]
        height = 34 + max(1, len(rows)) * ROW_H + (18 if len(attrs) > MAX_ATTRS else 0) + 8
        border = theme.LIME if changed else theme.CYAN
        box = self.scene_.addRect(
            QRectF(BOX_X, top, BOX_W, height),
            QPen(QColor(border), 3 if changed else 2),
            QBrush(QColor(theme.PANEL)),
        )
        box.setZValue(-1)
        self._text(f"{cls}", BOX_X + 10, top + 6, code_font(12), theme.TEXT)
        self._text(f"object {oid}", BOX_X + 180, top + 9, ui_font(9), theme.MUTED)
        y = top + 34
        if not rows:
            self._text("(no attributes yet)", BOX_X + 14, y, ui_font(10), theme.MUTED)
        for attr, v in rows:
            mark = ""
            if attr in changed:
                self.changed_attrs.add((oid, attr))
                mark = "◆ new " if attr in new else "◆ "
            if attr in new:
                self.new_attrs.add((oid, attr))
            text = f"{mark}{attr} = {short(display(v), 30)}"
            self._text(text, BOX_X + 14, y, code_font(11), theme.LIME if mark else theme.TEXT)
            y += ROW_H
        if len(attrs) > MAX_ATTRS:
            self._text(
                f"{len(attrs) - MAX_ATTRS} more attributes (see the Variables tab)",
                BOX_X + 14,
                y,
                ui_font(9),
                theme.MUTED,
            )
        # Name tags on the left, with an arrow to the box.
        for i, name in enumerate(names):
            ty = top + 6 + i * 26
            tag = self.scene_.addRect(
                QRectF(0, ty, TAG_W, 22), QPen(QColor(theme.PINK), 2), QBrush(QColor(theme.RAISED))
            )
            tag.setZValue(-1)
            self._text(short(name, 14), 8, ty + 2, code_font(11), theme.TEXT)
            self.scene_.addLine(TAG_W, ty + 11, BOX_X, top + 18, QPen(QColor(theme.PINK), 2))
        if len(names) > 1:
            self._text("(shared)", 8, top + 6 + len(names) * 26, ui_font(9), theme.PINK)
        self.y = max(top + height, top + 6 + len(names) * 26 + 20) + 12
        self.width_used = max(self.width_used, BOX_X + BOX_W)

    # ----- a list of instances ------------------------------------------------------------
    def _collection(self, oid: str, names: list[str], items: list[Any], touched: bool) -> None:
        texts = [display(v) for v in items]
        self.collections[names[0]] = texts
        top = self.y
        shown = texts[:MAX_ITEMS]
        height = 34 + len(shown) * ROW_H + (18 if len(texts) > MAX_ITEMS else 0) + 8
        box = self.scene_.addRect(
            QRectF(BOX_X, top, BOX_W, height),
            QPen(QColor(theme.LIME if touched else theme.ORANGE), 2),
            QBrush(QColor(theme.PANEL)),
        )
        box.setZValue(-1)
        cls = str(items[0].get("cls", "object"))
        mark = "◆ " if touched else ""
        self._text(
            f"{mark}list of {len(items)} {cls}s", BOX_X + 10, top + 6, code_font(12), theme.TEXT
        )
        self._text(f"object {oid}", BOX_X + 220, top + 9, ui_font(9), theme.MUTED)
        for i, text in enumerate(shown):
            self._text(
                f"[{i}] {short(text, 38)}",
                BOX_X + 14,
                top + 34 + i * ROW_H,
                code_font(10),
                theme.TEXT,
            )
        if len(texts) > MAX_ITEMS:
            self._text(
                f"{len(texts) - MAX_ITEMS} more (see the Variables tab)",
                BOX_X + 14,
                top + 34 + len(shown) * ROW_H,
                ui_font(9),
                theme.MUTED,
            )
        for i, name in enumerate(names):
            ty = top + 6 + i * 26
            tag = self.scene_.addRect(
                QRectF(0, ty, TAG_W, 22), QPen(QColor(theme.PINK), 2), QBrush(QColor(theme.RAISED))
            )
            tag.setZValue(-1)
            self._text(short(name, 14), 8, ty + 2, code_font(11), theme.TEXT)
            self.scene_.addLine(TAG_W, ty + 11, BOX_X, top + 18, QPen(QColor(theme.PINK), 2))
        self.y = top + height + 12
        self.width_used = max(self.width_used, BOX_X + BOX_W)
