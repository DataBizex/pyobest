"""First launch: a short welcome from Byte, an optional nickname, then Level 1 (or the
optional starting-point check for learners who know some Python already)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from pyobest.ui.widgets.common import SpeakerLine, button, label, panel

CARDS = (
    (
        "Welcome to Pyobest",
        "Hi, I am Byte, your teacher robot. Here you write real Python. When you press "
        "Run, the stage shows what your code does, one step at a time.",
    ),
    (
        "Help is free",
        "Stuck? Ask me for a hint at any time. Hints never cost XP, and wrong answers are "
        "part of learning. Your code runs on its own with time and memory limits, so a "
        "mistake simply stops the run.",
    ),
    (
        "What should we call you?",
        "Pick a nickname if you like. It stays on this computer. You can also leave it empty.",
    ),
)


class WelcomeScreen(QWidget):
    # nickname ("" when none), start Level 1?
    finished = Signal(str, bool)
    check_requested = Signal(str)  # nickname; open the starting-point check

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.index = 0
        outer = QVBoxLayout(self)
        outer.setContentsMargins(48, 40, 48, 40)
        outer.addStretch(1)
        card = panel()
        card.setMaximumWidth(720)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(28, 22, 28, 22)
        self.count = label("", "Muted")
        self.title = label("", "Title")
        self.line = SpeakerLine("Byte", "")
        self.nickname = QLineEdit()
        self.nickname.setMaxLength(40)
        self.nickname.setPlaceholderText("Nickname (optional)")
        self.nickname.setAccessibleName("Nickname (optional)")
        cl.addWidget(self.count)
        cl.addWidget(self.title)
        cl.addWidget(self.line)
        cl.addWidget(self.nickname)
        row = QHBoxLayout()
        self.skip_btn = button(
            "Skip intro", tooltip="Go to the home screen. This intro won't show again."
        )
        self.back_btn = button("◀ Back")
        self.next_btn = button("Next ▶", primary=True)
        self.check_btn = button(
            "I know some Python: quick check",
            tooltip="A few short questions. Do well and you can start further along.",
        )
        row.addWidget(self.skip_btn)
        row.addStretch(1)
        row.addWidget(self.back_btn)
        row.addWidget(self.check_btn)
        row.addWidget(self.next_btn)
        cl.addLayout(row)
        outer.addWidget(card, 0, Qt.AlignmentFlag.AlignHCenter)
        outer.addStretch(2)
        self.skip_btn.clicked.connect(
            lambda: self.finished.emit(self.nickname.text().strip(), False)
        )
        self.back_btn.clicked.connect(lambda: self.show_card(self.index - 1))
        self.next_btn.clicked.connect(self._next)
        self.check_btn.clicked.connect(
            lambda: self.check_requested.emit(self.nickname.text().strip())
        )
        self.nickname.returnPressed.connect(self._next)
        self.show_card(0)

    def show_card(self, index: int) -> None:
        self.index = max(0, min(index, len(CARDS) - 1))
        title, text = CARDS[self.index]
        last = self.index == len(CARDS) - 1
        self.count.setText(f"{self.index + 1} of {len(CARDS)}")
        self.title.setText(title)
        self.line.set_text(text)
        self.nickname.setVisible(last)
        self.check_btn.setVisible(last)
        self.back_btn.setEnabled(self.index > 0)
        self.next_btn.setText("Start Level 1 ▶" if last else "Next ▶")
        (self.nickname if last else self.next_btn).setFocus()

    def _next(self) -> None:
        if self.index < len(CARDS) - 1:
            self.show_card(self.index + 1)
        else:
            self.finished.emit(self.nickname.text().strip(), True)
