"""Request and result types passed between the app and the worker process.

Both types convert to and from plain JSON-safe dicts, because the worker sends
its result back as JSON text (never pickle), so the parent never unpickles data
produced next to learner code.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from pyobest.engine.events import SCHEMA_VERSION

DEFAULT_TIME_LIMIT_S = 3.0
DEFAULT_MAX_OUTPUT = 10_000
DEFAULT_MEMORY_LIMIT_MB = 256
DEFAULT_MAX_STEPS = 2_000
DEFAULT_RECURSION_LIMIT = 200
# Tracebacks keep the first and last few learner frames (deep recursion stays short).
TRACEBACK_KEEP = 6


def call_text(
    function: str, args: list[Any] | None = None, kwargs: dict[str, Any] | None = None
) -> str:
    """How a checked call is written, for example double_energy(7) or make(name='Bo')."""
    parts = [repr(a) for a in args or []]
    parts += [f"{k}={v!r}" for k, v in (kwargs or {}).items()]
    return f"{function}({', '.join(parts)})"


@dataclass
class RunRequest:
    code: str
    setup_code: str = ""
    inputs: list[str] = field(default_factory=list)
    watch: list[str] | None = None
    trace: bool = True
    time_limit_s: float = DEFAULT_TIME_LIMIT_S
    max_output: int = DEFAULT_MAX_OUTPUT
    memory_limit_mb: int = DEFAULT_MEMORY_LIMIT_MB
    max_steps: int = DEFAULT_MAX_STEPS
    recursion_limit: int = DEFAULT_RECURSION_LIMIT
    # Learner functions to call after the program ran, untraced, for call_returns checks:
    # [{"function": name, "args": [...], "kwargs": {...}}]
    calls: list[dict[str, Any]] = field(default_factory=list)
    # Virtual lab files the program can open(): {name: text}.
    files: dict[str, str] = field(default_factory=dict)
    # Run the learner's test functions (names starting with test_) after the program,
    # and again with each patch (code that replaces something with a broken version).
    run_tests: bool = False
    test_patches: list[str] = field(default_factory=list)
    # The names of the learner's test functions start with this.
    test_prefix: str = "test_"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RunRequest:
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class ErrorInfo:
    type: str
    message: str
    line: int | None = None
    # "syntax", "safety", "runtime" or "limit"
    kind: str = "runtime"
    # The learner's part of the traceback, outermost first: [line, function name]
    # ("<module>" for the main program). [0, "+N"] stands for N frames left out.
    traceback: list[list[Any]] = field(default_factory=list)
    # For an AssertionError: the assertion's text and the values of both sides
    # (see testing.py), so feedback can say which assertion failed and why.
    assertion: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> ErrorInfo | None:
        return None if data is None else cls(**data)


@dataclass
class RunResult:
    stdout: str = ""
    error: ErrorInfo | None = None
    # name -> encoded safe value (see serialize.py)
    final_variables: dict[str, Any] = field(default_factory=dict)
    # name -> Python type name
    final_types: dict[str, str] = field(default_factory=dict)
    # name -> run-local object id (obj_1, obj_2, ...)
    object_ids: dict[str, str] = field(default_factory=dict)
    # versioned event list (see events.py)
    events: list[dict[str, Any]] = field(default_factory=list)
    # one snapshot per traced step: {"step", "line", "bindings", "objects"}
    snapshots: list[dict[str, Any]] = field(default_factory=list)
    schema_version: str = SCHEMA_VERSION
    timed_out: bool = False
    memory_exceeded: bool = False
    output_truncated: bool = False
    duration_ms: int = 0
    # True when the run happened in a worker process with the audit-hook guard on.
    guarded: bool = False
    # Names that point to the learner's own functions at the end of the run.
    functions: list[str] = field(default_factory=list)
    # One entry per RunRequest.calls item: {"call", "value", "type", "printed", "error"}
    # ("error" is None, "missing" when there is no such function, or "Type: message").
    call_results: list[dict[str, Any]] = field(default_factory=list)
    # The virtual lab files at the end of the run: {name: text}.
    files: dict[str, str] = field(default_factory=dict)
    # One entry per test run: {"patch": "" or the patch code, "tests": [{"name",
    # "passed", "detail"}]}; detail is an assertion dict, {"error": text} or
    # {"returned": False}.
    test_runs: list[dict[str, Any]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.error is None and not self.timed_out and not self.memory_exceeded

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["error"] = self.error.to_dict() if self.error else None
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RunResult:
        data = dict(data)
        data["error"] = ErrorInfo.from_dict(data.get("error"))
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in data.items() if k in known})
