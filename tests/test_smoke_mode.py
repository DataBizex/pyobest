"""The --smoke-test mode used on the frozen build, run here from source."""

from __future__ import annotations

import json
import os
import subprocess
import sys


def _smoke(phase: str, tmp_path, data_dir) -> tuple[int, dict]:
    report = tmp_path / f"{phase}.json"
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    env.pop("PYOBEST_DATA_DIR", None)  # the smoke test must use --data-dir only
    out = subprocess.run(
        [
            sys.executable,
            "-m",
            "pyobest",
            "--smoke-test",
            phase,
            "--report",
            str(report),
            "--data-dir",
            str(data_dir),
        ],
        capture_output=True,
        text=True,
        timeout=300,
        env=env,
    )
    return out.returncode, json.loads(report.read_text(encoding="utf-8"))


def test_setup_then_verify_in_two_launches(tmp_path):
    data = tmp_path / "data"
    code, setup = _smoke("setup", tmp_path, data)
    assert code == 0, setup
    assert setup["checks"]["belt animates"] and setup["checks"]["level 1 replay plays to the end"]
    code, verify = _smoke("verify", tmp_path, data)
    assert code == 0, verify
    assert verify["checks"]["settings persist after restart"]
    assert verify["checks"]["progress persists after restart"]
    assert verify["checks"]["playtest log export works"]
    assert (data / "progress.db").exists()
    shots = sorted(p.name for p in (tmp_path / "smoke-screens").glob("*.png"))
    assert len(shots) == 5


def test_verify_fails_without_a_setup_launch(tmp_path):
    code, verify = _smoke("verify", tmp_path, tmp_path / "fresh")
    assert code == 1
    assert verify["checks"]["no welcome after the first launch"] is False
    assert verify["checks"]["progress persists after restart"] is False
