"""Keyboard shortcuts. One table feeds both the key bindings and the help overlay."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pyobest.ui.widgets.common import button, label


@dataclass(frozen=True)
class Shortcut:
    action: str  # name of the workspace action, "" for help-only rows
    keys: tuple[str, ...]
    text: str


# Code editor and replay (active while a level's workspace is on screen).
WORKSPACE_SHORTCUTS = (
    Shortcut("run", ("Ctrl+Return", "F5"), "Run your code"),
    Shortcut("step", ("Alt+Right",), "Replay: step forward"),
    Shortcut("back", ("Alt+Left",), "Replay: step back"),
    Shortcut("play", ("Alt+P",), "Replay: play or pause"),
    Shortcut("skip", ("Alt+Down",), "Replay: skip to the next change"),
    Shortcut("hint", ("Ctrl+H",), "Ask Byte for a hint"),
    Shortcut("next", ("Ctrl+Shift+Return",), "Next challenge (when it is unlocked)"),
)

GENERAL_SHORTCUTS = (
    Shortcut("", ("F1", "?"), "Show this list of shortcuts"),
    Shortcut("", ("Ctrl+Tab",), "Leave the code editor (Tab there adds spaces)"),
    Shortcut("", ("Tab", "Shift+Tab"), "Move between buttons and fields"),
    Shortcut("", ("Space", "Enter"), "Press the focused button"),
    Shortcut("", ("Esc",), "Close a dialog"),
)


def bind(widget: QWidget, actions: dict[str, object]) -> list[QShortcut]:
    """Create the workspace shortcuts on ``widget``; ``actions`` maps names to callables."""
    made = []
    for sc in WORKSPACE_SHORTCUTS:
        slot = actions.get(sc.action)
        if slot is None:
            continue
        for keys in sc.keys:
            shortcut = QShortcut(QKeySequence(keys), widget)
            # Window-wide, but only while the workspace is on screen (Qt ignores
            # shortcuts on hidden widgets), so it works wherever the focus is.
            shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
            shortcut.activated.connect(slot)  # type: ignore[arg-type]
            made.append(shortcut)
    return made


def _display(keys: tuple[str, ...]) -> str:
    return "  or  ".join(k.replace("Return", "Enter") for k in keys)


class ShortcutsDialog(QDialog):
    """The shortcut help overlay (F1 or ?)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Keyboard shortcuts")
        self.resize(560, 480)
        layout = QVBoxLayout(self)
        layout.addWidget(label("Keyboard shortcuts", "Title"))
        rows = list(WORKSPACE_SHORTCUTS) + list(GENERAL_SHORTCUTS)
        self.table = QTableWidget(len(rows), 2)
        self.table.setHorizontalHeaderLabels(["Keys", "What it does"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for r, sc in enumerate(rows):
            self.table.setItem(r, 0, QTableWidgetItem(_display(sc.keys)))
            self.table.setItem(r, 1, QTableWidgetItem(sc.text))
        layout.addWidget(self.table, 1)
        close = button("Close", primary=True)
        close.clicked.connect(self.close)
        layout.addWidget(close, 0, Qt.AlignmentFlag.AlignRight)
        close.setDefault(True)

    def rows(self) -> list[tuple[str, str]]:
        return [
            (self.table.item(r, 0).text(), self.table.item(r, 1).text())
            for r in range(self.table.rowCount())
        ]
