"""Review: a short set of predict, fill and fix items for the concepts that are due.

Nothing here can be lost: a review never removes a completion, never costs XP and
hints stay free. A wrong answer only brings the concept back sooner.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from pyobest.audio.service import AudioService
from pyobest.content.models import Predict
from pyobest.data.settings import AppSettings
from pyobest.engine.sandbox import RunRequest, RunResult
from pyobest.services.grading import blank_feedback, grade_result, request_for
from pyobest.services.level_session import HINT_SOLUTION
from pyobest.services.review import (
    ReviewItem,
    ReviewService,
    ReviewSummary,
    describe_wait,
    unit_name,
)
from pyobest.services.run_service import RunService
from pyobest.ui.editor.code_editor import CodeEditor
from pyobest.ui.screens.level_screen import hint_button_text, hint_message, stage_var_for
from pyobest.ui.screens.workspace import Workspace
from pyobest.ui.widgets.common import FeedbackBanner, SpeakerLine, button, label, panel


class PredictItemPage(QWidget):
    """One multiple-choice question; the first answer counts."""

    answered = Signal(bool)

    def __init__(self, predict: Predict, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.predict = predict
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        box = panel()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(20, 16, 20, 16)
        code = CodeEditor(read_only=True)
        code.set_code((predict.setup + "\n" if predict.setup else "") + predict.code)
        code.setMinimumHeight(150)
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
        bl.addStretch(1)
        outer.addWidget(box, 1)

    def choose(self, index: int) -> None:
        p = self.predict
        correct = index == p.answer
        if correct:
            self.feedback.show_status("success", f"Right! {p.explanation}")
        else:
            self.feedback.show_status(
                "warning",
                f"Not this time. The answer is {p.options[p.answer]}. {p.explanation} "
                "It will come back soon for another try.",
            )
        for btn in self.option_buttons:
            btn.setEnabled(False)
        self.answered.emit(correct)


class ReviewScreen(QWidget):
    finished = Signal(object)  # ReviewSummary
    closed = Signal()

    def __init__(
        self,
        service: ReviewService,
        audio: AudioService | None = None,
        settings: AppSettings | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.audio = audio or AudioService()
        self.settings = settings or AppSettings()
        self.items: list[ReviewItem] = []
        self.index = 0
        self.hint_step = 0
        self.ran = False
        self.workspace: Workspace | None = None
        self.page: QWidget | None = None
        self.summary: ReviewSummary | None = None
        self.runner = RunService(self)
        self.runner.finished.connect(self._on_run_finished)
        self._run_code = ""

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)
        head = panel()
        hl = QHBoxLayout(head)
        hl.setContentsMargins(16, 10, 16, 10)
        left = QVBoxLayout()
        self.heading = label("Review", "Heading")
        self.where = label("", "Muted")
        left.addWidget(self.heading)
        left.addWidget(self.where)
        hl.addLayout(left, 1)
        self.note = label(
            "No XP to lose, hints are free. A miss just brings it back sooner.", "Muted"
        )
        hl.addWidget(self.note, 0, Qt.AlignmentFlag.AlignTop)
        outer.addWidget(head)
        self.stack = QStackedWidget()
        outer.addWidget(self.stack, 1)
        row = QHBoxLayout()
        self.end_btn = button("End review", tooltip="Stop here. Unanswered items stay due.")
        self.skip_btn = button("Skip this item")
        self.next_btn = button("Next item ▶", primary=True)
        row.addWidget(self.end_btn)
        row.addStretch(1)
        row.addWidget(self.skip_btn)
        row.addWidget(self.next_btn)
        outer.addLayout(row)
        self.end_btn.clicked.connect(self.finish)
        self.skip_btn.clicked.connect(self.skip)
        self.next_btn.clicked.connect(self.next_item)

    # ----- session -----------------------------------------------------------------------
    def start(self, items: list[ReviewItem]) -> None:
        self.items = items
        self.index = 0
        self.summary = None
        self.skip_btn.show()
        self.end_btn.show()
        self.show_item()

    @property
    def item(self) -> ReviewItem:
        return self.items[self.index]

    def _clear_page(self) -> None:
        if self.page is not None:
            self.stack.removeWidget(self.page)
            self.page.deleteLater()
        self.page = None
        self.workspace = None

    def show_item(self) -> None:
        self._clear_page()
        item = self.item
        self.hint_step = 0
        self.ran = False
        self.heading.setText(f"Review • item {self.index + 1} of {len(self.items)} • {item.title}")
        practice = "" if item.counts else "   (extra practice)"
        self.where.setText(f"From {item.level.display_title}{practice}")
        last = self.index == len(self.items) - 1
        self.next_btn.setText("Finish review ▶" if last else "Next item ▶")
        self.next_btn.setEnabled(False)
        if item.predict is not None:
            page = PredictItemPage(item.predict)
            page.answered.connect(self._on_predict)
            self.page = page
        else:
            self.page = self._challenge_page(item)
        self.stack.addWidget(self.page)
        self.stack.setCurrentWidget(self.page)

    def _challenge_page(self, item: ReviewItem) -> Workspace:
        ch = item.challenge
        assert ch is not None
        level = item.level
        ws = Workspace(stage_var_for(level), level.scene, scene_style=level.scene_style)
        ws.set_reduced_motion(self.settings.reduced_motion)
        ws.set_replay_speed(self.settings.replay_speed)
        ws.set_instant(self.settings.instant_results)
        ws.configure(item.title, ch.title, ch.instructions, ch.starter, starting=bool(ch.setup))
        ws.next_btn.hide()
        ws.run_clicked.connect(self.run_current)
        ws.hint_clicked.connect(self.give_hint)
        ws.reset_clicked.connect(lambda: ws.editor.set_code(ch.starter))
        self.workspace = ws
        if ch.setup.strip() or ch.files:
            self.runner.run(
                RunRequest(code="", setup_code=ch.setup, files=dict(ch.files)), tag="setup"
            )
        return ws

    def _on_predict(self, correct: bool) -> None:
        self.item.passed = correct
        self.audio.play_effect("success" if correct else "almost")
        self.next_btn.setEnabled(True)

    def skip(self) -> None:
        """Skip an item. Tried and not solved counts as a miss; untried changes nothing."""
        if self.item.passed is None and self.ran:
            self.item.passed = False
        self.next_item()

    def next_item(self) -> None:
        if self.workspace is not None:
            self.workspace.replay.pause()
        if self.index + 1 < len(self.items):
            self.index += 1
            self.show_item()
        else:
            self.finish()

    def finish(self) -> ReviewSummary:
        self.runner.wait(5000)
        if self.items and self.index < len(self.items):
            item = self.item
            if item.passed is None and self.ran:
                item.passed = False
        summary = self.service.finish(self.items)
        self.summary = summary
        self._clear_page()
        self.page = self._summary_page(summary)
        self.stack.addWidget(self.page)
        self.stack.setCurrentWidget(self.page)
        self.heading.setText("✔ Review done")
        self.where.setText("")
        self.skip_btn.hide()
        self.end_btn.hide()
        self.next_btn.setText("Back to Home ▶")
        self.next_btn.setEnabled(True)
        self.next_btn.clicked.disconnect()
        self.next_btn.clicked.connect(self._close)
        self.audio.play_effect("review_done")
        self.finished.emit(summary)
        return summary

    def _close(self) -> None:
        self.next_btn.clicked.disconnect()
        self.next_btn.clicked.connect(self.next_item)
        self.closed.emit()

    def _summary_page(self, s: ReviewSummary) -> QWidget:
        box = panel()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(24, 20, 24, 20)
        bl.addWidget(label("Review done", "Title"))
        bl.addWidget(label(f"You got {s.correct} of {s.answered} answered items on your own."))
        now = self.service.schedule.now()
        self.result_lines: list[str] = []
        for state in s.passed:
            name = unit_name(state.concept_id)
            if state.concept_id in s.newly_retained:
                text = f"★ Retained: {name}."
            elif state.settled:
                text = f"✔ {name}: settled, no more reviews needed."
            else:
                assert state.due_at is not None
                text = f"✔ {name}: next review {describe_wait(state.due_at, now)}."
            self.result_lines.append(text)
        for state in s.again:
            assert state.due_at is not None
            name = unit_name(state.concept_id)
            self.result_lines.append(
                f"↻ {name}: back for another look {describe_wait(state.due_at, now)}."
            )
        for level_id in s.retained_levels:
            level = self.service.levels[level_id]
            self.result_lines.append(f"★ {level.display_title} is now Retained.")
        if not self.result_lines:
            self.result_lines.append(
                "ℹ Nothing was due in this set, so the schedule did not change."
            )
        for text in self.result_lines:
            bl.addWidget(label(text))
        if s.again:
            bl.addWidget(
                SpeakerLine(
                    "Byte",
                    "Forgetting a little is normal. Seeing it again soon is how it sticks. "
                    "Nothing you finished was taken away.",
                )
            )
        else:
            bl.addWidget(SpeakerLine("Byte", "Well remembered. See you at the next review."))
        bl.addStretch(1)
        return box

    # ----- running fill and fix items ---------------------------------------------------
    def run_current(self) -> None:
        ws, ch = self.workspace, self.item.challenge
        if ws is None or ch is None or self.runner.busy:
            return
        code = ws.editor.code()
        early = blank_feedback(code)
        if early is not None:
            ws.feedback.show_status("warning", early.feedback)
            return
        self._run_code = code
        ws.set_running(True)
        ws.feedback.show_status("info", "Running your code…")
        self.audio.play_effect("run")
        self.runner.run(request_for(ch, code), tag="review")

    def _on_run_finished(self, tag: str, result: RunResult) -> None:
        ws = self.workspace
        if ws is None:
            return
        ws.set_running(False)
        if tag == "setup":
            if result.snapshots:
                ws.show_starting_state(result)
                ws.feedback.clear_status()
            return
        item = self.item
        assert item.challenge is not None
        self.ran = True
        g = grade_result(item.level, item.challenge, self._run_code, result)
        ws.show_result(result, g.explanation.as_text() if g.explanation else "")
        if g.passed:
            ws.feedback.show_status("success", g.feedback)
            if item.passed is None:
                item.passed = True
            self.next_btn.setEnabled(True)
            self.audio.play_effect("success")
        else:
            ws.feedback.show_status("warning" if g.goal_passed else "error", g.feedback)
            self.audio.play_effect("almost" if g.goal_passed else "error")
        ws.after_run(result.error is not None)

    def give_hint(self) -> None:
        ws, ch = self.workspace, self.item.challenge
        if ws is None or ch is None:
            return
        self.hint_step = min(self.hint_step + 1, HINT_SOLUTION)
        if self.hint_step == HINT_SOLUTION:
            self.item.solution_viewed = True
        ws.show_hint(*hint_message(ch, self.hint_step, review=True))
        ws.hint_btn.setText(hint_button_text(self.hint_step))
        self.audio.play_effect("hint")

    def shutdown(self) -> None:
        if self.workspace is not None:
            self.workspace.replay.pause()
        self.runner.wait(5000)
