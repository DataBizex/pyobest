"""Replay controller: walks through recorded snapshots and drives the stage."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal

from pyobest.engine.animator.planner import describe_step, plan_step, value_at
from pyobest.engine.events import changed_steps, events_by_step
from pyobest.engine.sandbox import RunResult
from pyobest.ui.stage.belt import BeltStage

QUIET_STEP_MS = 260


class ReplayController(QObject):
    """Holds a run's snapshots; index 0 is the state before the first line."""

    position_changed = Signal(int, int, object)  # index, total, line
    snapshot_changed = Signal(object)  # snapshot dict
    explanation = Signal(list)  # lines for the current step
    playing_changed = Signal(bool)
    # For snapshot scenes (grid, lockers): previous snapshot (or None), the snapshot now
    # shown, and the versioned events recorded for this step.
    step_shown = Signal(object, object, list)

    def __init__(self, stage: BeltStage | None, stage_var: str, parent: QObject | None = None):
        super().__init__(parent)
        self.stage = stage
        self.stage_var = stage_var
        self.snapshots: list[dict[str, Any]] = []
        self.by_step: dict[int, list[dict[str, Any]]] = {}
        self.change_steps: list[int] = []
        self.index = 0
        self.playing = False
        self.speed = 1.0
        self.stage_enabled = stage is not None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._tick)
        if stage is not None:
            stage.animation_finished.connect(self._on_anim_done)
            stage.failed.connect(self._on_stage_failed)

    # ----- loading ---------------------------------------------------------------------
    def load(self, result: RunResult) -> None:
        self.pause()
        self.snapshots = list(result.snapshots) or [
            {"step": 0, "line": 0, "bindings": {}, "objects": {}}
        ]
        self.by_step = events_by_step(result.events)
        # Exceptions and fallbacks may sit on a step with no snapshot; keep them visible.
        self.change_steps = changed_steps(result.events)
        self.index = 0
        self._show_instant()

    @property
    def total(self) -> int:
        return max(0, len(self.snapshots) - 1)

    def current_snapshot(self) -> dict[str, Any]:
        return self.snapshots[self.index] if self.snapshots else {}

    def current_line(self) -> int | None:
        line = self.current_snapshot().get("line")
        return int(line) if line else None

    # ----- controls ----------------------------------------------------------------------
    def set_speed(self, speed: float) -> None:
        self.speed = speed
        if self.stage is not None:
            self.stage.speed = speed

    def play(self) -> None:
        if self.index >= self.total:
            self.index = 0
            self._show_instant()
        self.playing = True
        self.playing_changed.emit(True)
        self._timer.start(10)

    def pause(self) -> None:
        if self.playing:
            self.playing = False
            self.playing_changed.emit(False)
        self._timer.stop()

    def toggle(self) -> None:
        if self.playing:
            self.pause()
        else:
            self.play()

    def step_forward(self) -> bool:
        if self.index >= self.total:
            self.pause()
            return False
        prev = self.snapshots[self.index]
        self.index += 1
        snap = self.snapshots[self.index]
        events = self.by_step.get(int(snap["step"]), [])
        self._emit_position()
        self.snapshot_changed.emit(snap)
        self.step_shown.emit(prev, snap, events)
        self.explanation.emit(describe_step(events))
        animated = False
        if self.stage is not None and self.stage_enabled:
            plan = plan_step(events, self.stage_var, prev, snap)
            if plan is not None:
                self.stage.play(plan)
                animated = True
        if self.playing and not animated:
            self._timer.start(int(QUIET_STEP_MS / self.speed))
        return True

    def step_back(self) -> None:
        self.pause()
        if self.index > 0:
            self.index -= 1
        self._show_instant()

    def skip_to_next_change(self) -> None:
        """Jump (without animation) to just before the next change, then play it."""
        self.pause()
        current_step = int(self.current_snapshot().get("step", 0))
        target = next((s for s in self.change_steps if s > current_step), None)
        if target is None:
            self.index = self.total
            self._show_instant()
            return
        for i, snap in enumerate(self.snapshots):
            if int(snap["step"]) == target:
                self.index = max(0, i - 1)
                break
        self._show_instant()
        self.step_forward()

    def jump_to_end(self) -> None:
        self.pause()
        self.index = self.total
        self._show_instant()

    # ----- internals ---------------------------------------------------------------------
    def _emit_position(self) -> None:
        self.position_changed.emit(self.index, self.total, self.current_line())

    def _show_instant(self) -> None:
        snap = self.current_snapshot()
        if self.stage is not None and self.stage_enabled:
            bound, value = value_at(snap, self.stage_var)
            label = None
            if bound and not isinstance(value, list):
                from pyobest.engine.sandbox.serialize import display

                label = f"{self.stage_var} = {display(value)}"
            self.stage.set_caption("")
            self.stage.set_state(
                value if isinstance(value, list) else ([] if not bound else None), label
            )
        self._emit_position()
        self.snapshot_changed.emit(snap)
        events = self.by_step.get(int(snap.get("step", 0)), []) if self.index else []
        prev = self.snapshots[self.index - 1] if self.index > 0 else None
        self.step_shown.emit(prev, snap, events)
        self.explanation.emit(describe_step(events))

    def _tick(self) -> None:
        if self.playing:
            self.step_forward()

    def _on_anim_done(self) -> None:
        if self.playing:
            self._timer.start(int(120 / self.speed))

    def _on_stage_failed(self, _message: str) -> None:
        self.stage_enabled = False
