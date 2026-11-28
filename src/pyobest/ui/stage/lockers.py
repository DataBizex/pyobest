"""Locker Wall scene: dictionaries as walls of labeled lockers, sets as token pools.

Drawn only from recorded snapshots (see snapshot_scene.py). For an object this step's
events touched, keys that are new or whose value differs from the previous snapshot are
marked (lime border, "◆" or "◆ new"), and keys that disappeared are listed as removed.
Every wall is labeled with all the names that point to it, so two names sharing one
dictionary show as "a = b (shared)". Everything else is listed as text.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QRectF
from PySide6.QtGui import QBrush, QColor, QPen

from pyobest.core import theme
from pyobest.engine.sandbox.serialize import display
from pyobest.ui.fonts import code_font, ui_font
from pyobest.ui.stage.snapshot_scene import (
    Encoded,
    SnapshotScene,
    changed_objects,
    groups,
    items_of,
    label_for,
    short,
    tag_of,
)

LOCKER_W, LOCKER_H = 132.0, 62.0
PER_ROW = 4
MAX_LOCKERS = 24
TOKEN_W = 78.0


def _pairs(value: Encoded) -> list[tuple[str, str]]:
    return [(display(k), display(v)) for k, v in items_of(value)]


class LockerStage(SnapshotScene):
    TITLE = "Locker wall"

    def _begin(self) -> None:
        self.walls: dict[str, dict[str, str]] = {}  # first name -> {key text: value text}
        self.pools: dict[str, list[str]] = {}  # first name -> set items
        self.changed_keys: set[tuple[str, str]] = set()
        self.removed: dict[str, list[str]] = {}
        self.labels: dict[str, str] = {}  # first name -> wall label (shows sharing)

    def draw(
        self, prev: dict[str, Any] | None, snapshot: dict[str, Any], events: list[dict[str, Any]]
    ) -> None:
        _names, touched = changed_objects(events)
        before = dict((prev or {}).get("objects", {}))
        for oid, names, value in groups(snapshot):
            label = label_for(names, oid)
            self.labels[names[0]] = label
            old = before.get(oid, {}).get("value") if oid in touched else None
            if tag_of(value) == "dict":
                self._wall(label, names[0], value, old, oid in touched)
            elif tag_of(value) == "set":
                self._pool(label, names[0], value)
            elif isinstance(value, list) and value and all(tag_of(v) is None for v in value):
                self._pool(label, names[0], value, kind="list (in order)")
            else:
                self.add_other(names, value)

    # ----- dictionaries ----------------------------------------------------------------------
    def _wall(self, label: str, name: str, value: Encoded, old: Encoded, touched: bool) -> None:
        self._text(label, 0, self.y, code_font(11), theme.TEXT)
        self.y += 24
        pairs = _pairs(value)
        old_pairs = dict(_pairs(old)) if tag_of(old) == "dict" else {}
        wall: dict[str, str] = {}
        if not pairs:
            self._text("(empty dictionary: no lockers yet)", 0, self.y, ui_font(10), theme.MUTED)
            self.y += 24
        for i, (key, val) in enumerate(pairs[:MAX_LOCKERS]):
            wall[key] = val
            x = (i % PER_ROW) * (LOCKER_W + 10)
            y = self.y + (i // PER_ROW) * (LOCKER_H + 10)
            is_new = touched and key not in old_pairs and bool(old_pairs or old is not None)
            changed = touched and (is_new or (key in old_pairs and old_pairs[key] != val))
            if changed:
                self.changed_keys.add((name, key))
            pen = QPen(QColor(theme.LIME if changed else theme.PURPLE), 3 if changed else 2)
            self.scene_.addRect(QRectF(x, y, LOCKER_W, LOCKER_H), pen, QBrush(QColor(theme.PANEL)))
            tab = QRectF(x + 6, y + 6, LOCKER_W - 12, 20)
            self.scene_.addRect(tab, QPen(QColor(theme.CYAN), 1), QBrush(QColor(theme.RAISED)))
            mark = ("◆ new " if is_new else "◆ ") if changed else ""
            self._text(mark + short(key, 14), tab.x() + 4, tab.y() + 2, code_font(9), theme.TEXT)
            self._text(short(val, 14), x + 10, y + 32, code_font(11), theme.TEXT)
            self.width_used = max(self.width_used, x + LOCKER_W)
        rows = (min(len(pairs), MAX_LOCKERS) + PER_ROW - 1) // PER_ROW
        self.y += rows * (LOCKER_H + 10)
        if len(pairs) > MAX_LOCKERS:
            self._text(
                f"{len(pairs) - MAX_LOCKERS} more lockers (see the Variables tab)",
                0,
                self.y,
                ui_font(9),
                theme.MUTED,
            )
            self.y += 18
        gone = [k for k in old_pairs if k not in wall] if touched else []
        if gone:
            self.removed[name] = gone
            self._text("removed: " + ", ".join(gone), 0, self.y, code_font(10), theme.WARNING)
            self.y += 20
        self.walls[name] = wall
        self.y += 14

    # ----- sets (and plain lists, for comparison) -------------------------------------------
    def _pool(self, label: str, name: str, value: Encoded, kind: str = "") -> None:
        items = [display(v) for v in items_of(value)]
        kind = kind or "set: no order, no duplicates"
        self._text(f"{label}   [{kind}]", 0, self.y, code_font(11), theme.TEXT)
        self.y += 24
        per_row = 6
        rows = max(1, (len(items) + per_row - 1) // per_row)
        height = rows * 38 + 12
        border = theme.ORANGE if kind.startswith("set") else theme.RAISED
        self.scene_.addRect(
            QRectF(0, self.y, per_row * TOKEN_W + 16, height),
            QPen(QColor(border), 2),
            QBrush(QColor(theme.PANEL)),
        )
        if not items:
            self._text("(empty)", 12, self.y + 10, ui_font(10), theme.MUTED)
        for i, text in enumerate(items[:36]):
            x = 8 + (i % per_row) * TOKEN_W
            y = self.y + 8 + (i // per_row) * 38
            self.scene_.addEllipse(
                QRectF(x, y, TOKEN_W - 8, 30),
                QPen(QColor(theme.CYAN), 1),
                QBrush(QColor(theme.RAISED)),
            )
            self._text(short(text, 9), x + 8, y + 6, code_font(10), theme.TEXT)
        self.pools[name] = items
        self.width_used = max(self.width_used, per_row * TOKEN_W + 16)
        self.y += height + 16
