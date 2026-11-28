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


# ----- authoring rules from docs/curriculum.md ------------------------------------------
def test_every_level_follows_the_authoring_rules():
    for level in all_levels():
        assert level.predict.code and level.predict.question, level.id
        assert len(level.real_python_tip) > 80, level.id
        assert [c.kind for c in level.challenges] == ["fill", "fix", "write"], level.id
        assert len(level.challenge("write").solutions) >= 2, level.id
        for ch in level.challenges:
            h = ch.hints
            steps = [h.clue, h.pointer, h.partial, h.solution]
            assert all(s.strip() for s in steps), (level.id, ch.id)
            assert len(set(steps)) == 4, (level.id, ch.id)  # each step adds something
            assert h.solution in ch.solutions or any(
                h.solution.strip() == s.strip() for s in ch.solutions
            ), (level.id, ch.id)
            assert len(ch.wrong_attempts) >= 2, (level.id, ch.id)


def test_at_most_one_new_error_type_per_level():
    from pyobest.services.grading import grade

    seen: set[str] = set()
    new_per_level = {}
    for level in all_levels():
        types = set()
        for ch in level.challenges:
            for attempt in ch.wrong_attempts:
                g = grade(level, ch, attempt.code)
                if g.result is not None and g.result.error is not None:
                    types.add(g.result.error.type)
        new = types - seen
        new_per_level[level.number] = sorted(new)
        assert len(new) <= 1, (level.id, sorted(new))
        seen |= types
    # Matches the table in docs/curriculum.md.
    assert new_per_level == {
        1: ["SyntaxError"],
        2: ["NameError"],
        3: [],
        4: ["TypeError"],
        5: ["IndentationError"],
        6: [],
        7: ["IndexError"],
        8: [],
        9: ["ValueError"],
    }
