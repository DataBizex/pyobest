"""Code that runs inside the isolated worker process.

The worker receives a request as JSON text, runs the learner code with
restricted builtins and the tracer, and sends back a RunResult as JSON text.
``execute`` is also usable in-process for tests of pure logic, but the app
always goes through ``runner.run_code``.
"""

from __future__ import annotations

import ast
import copy
import json
import sys
import time
import traceback
import types
from typing import Any

from pyobest.engine.sandbox.models import (
    TRACEBACK_KEEP,
    ErrorInfo,
    RunRequest,
    RunResult,
    call_text,
)
from pyobest.engine.sandbox.restricted import OutputBuffer, OutputLimitError, make_builtins
from pyobest.engine.sandbox.safety import scan
from pyobest.engine.sandbox.serialize import encode, safe_type_name
from pyobest.engine.sandbox.vfs import VirtualFiles
from pyobest.engine.tracer import LEARNER_FILENAME, Tracer

_SAFE_ARG_TYPES = (int, float, str, bool, type(None))


def _safe_message(exc: BaseException) -> str:
    """Exception text without calling methods on learner objects."""
    if type(exc).__module__ != "builtins":
        return ""
    args = exc.args
    if all(type(a) in _SAFE_ARG_TYPES for a in args):
        try:
            return str(exc)
        except Exception:  # pragma: no cover - defensive
            return ""
    return ""


def _learner_line(exc: BaseException) -> int | None:
    line = None
    for frame in traceback.extract_tb(exc.__traceback__):
        if frame.filename == LEARNER_FILENAME:
            line = frame.lineno
    return line


def _learner_traceback(exc: BaseException) -> list[list[Any]]:
    """The learner's frames of the traceback, outermost first, kept short for recursion."""
    frames: list[list[Any]] = [
        [frame.lineno, frame.name]
        for frame in traceback.extract_tb(exc.__traceback__)
        if frame.filename == LEARNER_FILENAME
    ]
    if len(frames) > 2 * TRACEBACK_KEEP:
        hidden = len(frames) - 2 * TRACEBACK_KEEP
        frames = frames[:TRACEBACK_KEEP] + [[0, f"+{hidden}"]] + frames[-TRACEBACK_KEEP:]
    return frames


def _run_calls(request: RunRequest, namespace: dict[str, Any], output: Any) -> list[dict[str, Any]]:
    """Call the learner's functions for call_returns checks (after the program, untraced)."""
    results: list[dict[str, Any]] = []
    for spec in request.calls:
        name = str(spec.get("function", ""))
        args = copy.deepcopy(list(spec.get("args") or []))
        kwargs = copy.deepcopy(dict(spec.get("kwargs") or {}))
        entry: dict[str, Any] = {
            "call": call_text(name, args, kwargs),
            "value": None,
            "type": "NoneType",
            "printed": "",
            "error": None,
        }
        fn = namespace.get(name)
        if not isinstance(fn, types.FunctionType):
            entry["error"] = "missing"
            results.append(entry)
            continue
        before = len(output.getvalue())
        try:
            value = fn(*args, **kwargs)
            entry["value"] = encode(value)
            entry["type"] = safe_type_name(value)
        except OutputLimitError:
            entry["error"] = "OutputLimit: it printed too much"
        except BaseException as exc:  # noqa: BLE001 - reported to the learner
            entry["error"] = f"{safe_type_name(exc)}: {_safe_message(exc)}"
        entry["printed"] = output.getvalue()[before:][:200]
        results.append(entry)
    return results


def check_syntax_and_safety(code: str) -> ErrorInfo | None:
    try:
        tree = ast.parse(code, filename=LEARNER_FILENAME)
    except SyntaxError as exc:
        return ErrorInfo(
            type=type(exc).__name__,
            message=exc.msg or "invalid syntax",
            line=exc.lineno,
            kind="syntax",
        )
    violations = scan(tree)
    if violations:
        first = violations[0]
        return ErrorInfo(type="SafetyError", message=first.message, line=first.line, kind="safety")
    return None


def execute(request: RunRequest) -> RunResult:
    start = time.perf_counter()
    result = RunResult()
    error = check_syntax_and_safety(request.code)
    if error is not None:
        result.error = error
        result.duration_ms = int((time.perf_counter() - start) * 1000)
        return result

    tracer: Tracer | None = None

    def on_write(text: str) -> None:
        if tracer is not None:
            tracer.record_output(text)

    output = OutputBuffer(request.max_output, on_write)
    lab_files = VirtualFiles(request.files)
    namespace: dict[str, Any] = {
        "__builtins__": make_builtins(output, request.inputs, lab_files),
        "__name__": "__main__",
    }

    old_limit = sys.getrecursionlimit()
    try:
        if request.setup_code.strip():
            exec(compile(request.setup_code, "<setup>", "exec"), namespace)  # noqa: S102
        code_obj = compile(request.code, LEARNER_FILENAME, "exec")
        tracer = Tracer(namespace, request.code, request.watch, request.max_steps, lab_files.files)
        tracer.baseline()
        result.snapshots.append(tracer.initial_snapshot())
        if not request.trace:
            tracer.stopped = True
        sys.setrecursionlimit(request.recursion_limit + _depth())
        try:
            tracer.install()
            exec(code_obj, namespace)  # noqa: S102
        finally:
            tracer.uninstall()
            sys.setrecursionlimit(old_limit)
        tracer.finish()
    except OutputLimitError:
        result.output_truncated = True
        if tracer is not None:
            tracer.uninstall()
            tracer.finish()
        result.error = ErrorInfo(
            type="OutputLimit",
            message=f"Your program printed more than {request.max_output} characters, "
            "so it was stopped.",
            line=tracer.current_line if tracer else None,
            kind="limit",
        )
    except RecursionError as exc:
        sys.setrecursionlimit(old_limit)
        if tracer is not None:
            tracer.uninstall()
            tracer.stopped = True
        result.error = ErrorInfo(
            "RecursionError",
            _safe_message(exc),
            _learner_line(exc),
            traceback=_learner_traceback(exc),
        )
    except BaseException as exc:  # noqa: BLE001 - every learner error is reported
        if tracer is not None:
            tracer.uninstall()
        line = _learner_line(exc)
        message = _safe_message(exc)
        type_name = safe_type_name(exc)
        if isinstance(exc, SyntaxError):  # raised by setup code only
            line, message = exc.lineno, exc.msg or message
        result.error = ErrorInfo(type_name, message, line, traceback=_learner_traceback(exc))
        if tracer is not None:
            tracer.record_exception(type_name, message, line)

    result.stdout = output.getvalue()
    if result.error is None and request.calls:
        # The checked calls print into the same buffer; keep their text apart.
        sys.setrecursionlimit(request.recursion_limit + _depth())
        try:
            result.call_results = _run_calls(request, namespace, output)
        finally:
            sys.setrecursionlimit(old_limit)
    result.functions = sorted(
        name
        for name, value in namespace.items()
        if isinstance(value, types.FunctionType)
        and value.__code__.co_filename == LEARNER_FILENAME
        and not name.startswith("_")
    )
    result.files = dict(lab_files.files)
    result.output_truncated = result.output_truncated or output.truncated
    if tracer is not None:
        result.events = tracer.events
        result.snapshots.extend(tracer.snapshots)
        _fill_final(result, namespace, tracer)
    result.duration_ms = int((time.perf_counter() - start) * 1000)
    return result


def _depth() -> int:
    frame = sys._getframe()
    depth = 0
    while frame is not None:
        depth += 1
        frame = frame.f_back  # type: ignore[assignment]
    return depth


def _fill_final(result: RunResult, namespace: dict[str, Any], tracer: Tracer) -> None:
    for name in tracer._visible_names():
        value = namespace[name]
        result.final_variables[name] = encode(value)
        result.final_types[name] = safe_type_name(value)
        result.object_ids[name] = tracer.object_id(value)


def _prepare_guard() -> None:
    """Load the allowed modules, then install the audit-hook guard (worker only)."""
    import importlib

    from pyobest.engine.sandbox import guard
    from pyobest.engine.sandbox.safety import ALLOWED_MODULES

    for name in sorted(ALLOWED_MODULES) + ["collections.abc", "json.decoder", "json.encoder"]:
        importlib.import_module(name)
    guard.install()


def worker_entry(conn: Any) -> None:
    """Process target: wait for the request, run it, reply with JSON text."""
    try:
        conn.send_bytes(b"ready")
        raw = conn.recv_bytes()
        request = RunRequest.from_dict(json.loads(raw.decode("utf-8")))
        _prepare_guard()
        result = execute(request)
        result.guarded = True
        payload = json.dumps(result.to_dict())
    except BaseException as exc:  # noqa: BLE001
        fallback = RunResult(error=ErrorInfo("WorkerError", type(exc).__name__, None, "limit"))
        payload = json.dumps(fallback.to_dict())
    try:
        conn.send_bytes(payload.encode("utf-8"))
    finally:
        conn.close()
