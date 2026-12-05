"""Self-test: every level's solutions and wrong attempts through the real worker process.

Used by ``tools/run_solutions.py`` during development and by ``Pyobest.exe --self-test``
in a frozen build, where it proves that the worker process starts, finds its code and
the level files, and runs learner code with its limits and guard in place.
"""

from __future__ import annotations

import sys
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from pyobest.content.loader import all_content, load_concepts, load_start_check
from pyobest.content.models import Level, Predict
from pyobest.engine.sandbox import RunRequest, run_code
from pyobest.services.grading import grade


@dataclass
class Problem:
    level: str
    challenge: str
    what: str


def check_levels(levels: Iterable[Level] | None = None) -> tuple[int, list[Problem]]:
    """Solutions (and Byte's full-solution hint) must pass; wrong attempts must fail
    with their expected feedback. Returns (attempts checked, problems)."""
    checked = 0
    problems: list[Problem] = []
    for level in levels if levels is not None else all_content():
        for ch in level.challenges:
            for i, solution in enumerate(ch.solutions + [ch.hints.solution]):
                checked += 1
                g = grade(level, ch, solution)
                if not g.passed:
                    problems.append(
                        Problem(level.id, ch.id, f"solution {i + 1} failed: {g.full_feedback}")
                    )
            for attempt in ch.wrong_attempts:
                checked += 1
                g = grade(level, ch, attempt.code)
                if g.passed:
                    problems.append(
                        Problem(level.id, ch.id, f"wrong attempt passed: {attempt.code!r}")
                    )
                elif attempt.expected_feedback not in g.full_feedback:
                    problems.append(
                        Problem(
                            level.id,
                            ch.id,
                            f"wrong attempt {attempt.code!r}: expected "
                            f"{attempt.expected_feedback!r} in feedback, got {g.full_feedback!r}",
                        )
                    )
    return checked, problems


def _predict_problem(where: str, name: str, p: Predict) -> Problem | None:
    result = run_code(RunRequest(code=p.code, setup_code=p.setup))
    if not result.ok:
        return Problem(where, name, f"question failed to run: {result.error}")
    if p.options[p.answer] not in result.stdout:
        return Problem(where, name, f"answer {p.options[p.answer]!r} not in {result.stdout!r}")
    return None


def check_questions(levels: Iterable[Level] | None = None) -> tuple[int, list[Problem]]:
    """Review-only questions and the starting-point check, through the worker.

    Also proves that the concept inventory and the check ship with the build.
    """
    problems: list[Problem] = []
    checked = 0
    if not load_concepts().concepts:
        problems.append(Problem("content", "concepts", "the concept inventory is empty"))
    for level in levels if levels is not None else all_content():
        for i, q in enumerate(level.review_questions):
            checked += 1
            problem = _predict_problem(level.id, f"review question {i + 1}", q)
            if problem is not None:
                problems.append(problem)
    for i, sq in enumerate(load_start_check().questions):
        checked += 1
        problem = _predict_problem("start check", f"question {i + 1}", sq.predict)
        if problem is not None:
            problems.append(problem)
    return checked, problems


def check_worker() -> tuple[int, list[Problem]]:
    """The worker itself: it runs, the guard is on, and the limits and refusals hold."""
    problems: list[Problem] = []

    def expect(name: str, ok: bool, detail: str) -> None:
        if not ok:
            problems.append(Problem("worker", name, detail))

    result = run_code(RunRequest(code="total = 0\nfor n in range(3):\n    total = total + n\n"))
    expect("runs", result.ok, f"a simple program failed: {result.error}")
    expect("guard", result.guarded, "the audit-hook guard was not installed in the worker")
    expect("trace", len(result.snapshots) > 1, "no snapshots were recorded")

    result = run_code(RunRequest(code="import statistics\nx = statistics.sys\n"))
    expect("module view", not result.ok, "statistics.sys was reachable")

    result = run_code(RunRequest(code="import socket\n"))
    expect(
        "blocked import",
        result.error is not None and result.error.kind == "safety",
        f"import socket was not refused: {result.error}",
    )

    result = run_code(RunRequest(code="while True:\n    pass\n", time_limit_s=1.0))
    expect("time limit", result.timed_out, f"an endless loop was not stopped: {result.error}")

    # Paths that import modules lazily inside the worker after the guard is on (in a
    # frozen build those modules come from the bundle, so this proves they still load).
    result = run_code(RunRequest(code="data = 'café'.encode('utf-16')\nsize = len(data)\n"))
    expect("lazy import", result.ok, f"a codec could not be loaded: {result.error}")
    result = run_code(RunRequest(code="crates = [1]\nx = crates[5]\n"))
    expect(
        "error line",
        result.error is not None and result.error.type == "IndexError" and result.error.line == 2,
        f"a runtime error was not reported with its line: {result.error}",
    )
    result = run_code(RunRequest(code="def f(n):\n    return f(n + 1)\nf(0)\n"))
    expect(
        "recursion",
        result.error is not None and result.error.type == "RecursionError",
        f"deep recursion was not stopped cleanly: {result.error}",
    )
    return 8, problems


def run_self_test(
    only: Iterable[str] | None = None,
    report: Path | None = None,
    out: Callable[[str], None] | None = None,
) -> int:
    """Run the self-test, print and optionally save a report. Returns the exit code."""
    lines: list[str] = []

    def say(text: str) -> None:
        lines.append(text)
        if out is not None:
            out(text)

    from pyobest import __version__

    start = time.perf_counter()
    frozen = bool(getattr(sys, "frozen", False))
    say(f"Pyobest {__version__} self-test ({'frozen build' if frozen else 'source'})")
    wanted = {x.strip().upper() for x in only} if only else None
    levels = [lv for lv in all_content() if wanted is None or lv.id in wanted]
    say(f"Levels: {', '.join(lv.id for lv in levels) or 'none'}")
    worker_checks, problems = check_worker()
    level_checks, level_problems = check_levels(levels)
    problems += level_problems
    question_checks, question_problems = check_questions(levels)
    problems += question_problems
    for p in problems:
        say(f"FAIL {p.level}/{p.challenge}: {p.what}")
    seconds = time.perf_counter() - start
    say(
        f"{level_checks} attempts, {question_checks} questions and {worker_checks} worker "
        f"checks, {len(problems)} problems ({seconds:.1f} s)"
    )
    ok = not problems and bool(levels)
    say("SELF-TEST PASSED" if ok else "SELF-TEST FAILED")
    if report is not None:
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0 if ok else 1
