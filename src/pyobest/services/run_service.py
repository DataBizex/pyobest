"""Run learner code on a background thread so the UI never freezes."""

from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QThread, Signal

from pyobest.engine.sandbox import ErrorInfo, RunRequest, RunResult, run_code

log = logging.getLogger("pyobest.run")


class _RunThread(QThread):
    done = Signal(object)

    def __init__(self, request: RunRequest, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.request = request

    def run(self) -> None:
        try:
            result = run_code(self.request)
        except Exception as exc:  # noqa: BLE001 - never crash the UI on a run
            log.exception("The code runner failed")
            result = RunResult(error=ErrorInfo("WorkerError", str(exc), None, "limit"))
        self.done.emit(result)


class RunService(QObject):
    """Starts one run at a time. ``finished`` carries (tag, RunResult)."""

    started = Signal(str)
    finished = Signal(str, object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._thread: _RunThread | None = None
        self._tag = ""

    @property
    def tag(self) -> str:
        """Tag of the run in progress ("" when idle)."""
        return self._tag if self._thread is not None else ""

    @property
    def busy(self) -> bool:
        return self._thread is not None

    def run(self, request: RunRequest, tag: str = "") -> bool:
        if self._thread is not None:
            return False
        self._tag = tag
        thread = _RunThread(request, self)
        thread.done.connect(self._on_done)
        thread.finished.connect(thread.deleteLater)
        self._thread = thread
        self.started.emit(tag)
        thread.start()
        return True

    def _on_done(self, result: RunResult) -> None:
        self._thread = None
        if result.error is not None and result.error.type in ("WorkerCrash", "WorkerError"):
            log.warning("Code runner problem: %s: %s", result.error.type, result.error.message)
        self.finished.emit(self._tag, result)

    def wait(self, ms: int = 10_000) -> None:
        if self._thread is not None:
            self._thread.wait(ms)
