"""A short, skippable celebration when the learner reaches a new rank."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QVBoxLayout, QWidget

from pyobest.services.ranks import Rank
from pyobest.ui.widgets.common import SpeakerLine, button, label
from pyobest.ui.widgets.pixel import PixelWidget

POP_MS = 600


class RankUpDialog(QDialog):
    """Pixel in its new form, the rank title and one Continue button (Esc works too).

    It is not modal, never closes by itself and never blocks a lesson. With reduced
    motion Pixel is simply shown; otherwise it pops in once.
    """

    def __init__(self, rank: Rank, reduced_motion: bool, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("New rank")
        self.setModal(False)
        self.rank = rank
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.addWidget(label("★ New rank!", "Title"), 0, Qt.AlignmentFlag.AlignHCenter)
        self.pixel = PixelWidget(rank.index, 180)
        layout.addWidget(self.pixel, 0, Qt.AlignmentFlag.AlignHCenter)
        self.title = label(f"Your new rank: {rank.title}", "Heading")
        self.title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.title)
        layout.addWidget(SpeakerLine("Pixel", f"Look, I changed too! {rank.text}"))
        row = QHBoxLayout()
        row.addStretch(1)
        self.continue_btn = button("Continue ▶", primary=True)
        self.continue_btn.clicked.connect(self.accept)
        row.addWidget(self.continue_btn)
        layout.addLayout(row)
        self.animation: QPropertyAnimation | None = None
        if not reduced_motion:
            self.animation = QPropertyAnimation(self.pixel, b"scale", self)
            self.animation.setDuration(POP_MS)
            self.animation.setStartValue(0.4)
            self.animation.setEndValue(1.0)
            self.animation.setEasingCurve(QEasingCurve.Type.OutBack)
        self.continue_btn.setFocus()

    def showEvent(self, event) -> None:  # type: ignore[no-untyped-def]  # noqa: N802
        super().showEvent(event)
        if self.animation is not None:
            self.animation.start()
