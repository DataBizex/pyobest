"""Small shared widgets."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pyobest.core import theme
from pyobest.engine.sandbox.serialize import display

SPEAKER_COLORS = {"Pixel": theme.CYAN, "Byte": theme.LIME, "Glitch": theme.PINK}
SPEAKER_ROLES = {"Pixel": "you", "Byte": "teacher", "Glitch": "villain"}


def panel(parent: QWidget | None = None) -> QFrame:
    frame = QFrame(parent)
    frame.setObjectName("Panel")
    return frame


def label(text: str, kind: str = "", wrap: bool = True) -> QLabel:
    lab = QLabel(text)
    if kind:
        lab.setObjectName(kind)
    lab.setWordWrap(wrap)
    lab.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return lab


def button(text: str, primary: bool = False, tooltip: str = "") -> QPushButton:
    btn = QPushButton(text)
    if primary:
        btn.setObjectName("Primary")
    if tooltip:
        btn.setToolTip(tooltip)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    return btn


class Header(QFrame):
    """Topic, goal and mastery on the left; XP and coins on the right."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        row = QHBoxLayout(self)
        row.setContentsMargins(16, 10, 16, 10)
        left = QVBoxLayout()
        self.topic = label("", "Heading")
        self.goal = label("", "Muted")
        self.mastery = label("", "Muted")
        left.addWidget(self.topic)
        left.addWidget(self.goal)
        left.addWidget(self.mastery)
        row.addLayout(left, 1)
        self.xp = label("★ 0 XP", wrap=False)
        self.xp.setStyleSheet(f"color: {theme.WARNING}; font-weight: 600;")
        self.coins = label("● 0 coins", wrap=False)
        self.coins.setStyleSheet(f"color: {theme.ORANGE}; font-weight: 600;")
        row.addWidget(self.xp, 0, Qt.AlignmentFlag.AlignTop)
        row.addSpacing(12)
        row.addWidget(self.coins, 0, Qt.AlignmentFlag.AlignTop)

    def set_level(self, topic: str, goal: str, mastery: str) -> None:
        self.topic.setText(topic)
        self.goal.setText(f"Goal: {goal}")
        self.mastery.setText(mastery)

    def set_score(self, xp: int, coins: int) -> None:
        self.xp.setText(f"★ {xp} XP")
        self.coins.setText(f"● {coins} coins")


class FeedbackBanner(QLabel):
    """Status message: color is always paired with an icon and a word."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWordWrap(True)
        self.status = ""
        self.hide()

    def show_status(self, status: str, text: str) -> None:
        color, icon, word = theme.STATUS[status]
        self.status = status
        self.setText(f"{icon}  {word}: {text}")
        self.setStyleSheet(
            f"background: {theme.PANEL}; color: {theme.TEXT}; border: 2px solid {color};"
            f" border-left: 8px solid {color}; border-radius: 8px; padding: 8px 12px;"
        )
        self.show()

    def clear_status(self) -> None:
        self.status = ""
        self.setText("")
        self.hide()


class SpeakerLine(QFrame):
    """One line of story: a colored badge with the robot's initial, then text."""

    def __init__(self, speaker: str, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 4, 0, 4)
        color = SPEAKER_COLORS.get(speaker, theme.PURPLE)
        badge = QLabel(speaker[0])
        badge.setFixedSize(40, 40)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(
            f"background: {color}; color: {theme.BG}; border-radius: 20px;"
            " font-size: 16pt; font-weight: 700;"
        )
        row.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
        role = SPEAKER_ROLES.get(speaker, "")
        self._head = (
            f"<b style='color:{color}'>{speaker}</b> "
            f"<span style='color:{theme.MUTED}'>({role})</span><br>"
        )
        self.body = label("")
        self.body.setTextFormat(Qt.TextFormat.RichText)
        row.addWidget(self.body, 1)
        self.set_text(text)

    def set_text(self, text: str) -> None:
        self.text = text
        self.body.setText(self._head + text)


class VariablesTable(QTableWidget):
    """Name, type, value and object ID. This text panel is the source of truth."""

    COLUMNS = ("Name", "Type", "Value", "Object ID")

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(0, len(self.COLUMNS), parent)
        self.setHorizontalHeaderLabels(list(self.COLUMNS))
        self.verticalHeader().hide()
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self._last: dict[str, tuple[str, str]] = {}

    def show_snapshot(self, snapshot: dict[str, Any] | None) -> None:
        bindings = dict((snapshot or {}).get("bindings", {}))
        objects = (snapshot or {}).get("objects", {})
        # Local names of open function calls get rows like "double() › x".
        for frame in (snapshot or {}).get("frames", []):
            for local, oid in dict(frame.get("locals", {})).items():
                bindings[f"{frame.get('function')}() › {local}"] = oid
        hidden = int((snapshot or {}).get("hidden_frames", 0))
        files = dict((snapshot or {}).get("files", {}))
        self.setRowCount(len(bindings) + (1 if hidden else 0) + len(files))
        # Virtual lab files: their whole text, so the text panel shows everything a scene does.
        for i, (fname, text) in enumerate(sorted(files.items())):
            cells = (f"📄 {fname}", "lab file", repr(text), "")
            for col, cell in enumerate(cells):
                item = QTableWidgetItem(cell)
                if col == 2:
                    item.setToolTip(text)
                self.setItem(len(bindings) + (1 if hidden else 0) + i, col, item)
        if hidden:
            note = ("…", "", f"{hidden} more open calls not shown", "")
            for col, text in enumerate(note):
                self.setItem(len(bindings), col, QTableWidgetItem(text))
        current: dict[str, tuple[str, str]] = {}
        shared = {oid for oid in bindings.values() if list(bindings.values()).count(oid) > 1}
        for row, (name, oid) in enumerate(bindings.items()):
            obj = objects.get(oid, {})
            value_text = display(obj.get("value"))
            current[name] = (oid, value_text)
            changed = self._last.get(name) != (oid, value_text) and bool(self._last)
            name_text = f"◆ {name}" if changed else name
            id_text = f"{oid}  (shared)" if oid in shared else oid
            cells = (name_text, obj.get("type", "?"), value_text, id_text)
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if changed:
                    item.setForeground(QColor(theme.LIME))
                    item.setToolTip("Changed in this step")
                self.setItem(row, col, item)
        self._last = current

    def reset(self) -> None:
        self._last = {}
        self.setRowCount(0)

    def rows(self) -> list[tuple[str, ...]]:
        out = []
        for r in range(self.rowCount()):
            out.append(tuple(self.item(r, c).text() for c in range(self.columnCount())))
        return out


class ReplayControls(QWidget):
    back = Signal()
    play_pause = Signal()
    step = Signal()
    skip = Signal()
    speed_changed = Signal(float)

    SPEEDS = (0.5, 1.0, 1.5, 2.0, 3.0)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.back_btn = button("◀ Back", tooltip="Go back one step")
        self.play_btn = button("▶ Play", tooltip="Play or pause the replay")
        self.step_btn = button("Step ▶", tooltip="Show the next step")
        self.skip_btn = button("Skip to changes ⏩", tooltip="Jump to the next change")
        self.speed = QComboBox()
        for s in self.SPEEDS:
            self.speed.addItem(f"{s:g}x", s)
        self.speed.setCurrentIndex(1)
        self.speed.setToolTip("Replay speed")
        self.position = label("Step 0 of 0", "Muted", wrap=False)
        for w in (self.back_btn, self.play_btn, self.step_btn, self.skip_btn):
            row.addWidget(w)
        row.addWidget(QLabel("Speed:"))
        row.addWidget(self.speed)
        row.addStretch(1)
        row.addWidget(self.position)
        self.back_btn.clicked.connect(self.back)
        self.play_btn.clicked.connect(self.play_pause)
        self.step_btn.clicked.connect(self.step)
        self.skip_btn.clicked.connect(self.skip)
        self.speed.currentIndexChanged.connect(
            lambda i: self.speed_changed.emit(float(self.speed.itemData(i)))
        )

    def set_playing(self, playing: bool) -> None:
        self.play_btn.setText("❚❚ Pause" if playing else "▶ Play")

    def set_position(self, index: int, total: int, line: int | None) -> None:
        where = f" • line {line}" if line else ""
        self.position.setText(f"Step {index} of {total}{where}")
