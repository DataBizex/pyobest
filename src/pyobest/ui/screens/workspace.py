"""Workspace: code editor, game stage, replay controls and the lower dock tabs."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QPlainTextEdit,
    QSplitter,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from pyobest.core import theme
from pyobest.engine.sandbox import RunResult
from pyobest.ui.editor.code_editor import CodeEditor
from pyobest.ui.fonts import code_font, code_size
from pyobest.ui.shortcuts import bind
from pyobest.ui.stage.belt import BeltStage
from pyobest.ui.stage.frames import CallStackStage
from pyobest.ui.stage.grid import GridStage
from pyobest.ui.stage.lockers import LockerStage
from pyobest.ui.stage.objects import ObjectStage
from pyobest.ui.stage.replay import ReplayController
from pyobest.ui.stage.vault import VaultStage
from pyobest.ui.widgets.common import (
    FeedbackBanner,
    ReplayControls,
    VariablesTable,
    button,
    label,
    panel,
)

TAB_OUTPUT, TAB_ERRORS, TAB_VARIABLES, TAB_EXPLANATION = range(4)

# The Zone 4 scenes are the call-stack scene with a lab title (see ui/stage/frames.py).
LAB_TITLES = {
    "console": "Lab console: exception path",
    "lab_shelves": "Lab shelves: files and frames",
    "lab_toolbox": "Lab toolbox: imported tools",
}
# Zone 5: the object scene (ui/stage/objects.py).
OBJECT_TITLES = {
    "blueprint_hall": "Blueprint Hall: objects and name tags",
    "city_core": "City core: Glitch Prime's last stand",
}

RUN_HINT = "▶ Press Run to see what your code does."
START_HINT = "These are the starting values for this challenge. " + RUN_HINT
LOADING_START = "Loading the starting values…"
BELT_EMPTY = "The belt is empty. Your code will put crates on it."
MOTION_OFF = (
    "ℹ  Reduced motion is on, so the stage is hidden. The Variables tab below shows "
    "every value at every step; use Step and Back to move through the run."
)


class Workspace(QWidget):
    run_clicked = Signal()
    hint_clicked = Signal()
    reset_clicked = Signal()
    next_clicked = Signal()

    def __init__(
        self,
        stage_var: str,
        scene: str = "conveyor_belt",
        parent: QWidget | None = None,
        scene_style: str = "plain",
    ) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        vertical = QSplitter(Qt.Orientation.Vertical)
        top = QSplitter(Qt.Orientation.Horizontal)

        # Left: instructions, editor, buttons.
        left = panel()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(14, 12, 14, 12)
        self.kind_label = label("", "Muted")
        self.title_label = label("", "Heading")
        self.instructions = label("")
        self.hint_box = label("")
        self.hint_box.setTextFormat(Qt.TextFormat.PlainText)
        self.hint_box.setStyleSheet(
            f"border: 2px solid {theme.LIME}; border-radius: 8px; padding: 8px;"
        )
        self.hint_box.hide()
        self.use_hint_btn = button("Put this code in the editor")
        self.use_hint_btn.hide()
        self.editor = CodeEditor()
        self.editor.setMinimumHeight(160)
        ll.addWidget(self.kind_label)
        ll.addWidget(self.title_label)
        ll.addWidget(self.instructions)
        ll.addWidget(self.hint_box)
        ll.addWidget(self.use_hint_btn, 0, Qt.AlignmentFlag.AlignLeft)
        ll.addWidget(self.editor, 1)
        buttons = QHBoxLayout()
        self.run_btn = button("▶ Run  (Ctrl+Enter)", primary=True)
        self.hint_btn = button("? Ask Byte for a hint", tooltip="Hints never cost XP.")
        self.reset_btn = button("↺ Reset code")
        self.next_btn = button("Next ▶", primary=True)
        self.next_btn.setEnabled(False)
        # Per-run choice, preset from Settings: skip the animation and show the end state.
        self.instant = QCheckBox("⚡ Instant result")
        self.instant.setToolTip(
            "Skip the animation and show the final values and output at once. "
            "The replay controls still work afterwards."
        )
        self.instant.setAccessibleName("Instant result")
        buttons.addWidget(self.run_btn)
        buttons.addWidget(self.hint_btn)
        buttons.addWidget(self.reset_btn)
        buttons.addWidget(self.instant)
        buttons.addStretch(1)
        buttons.addWidget(self.next_btn)
        ll.addLayout(buttons)
        top.addWidget(left)

        # Right: stage, replay controls, feedback.
        right = panel()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(14, 12, 14, 12)
        rl.addWidget(label("Stage", "Heading"))
        self.boss_banner = label("", wrap=False)
        self.boss_banner.setStyleSheet(
            f"color: {theme.TEXT}; background: {theme.RAISED}; border: 2px solid {theme.PINK};"
            " border-radius: 8px; padding: 6px 10px; font-weight: 600;"
        )
        self.boss_banner.hide()
        rl.addWidget(self.boss_banner)
        self.stage = BeltStage()
        self.stage_off = label(
            "ℹ  The animation is off for this run. The Variables tab below shows "
            "every change exactly.",
            "Muted",
        )
        self.stage_off.hide()
        self.vault = VaultStage(style=scene_style)
        self.use_vault = scene == "memory_vault"
        self.grid = GridStage()
        self.lockers = LockerStage()
        self.frames = CallStackStage(LAB_TITLES.get(scene, ""))
        self.objects = ObjectStage(OBJECT_TITLES.get(scene, ""))
        # The scene drawn from snapshots, or None for the animated conveyor belt.
        self.scene_view: VaultStage | GridStage | LockerStage | CallStackStage | None = {
            "memory_vault": self.vault,
            "cargo_grid": self.grid,
            "locker_wall": self.lockers,
            "machine_forge": self.frames,
            "console": self.frames,
            "lab_shelves": self.frames,
            "lab_toolbox": self.frames,
            "blueprint_hall": self.objects,
            "city_core": self.objects,
        }.get(scene)
        self.reduced_motion = False
        self.motion_off = label(MOTION_OFF, "Muted")
        self.motion_off.hide()
        rl.addWidget(self.stage, 1)
        rl.addWidget(self.vault, 1)
        rl.addWidget(self.grid, 1)
        rl.addWidget(self.lockers, 1)
        rl.addWidget(self.frames, 1)
        rl.addWidget(self.objects, 1)
        rl.addWidget(self.stage_off)
        rl.addWidget(self.motion_off, 1)
        self.stage_hint = label(RUN_HINT, "Muted")
        rl.addWidget(self.stage_hint)
        self.controls = ReplayControls()
        rl.addWidget(self.controls)
        self.feedback = FeedbackBanner()
        rl.addWidget(self.feedback)
        top.addWidget(right)
        top.setSizes([520, 640])
        vertical.addWidget(top)

        # Lower dock tabs.
        self.tabs = QTabWidget()
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setFont(code_font(code_size() - 1))
        self.errors = QTextBrowser()
        self.variables = VariablesTable()
        self.explanation = QTextBrowser()
        self.tabs.addTab(self.output, "Output")
        self.tabs.addTab(self.errors, "Errors")
        self.tabs.addTab(self.variables, "Variables")
        self.tabs.addTab(self.explanation, "Explanation")
        vertical.addWidget(self.tabs)
        vertical.setSizes([560, 220])
        outer.addWidget(vertical)

        # Replay.
        self.replay = ReplayController(
            None if self.scene_view is not None else self.stage, stage_var, self
        )
        if self.use_vault:
            self.replay.snapshot_changed.connect(self.vault.show_snapshot)
        for scene_stage in (self.grid, self.lockers, self.frames, self.objects):
            if self.scene_view is scene_stage:
                self.replay.step_shown.connect(scene_stage.show_step)
                scene_stage.failed.connect(self._on_stage_failed)
        self.controls.back.connect(self.replay.step_back)
        self.controls.play_pause.connect(self.replay.toggle)
        self.controls.step.connect(self._manual_step)
        self.controls.skip.connect(self.replay.skip_to_next_change)
        self.controls.speed_changed.connect(self.replay.set_speed)
        self.replay.playing_changed.connect(self.controls.set_playing)
        self.replay.position_changed.connect(self._on_position)
        self.replay.snapshot_changed.connect(self.variables.show_snapshot)
        self.replay.explanation.connect(self._on_explanation)
        self.stage.failed.connect(self._on_stage_failed)

        self.run_btn.clicked.connect(self.run_clicked)
        self.editor.run_requested.connect(self.run_clicked)
        self.hint_btn.clicked.connect(self.hint_clicked)
        self.reset_btn.clicked.connect(self.reset_clicked)
        self.next_btn.clicked.connect(self.next_clicked)
        self.use_hint_btn.clicked.connect(self._use_hint)
        self._hint_code = ""
        self.shortcuts = bind(
            self,
            {
                "run": self.run_clicked.emit,
                "step": self._manual_step,
                "back": self.replay.step_back,
                "play": self.replay.toggle,
                "skip": self.replay.skip_to_next_change,
                "hint": self._shortcut_hint,
                "next": self._shortcut_next,
            },
        )
        self._set_tab_order()

    def _set_tab_order(self) -> None:
        c = self.controls
        chain: list[QWidget] = [
            self.use_hint_btn,
            self.editor,
            self.run_btn,
            self.hint_btn,
            self.reset_btn,
            self.instant,
            self.next_btn,
            c.back_btn,
            c.play_btn,
            c.step_btn,
            c.skip_btn,
            c.speed,
            self.tabs,
        ]
        for first, second in zip(chain, chain[1:]):
            QWidget.setTabOrder(first, second)

    def _shortcut_hint(self) -> None:
        if self.hint_btn.isVisible() and self.hint_btn.isEnabled():
            self.hint_clicked.emit()

    def _shortcut_next(self) -> None:
        if self.next_btn.isEnabled():
            self.next_btn.click()

    # ----- configuration -------------------------------------------------------------
    def configure(
        self,
        kind: str,
        title: str,
        instructions: str,
        code: str,
        read_only: bool = False,
        hints: bool = True,
        starting: bool = False,
    ) -> None:
        """Set up the workspace for a new task.

        ``starting`` means a setup run will deliver the starting values shortly
        (see ``show_starting_state``); until then the stage says it is loading.
        """
        self.kind_label.setText(kind)
        self.title_label.setText(title)
        self.instructions.setText(instructions)
        self.editor.setReadOnly(read_only)
        self.editor.set_code(code)
        self.hint_btn.setVisible(hints)
        self.reset_btn.setVisible(not read_only)
        self.hint_box.hide()
        self.use_hint_btn.hide()
        self.next_btn.setEnabled(False)
        self.feedback.clear_status()
        self.output.setPlainText("")
        self.errors.setPlainText("")
        self.explanation.setPlainText("")
        self.variables.reset()
        self.stage.set_state([])
        self.stage.set_caption(LOADING_START if starting else BELT_EMPTY)
        self.vault.reset(LOADING_START if starting else "")
        for scene_stage in (self.grid, self.lockers, self.frames, self.objects):
            scene_stage.reset(LOADING_START if starting else "Nothing here yet. Run your code!")
        self.stage_hint.setText(RUN_HINT)
        self.stage_hint.show()
        self._show_stage(True)

    def show_starting_state(self, result: RunResult) -> None:
        """Show the challenge's starting values (from its setup code) before any run."""
        self.replay.load(result)
        bound = bool(result.snapshots and result.snapshots[-1].get("bindings"))
        if not self.stage.values:
            self.stage.set_caption(BELT_EMPTY)
        self.stage_hint.setText(START_HINT if bound else RUN_HINT)
        self.stage_hint.show()

    def show_hint(self, text: str, code: str = "") -> None:
        self.hint_box.setText(text + (f"\n\n{code}" if code else ""))
        self.hint_box.setFont(code_font(code_size() - 1) if code else self.font())
        self.hint_box.show()
        self._hint_code = code
        self.use_hint_btn.setVisible(bool(code))

    def _use_hint(self) -> None:
        if self._hint_code:
            self.editor.set_code(self._hint_code)

    def set_running(self, running: bool) -> None:
        self.run_btn.setEnabled(not running)
        self.run_btn.setText("⏳ Running…" if running else "▶ Run  (Ctrl+Enter)")

    # ----- results -------------------------------------------------------------------
    def show_result(self, result: RunResult, error_text: str = "") -> None:
        out = result.stdout
        if result.output_truncated:
            out += "\n[Output was cut at 10,000 characters.]"
        self.output.setPlainText(out or "(nothing was printed)")
        self.errors.setPlainText(error_text or "✔ No errors.")
        if error_text:
            self.tabs.setCurrentIndex(TAB_ERRORS)
        elif self.tabs.currentIndex() == TAB_ERRORS:
            self.tabs.setCurrentIndex(TAB_VARIABLES)
        self.editor.set_error_line(result.error.line if result.error else None)
        self.stage_hint.hide()
        self.explanation.setPlainText("")
        self.variables.reset()
        self._show_stage(True)
        self.replay.stage_enabled = not self.reduced_motion
        self.replay.load(result)

    def _manual_step(self) -> None:
        self.replay.pause()
        self.replay.step_forward()

    def _on_position(self, index: int, total: int, line: object) -> None:
        self.controls.set_position(index, total, line if isinstance(line, int) else None)
        self.editor.set_exec_line(line if isinstance(line, int) and index else None)

    def _on_explanation(self, lines: list[str]) -> None:
        for text in lines:
            self.explanation.append(text)

    def _on_stage_failed(self, _message: str) -> None:
        self._show_stage(False)

    def _show_stage(self, visible: bool) -> None:
        moving = not self.reduced_motion
        view = self.scene_view
        self.stage.setVisible(visible and moving and view is None)
        # The vault never fails over to text; the grid and lockers can (see failed).
        self.vault.setVisible(moving and view is self.vault)
        for scene_stage in (self.grid, self.lockers, self.frames, self.objects):
            scene_stage.setVisible(visible and moving and view is scene_stage)
        self.stage_off.setVisible(not visible and moving and not self.use_vault)
        self.motion_off.setVisible(not moving)

    # ----- settings --------------------------------------------------------------------
    def set_reduced_motion(self, on: bool) -> None:
        """No animation at all: hide the stage and rely on the Variables panel."""
        self.reduced_motion = on
        self.replay.pause()
        self.replay.stage_enabled = not on
        self.frames.animate = not on
        self.objects.animate = not on
        if on:
            self.stage.stop()
            self.frames.finish_animation()
            self.objects.finish_animation()
            self.tabs.setCurrentIndex(TAB_VARIABLES)
        self._show_stage(True)

    def set_instant(self, on: bool) -> None:
        """Preset the Instant result box (the learner can still change it per run)."""
        self.instant.setChecked(on)

    def show_boss(self, left: int, total: int) -> None:
        """Glitch's health on a boss level: one heart per challenge not passed yet."""
        if left <= 0:
            text = "✔  Boss: Glitch is defeated!"
        else:
            hearts = " ".join(["♥"] * left + ["♡"] * (total - left))
            bugs = "bug" if left == 1 else "bugs"
            text = f"⚔  Boss: Glitch   {hearts}   ({left} {bugs} left to fix)"
        self.boss_banner.setText(text)
        self.boss_banner.show()

    def set_replay_speed(self, speed: float) -> None:
        index = self.controls.speed.findData(speed)
        if index >= 0:
            self.controls.speed.setCurrentIndex(index)
        self.replay.set_speed(speed)

    def apply_text_size(self) -> None:
        self.output.setFont(code_font(code_size() - 1))
        if self._hint_code:
            self.hint_box.setFont(code_font(code_size() - 1))

    def after_run(self, has_error: bool) -> None:
        """Start the replay, or jump straight to the final state.

        With reduced motion the stage is hidden; with Instant result the stage stays and
        shows the end state at once. Either way Back, Step and Play replay the run.
        """
        if self.reduced_motion:
            self.replay.jump_to_end()
            if not has_error:
                self.tabs.setCurrentIndex(TAB_VARIABLES)
        elif self.instant.isChecked():
            self.stage.stop()
            self.replay.jump_to_end()
        else:
            self.replay.play()
