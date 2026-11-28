"""Learn screen: the list of levels."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QGridLayout, QVBoxLayout, QWidget

from pyobest.content.loader import all_levels
from pyobest.core import theme
from pyobest.ui.widgets.common import button, label, panel

# First-release curriculum. Levels without a content file show as "coming soon".
PLANNED = {
    1: "Hello, Pixel",
    2: "Memory Vault",
    3: "Number Forge",
    4: "Text Tools",
    5: "Decision Gate",
    6: "Loop Line",
    7: "Stack the Belt",
    8: "Cargo Train",
    9: "Crate Smasher",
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
        grid = QGridLayout()
        outer.addLayout(grid)
        outer.addStretch(1)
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

    def clear_marks(self) -> None:
        for status in self._cards.values():
            status.setText("")  # type: ignore[attr-defined]
            status.setStyleSheet("")  # type: ignore[attr-defined]

    def mark_completed(self, level_id: str, solution_viewed: bool = False) -> None:
        status = self._cards.get(level_id)
        if status is None:
            return
        text = "✔ Completed" + (" (solution viewed)" if solution_viewed else "")
        status.setText(text)  # type: ignore[attr-defined]
        status.setStyleSheet(f"color: {theme.SUCCESS};")  # type: ignore[attr-defined]
