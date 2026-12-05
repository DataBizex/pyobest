"""Home: Pixel in its current form, the rank, where to continue and the review box."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from pyobest.services.ranks import Rank, progress_line
from pyobest.ui.widgets.common import SpeakerLine, button, label, panel
from pyobest.ui.widgets.pixel import PixelWidget


class HomeScreen(QWidget):
    continue_clicked = Signal()
    review_clicked = Signal()
    learn_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.addWidget(label("Welcome to Pyobest", "Title"))
        layout.addWidget(
            label(
                "Learn Python by writing real code. Every change to your "
                "variables is replayed on the stage.",
                "Muted",
            )
        )

        top = QHBoxLayout()
        rank_box = panel()
        rl = QHBoxLayout(rank_box)
        rl.setContentsMargins(16, 12, 16, 12)
        self.pixel = PixelWidget(0, 132)
        rl.addWidget(self.pixel, 0, Qt.AlignmentFlag.AlignTop)
        info = QVBoxLayout()
        self.rank_kicker = label("Your rank", "Muted")
        self.rank_title = label("", "Heading")
        self.rank_text = label("")
        self.rank_progress = label("", "Muted")
        info.addWidget(self.rank_kicker)
        info.addWidget(self.rank_title)
        info.addWidget(self.rank_text)
        info.addWidget(self.rank_progress)
        info.addStretch(1)
        self.continue_btn = button("Start learning ▶", primary=True)
        info.addWidget(self.continue_btn, 0, Qt.AlignmentFlag.AlignLeft)
        rl.addLayout(info, 1)
        top.addWidget(rank_box, 3)

        review_box = panel()
        vl = QVBoxLayout(review_box)
        vl.setContentsMargins(16, 12, 16, 12)
        vl.addWidget(label("↻ Review", "Heading"))
        self.review_text = label("")
        vl.addWidget(self.review_text)
        vl.addStretch(1)
        self.review_btn = button("Start review ▶", primary=True)
        vl.addWidget(self.review_btn, 0, Qt.AlignmentFlag.AlignLeft)
        top.addWidget(review_box, 2)
        layout.addLayout(top)

        layout.addWidget(
            SpeakerLine("Pixel", "Hi! I am Pixel, your robot. I run the code you write.")
        )
        layout.addWidget(
            SpeakerLine(
                "Byte",
                "I am Byte. I give hints whenever you want them. Hints never cost you anything.",
            )
        )
        layout.addWidget(
            SpeakerLine("Glitch", "And I am Glitch. I hide bugs in your code. Heh heh.")
        )
        self.levels_btn = button("All levels")
        layout.addWidget(self.levels_btn, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)
        self.continue_btn.clicked.connect(self.continue_clicked)
        self.review_btn.clicked.connect(self.review_clicked)
        self.levels_btn.clicked.connect(self.learn_clicked)

    def set_rank(self, rank: Rank, completed: int, total: int) -> None:
        self.pixel.set_form(rank.index)
        self.pixel.setToolTip(f"Pixel as a {rank.title}")
        self.rank_title.setText(f"★ {rank.title}")
        self.rank_text.setText(rank.text)
        self.rank_progress.setText(
            f"{completed} of {total} levels completed. {progress_line(completed)}"
        )

    def set_continue(self, text: str) -> None:
        self.continue_btn.setText(text)

    def set_review(self, due: int, next_due: str | None) -> None:
        """Due concepts, or when the next review will be (or that none is planned)."""
        self.review_btn.setEnabled(due > 0)
        if due:
            word = "concept is" if due == 1 else "concepts are"
            self.review_text.setText(
                f"{due} {word} ready for a short review: a few predict, fill and fix items "
                "from levels you finished. No XP to lose, hints are free."
            )
        elif next_due:
            self.review_text.setText(f"✔ Nothing to review right now. Next review {next_due}.")
        else:
            self.review_text.setText(
                "Finish a level without viewing a solution and its ideas come back here a "
                "day later, then after 3 and 7 days. That is how they stick."
            )
