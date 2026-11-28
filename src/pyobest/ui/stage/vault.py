"""Memory Vault stage: name tags with arrows pointing to value boxes.

Each object gets one box (keyed by its run-local object ID), so two names that
share one object show two arrows into the same box. Drawn only from snapshots.
"""

from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF, QResizeEvent
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView, QWidget

from pyobest.core import theme
from pyobest.engine.sandbox.serialize import display
from pyobest.ui.fonts import code_font, ui_font

TAG_W, TAG_H = 130.0, 38.0
BOX_W, BOX_H = 230.0, 54.0
ROW = 70.0
BOX_X = 300.0

VAULT_EMPTY = "Nothing in the vault yet. Your code will put name tags here."
CELL_W = 24.0  # one letter cell (scene_style "letters")
MAX_LETTERS = 16


def _short(text: str, limit: int = 24) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


class VaultStage(QGraphicsView):
    def __init__(self, parent: QWidget | None = None, style: str = "plain") -> None:
        super().__init__(parent)
        self.style = style
        self.letters: dict[str, list[str]] = {}  # object id -> letter cells (for tests)
        self.lights: dict[str, bool] = {}  # object id -> light state (for tests)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setMinimumHeight(220)
        self._scene = QGraphicsScene(self)
        self._scene.setBackgroundBrush(QColor(theme.BG))
        self.setScene(self._scene)
        self._last: dict[str, tuple[str, Any]] = {}
        self.tags: dict[str, str] = {}  # name -> object id (for tests)
        self.boxes: dict[str, str] = {}  # object id -> value text
        self.changed: set[str] = set()
        self.empty_text = VAULT_EMPTY
        self.show_snapshot(None)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        self.fitInView(self._scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def reset(self, empty_text: str = "") -> None:
        """Clear the vault. ``empty_text`` is shown until a snapshot arrives."""
        self._last = {}
        self.empty_text = empty_text or VAULT_EMPTY
        self.show_snapshot(None)

    def show_snapshot(self, snapshot: dict[str, Any] | None) -> None:
        self._scene.clear()
        bindings: dict[str, str] = dict((snapshot or {}).get("bindings", {}))
        objects: dict[str, Any] = dict((snapshot or {}).get("objects", {}))
        current = {n: (oid, objects.get(oid, {}).get("value")) for n, oid in bindings.items()}
        self.changed = (
            {n for n, v in current.items() if self._last.get(n) != v} if self._last else set()
        )
        self._last = current
        self.tags = dict(bindings)
        self.boxes = {}
        self.letters = {}
        self.lights = {}
        widest = BOX_W

        title = self._scene.addSimpleText("Name tags", ui_font(10))
        title.setBrush(QColor(theme.MUTED))
        title.setPos(0, -34)
        title2 = self._scene.addSimpleText("Values in memory", ui_font(10))
        title2.setBrush(QColor(theme.MUTED))
        title2.setPos(BOX_X, -34)

        if not bindings:
            text = (
                self.empty_text
                if snapshot is None
                else "No name tags yet. Printed text is in the Output tab."
            )
            empty = self._scene.addSimpleText(text, ui_font(11))
            empty.setBrush(QColor(theme.MUTED))
            empty.setPos(0, 10)

        # One box per object, in order of first use.
        box_rows: dict[str, int] = {}
        for oid in bindings.values():
            box_rows.setdefault(oid, len(box_rows))
        for oid, row in box_rows.items():
            obj = objects.get(oid, {})
            raw = obj.get("value")
            text = display(raw)
            self.boxes[oid] = text
            as_letters = (
                self.style == "letters" and isinstance(raw, str) and 0 < len(raw) <= MAX_LETTERS
            )
            width = max(BOX_W, 20 + len(raw) * CELL_W) if as_letters else BOX_W
            widest = max(widest, width)
            rect = QRectF(BOX_X, row * ROW, width, BOX_H)
            self._scene.addRect(rect, QPen(QColor(theme.PURPLE), 2), QBrush(QColor(theme.PANEL)))
            if as_letters:
                self._draw_letters(rect, str(raw), oid)
            elif self.style == "lights" and isinstance(raw, bool):
                self._draw_light(rect, raw, oid)
            else:
                value = self._scene.addSimpleText(_short(text), code_font(12))
                value.setBrush(QColor(theme.TEXT))
                value.setPos(rect.x() + 10, rect.y() + 6)
            meta = self._scene.addSimpleText(f"{obj.get('type', '?')} • {oid}", ui_font(8))
            meta.setBrush(QColor(theme.MUTED))
            meta.setPos(rect.x() + 10, rect.y() + 38 if as_letters else rect.y() + 32)

        for row, (name, oid) in enumerate(bindings.items()):
            changed = name in self.changed
            color = QColor(theme.LIME if changed else theme.CYAN)
            rect = QRectF(0, row * ROW + (BOX_H - TAG_H) / 2, TAG_W, TAG_H)
            self._scene.addRect(
                rect, QPen(color, 3 if changed else 2), QBrush(QColor(theme.RAISED))
            )
            label = ("◆ " if changed else "") + _short(name, 12)
            tag = self._scene.addSimpleText(label, code_font(12))
            tag.setBrush(QColor(theme.TEXT))
            tag.setPos(rect.x() + 10, rect.y() + 8)
            start = QPointF(rect.right(), rect.center().y())
            end = QPointF(BOX_X - 4, box_rows[oid] * ROW + BOX_H / 2)
            self._arrow(start, end, color)

        rows = max(len(bindings), len(box_rows), 1)
        self._scene.setSceneRect(QRectF(-20, -50, BOX_X + widest + 40, rows * ROW + 60))
        self._fit()

    def _draw_letters(self, rect: QRectF, text: str, oid: str) -> None:
        """One cell per letter with its index above it, like crates on a tiny belt."""
        self.letters[oid] = list(text)
        for i, letter in enumerate(text):
            cell = QRectF(rect.x() + 10 + i * CELL_W, rect.y() + 12, CELL_W - 3, 24)
            self._scene.addRect(cell, QPen(QColor(theme.CYAN), 1), QBrush(QColor(theme.RAISED)))
            index = self._scene.addSimpleText(str(i), ui_font(7))
            index.setBrush(QColor(theme.MUTED))
            index.setPos(cell.x() + 2, rect.y() + 1)
            glyph = self._scene.addSimpleText("␣" if letter == " " else letter, code_font(12))
            glyph.setBrush(QColor(theme.TEXT))
            glyph.setPos(cell.x() + 5, cell.y() + 2)

    def _draw_light(self, rect: QRectF, on: bool, oid: str) -> None:
        """A gate light: color plus the words ON/OFF and True/False (never color alone)."""
        self.lights[oid] = on
        color = QColor(theme.SUCCESS if on else theme.RAISED)
        self._scene.addEllipse(
            QRectF(rect.x() + 10, rect.y() + 8, 20, 20), QPen(QColor(theme.TEXT), 1), QBrush(color)
        )
        words = self._scene.addSimpleText(("ON   True" if on else "OFF  False"), code_font(12))
        words.setBrush(QColor(theme.TEXT))
        words.setPos(rect.x() + 38, rect.y() + 6)

    def _arrow(self, start: QPointF, end: QPointF, color: QColor) -> None:
        pen = QPen(color, 2)
        self._scene.addLine(start.x(), start.y(), end.x(), end.y(), pen)
        angle = math.atan2(end.y() - start.y(), end.x() - start.x())
        size = 10.0
        p1 = end - QPointF(size * math.cos(angle - 0.4), size * math.sin(angle - 0.4))
        p2 = end - QPointF(size * math.cos(angle + 0.4), size * math.sin(angle + 0.4))
        self._scene.addPolygon(QPolygonF([end, p1, p2]), pen, QBrush(color))
