"""Conveyor-belt stage: crates on a belt, animated only from recorded events.

Every animation ends by snapping the belt to the recorded ``after`` state, so the
picture always matches the variable panel. Any error while building or playing
an animation emits ``failed`` and the lesson continues with the text panel.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QParallelAnimationGroup,
    QPauseAnimation,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSequentialAnimationGroup,
    Qt,
    Signal,
)
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QResizeEvent
from PySide6.QtWidgets import (
    QGraphicsObject,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QStyleOptionGraphicsItem,
    QWidget,
)

from pyobest.core import theme
from pyobest.engine.animator.planner import BeltPlan
from pyobest.engine.sandbox.serialize import display
from pyobest.ui.fonts import code_font, ui_font

SLOT_W = 88.0
CRATE = 68.0
BELT_Y = 0.0
MIN_SLOTS = 6
BASE_MS = 650


def crate_text(value: Any) -> str:
    text = value if isinstance(value, str) else display(value)
    return text if len(text) <= 5 else text[:4] + "…"


def crate_color(text: str) -> str:
    return theme.CRATE_COLORS[sum(map(ord, text)) % len(theme.CRATE_COLORS)]


def slot_pos(index: int) -> QPointF:
    return QPointF(index * SLOT_W, BELT_Y - CRATE / 2 - 6)


class CrateItem(QGraphicsObject):
    def __init__(self, value: Any, index: int) -> None:
        super().__init__()
        self.value = value
        self.text = crate_text(value)
        self.color = QColor(crate_color(self.text))
        self.index = index
        self.highlight = False
        self.setTransformOriginPoint(0, 0)

    def boundingRect(self) -> QRectF:  # noqa: N802
        return QRectF(-CRATE / 2 - 2, -CRATE / 2 - 2, CRATE + 4, CRATE + 4)

    def set_index(self, index: int) -> None:
        self.index = index
        self.update()

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(-CRATE / 2, -CRATE / 2, CRATE, CRATE)
        border = QColor(theme.TEXT) if self.highlight else self.color.darker(160)
        painter.setPen(QPen(border, 3 if self.highlight else 2))
        painter.setBrush(QBrush(self.color))
        painter.drawRoundedRect(rect, 12, 12)
        # Plank lines so a crate reads as a crate.
        painter.setPen(QPen(self.color.darker(125), 1.5))
        painter.drawLine(QPointF(-CRATE / 2 + 8, -8), QPointF(CRATE / 2 - 8, -8))
        # Index pill (text, so color is never the only cue).
        pill = QRectF(-CRATE / 2 + 5, -CRATE / 2 + 5, 26, 16)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(theme.BG)))
        painter.drawRoundedRect(pill, 6, 6)
        painter.setPen(QColor(theme.TEXT))
        painter.setFont(ui_font(8))
        painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, str(self.index))
        # Value label.
        painter.setPen(QColor(theme.BG))
        font = code_font(15 if len(self.text) <= 2 else 11)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(rect.adjusted(0, 14, 0, 0), Qt.AlignmentFlag.AlignCenter, self.text)


class ScannerItem(QGraphicsObject):
    """A cyan scan bar used by remove() while it looks for the value."""

    def boundingRect(self) -> QRectF:  # noqa: N802
        return QRectF(-CRATE / 2 - 6, -CRATE / 2 - 10, CRATE + 12, CRATE + 20)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor(theme.CYAN)
        painter.setPen(QPen(color, 3))
        color.setAlpha(40)
        painter.setBrush(QBrush(color))
        painter.drawRoundedRect(self.boundingRect().adjusted(2, 2, -2, -2), 14, 14)


class BeltStage(QGraphicsView):
    animation_finished = Signal()
    failed = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMinimumHeight(220)
        self._scene = QGraphicsScene(self)
        self._scene.setBackgroundBrush(QColor(theme.BG))
        self.setScene(self._scene)
        self.crates: list[CrateItem] = []
        self._static: list[Any] = []
        self._group: QAbstractAnimation | None = None
        self._pending_after: tuple[list[Any] | None, str | None] | None = None
        self._then: BeltPlan | None = None
        self.speed = 1.0
        self.values: list[Any] | None = []
        self._label = QGraphicsSimpleTextItem()
        self._label.setFont(code_font(13))
        self._label.setBrush(QColor(theme.WARNING))
        self._caption = QGraphicsSimpleTextItem()
        self._caption.setFont(ui_font(11))
        self._caption.setBrush(QColor(theme.CYAN))
        self._scene.addItem(self._label)
        self._scene.addItem(self._caption)
        self._label.setZValue(5)
        self._caption.setZValue(5)
        self.set_state([])

    # ----- layout -----------------------------------------------------------------
    def _slots(self, count: int) -> int:
        return max(MIN_SLOTS, count)

    def _draw_belt(self, count: int) -> None:
        for item in self._static:
            self._scene.removeItem(item)
        self._static = []
        slots = self._slots(count)
        left = -SLOT_W / 2 - 10
        width = slots * SLOT_W + 20
        belt = self._scene.addRect(
            QRectF(left, BELT_Y - 4, width, 22),
            QPen(QColor(theme.RAISED), 2),
            QBrush(QColor(theme.PANEL)),
        )
        self._static.append(belt)
        roller_pen = QPen(QColor(theme.MUTED), 1.5)
        for i in range(int(width // 28) + 1):
            r = self._scene.addEllipse(
                QRectF(left + 6 + i * 28, BELT_Y + 1, 12, 12), roller_pen, QBrush(QColor(theme.BG))
            )
            self._static.append(r)
        self._scene.setSceneRect(QRectF(left - 30, -190, width + 60, 250))
        self._label.setPos(left + 10, BELT_Y - 150)
        self._caption.setPos(left + 10, -180)
        self._fit()

    def _fit(self) -> None:
        self.fitInView(self._scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit()

    # ----- instant state -------------------------------------------------------------
    def set_state(self, values: list[Any] | None, label: str | None = None) -> None:
        self.stop()
        for crate in self.crates:
            self._scene.removeItem(crate)
        self.crates = []
        self.values = list(values) if isinstance(values, list) else None
        items = self.values or []
        self._draw_belt(len(items))
        for i, value in enumerate(items):
            crate = CrateItem(value, i)
            crate.setPos(slot_pos(i))
            self._scene.addItem(crate)
            self.crates.append(crate)
        self._label.setText(label or ("" if values is not None else "(no list)"))

    def set_caption(self, text: str) -> None:
        self._caption.setText(text)

    # ----- animation -------------------------------------------------------------------
    @property
    def animating(self) -> bool:
        return self._group is not None

    def stop(self) -> None:
        group = self._group
        if group is not None:
            self._group = None
            self._then = None
            group.stop()
            pending = self._pending_after
            self._pending_after = None
            if pending is not None:
                self.set_state(*pending)

    def _ms(self, factor: float) -> int:
        return max(30, int(BASE_MS * factor / max(self.speed, 0.1)))

    def play(self, plan: BeltPlan) -> None:
        """Animate one planned change. Always ends in the recorded state."""
        self.stop()
        try:
            group = self._build(plan)
        except Exception as exc:  # noqa: BLE001 - fallback never blocks the lesson
            self.set_state(plan.after, plan.label)
            self.failed.emit(f"{type(exc).__name__}: {exc}")
            self.animation_finished.emit()
            return
        self._pending_after = (plan.after, plan.label)
        self._then = plan.then
        self._group = group
        group.finished.connect(self._on_group_finished)
        group.start()

    def _on_group_finished(self) -> None:
        if self._group is None:
            return
        self._group = None
        pending = self._pending_after
        self._pending_after = None
        then = self._then
        self._then = None
        if pending is not None:
            self.set_state(*pending)
        if then is not None:
            self.play(then)
            return
        self.animation_finished.emit()

    def _anim(
        self,
        target: QGraphicsObject,
        prop: bytes,
        end: Any,
        ms: int,
        curve: QEasingCurve.Type = QEasingCurve.Type.OutCubic,
    ) -> QPropertyAnimation:
        anim = QPropertyAnimation(target, prop, self)
        anim.setDuration(ms)
        anim.setEndValue(end)
        anim.setEasingCurve(curve)
        return anim

    def _build(self, plan: BeltPlan) -> QAbstractAnimation:
        before = plan.before or []
        if len(before) != len(self.crates):
            # The picture is out of sync: rebuild from the recorded "before" state.
            self.set_state(plan.before)
        after = plan.after or []
        self._draw_belt(max(len(before), len(after)))
        seq = QSequentialAnimationGroup(self)
        caption = plan.operation.replace("+rebind", "")
        if plan.operation == "pop":
            caption = f"pop() gave back {display(plan.return_value)}"
        elif plan.operation not in ("create", "rebind"):
            caption = f"{caption}()"
        else:
            caption = ""
        self.set_caption(caption)

        if plan.fade_all:
            fade = QParallelAnimationGroup(self)
            for crate in self.crates:
                fade.addAnimation(self._anim(crate, b"opacity", 0.0, self._ms(0.5)))
            seq.addAnimation(fade)
            seq.addAnimation(QPauseAnimation(self._ms(0.1), self))
            return seq

        # Phase 1: crates leave.
        leaving = QParallelAnimationGroup(self)
        for index, style in plan.leaving:
            if not 0 <= index < len(self.crates):
                continue
            crate = self.crates[index]
            leaving.addAnimation(self._leave(crate, index, style, len(plan.leaving)))
        if leaving.animationCount():
            seq.addAnimation(leaving)

        # Phase 2: remaining crates move (gap closes / opens, reorder).
        moving = QParallelAnimationGroup(self)
        reorder = plan.operation in ("reverse", "sort", "reorder")
        for old, new in plan.moves:
            if not 0 <= old < len(self.crates) or old == new:
                continue
            crate = self.crates[old]
            anim = self._anim(
                crate,
                b"pos",
                slot_pos(new),
                self._ms(0.7 if reorder else 0.45),
                QEasingCurve.Type.InOutCubic,
            )
            if reorder:
                lift = -40.0 if (old + new) % 2 == 0 else -80.0
                start = crate.pos()
                mid = (start + slot_pos(new)) / 2
                anim.setKeyValueAt(0.5, QPointF(mid.x(), mid.y() + lift))
            moving.addAnimation(anim)
        if moving.animationCount():
            seq.addAnimation(moving)

        # Phase 3: new crates arrive.
        entering = QParallelAnimationGroup(self)
        for n, (index, style) in enumerate(plan.entering):
            if not 0 <= index < len(after):
                continue
            crate = CrateItem(after[index], index)
            self._scene.addItem(crate)
            self.crates.append(crate)
            target = slot_pos(index)
            if style == "drop":
                crate.setPos(target.x(), target.y() - 150)
                crate.setOpacity(0.0)
                drop = QSequentialAnimationGroup(self)
                drop.addAnimation(QPauseAnimation(self._ms(0.12) * n, self))
                both = QParallelAnimationGroup(self)
                both.addAnimation(
                    self._anim(crate, b"pos", target, self._ms(0.8), QEasingCurve.Type.OutBounce)
                )
                both.addAnimation(self._anim(crate, b"opacity", 1.0, self._ms(0.2)))
                drop.addAnimation(both)
                entering.addAnimation(drop)
            else:
                crate.setPos(target)
                crate.setOpacity(0.0)
                entering.addAnimation(self._anim(crate, b"opacity", 1.0, self._ms(0.5)))
        if entering.animationCount():
            seq.addAnimation(entering)

        if plan.label:
            self._label.setText(plan.label)
        seq.addAnimation(QPauseAnimation(self._ms(0.15), self))
        return seq

    def _leave(self, crate: CrateItem, index: int, style: str, total: int) -> QAbstractAnimation:
        if style == "burst":
            seq = QSequentialAnimationGroup(self)
            up = crate.pos() + QPointF(0, -55)
            seq.addAnimation(self._anim(crate, b"pos", up, self._ms(0.35)))
            burst = QParallelAnimationGroup(self)
            burst.addAnimation(self._anim(crate, b"scale", 1.7, self._ms(0.3)))
            burst.addAnimation(self._anim(crate, b"opacity", 0.0, self._ms(0.3)))
            seq.addAnimation(burst)
            return seq
        if style == "scan_fade":
            scanner = ScannerItem()
            scanner.setPos(slot_pos(0))
            scanner.setZValue(3)
            self._scene.addItem(scanner)
            self._static.append(scanner)
            seq = QSequentialAnimationGroup(self)
            seq.addAnimation(
                self._anim(
                    scanner,
                    b"pos",
                    slot_pos(index),
                    self._ms(0.25 * (index + 1)),
                    QEasingCurve.Type.Linear,
                )
            )
            fade = QParallelAnimationGroup(self)
            fade.addAnimation(self._anim(crate, b"opacity", 0.0, self._ms(0.4)))
            fade.addAnimation(self._anim(scanner, b"opacity", 0.0, self._ms(0.4)))
            seq.addAnimation(fade)
            return seq
        if style == "slide_off":
            seq = QSequentialAnimationGroup(self)
            seq.addAnimation(QPauseAnimation(self._ms(0.08) * (total - 1 - index) + 1, self))
            off = QParallelAnimationGroup(self)
            end = QPointF(self._scene.sceneRect().right() + SLOT_W, crate.pos().y())
            off.addAnimation(
                self._anim(crate, b"pos", end, self._ms(0.7), QEasingCurve.Type.InCubic)
            )
            off.addAnimation(self._anim(crate, b"opacity", 0.0, self._ms(0.7)))
            seq.addAnimation(off)
            return seq
        return self._anim(crate, b"opacity", 0.0, self._ms(0.45))
