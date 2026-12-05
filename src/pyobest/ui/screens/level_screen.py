"""The playable level: lesson -> predict -> observe -> fill -> fix -> write -> real python."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QStackedWidget, QVBoxLayout, QWidget

from pyobest.audio.service import AudioService
from pyobest.content.models import Challenge, Level
from pyobest.content.real_python import make_script
from pyobest.data.progress import MASTERY_LABELS, NOT_YET
from pyobest.data.settings import AppSettings
from pyobest.engine.sandbox import RunRequest, RunResult
from pyobest.services.grading import blank_feedback, grade_result, request_for
from pyobest.services.level_session import (
    HINT_CLUE,
    HINT_PARTIAL,
    HINT_POINTER,
    HINT_SOLUTION,
    LevelSession,
)
from pyobest.services.run_service import RunService
from pyobest.ui.screens.level_pages import (
    LessonPage,
    PredictPage,
    RealPythonPage,
    ResultPage,
    prediction_message,
)
from pyobest.ui.screens.workspace import LOADING_START, Workspace
from pyobest.ui.widgets.common import Header

KIND_NAMES = {"fill": "Fill the blanks", "fix": "Fix Glitch's bug", "write": "Write it yourself"}
HINT_NAMES = {1: "Clue", 2: "Where to look", 3: "Partial code", 4: "Full solution"}


def stage_var_for(level: Level) -> str:
    return level.stage_var if level.scene == "conveyor_belt" else ""


def hint_message(ch: Challenge, step: int, review: bool = False) -> tuple[str, str]:
    """Byte's text and code (may be empty) for one of the four free hint steps."""
    name = HINT_NAMES[step]
    if step == HINT_CLUE:
        return f"Byte • {name}: {ch.hints.clue}", ""
    if step == HINT_POINTER:
        return f"Byte • {name}: {ch.hints.pointer}", ""
    if step == HINT_PARTIAL:
        return f"Byte • {name}: fill in the rest.", ch.hints.partial
    after = (
        "This item will simply come back a little sooner; nothing is lost."
        if review
        else 'The level still counts; it will be marked "solution viewed".'
    )
    return (
        f"Byte • {name}: here is one way to do it. Read it, then run it. {after}",
        ch.hints.solution,
    )


def hint_button_text(step: int) -> str:
    if step == 0:
        return "? Ask Byte for a hint"
    if step >= HINT_SOLUTION:
        return "? Show hint again"
    return f"? Next hint ({step + 1} of {HINT_SOLUTION})"


class LevelScreen(QWidget):
    finished = Signal()
    next_level = Signal()
    progress = Signal(object)  # LevelSession, after each change worth saving
    attempt = Signal(str, str, bool, int)  # level id, challenge id, passed, hint level
    activity = Signal(str, dict)  # event name, details (for the opt-in playtest log)
    prediction = Signal(str, int, bool)  # level id, chosen option, correct

    def __init__(
        self, level: Level, audio: AudioService | None = None, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.level = level
        self.audio = audio or AudioService()
        self.session = LevelSession(level)
        self.runner = RunService(self)
        self.runner.finished.connect(self._on_run_finished)
        self.last_grade = None
        self._run_code = ""
        self.mastery_state = NOT_YET

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        self.header = Header()
        self.header.set_level(level.display_title, level.objective, level.mastery_text)
        layout.addWidget(self.header)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)

        self.lesson = LessonPage(level)
        self.predict = PredictPage(self.session)
        self.workspace = Workspace(stage_var_for(level), level.scene, scene_style=level.scene_style)
        self.real_python = RealPythonPage(level)
        self.result_page = ResultPage()
        for page in (self.lesson, self.predict, self.workspace, self.real_python, self.result_page):
            self.stack.addWidget(page)

        self.lesson.done.connect(self.show_predict)
        self.predict.done.connect(self.show_observe)
        self.predict.answered.connect(self._on_predict_answered)
        self.real_python.done.connect(self.show_result)
        self.result_page.back_to_levels.connect(self.finished)
        self.result_page.play_again.connect(self.restart)
        self.result_page.next_level.connect(self.next_level)
        self.workspace.run_clicked.connect(self.run_current)
        self.workspace.hint_clicked.connect(self.give_hint)
        self.workspace.reset_clicked.connect(self.reset_code)
        self.workspace.next_clicked.connect(self.next_step)
        self._refresh_score()
        self.show_lesson()

    # ----- phases ----------------------------------------------------------------------
    @property
    def phase(self) -> str:
        return self.session.phase

    def show_lesson(self) -> None:
        self.session.phase = "lesson"
        self.stack.setCurrentWidget(self.lesson)

    def show_predict(self) -> None:
        self.session.phase = "predict"
        self.stack.setCurrentWidget(self.predict)

    def show_observe(self) -> None:
        self.session.phase = "observe"
        p = self.level.predict
        self.workspace.configure(
            "Observe",
            "Watch it run",
            "Press Run to watch the code you just read. Use Step and Back to move through it "
            "line by line. The Variables tab is always exact; the stage explains it.",
            (p.setup + "\n" if p.setup else "") + p.code,
            read_only=True,
            hints=False,
        )
        self.workspace.next_btn.setText("Start the challenges ▶")
        self.stack.setCurrentWidget(self.workspace)

    def start_challenges(self) -> None:
        self.session.challenge_index = 0
        self.show_challenge()

    def _refresh_boss(self) -> None:
        if self.level.boss:
            left = sum(1 for s in self.session.challenges.values() if not s.passed)
            self.workspace.show_boss(left, len(self.level.challenges))

    def show_challenge(self) -> None:
        self.session.phase = "challenge"
        ch = self.current_challenge
        n = self.session.challenge_index + 1
        total = len(self.level.challenges)
        state = self.session.current
        starter = ch.starter
        if ch.carry_code and self.session.challenge_index > 0:
            # A project stage starts from the learner's own code of the previous stage.
            before = self.level.challenges[self.session.challenge_index - 1]
            starter = self.session.challenges[before.id].last_code or ch.starter
        heading = (
            f"Stage {n} of {total}"
            if self.level.kind == "project"
            else f"Challenge {n} of {total} • {KIND_NAMES[ch.kind]}"
        )
        self.workspace.configure(
            heading,
            ch.title,
            ch.instructions,
            state.last_code or starter,
            starting=bool(ch.setup.strip()),
        )
        step = "Next stage ▶" if self.level.kind == "project" else "Next challenge ▶"
        self.workspace.next_btn.setText(step if n < total else "See it in real Python ▶")
        self.workspace.next_btn.setEnabled(state.passed)
        self.workspace.hint_btn.setText(
            "? Ask Byte for a hint"
            if state.hint_level == 0
            else f"? Next hint ({min(state.hint_level + 1, HINT_SOLUTION)} of {HINT_SOLUTION})"
        )
        self._show_setup_state(ch)
        self.stack.setCurrentWidget(self.workspace)
        self._refresh_boss()
        self._activity("challenge_start", challenge=ch.id)

    def show_real_python(self) -> None:
        self.session.phase = "real_python"
        ch = self.level.challenges[-1]
        code = self.session.challenges[ch.id].last_code or ch.solutions[0]
        self.real_python.set_script(make_script(self.level, ch, code))
        self.stack.setCurrentWidget(self.real_python)

    def show_result(self) -> None:
        self.session.phase = "result"
        self.result_page.show_session(self.session)
        self.stack.setCurrentWidget(self.result_page)
        if self.session.completed:
            self.audio.play_effect("level_complete")
        if self.session.completed:
            self._activity(
                "level_complete",
                xp=self.session.xp,
                solution_viewed=self.session.solution_viewed_any,
            )
        self.progress.emit(self.session)

    def restart(self) -> None:
        self.session = LevelSession(self.level)
        self.predict.reset(self.session)
        self.lesson.show_card(0)
        self._refresh_score()
        self.show_lesson()

    def set_mastery(self, state: str) -> None:
        """Show the level's mastery state next to its mastery goal in the header."""
        self.mastery_state = state
        self.header.mastery.setText(f"{self.level.mastery_text}   ·   {MASTERY_LABELS[state]}")

    def apply_settings(self, settings: AppSettings) -> None:
        self.workspace.set_reduced_motion(settings.reduced_motion)
        self.workspace.set_replay_speed(settings.replay_speed)
        self.workspace.set_instant(settings.instant_results)

    def set_next_level(self, title: str | None) -> None:
        self.result_page.set_next(title)

    def set_finale(self) -> None:
        """After the last core level, the result page leads to the completion screen."""
        self.result_page.set_finale()

    @property
    def current_challenge(self) -> Challenge:
        return self.level.challenges[self.session.challenge_index]

    # ----- actions -----------------------------------------------------------------------
    def _activity(self, event: str, **data: object) -> None:
        self.activity.emit(event, {"level": self.level.id, **data})

    def _on_predict_answered(self, correct: bool) -> None:
        self._activity("predict", correct=correct)
        choice = self.session.predict_answer
        if choice is not None:
            self.prediction.emit(self.level.id, choice, correct)
        # XP shows at once, so the header always matches the saved total (DECISIONS 20).
        self._refresh_score()
        self.progress.emit(self.session)

    def _show_setup_state(self, ch: Challenge) -> None:
        """Show the starting belt before the learner runs anything."""
        if ch.setup.strip() or ch.files:
            self.runner.run(
                RunRequest(code="", setup_code=ch.setup, files=dict(ch.files)), tag="setup"
            )

    def run_current(self) -> None:
        if self.runner.busy:
            if self.runner.tag == "setup":
                self.workspace.feedback.show_status("info", "One moment: " + LOADING_START)
            return
        code = self.workspace.editor.code()
        if self.phase == "challenge":
            early = blank_feedback(code)
            if early is not None:
                self.workspace.feedback.show_status("warning", early.feedback)
                return
            request = request_for(self.current_challenge, code)
        elif self.phase == "observe":
            request = RunRequest(code=code)
        else:
            return
        self._run_code = code
        self.workspace.set_running(True)
        self.workspace.feedback.show_status("info", "Running your code…")
        self.audio.play_effect("run")
        self.runner.run(request, tag=self.phase)

    def _on_run_finished(self, tag: str, result: RunResult) -> None:
        self.workspace.set_running(False)
        if tag == "setup":
            if self.phase == "challenge" and result.snapshots:
                self.workspace.show_starting_state(result)
                self.workspace.feedback.clear_status()
            return
        if tag == "observe" and self.phase == "observe":
            self.workspace.show_result(result, self._error_text(result, self._run_code))
            more = (
                "Step back and forth as often as you like."
                if self.workspace.reduced_motion
                else "Watch the stage. Step back and forth as often as you like."
            )
            choice = self.session.predict_answer
            if choice is None:
                self.workspace.feedback.show_status("info", more)
            else:
                status, text = prediction_message(self.level.predict, choice)
                self.workspace.feedback.show_status(status, f"{text} {more}")
                self.audio.play_effect("success" if status == "success" else "almost")
            self._refresh_score()
            self.workspace.next_btn.setEnabled(True)
            self.workspace.after_run(result.error is not None)
            return
        if tag != "challenge" or self.phase != "challenge":
            return
        ch = self.current_challenge
        g = grade_result(self.level, ch, self._run_code, result)
        self.last_grade = g
        error_text = g.explanation.as_text() if g.explanation else ""
        self.workspace.show_result(result, error_text)
        first_pass = g.passed and not self.session.current.passed
        self.session.record_attempt(self._run_code, g.passed)
        self.attempt.emit(self.level.id, ch.id, g.passed, self.session.current.hint_level)
        self._activity(
            "run",
            challenge=ch.id,
            passed=g.passed,
            goal_passed=g.goal_passed,
            concept_passed=g.concept_passed,
            error_type=result.error.type if result.error else None,
        )
        if first_pass:
            self._activity("challenge_passed", challenge=ch.id)
            self._refresh_boss()
        if g.passed:
            self.workspace.feedback.show_status("success", g.feedback)
            self.workspace.next_btn.setEnabled(True)
            self.audio.play_effect("success")
        elif g.goal_passed:
            self.workspace.feedback.show_status("warning", " ".join([g.feedback]))
            self.audio.play_effect("almost")
        else:
            extra = [m for m in g.extra_messages if m not in g.feedback]
            self.workspace.feedback.show_status("error", " ".join([g.feedback, *extra[:1]]))
            self.audio.play_effect("error")
        self._refresh_score()
        self.progress.emit(self.session)
        self.workspace.after_run(result.error is not None)

    def _error_text(self, result: RunResult, code: str) -> str:
        if result.error is None:
            return ""
        from pyobest.engine.errors import translate

        return translate(
            result.error, code, result.final_variables, self.level.vocab, list(result.files)
        ).as_text()

    def give_hint(self) -> None:
        if self.phase != "challenge":
            return
        ch = self.current_challenge
        level = self.session.next_hint()
        self._activity("hint", challenge=ch.id, hint_level=level)
        self.workspace.show_hint(*hint_message(ch, level))
        self.workspace.hint_btn.setText(hint_button_text(level))
        self.audio.play_effect("hint")

    def reset_code(self) -> None:
        if self.phase == "challenge":
            self.workspace.editor.set_code(self.current_challenge.starter)

    def next_step(self) -> None:
        self.workspace.replay.pause()
        if self.phase == "observe":
            self.start_challenges()
        elif self.phase == "challenge":
            if self.session.advance_challenge():
                self.show_challenge()
            else:
                self.show_real_python()

    def _refresh_score(self) -> None:
        self.header.set_score(self.session.xp, self.session.coins)

    def shutdown(self) -> None:
        self.workspace.replay.pause()
        self.runner.wait(5000)
