"""Start learner code in a separate process and enforce limits.

Each run uses a fresh ``spawn`` process. The parent:
- waits for the worker to signal it is ready (process start-up is not counted),
- on Windows, puts the worker in a Job Object (memory, CPU time, one active
  process, kill on close) when pywin32 is available,
- sends the request, then watches wall time and memory (psutil),
- kills the whole process tree on timeout or memory overuse.
"""

from __future__ import annotations

import json
import multiprocessing as mp
import sys
import time
from typing import Any

import psutil

from pyobest.engine.sandbox.models import ErrorInfo, RunRequest, RunResult
from pyobest.engine.sandbox.worker import check_syntax_and_safety, worker_entry

STARTUP_TIMEOUT_S = 20.0
POLL_INTERVAL_S = 0.02
# Hard Job Object ceiling; the softer psutil watch uses request.memory_limit_mb.
JOB_MEMORY_FACTOR = 2


class _JobObject:
    """Windows Job Object wrapper. Does nothing when pywin32 is missing."""

    def __init__(self, pid: int, memory_mb: int, cpu_seconds: float) -> None:
        self.handle: Any = None
        if sys.platform != "win32":
            return
        try:
            import win32api
            import win32con
            import win32job
        except ImportError:
            return
        try:
            job = win32job.CreateJobObject(None, "")
            info = win32job.QueryInformationJobObject(
                job, win32job.JobObjectExtendedLimitInformation
            )
            basic = info["BasicLimitInformation"]
            basic["LimitFlags"] = (
                win32job.JOB_OBJECT_LIMIT_PROCESS_MEMORY
                | win32job.JOB_OBJECT_LIMIT_PROCESS_TIME
                | win32job.JOB_OBJECT_LIMIT_ACTIVE_PROCESS
                | win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
                | win32job.JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION
            )
            basic["ActiveProcessLimit"] = 1
            basic["PerProcessUserTimeLimit"] = int(cpu_seconds * 10_000_000)
            info["ProcessMemoryLimit"] = memory_mb * 1024 * 1024
            win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info)
            access = win32con.PROCESS_SET_QUOTA | win32con.PROCESS_TERMINATE
            proc = win32api.OpenProcess(access, False, pid)
            try:
                win32job.AssignProcessToJobObject(job, proc)
            finally:
                win32api.CloseHandle(proc)
            self.handle = job
        except Exception:  # noqa: BLE001 - job limits are an extra layer only
            self.handle = None

    def terminate(self) -> None:
        if self.handle is None:
            return
        try:
            import win32job

            win32job.TerminateJobObject(self.handle, 1)
        except Exception:  # noqa: BLE001
            pass

    def close(self) -> None:
        if self.handle is None:
            return
        try:
            self.handle.Close()
        except Exception:  # noqa: BLE001
            pass
        self.handle = None


def _kill_tree(pid: int) -> None:
    try:
        parent = psutil.Process(pid)
    except psutil.Error:
        return
    procs = [parent]
    try:
        procs += parent.children(recursive=True)
    except psutil.Error:
        pass
    for proc in procs:
        try:
            proc.kill()
        except psutil.Error:
            pass
    psutil.wait_procs(procs, timeout=2)


def _rss_mb(proc: psutil.Process) -> float:
    try:
        total = proc.memory_info().rss
        for child in proc.children(recursive=True):
            try:
                total += child.memory_info().rss
            except psutil.Error:
                pass
        return total / (1024 * 1024)
    except psutil.Error:
        return 0.0


def run_code(request: RunRequest) -> RunResult:
    """Run learner code in an isolated worker process and return its result."""
    start = time.perf_counter()

    # Syntax and safety problems are reported without starting a process.
    early = check_syntax_and_safety(request.code)
    if early is not None:
        return RunResult(error=early, duration_ms=int((time.perf_counter() - start) * 1000))

    ctx = mp.get_context("spawn")
    parent_conn, child_conn = ctx.Pipe(duplex=True)
    process = ctx.Process(target=worker_entry, args=(child_conn,), daemon=True)
    process.start()
    child_conn.close()
    job: _JobObject | None = None
    pid = process.pid or 0
    try:
        if not _poll(parent_conn, STARTUP_TIMEOUT_S):
            return _failure("WorkerError", "The code runner did not start.", start)
        parent_conn.recv_bytes()  # "ready"
        job = _JobObject(
            pid,
            request.memory_limit_mb * JOB_MEMORY_FACTOR,
            request.time_limit_s + 2.0,
        )
        parent_conn.send_bytes(json.dumps(request.to_dict()).encode("utf-8"))
        run_start = time.perf_counter()
        ps_proc = psutil.Process(pid)
        while True:
            ready = _poll(parent_conn, POLL_INTERVAL_S)
            if ready is None:
                return _crashed(request, start)
            if ready:
                try:
                    raw = parent_conn.recv_bytes()
                except (EOFError, OSError):
                    return _crashed(request, start)
                result = RunResult.from_dict(json.loads(raw.decode("utf-8")))
                result.duration_ms = int((time.perf_counter() - run_start) * 1000)
                return result
            elapsed = time.perf_counter() - run_start
            if elapsed > request.time_limit_s:
                _stop(job, pid)
                return RunResult(
                    error=ErrorInfo(
                        "Timeout",
                        f"Your code ran for more than {request.time_limit_s:g} seconds, "
                        "so it was stopped. Check for a loop that never ends.",
                        None,
                        "limit",
                    ),
                    timed_out=True,
                    duration_ms=int(elapsed * 1000),
                )
            if _rss_mb(ps_proc) > request.memory_limit_mb:
                _stop(job, pid)
                return RunResult(
                    error=ErrorInfo(
                        "MemoryLimit",
                        f"Your code used more than about {request.memory_limit_mb} MB "
                        "of memory, so it was stopped.",
                        None,
                        "limit",
                    ),
                    memory_exceeded=True,
                    duration_ms=int(elapsed * 1000),
                )
            if not process.is_alive() and not _poll(parent_conn, 0):
                return _crashed(request, start)
    finally:
        if process.is_alive():
            _stop(job, pid)
        if job is not None:
            job.close()
        parent_conn.close()
        process.join(timeout=2)


def _poll(conn: Any, timeout: float) -> bool | None:
    """Like ``conn.poll`` but returns None instead of raising when the worker is gone."""
    try:
        return bool(conn.poll(timeout))
    except (EOFError, OSError):
        return None


def _stop(job: _JobObject | None, pid: int) -> None:
    if job is not None:
        job.terminate()
    _kill_tree(pid)


def _crashed(request: RunRequest, start: float) -> RunResult:
    """The worker ended without a result (killed, crashed, or stopped by a Job Object limit).

    The reason is not known for sure, so the message does not guess; the learner can
    simply run again, because every run starts a fresh worker.
    """
    return RunResult(
        error=ErrorInfo(
            "WorkerCrash",
            "The code runner stopped before it could finish. Press Run to try again.",
            None,
            "limit",
        ),
        duration_ms=int((time.perf_counter() - start) * 1000),
    )


def _failure(type_name: str, message: str, start: float) -> RunResult:
    return RunResult(
        error=ErrorInfo(type_name, message, None, "limit"),
        duration_ms=int((time.perf_counter() - start) * 1000),
    )
