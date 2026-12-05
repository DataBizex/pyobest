"""Optional starting-point check: a few predict questions for learners who know some Python.

Each question stands for a block of five levels. The check stops at the first miss, and
the learner may start at the level the last right answer opened. Levels before that are
open (as every core level is) but are never marked complete; a beginner can skip the
check at any time and start at Level 1.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from pyobest.content.loader import all_levels, load_start_check
from pyobest.content.models import StartCheck
from pyobest.ui.editor.code_editor import CodeEditor
from pyobest.ui.widgets.common import FeedbackBanner, SpeakerLine, button, label, panel


def start_from(check: StartCheck, answers: list[bool]) -> int:
    """The level to start at: opened by the last of the leading right answers."""
    start = 1
    for question, right in zip(check.questions, answers):
        if not right:
            break
        start = question.opens
    return start


class StartCheckScreen(QWidget):
    finished = Signal(int)  # the level number to start at (1 = from the beginning)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.check = load_start_check()
        self.titles = {lv.number: lv.title for lv in all_levels()}
        self.answers: list[bool] = []
        self.index = 0
        outer = QVBoxLayout(self)
        outer.setContentsMargins(48, 28, 48, 28)
        card = panel()
        card.setMaximumWidth(820)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(28, 22, 28, 22)
        self.count = label("", "Muted")
        self.title = label("Where should you start?", "Title")
        self.intro = SpeakerLine(
            "Byte",
            "Already know some Python? Answer a few short questions and you can start "
            "further along. Skipped levels stay open; they are just not marked complete.",
        )
        self.covers = label("", "Muted")
        self.code = CodeEditor(read_only=True)
        self.code.setMinimumHeight(170)
        self.question = label("", "Heading")
        cl.addWidget(self.count)
        cl.addWidget(self.title)
        cl.addWidget(self.intro)
        cl.addWidget(self.covers)
        cl.addWidget(self.code, 1)
        cl.addWidget(self.question)
        self.options_box = QVBoxLayout()
        cl.addLayout(self.options_box)
        self.option_buttons: list[QWidget] = []
        self.feedback = FeedbackBanner()
        cl.addWidget(self.feedback)
        row = QHBoxLayout()
        self.skip_btn = button(
            "Skip: start at Level 1", tooltip="The check is optional. Nothing is lost."
        )
        self.next_btn = button("Next question ▶", primary=True)
        self.start_btn = button("", primary=True)
        row.addWidget(self.skip_btn)
        row.addStretch(1)
        row.addWidget(self.next_btn)
        row.addWidget(self.start_btn)
        cl.addLayout(row)
        outer.addWidget(card, 1, Qt.AlignmentFlag.AlignHCenter)
        self.skip_btn.clicked.connect(lambda: self.finished.emit(1))
        self.next_btn.clicked.connect(self._next)
        self.start_btn.clicked.connect(lambda: self.finished.emit(self.result))
        self.restart()

    @property
    def result(self) -> int:
        return start_from(self.check, self.answers)

    def restart(self) -> None:
        self.answers = []
        self.show_question(0)

    def show_question(self, index: int) -> None:
        self.index = index
        q = self.check.questions[index]
        self.count.setText(f"Question {index + 1} of {len(self.check.questions)}")
        self.covers.setText(f"About {q.covers}")
        self.code.set_code(q.predict.code)
        self.code.show()
        self.question.setText(q.predict.question)
        self.question.show()
        for btn in self.option_buttons:
            self.options_box.removeWidget(btn)
            btn.deleteLater()
        self.option_buttons = []
        for i, option in enumerate(q.predict.options):
            btn = button(f"{chr(65 + i)}.  {option}")
            btn.setObjectName("Option")
            btn.clicked.connect(lambda _=False, idx=i: self.choose(idx))
            self.options_box.addWidget(btn)
            self.option_buttons.append(btn)
        self.feedback.clear_status()
        self.next_btn.show()
        self.next_btn.setEnabled(False)
        self.start_btn.hide()

    def choose(self, option: int) -> None:
        q = self.check.questions[self.index]
        right = option == q.predict.answer
        self.answers.append(right)
        for btn in self.option_buttons:
            btn.setEnabled(False)
        if right:
            self.feedback.show_status("success", f"Right. {q.predict.explanation}")
        else:
            answer = q.predict.options[q.predict.answer]
            self.feedback.show_status(
                "info",
                f"The answer is {answer}. {q.predict.explanation} "
                "That tells us a good place to start.",
            )
        last = self.index == len(self.check.questions) - 1
        if right and not last:
            self.next_btn.setEnabled(True)
        else:
            self._show_result()

    def _next(self) -> None:
        if self.index + 1 < len(self.check.questions):
            self.show_question(self.index + 1)

    def _show_result(self) -> None:
        start = self.result
        self.next_btn.hide()
        self.start_btn.show()
        title = self.titles.get(start, "")
        self.start_btn.setText(f"Start at Level {start}: {title} ▶")
        self.start_btn.setFocus()
        if start > 1:
            self.skip_btn.setText("Start at Level 1 instead")
