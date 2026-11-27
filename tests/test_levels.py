import json
import subprocess
import sys

import pytest
from pydantic import ValidationError

from pyobest.content.loader import all_levels, level_files, load_level
from pyobest.content.models import Level
from pyobest.content.real_python import make_script

sys_path_root = __import__("pathlib").Path(__file__).resolve().parents[1]
sys.path.insert(0, str(sys_path_root / "tools"))

import run_solutions  # noqa: E402


def test_every_level_file_loads():
    files = level_files()
    assert files, "no level files found"
    levels = all_levels()
    assert len(levels) == len(files)
    assert len({lv.id for lv in levels}) == len(levels)


def test_l09_shape():
    level = load_level("L09")
    assert level.title == "Crate Smasher"
    assert [c.kind for c in level.challenges] == ["fill", "fix", "write"]
    assert "crates = crates.sort()" in level.challenge("fix").starter
    for method in ("pop", "remove", "clear", "reverse", "sort"):
        assert any(method in card.code for card in level.lesson_cards), method


def test_all_solutions_pass_and_wrong_attempts_fail():
    checked, problems = run_solutions.check_all()
    assert checked > 0
    assert problems == [], "\n".join(f"{p.level}/{p.challenge}: {p.what}" for p in problems)


def test_invalid_level_is_rejected():
    data = json.loads(level_files()[0].read_text(encoding="utf-8"))
    data["predict"]["answer"] = 99
    with pytest.raises(ValidationError):
        Level.model_validate(data)
    data = json.loads(level_files()[0].read_text(encoding="utf-8"))
    data["challenges"][0]["checks"] = [{"type": "var_equals"}]
    with pytest.raises(ValidationError):
        Level.model_validate(data)


def test_real_python_script_runs_as_plain_python(tmp_path):
    level = load_level("L09")
    ch = level.challenge("write")
    script = make_script(level, ch, ch.solutions[0])
    path = tmp_path / "belt.py"
    path.write_text(script, encoding="utf-8")
    out = subprocess.run([sys.executable, str(path)], capture_output=True, text=True, timeout=20)
    assert out.returncode == 0
    assert "['E', 'D', 'C', 'B', 'A']" in out.stdout


def test_predict_answer_matches_real_output():
    from pyobest.engine.sandbox import RunRequest, run_code

    for level in all_levels():
        p = level.predict
        result = run_code(RunRequest(code=p.code, setup_code=p.setup))
        assert result.ok, (level.id, result.error)
        assert p.options[p.answer] in result.stdout, level.id
        wrong = [o for i, o in enumerate(p.options) if i != p.answer]
        assert all(o.strip() != result.stdout.strip() for o in wrong), level.id
