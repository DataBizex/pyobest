"""Cargo Grid scene: lists of lists as rows and columns, tuples as sealed boxes.

Drawn only from recorded snapshots (see snapshot_scene.py). A cell is marked as changed
(lime border and a ◆) when this step's events touched its object and its value differs
from the previous snapshot. Lists of tuples (from zip() or enumerate()) are rows of
sealed boxes. Everything else is listed as text.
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

CELL_W, CELL_H = 74.0, 34.0
MAX_ROWS, MAX_COLS = 8, 10
LEFT = 44.0  # room for row numbers


def _is_scalar(value: Encoded) -> bool:
    return not isinstance(value, list) and tag_of(value) not in ("tuple", "set", "dict")


# Containers named after a color are drawn in that color; the text always stays.
NAMED_COLORS = {
    "red": "#F87171",
    "blue": "#60A5FA",
    "green": "#4ADE80",
    "gold": "#FACC15",
    "yellow": "#FDE047",
    "orange": "#FB923C",
    "purple": "#C084FC",
    "pink": "#F472B6",
    "white": "#F5F3FF",
    "silver": "#CBD5E1",
    "black": "#94A3B8",
}


def _cell_color(text: str) -> str:
    named = NAMED_COLORS.get(text.strip("'\"").lower())
    if named:
        return named
    return theme.CRATE_COLORS[sum(map(ord, text)) % len(theme.CRATE_COLORS)]


class GridStage(SnapshotScene):
    TITLE = "Cargo grid"

    def _begin(self) -> None:
        self.grids: dict[str, list[list[str]]] = {}  # label -> rows of cell texts
        self.sealed: dict[str, list[list[str]]] = {}  # label -> tuples as lists of texts
        self.changed_cells: set[tuple[str, int, int]] = set()

    def draw(
        self, prev: dict[str, Any] | None, snapshot: dict[str, Any], events: list[dict[str, Any]]
    ) -> None:
        _names, touched = changed_objects(events)
        before = dict((prev or {}).get("objects", {}))
        for oid, names, value in groups(snapshot):
            old = before.get(oid, {}).get("value") if oid in touched else None
            rows = items_of(value) if isinstance(value, list) else []
            if rows and all(isinstance(r, list) for r in rows):
                self._grid(label_for(names, oid), names[0], rows, old, oid in touched)
            elif tag_of(value) == "tuple" and all(_is_scalar(v) for v in items_of(value)):
                self._sealed_row(label_for(names, oid), names[0], [value])
            elif rows and all(tag_of(r) == "tuple" for r in rows):
                self._sealed_row(label_for(names, oid), names[0], rows)
            elif isinstance(value, list) and all(_is_scalar(v) for v in rows):
                self._grid(
                    label_for(names, oid),
                    names[0],
                    [value],
                    [old] if old else None,
                    oid in touched,
                    single_row=True,
                )
            else:
                self.add_other(names, value)

    # ----- grids --------------------------------------------------------------------------
    def _grid(
        self,
        label: str,
        name: str,
        rows: list[Encoded],
        old: Encoded,
        touched: bool,
        single_row: bool = False,
    ) -> None:
        self._text(label, 0, self.y, code_font(11), theme.TEXT)
        self.y += 22
        old_rows = items_of(old) if isinstance(old, list) else []
        shown_rows = rows[:MAX_ROWS]
        widest = max((len(items_of(r)) for r in shown_rows), default=0)
        for c in range(min(widest, MAX_COLS)):
            self._text(str(c), LEFT + c * CELL_W + CELL_W / 2 - 4, self.y, ui_font(8), theme.MUTED)
        self.y += 14
        texts: list[list[str]] = []
        for r, row in enumerate(shown_rows):
            if not single_row:
                self._text(str(r), 10, self.y + 9, ui_font(8), theme.MUTED)
            cells = items_of(row)
            old_cells = items_of(old_rows[r]) if r < len(old_rows) else []
            row_texts = []
            for c, cell in enumerate(cells[:MAX_COLS]):
                text = display(cell)
                row_texts.append(text)
                was = display(old_cells[c]) if c < len(old_cells) else None
                # Only an object that already existed can have changed cells; a brand-new
                # grid is not marked cell by cell.
                changed = touched and isinstance(old, list) and was != text
                if changed:
                    self.changed_cells.add((name, r, c))
                self._cell(LEFT + c * CELL_W, self.y, text, changed)
            if len(cells) > MAX_COLS:
                self._text(
                    f"+{len(cells) - MAX_COLS}",
                    LEFT + MAX_COLS * CELL_W + 4,
                    self.y + 9,
                    ui_font(9),
                    theme.MUTED,
                )
            texts.append(row_texts)
            self.width_used = max(self.width_used, LEFT + min(len(cells), MAX_COLS) * CELL_W + 40)
            self.y += CELL_H + 6
        if len(rows) > MAX_ROWS:
            self._text(
                f"{len(rows) - MAX_ROWS} more rows (see the Variables tab)",
                LEFT,
                self.y,
                ui_font(9),
                theme.MUTED,
            )
            self.y += 18
        self.grids[name] = texts
        self.y += 12

    def _cell(self, x: float, y: float, text: str, changed: bool) -> None:
        pen = QPen(QColor(theme.LIME if changed else theme.RAISED), 3 if changed else 1)
        self.scene_.addRect(
            QRectF(x, y, CELL_W - 6, CELL_H), pen, QBrush(QColor(_cell_color(text)))
        )
        shown = ("◆ " if changed else "") + short(text, 8)
        self._text(shown, x + 6, y + 8, code_font(10), theme.BG)

    # ----- tuples ---------------------------------------------------------------------------
    def _sealed_row(self, label: str, name: str, tuples: list[Encoded]) -> None:
        self._text(label, 0, self.y, code_font(11), theme.TEXT)
        self.y += 22
        boxes: list[list[str]] = []
        x = 0.0
        for i, tup in enumerate(tuples[:MAX_COLS]):
            items = [display(v) for v in items_of(tup)]
            boxes.append(items)
            width = 16 + max(len(items), 1) * 62
            if len(tuples) > 1:
                self._text(str(i), x + width / 2 - 4, self.y, ui_font(8), theme.MUTED)
            box = QRectF(x, self.y + 14, width, CELL_H + 18)
            self.scene_.addRect(box, QPen(QColor(theme.PINK), 2), QBrush(QColor(theme.PANEL)))
            self._text("sealed tuple", x + 6, self.y + 16, ui_font(7), theme.PINK)
            for j, text in enumerate(items):
                cell = QRectF(x + 8 + j * 62, self.y + 30, 56, CELL_H - 4)
                self.scene_.addRect(
                    cell, QPen(QColor(theme.RAISED), 1), QBrush(QColor(theme.RAISED))
                )
                self._text(short(text, 7), cell.x() + 4, cell.y() + 6, code_font(10), theme.TEXT)
            x += width + 12
            self.width_used = max(self.width_used, x)
        self.sealed[name] = boxes
        self.y += CELL_H + 46
