"""The short completion screen shown after Level 30.

It says honestly what the 30 core levels covered: Python foundations plus a selection
of intermediate skills, what is still ahead in real-world Python, and the graduation
mission that happens outside the game.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QScrollArea, QVBoxLayout, QWidget

from pyobest.ui.widgets.common import button, label, panel

FOUNDATIONS = [
    "Write and run programs that print, calculate and work with text",
    "Store data in variables, lists, tuples, dictionaries and sets",
    "Make decisions with if/else and repeat work with for and while loops",
    "Write your own functions with parameters, defaults and return values",
    "Read a full traceback calmly and find the real cause of an error",
]
INTERMEDIATE = [
    "Transform data with comprehensions, lambda and sorted(key=...)",
    "Keep programs running with try/except, and raise your own errors",
    "Read and write CSV and JSON files (in Pyobest's virtual lab)",
    "Use the standard library: math, random, datetime, statistics",
    "Model things with your own classes, methods and objects",
    "Check your code with assert-based tests, including edge cases",
]
AHEAD = (
    "This is a solid foundation, not the whole language. Real projects also use virtual "
    "environments and packages from PyPI, larger codebases split into modules, a debugger, "
    "and topics Pyobest does not cover, such as decorators, generators and type hints."
)
GRADUATION = (
    "Graduation mission (outside the game): install Python and VS Code, open a project you "
    'exported with "Save as .py", run it, change one feature, and read one real traceback '
    "on your own, without the translator."
)


class CompletionScreen(QWidget):
    back_to_levels = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 20, 24, 20)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        body = QWidget()
        layout = QVBoxLayout(body)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        layout.addWidget(label("You finished all 30 core levels", "Title"))
        self.summary = label("", "Muted")
        layout.addWidget(self.summary)
        self.sections: dict[str, list[str]] = {
            "Python foundations": FOUNDATIONS,
            "Selected intermediate skills": INTERMEDIATE,
        }
        for title, items in self.sections.items():
            box = panel()
            bl = QVBoxLayout(box)
            bl.addWidget(label(title, "Heading"))
            for item in items:
                bl.addWidget(label(f"✔  {item}"))
            layout.addWidget(box)
        ahead = panel()
        al = QVBoxLayout(ahead)
        al.addWidget(label("What is still ahead", "Heading"))
        al.addWidget(label(AHEAD))
        al.addWidget(label(GRADUATION))
        al.addWidget(
            label(
                "The optional lessons (Robot Families, Robot Manners) and the practical "
                "projects are waiting in Learn whenever you want more practice.",
                "Muted",
            )
        )
        layout.addWidget(ahead)
        back = button("Back to levels", primary=True)
        back.clicked.connect(self.back_to_levels)
        layout.addWidget(back)
        layout.addStretch(1)

    def set_stats(self, completed: int, total: int, xp: int) -> None:
        self.summary.setText(
            f"{completed} of {total} core levels completed, {xp} XP. Here is what you can do now."
        )
