"""Check every level: solutions must pass, wrong attempts must fail with their feedback.

Usage: python tools/run_solutions.py

The checks live in pyobest.services.selftest, so the frozen build can run the same
checks with ``Pyobest.exe --self-test``.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pyobest.services.selftest import Problem, check_levels  # noqa: E402

__all__ = ["Problem", "check_all", "main"]


def check_all() -> tuple[int, list[Problem]]:
    return check_levels()


def main() -> int:
    checked, problems = check_all()
    for p in problems:
        print(f"FAIL {p.level}/{p.challenge}: {p.what}")
    print(f"{checked} attempts checked, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
