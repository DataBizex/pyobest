"""Check every level: solutions must pass, wrong attempts must fail with their feedback.

Usage: python tools/run_solutions.py
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pyobest.content.loader import all_levels  # noqa: E402
from pyobest.services.grading import grade  # noqa: E402


@dataclass
class Problem:
    level: str
    challenge: str
    what: str


def check_all() -> tuple[int, list[Problem]]:
    checked = 0
    problems: list[Problem] = []
    for level in all_levels():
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


def main() -> int:
    checked, problems = check_all()
    for p in problems:
        print(f"FAIL {p.level}/{p.challenge}: {p.what}")
    print(f"{checked} attempts checked, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
