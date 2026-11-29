"""Machine Forge scene: the call stack, one card per function frame.

Drawn only from recorded snapshots and the step's versioned events (see
snapshot_scene.py and events.py, schema "2"). The main program's names are the top
card; every open function call is a card under its caller with its own local names.
A name whose object id also appears in another card is labeled "shared with ...", so a
list passed into a function is visibly the same list in both frames. On a step with a
``return`` event a token with the value travels from the finished frame back to the
caller; on a step with an ``exception`` event the innermost frame is marked and the
exception path (who called whom) is written out. Deep recursion shows the first and the
newest frames with a line counting the ones in between (the tracer keeps at most 8).

The same scene is the Lab console, the Lab shelves and the Lab toolbox of Zone 4: the
virtual lab files of the snapshot (``files``) are drawn as shelves under the frames, a
file written in this step marked "◆", and imported modules and library functions
(``tools``) are listed on one toolbox line under the main program.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QVariantAnimation
from PySide6.QtGui import QBrush, QColor, QPen

from pyobest.core import theme
from pyobest.engine.sandbox.serialize import display
from pyobest.ui.fonts import code_font, ui_font
from pyobest.ui.stage.snapshot_scene import SnapshotScene, short

CARD_W = 460.0
ROW_H = 22.0
META_X = 250.0  # where the object id and sharing note start in a card row
INDENT = 22.0
MAX_INDENT_LEVELS = 6
RETURN_MS = 450
SHELF_LINES = 4
MAIN = "Main program"


SHARED_TYPES = ("list", "dict", "set")


def _type_of(snapshot: dict[str, Any], oid: str) -> str:
    return str(dict(snapshot.get("objects", {})).get(oid, {}).get("type", ""))


def _is_instance(snapshot: dict[str, Any], oid: str) -> bool:
    value = dict(snapshot.get("objects", {})).get(oid, {}).get("value")
    return isinstance(value, dict) and value.get("t") == "obj"


def _value_text(snapshot: dict[str, Any], oid: str) -> str:
    obj = dict(snapshot.get("objects", {})).get(oid)
    if obj is None:
        return "?"
    return short(display(obj.get("value")), 34)


class CallStackStage(SnapshotScene):
    TITLE = "Machine Forge: call frames"

    def __init__(self, title: str = "", parent: Any = None) -> None:
        self.animate = True
        self._anim: QVariantAnimation | None = None
        if title:
            self.TITLE = title
        super().__init__(parent)

    def _begin(self) -> None:
        if self._anim is not None:
            self._anim.stop()
            self._anim = None
        self.cards: list[tuple[str, dict[str, str]]] = []  # (card title, {name: value})
        self.marked: set[tuple[str, str]] = set()  # (card title, name) changed this step
        self.shared: dict[tuple[str, str], list[str]] = {}  # (card, name) -> other places
        self.new_frame: str | None = None
        self.returned: tuple[str, str] | None = None  # (function, value text)
        self.return_token: Any = None
        self.return_target: QPointF | None = None
        self.error_frame: str | None = None
        self.path: list[str] = []
        self.hidden = 0
        self.tools: list[str] = []
        self.shelves: dict[str, list[str]] = {}  # file name -> the lines drawn
        self.changed_files: set[str] = set()

    def draw(
        self, prev: dict[str, Any] | None, snapshot: dict[str, Any], events: list[dict[str, Any]]
    ) -> None:
        frames = list(snapshot.get("frames", []))
        self.hidden = int(snapshot.get("hidden_frames", 0))
        bindings: dict[str, str] = dict(snapshot.get("bindings", {}))
        places = self._places(bindings, frames)
        changed_globals = {str(e["name"]) for e in events if e.get("kind") == "binding"}
        changed_locals = {
            (str(e["frame_id"]), str(e["name"])) for e in events if e.get("kind") == "local"
        }
        calls = {str(e["frame_id"]) for e in events if e.get("kind") == "call"}
        mutated = {str(e["object_id"]) for e in events if e.get("kind") == "mutation"}
        returns = [e for e in events if e.get("kind") == "return"]
        error = next((e for e in events if e.get("kind") == "exception"), None)

        main_rows = {name: oid for name, oid in bindings.items() if not name.startswith("_")}
        main_status, main_color = "global names", theme.PURPLE
        if error is not None and not frames:
            main_status = f"✖ {error.get('type')} here, line {snapshot.get('line')}"
            main_color = theme.ERROR
            self.error_frame = MAIN
        main_box = self._draw_main(
            main_status,
            main_rows,
            snapshot,
            places,
            {n for n, oid in main_rows.items() if n in changed_globals or oid in mutated},
            main_color,
            events,
        )
        self.tools = [str(t) for t in snapshot.get("tools", [])]
        if self.tools:
            self._text(
                short("Toolbox: " + ", ".join(self.tools), 70),
                14,
                self.y - 6,
                code_font(10),
                theme.ORANGE,
            )
            self.y += 20
        boxes = {"main": main_box}
        for i, frame in enumerate(frames):
            if self.hidden and i == 2:
                self._text(
                    f"…  {self.hidden} more calls are open here (not shown)",
                    INDENT * 2,
                    self.y,
                    ui_font(10),
                    theme.MUTED,
                )
                self.y += 24
            fid = str(frame.get("frame_id"))
            function = str(frame.get("function"))
            depth = int(frame.get("depth", i + 1))
            innermost = i == len(frames) - 1
            if innermost and error is not None:
                status = f"✖ {error.get('type')} here, line {frame.get('line')}"
                color = theme.ERROR
                self.error_frame = function
            elif innermost:
                status = f"running line {frame.get('line')}"
                color = theme.CYAN if fid in calls else theme.LIME
            else:
                status = f"waiting at line {frame.get('line')}"
                color = theme.PURPLE
            if fid in calls:
                status = "◆ new frame · " + status
                self.new_frame = function
            local_rows = {str(k): str(v) for k, v in dict(frame.get("locals", {})).items()}
            marked = {
                n
                for n, oid in local_rows.items()
                if fid in calls or (fid, n) in changed_locals or oid in mutated
            }
            boxes[fid] = self._card(
                f"{function}()",
                status,
                local_rows,
                snapshot,
                places,
                min(depth, MAX_INDENT_LEVELS),
                marked,
                color,
                key=f"{function}() #{depth}",
            )
        if error is not None and frames:
            self.path = [MAIN] + [f"{f.get('function')}()" for f in frames]
            hidden = f" (+{self.hidden} more)" if self.hidden else ""
            text = "Exception path: " + " → ".join(self.path) + hidden
            self._text(short(text, 70), 0, self.y, code_font(10), theme.ERROR)
            self.y += 24
        if returns:
            self._return_token(returns[-1], frames, boxes)
        files = dict(snapshot.get("files", {}))
        if files:
            written = {str(e["name"]) for e in events if e.get("kind") == "file"}
            self._shelves(files, written)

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
        """The main program's card (the object scene draws instances here instead)."""
        return self._card(MAIN, status, rows, snapshot, places, 0, marked, color)

    def _shelves(self, files: dict[str, str], written: set[str]) -> None:
        self._text("Lab shelves (virtual files)", 0, self.y, ui_font(10), theme.MUTED)
        self.y += 22
        for name, text in sorted(files.items()):
            lines = text.splitlines()
            shown = [short(line, 52) for line in lines[:SHELF_LINES]]
            if len(lines) > SHELF_LINES:
                shown.append(f"… {len(lines) - SHELF_LINES} more lines (see the Variables tab)")
            if not lines:
                shown = ["(empty file)"]
            changed = name in written
            if changed:
                self.changed_files.add(name)
            self.shelves[name] = shown
            height = 30 + len(shown) * 18 + 8
            color = theme.LIME if changed else theme.CYAN
            box = self.scene_.addRect(
                QRectF(0, self.y, CARD_W, height),
                QPen(QColor(color), 3 if changed else 1),
                QBrush(QColor(theme.RAISED)),
            )
            box.setZValue(-1)
            mark = "◆ " if changed else ""
            self._text(f"{mark}📄 {name}", 10, self.y + 6, code_font(11), color)
            for i, line in enumerate(shown):
                self._text(line, 16, self.y + 30 + i * 18, code_font(10), theme.TEXT)
            self.y += height + 10
            self.width_used = max(self.width_used, CARD_W)

    # ----- helpers ---------------------------------------------------------------------------
    def _places(
        self, bindings: dict[str, str], frames: list[dict[str, Any]]
    ) -> dict[str, list[str]]:
        """object id -> every 'name' or 'function() name' that points to it."""
        places: dict[str, list[str]] = {}
        for name, oid in bindings.items():
            places.setdefault(oid, []).append(name)
        for frame in frames:
            for name, oid in dict(frame.get("locals", {})).items():
                places.setdefault(str(oid), []).append(f"{frame.get('function')}() {name}")
        return places

    def _card(
        self,
        title: str,
        status: str,
        rows: dict[str, str],
        snapshot: dict[str, Any],
        places: dict[str, list[str]],
        level: int,
        marked: set[str],
        color: str,
        key: str = "",
    ) -> QRectF:
        key = key or title
        x = level * INDENT
        top = self.y
        self._text(title, x + 10, top + 6, code_font(12), theme.TEXT)
        self._text(short(status, 44), x + 170, top + 8, ui_font(10), color)
        values: dict[str, str] = {}
        y = top + 34
        if not rows:
            self._text("(no names yet)", x + 14, y, ui_font(10), theme.MUTED)
        for name, oid in rows.items():
            here = name if title == MAIN else f"{title} {name}"
            # Sharing matters for containers that can change (a list passed into a
            # function); small numbers and text are shared by Python too, which only confuses.
            container = _type_of(snapshot, oid) in SHARED_TYPES or _is_instance(snapshot, oid)
            others = [p for p in places.get(oid, []) if p != here] if container else []
            text = _value_text(snapshot, oid)
            values[name] = text
            mark = "◆ " if name in marked else ""
            if name in marked:
                self.marked.add((key, name))
            shared = ""
            if others:
                self.shared[(key, name)] = others
                shared = "   shared with " + ", ".join(others)
            line = f"{mark}{name} = {text}"
            item = self._text(
                line, x + 14, y, code_font(11), theme.LIME if name in marked else theme.TEXT
            )
            meta = short(f"{oid}{shared}", 46)
            if x + 14 + item.boundingRect().width() + 12 > x + META_X:
                # A long value: the id and sharing note go on their own line under it.
                y += ROW_H - 4
                self._text(meta, x + 40, y + 2, ui_font(9), theme.MUTED)
            else:
                self._text(meta, x + META_X, y + 2, ui_font(9), theme.MUTED)
            y += ROW_H
        height = max(y, top + 34 + ROW_H) - top + 8
        rect = QRectF(x, top, CARD_W, height)
        frame = self.scene_.addRect(rect, QPen(QColor(color), 2), QBrush(QColor(theme.PANEL)))
        frame.setZValue(-1)  # drawn after its rows, so it must sit behind them
        self.cards.append((key, values))
        self.width_used = max(self.width_used, x + CARD_W)
        self.y = top + height + 12
        return rect

    def _return_token(
        self, ret: dict[str, Any], frames: list[dict[str, Any]], boxes: dict[str, QRectF]
    ) -> None:
        function = str(ret.get("function"))
        value = short(display(ret.get("value")), 24)
        self.returned = (function, value)
        caller = boxes.get(str(frames[-1].get("frame_id"))) if frames else boxes["main"]
        caller = caller or boxes["main"]
        text = f"↩ {function}() gave back {value}"
        token = self._text(text, 0, 0, code_font(11), theme.ORANGE)
        width = token.boundingRect().width() + 16
        # It lands just under the caller's card, where the value arrives.
        target = QPointF(caller.left() + 14, caller.bottom() + 4)
        start = QPointF(target.x(), target.y() + 90)  # where the finished frame was
        self.y = max(self.y, target.y() + 40)
        box = self.scene_.addRect(
            QRectF(0, 0, width, 24), QPen(QColor(theme.ORANGE), 2), QBrush(QColor(theme.RAISED))
        )
        box.setZValue(5)
        token.setZValue(6)
        self.return_token = token
        self.return_target = target

        def place(point: QPointF) -> None:
            box.setPos(point)
            token.setPos(point.x() + 8, point.y() + 3)

        if not self.animate:
            place(target)
            return
        place(start)
        anim = QVariantAnimation(self)
        anim.setDuration(RETURN_MS)
        anim.setStartValue(start)
        anim.setEndValue(target)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.valueChanged.connect(place)
        anim.start()
        self._anim = anim

    def finish_animation(self) -> None:
        """Jump a running return animation to its end (used by tests and fast replays)."""
        if self._anim is not None:
            self._anim.setCurrentTime(RETURN_MS)
            self._anim.stop()
