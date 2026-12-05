"""The --self-test command line: no window, real worker, exit code tells the result."""

from __future__ import annotations

import os
import subprocess
import sys

from pyobest.services import selftest
from pyobest.services.selftest import Problem, run_self_test


def _cli(*args: str, tmp_path) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYOBEST_DATA_DIR": str(tmp_path / "data")}
    return subprocess.run(
        [sys.executable, "-m", "pyobest", *args],
        capture_output=True,
        text=True,
        timeout=300,
        env=env,
    )


def test_cli_self_test_passes_and_writes_a_report(tmp_path):
    report = tmp_path / "report.txt"
    out = _cli("--self-test", "--only", "L01,L05", "--report", str(report), tmp_path=tmp_path)
    assert out.returncode == 0, out.stdout + out.stderr
    text = report.read_text(encoding="utf-8")
    assert "Levels: L01, L05" in text
    assert "SELF-TEST PASSED" in text and "SELF-TEST PASSED" in out.stdout
    assert ", 0 problems" in text
    assert not (tmp_path / "data").exists() or not any((tmp_path / "data").iterdir())


def test_cli_self_test_fails_when_no_level_matches(tmp_path):
    out = _cli("--self-test", "--only", "L99", tmp_path=tmp_path)
    assert out.returncode == 1
    assert "SELF-TEST FAILED" in out.stdout


def test_a_problem_gives_a_non_zero_exit_code(tmp_path, monkeypatch):
    monkeypatch.setattr(selftest, "check_worker", lambda: (8, []))
    monkeypatch.setattr(
        selftest,
        "check_levels",
        lambda levels: (3, [Problem("L01", "fill", "solution 1 failed: broken")]),
    )
    lines: list[str] = []
    code = run_self_test(only=["L01"], report=tmp_path / "r.txt", out=lines.append)
    assert code == 1
    assert "FAIL L01/fill: solution 1 failed: broken" in lines
    assert lines[-1] == "SELF-TEST FAILED"


def test_worker_checks_pass_in_source_mode():
    count, problems = selftest.check_worker()
    assert count == 8 and problems == []


def test_review_and_start_check_questions_pass_through_the_worker():
    from pyobest.content.loader import load_level
    from pyobest.services.selftest import check_questions

    count, problems = check_questions([load_level("L01"), load_level("X1")])
    assert count == 2 + 5 and problems == []
