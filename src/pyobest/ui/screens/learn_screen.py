"""Learn screen: the list of levels."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QGridLayout, QScrollArea, QVBoxLayout, QWidget

from pyobest.content.loader import all_levels
from pyobest.core import theme
from pyobest.data.progress import MASTERY_LABELS
from pyobest.ui.widgets.common import button, label, panel

# First-release curriculum. Levels without a content file show as "coming soon".
PLANNED = {
    1: "Hello, Pixel",
    2: "Memory Vault",
    3: "Number Forge",
    4: "Text Lab",
    5: "BOSS: Type Glitch",
    6: "Logic Gates",
    7: "Stack the Belt",
    8: "Cargo Train",
    9: "Crate Smasher",
    10: "BOSS: Loop Overlord",
    11: "Stack Master",
    12: "Sealed Boxes",
    13: "Locker Room",
    14: "Locker Scan",
    15: "BOSS: Memory Beast",
    16: "First Machine",
    17: "Machine Settings",
    18: "Private Rooms",
    19: "Quick Tools",
    20: "BOSS: Forge Flood",
    21: "Read the Red",
    22: "Safety Net",
    23: "Lab Notebook",
    24: "Toolbox",
    25: "BOSS: Messy Data",
    26: "Blueprints",
    27: "Robot Brains",
    28: "Robot Teams",
    29: "Test Bench",
    30: "FINAL BOSS: Glitch Prime",
}


class LearnScreen(QWidget):
    open_level = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 20, 24, 20)
        outer.addWidget(label("Learn", "Title"))
        outer.addWidget(
            label(
                "Pick a level. Each one has short cards, a guess, a replay and three challenges.",
                "Muted",
            )
        )
        # The cards scroll, so 15 or more levels never stretch the window.
        cards = QWidget()
        grid = QGridLayout(cards)
        grid.setContentsMargins(0, 0, 8, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(cards)
        outer.addWidget(scroll, 1)
        self.scroll = scroll
        self.level_buttons: dict[str, object] = {}
        self.completed: set[str] = set()
        available = {lv.number: lv for lv in all_levels()}
        self._cards: dict[str, object] = {}
        for i, (number, title) in enumerate(sorted(PLANNED.items())):
            card = panel()
            cl = QVBoxLayout(card)
            cl.setContentsMargins(16, 14, 16, 14)
            level = available.get(number)
            cl.addWidget(label(f"Level {number}", "Muted"))
            cl.addWidget(label(level.title if level else title, "Heading"))
            if level is not None:
                cl.addWidget(label(level.objective))
                status = label("", wrap=False)
                cl.addWidget(status)
                btn = button("Play ▶", primary=True)
                btn.clicked.connect(lambda _=False, lid=level.id: self.open_level.emit(lid))
                cl.addWidget(btn)
                self.level_buttons[level.id] = btn
                self._cards[level.id] = status
            else:
                soon = label("⏳ Coming soon", "Muted")
                cl.addWidget(soon)
            grid.addWidget(card, i // 3, i % 3)

    def set_progress(
        self, level_id: str, completed: bool, solution_viewed: bool, mastery: str
    ) -> None:
        """Completion mark and mastery for one level card (always icon plus words)."""
        status = self._cards.get(level_id)
        if status is None:
            return
        parts = []
        if completed:
            parts.append("✔ Completed" + (" (solution viewed)" if solution_viewed else ""))
        parts.append(MASTERY_LABELS[mastery])
        status.setText("   ".join(parts))  # type: ignore[attr-defined]
        color = theme.SUCCESS if completed else theme.MUTED
        status.setStyleSheet(f"color: {color};")  # type: ignore[attr-defined]

    def status_text(self, level_id: str) -> str:
        status = self._cards.get(level_id)
        return status.text() if status is not None else ""  # type: ignore[attr-defined]
