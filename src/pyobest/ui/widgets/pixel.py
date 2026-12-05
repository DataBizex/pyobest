"""Pixel, the player's robot, drawn with QPainter. One form per rank (0 to 6).

Every form keeps the same base (a square head with two round eyes on a box body) and
adds one part per rank, so the robot visibly grows with the learner: an antenna, arms,
a chest light, shoulder plates, boosters and finally a star. Colors come from the theme;
the rank title is always shown next to the drawing, so color is never the only cue.
"""

from __future__ import annotations

import math

from PySide6.QtCore import Property, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPaintEvent, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from pyobest.core import theme

MAX_FORM = 6


class PixelWidget(QWidget):
    """Draws Pixel in a 100 x 100 box scaled to the widget."""

    def __init__(self, form: int = 0, size: int = 120, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._form = 0
        self._scale = 1.0  # for the rank-up pop (see ui/widgets/rank_up.py)
        self._size = size
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.set_form(form)

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt override
        return QSize(self._size, self._size)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt override
        return self.sizeHint()

    @property
    def form(self) -> int:
        return self._form

    def set_form(self, form: int) -> None:
        self._form = max(0, min(MAX_FORM, form))
        self.setAccessibleName(f"Pixel the robot, form {self._form + 1} of {MAX_FORM + 1}")
        self.update()

    def _get_scale(self) -> float:
        return self._scale

    def _set_scale(self, value: float) -> None:
        self._scale = value
        self.update()

    scale = Property(float, _get_scale, _set_scale)

    # ----- drawing -------------------------------------------------------------------------
    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt override
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height())
        p.translate(self.width() / 2, self.height() / 2)
        p.scale(side / 100 * self._scale, side / 100 * self._scale)
        p.translate(-50, -50)
        self.draw(p, self._form)
        p.end()

    @staticmethod
    def draw(p: QPainter, form: int) -> None:
        outline = QPen(QColor(theme.TEXT), 1.6)
        purple, cyan, lime = QColor(theme.PURPLE), QColor(theme.CYAN), QColor(theme.LIME)
        pink, orange, star = QColor(theme.PINK), QColor(theme.ORANGE), QColor(theme.WARNING)
        panel = QColor(theme.RAISED)

        if form >= 6:  # a soft ring behind the top rank
            glow = QColor(theme.WARNING)
            glow.setAlpha(60)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glow)
            p.drawEllipse(QPointF(50, 52), 46, 46)
        if form >= 5:  # boosters with small flames
            p.setPen(outline)
            p.setBrush(panel)
            p.drawRoundedRect(QRectF(22, 60, 8, 18), 3, 3)
            p.drawRoundedRect(QRectF(70, 60, 8, 18), 3, 3)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(orange)
            for x in (26, 74):
                p.drawPolygon(QPolygonF([QPointF(x - 3, 78), QPointF(x + 3, 78), QPointF(x, 86)]))
        if form >= 2:  # arms
            p.setPen(outline)
            p.setBrush(lime if form >= 4 else purple)
            p.drawRoundedRect(QRectF(16, 56, 9, 20), 4, 4)
            p.drawRoundedRect(QRectF(75, 56, 9, 20), 4, 4)

        # Legs and feet.
        p.setPen(outline)
        p.setBrush(panel)
        p.drawRoundedRect(QRectF(36, 84, 10, 8), 2, 2)
        p.drawRoundedRect(QRectF(54, 84, 10, 8), 2, 2)
        # Body.
        p.setBrush(purple)
        p.drawRoundedRect(QRectF(28, 52, 44, 34), 8, 8)
        if form >= 4:  # shoulder plates
            p.setBrush(lime)
            p.drawRoundedRect(QRectF(24, 50, 14, 8), 4, 4)
            p.drawRoundedRect(QRectF(62, 50, 14, 8), 4, 4)
        if form >= 3:  # chest light with a bright core
            p.setBrush(orange)
            p.drawEllipse(QPointF(50, 68), 6, 6)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.WARNING))
            p.drawEllipse(QPointF(50, 68), 2.5, 2.5)
            p.setPen(outline)

        # Antenna.
        if form >= 1:
            p.drawLine(QPointF(50, 22), QPointF(50, 11))
            p.setBrush(pink)
            p.drawEllipse(QPointF(50, 9), 4, 4)
        # Head.
        p.setBrush(panel)
        p.drawRoundedRect(QRectF(27, 20, 46, 34), 9, 9)
        if form >= 3:  # visor band
            visor = QColor(theme.CYAN)
            visor.setAlpha(70)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(visor)
            p.drawRoundedRect(QRectF(31, 30, 38, 13), 6, 6)
            p.setPen(outline)
        # Eyes and mouth.
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(cyan)
        p.drawEllipse(QPointF(41, 36), 4.5, 4.5)
        p.drawEllipse(QPointF(59, 36), 4.5, 4.5)
        p.setPen(QPen(lime, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        mouth = QPainterPath(QPointF(43, 46))
        mouth.quadTo(QPointF(50, 50 if form >= 2 else 47), QPointF(57, 46))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(mouth)

        if form >= 6:  # a star above the antenna
            p.setPen(QPen(QColor(theme.TEXT), 1.0))
            p.setBrush(star)
            points = []
            for i in range(10):
                r = 7 if i % 2 == 0 else 3
                a = -math.pi / 2 + i * math.pi / 5
                points.append(QPointF(70 + r * math.cos(a), 12 + r * math.sin(a)))
            p.drawPolygon(QPolygonF(points))
