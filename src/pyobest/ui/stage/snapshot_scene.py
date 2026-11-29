"""Base for scenes drawn from recorded snapshots and the step's versioned events.

A snapshot scene never keeps its own model of the program: every step it draws the
snapshot the replay controller hands it (``bindings`` + ``objects``, and since schema "2"
the open function ``frames``). The
step's events (binding, mutation and fallback with an object id) say which objects
changed; comparing the previous and current snapshot of those objects says which keys or
cells changed. Anything the scene can not draw is listed as text, and if drawing ever
fails the scene emits ``failed`` and the workspace falls back to the Variables panel.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QResizeEvent
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView, QWidget

from pyobest.core import theme
from pyobest.engine.animator.planner import describe_step
from pyobest.engine.sandbox.serialize import display
from pyobest.ui.fonts import code_font, ui_font

Encoded = Any  # a value in the serializer's encoded form


def tag_of(value: Encoded) -> str | None:
    """'tuple', 'set', 'dict' or 'more' for encoded containers, None otherwise."""
    if isinstance(value, dict):
        tag = value.get("t")
        return str(tag) if tag else None
    return None


def items_of(value: Encoded) -> list[Encoded]:
    """Items of an encoded list, tuple or set (dict items are [key, value] pairs)."""
    if isinstance(value, list):
        return [v for v in value if tag_of(v) != "more"]
    if tag_of(value) in ("tuple", "set", "dict"):
        return [v for v in value.get("v", []) if tag_of(v) != "more"]
    return []


def short(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def changed_objects(events: list[dict[str, Any]]) -> tuple[set[str], set[str]]:
    """(names rebound, object ids changed) according to this step's events."""
    names: set[str] = set()
    oids: set[str] = set()
    for e in events:
        kind = e.get("kind")
        if kind == "binding":
            names.add(str(e.get("name")))
            if e.get("object_id"):
                oids.add(str(e["object_id"]))
        elif kind == "mutation":
            oids.add(str(e.get("object_id")))
        elif kind == "fallback" and e.get("object_id"):
            oids.add(str(e["object_id"]))
    return names, oids


def groups(snapshot: dict[str, Any]) -> list[tuple[str, list[str], Encoded]]:
    """(object id, names that point to it, encoded value), in order of first binding."""
    bindings: dict[str, str] = dict(snapshot.get("bindings", {}))
    objects: dict[str, Any] = dict(snapshot.get("objects", {}))
    order: dict[str, list[str]] = {}
    for name, oid in bindings.items():
        order.setdefault(oid, []).append(name)
    return [(oid, names, objects.get(oid, {}).get("value")) for oid, names in order.items()]


def label_for(names: list[str], oid: str) -> str:
    shared = "  (shared)" if len(names) > 1 else ""
    return f"{' = '.join(names)}   {oid}{shared}"


class SnapshotScene(QGraphicsView):
    failed = Signal(str)
    TITLE = ""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setMinimumHeight(220)
        self.scene_ = QGraphicsScene(self)
        self.scene_.setBackgroundBrush(QColor(theme.BG))
        self.setScene(self.scene_)
        self.empty_text = "Nothing here yet. Your code will fill this scene."
        self.caption = ""
        self.others: dict[str, str] = {}  # values drawn as text: label -> value text
        self.disabled = False
        self.y = 0.0
        self.width_used = 400.0
        self.show_step(None, None, [])

    # ----- public ---------------------------------------------------------------------
    def reset(self, empty_text: str = "") -> None:
        self.disabled = False
        if empty_text:
            self.empty_text = empty_text
        self.show_step(None, None, [])

    def show_step(
        self,
        prev: dict[str, Any] | None,
        snapshot: dict[str, Any] | None,
        events: list[dict[str, Any]],
    ) -> None:
        if self.disabled:
            return
        try:
            self.scene_.clear()
            self.others = {}
            self.y = 0.0
            self.width_used = 400.0
            self._begin()
            self.caption = (describe_step(events) or [""])[0] if events else ""
            self._text(self.TITLE, 0, -60, ui_font(10), theme.MUTED)
            if self.caption:
                self._text(short(self.caption, 64), 0, -38, ui_font(10), theme.CYAN)
            failed_here = any(e.get("kind") == "exception" for e in events)
            if snapshot is None or not (
                snapshot.get("bindings")
                or snapshot.get("frames")
                or snapshot.get("files")
                or failed_here
            ):
                self._text(
                    self.empty_text
                    if snapshot is None
                    else "Nothing to show yet. The Output "
                    "and Variables tabs show what your code did.",
                    0,
                    0,
                    ui_font(11),
                    theme.MUTED,
                )
                self.y = 40
            else:
                self.draw(prev, snapshot, events)
            self._draw_others()
            self.scene_.setSceneRect(QRectF(-20, -70, self.width_used + 40, self.y + 90))
            self._fit()
        except Exception as exc:  # noqa: BLE001 - never break the lesson over a drawing
            self.disabled = True
            self.scene_.clear()
            self.failed.emit(f"{type(exc).__name__}: {exc}")

    # ----- for subclasses -------------------------------------------------------------------
    def _begin(self) -> None:
        """Clear the records a subclass keeps for tests."""

    def draw(
        self, prev: dict[str, Any] | None, snapshot: dict[str, Any], events: list[dict[str, Any]]
    ) -> None:
        raise NotImplementedError

    def _text(self, text: str, x: float, y: float, font: Any, color: str) -> Any:
        item = self.scene_.addSimpleText(text, font)
        item.setBrush(QColor(color))
        item.setPos(x, y)
        return item

    def add_other(self, names: list[str], value: Encoded) -> None:
        self.others[" = ".join(names)] = display(value)

    def _draw_others(self) -> None:
        if not self.others:
            return
        self.y += 10
        self._text("Other values", 0, self.y, ui_font(9), theme.MUTED)
        self.y += 18
        for name, text in self.others.items():
            self._text(f"{name} = {short(text, 48)}", 0, self.y, code_font(11), theme.TEXT)
            self.y += 20

    # ----- view -------------------------------------------------------------------------
    def _fit(self) -> None:
        self.fitInView(self.scene_.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit()
