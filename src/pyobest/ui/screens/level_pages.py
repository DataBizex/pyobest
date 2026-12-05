"""Pages of the level flow that do not run code: lesson, predict, real python, result."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from pyobest.content.models import Level, Predict
from pyobest.core import theme
from pyobest.services.level_session import HINT_SOLUTION, LevelSession
from pyobest.ui.editor.code_editor import CodeEditor
from pyobest.ui.widgets.common import FeedbackBanner, SpeakerLine, button, label, panel


def _scroll(inner: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QScrollArea.Shape.NoFrame)
    area.setWidget(inner)
    return area


class LessonPage(QWidget):
    """Story intro, then lesson cards one at a time."""

    done = Signal()

    def __init__(self, level: Level, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.level = level
        self.card_index = 0
        outer = QVBoxLayout(self)
        story = panel()
        sl = QVBoxLayout(story)
        sl.setContentsMargins(16, 12, 16, 12)
        for line in level.story.intro:
            sl.addWidget(SpeakerLine(line.speaker, line.text))
        outer.addWidget(story)

        card = panel()
        cl = QVBoxLayout(card)
        cl.setContentsMargins(20, 16, 20, 16)
        self.card_count = label("", "Muted")
        self.card_title = label("", "Heading")
        self.card_text = label("")
        self.card_code = CodeEditor(read_only=True)
        self.card_code.setMinimumHeight(130)
        cl.addWidget(self.card_count)
        cl.addWidget(self.card_title)
        cl.addWidget(self.card_text)
        cl.addWidget(self.card_code, 1)
        outer.addWidget(card, 1)

        nav = QHBoxLayout()
        self.prev_btn = button("◀ Previous card")
        self.next_btn = button("Next card ▶", primary=True)
        nav.addWidget(self.prev_btn)
        nav.addStretch(1)
        nav.addWidget(self.next_btn)
        outer.addLayout(nav)
        self.prev_btn.clicked.connect(lambda: self.show_card(self.card_index - 1))
        self.next_btn.clicked.connect(self._next)
        self.show_card(0)

    def show_card(self, index: int) -> None:
        cards = self.level.lesson_cards
        self.card_index = max(0, min(index, len(cards) - 1))
        card = cards[self.card_index]
        self.card_count.setText(f"Learn card {self.card_index + 1} of {len(cards)}")
        self.card_title.setText(card.title)
        self.card_text.setText(card.text)
        self.card_code.set_code(card.code)
        self.card_code.setVisible(bool(card.code))
        self.prev_btn.setEnabled(self.card_index > 0)
        last = self.card_index == len(cards) - 1
        self.next_btn.setText("Go to the question ▶" if last else "Next card ▶")

    def _next(self) -> None:
        if self.card_index < len(self.level.lesson_cards) - 1:
            self.show_card(self.card_index + 1)
        else:
            self.done.emit()


def prediction_message(predict: Predict, choice: int) -> tuple[str, str]:
    """Status and text comparing the learner's prediction with what the run showed.

    Shown after the Observe replay; the answer was checked against the real output of
    the code by the level tests, so it is what the run shows.
    """
    letter = chr(65 + choice)
    answer = predict.options[predict.answer]
    if choice == predict.answer:
        return "success", (
            f"You predicted {letter}: {answer}, and the run agrees. {predict.explanation}"
        )
    return "warning", (
        f"You predicted {letter}: {predict.options[choice]}. The run shows "
        f"{chr(65 + predict.answer)}: {answer}. {predict.explanation} "
        "A guess that misses is useful: step back to the line where the run surprised you."
    )


class PredictPage(QWidget):
    """Multiple choice: what will this code do? The answer is locked in before the
    replay and compared with the run afterwards (see ``prediction_message``)."""

    done = Signal()
    answered = Signal(bool)  # correct?

    def __init__(self, session: LevelSession, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = session
        predict = session.level.predict
        outer = QVBoxLayout(self)
        box = panel()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(20, 16, 20, 16)
        bl.addWidget(label("Predict", "Heading"))
        bl.addWidget(SpeakerLine("Byte", "Read the code. Guess first, then we will watch it run."))
        code = CodeEditor(read_only=True)
        code.set_code((predict.setup + "\n" if predict.setup else "") + predict.code)
        code.setMinimumHeight(140)
        bl.addWidget(code)
        bl.addWidget(label(predict.question, "Heading"))
        self.option_buttons = []
        for i, option in enumerate(predict.options):
            btn = button(f"{chr(65 + i)}.  {option}")
            btn.setObjectName("Option")
            btn.clicked.connect(lambda _=False, idx=i: self.choose(idx))
            bl.addWidget(btn)
            self.option_buttons.append(btn)
        self.feedback = FeedbackBanner()
        bl.addWidget(self.feedback)
        outer.addWidget(box, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        self.continue_btn = button("Watch the replay ▶", primary=True)
        self.continue_btn.setEnabled(False)
        self.continue_btn.clicked.connect(self.done)
        row.addWidget(self.continue_btn)
        outer.addLayout(row)

    def reset(self, session: LevelSession) -> None:
        """Start over with a new session (Play again): the question can be answered again."""
        self.session = session
        for btn in self.option_buttons:
            btn.setEnabled(True)
        self.feedback.clear_status()
        self.continue_btn.setEnabled(False)

    def choose(self, index: int) -> None:
        predict = self.session.level.predict
        correct = self.session.answer_predict(index)
        self.feedback.show_status(
            "info",
            f"Locked in: {chr(65 + index)}. {predict.options[index]}. Now watch the replay "
            "and see whether the run agrees.",
        )
        for btn in self.option_buttons:
            btn.setEnabled(False)
        self.continue_btn.setEnabled(True)
        self.answered.emit(correct)


class RealPythonPage(QWidget):
    done = Signal()

    def __init__(self, level: Level, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        box = panel()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(20, 16, 20, 16)
        bl.addWidget(label("In Real Python", "Heading"))
        bl.addWidget(
            label(
                "This is your code as a normal Python script. It runs the same way outside "
                "Pyobest: no game, just Python.",
                "Muted",
            )
        )
        self.script = CodeEditor(read_only=True)
        self.script.setMinimumHeight(220)
        bl.addWidget(self.script, 1)
        tip = label(f"ℹ  Tip: {level.real_python_tip}")
        tip.setStyleSheet(f"border: 2px solid {theme.CYAN}; border-radius: 8px; padding: 8px;")
        bl.addWidget(tip)
        outer.addWidget(box, 1)
        row = QHBoxLayout()
        self.copy_btn = button("Copy script")
        self.save_btn = button("Save as .py…")
        self.copied = label("", "Muted", wrap=False)
        self.continue_btn = button("See results ▶", primary=True)
        row.addWidget(self.copy_btn)
        row.addWidget(self.save_btn)
        row.addWidget(self.copied)
        row.addStretch(1)
        row.addWidget(self.continue_btn)
        outer.addLayout(row)
        self.copy_btn.clicked.connect(self._copy)
        self.save_btn.clicked.connect(self._save)
        self.continue_btn.clicked.connect(self.done)

    def set_script(self, text: str) -> None:
        self.script.set_code(text)

    def _copy(self) -> None:
        QGuiApplication.clipboard().setText(self.script.code())
        self.copied.setText("✔ Copied")

    def _save(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Save script", "pyobest_script.py", "Python files (*.py)"
        )
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.script.code())
            self.copied.setText("✔ Saved")


class ResultPage(QWidget):
    back_to_levels = Signal()
    play_again = Signal()
    next_level = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        self.box = panel()
        self.inner = QVBoxLayout(self.box)
        self.inner.setContentsMargins(24, 20, 24, 20)
        outer.addWidget(_scroll(self.box), 1)
        row = QHBoxLayout()
        again = button("Play again")
        back = button("Back to levels")
        self.next_btn = button("Next level ▶", primary=True)
        self.next_btn.hide()
        row.addStretch(1)
        row.addWidget(again)
        row.addWidget(back)
        row.addWidget(self.next_btn)
        outer.addLayout(row)
        again.clicked.connect(self.play_again)
        back.clicked.connect(self.back_to_levels)
        self.next_btn.clicked.connect(self.next_level)
        self.title = label("")

    def set_next(self, title: str | None) -> None:
        """Show "Next level" with the next level's name, or hide it after the last level."""
        self.next_btn.setVisible(title is not None)
        if title is not None:
            self.next_btn.setText(f"Next level: {title} ▶")

    def set_finale(self) -> None:
        self.next_btn.setVisible(True)
        self.next_btn.setText("What you can do now ▶")

    def show_session(self, session: LevelSession) -> None:
        while self.inner.count():
            item = self.inner.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        level = session.level
        done = session.completed
        self.title = label(
            f"✔ Level {level.number} complete: {level.title}"
            if done
            else f"Level {level.number}: {level.title}",
            "Title",
        )
        self.inner.addWidget(self.title)
        self.inner.addWidget(label(f"★ {session.xp} XP     ● {session.coins} coins"))
        for ch in level.challenges:
            state = session.challenges[ch.id]
            mark = "✔ Passed" if state.passed else "✖ Not passed yet"
            extra = []
            if state.hint_level and state.hint_level < HINT_SOLUTION:
                extra.append(f"{state.hint_level} hint(s)")
            if state.solution_viewed:
                extra.append("solution viewed")
            tail = f" — {', '.join(extra)}" if extra else ""
            row = label(f"{mark}  {ch.kind.title()}: {ch.title} ({state.attempts} runs){tail}")
            color = theme.SUCCESS if state.passed else theme.WARNING
            row.setStyleSheet(f"color: {color};")
            self.inner.addWidget(row)
        if session.solution_viewed_any:
            self.inner.addWidget(
                label(
                    "You looked at a full solution. That is fine: the level still counts as "
                    'complete, and it is marked "solution viewed" so you can try it again '
                    "on your own later.",
                    "Muted",
                )
            )
        for line in level.story.outro:
            self.inner.addWidget(SpeakerLine(line.speaker, line.text))
        self.inner.addStretch(1)
        self.inner.setAlignment(Qt.AlignmentFlag.AlignTop)
