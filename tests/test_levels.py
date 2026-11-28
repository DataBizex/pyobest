import json
import subprocess
import sys
from pathlib import Path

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


# Error types the curriculum teaches together as one family (Level 5, conversions).
ERROR_FAMILIES = [frozenset({"TypeError", "ValueError"})]


def _family_count(types: set[str]) -> int:
    count = len(types)
    for family in ERROR_FAMILIES:
        if family <= types:
            count -= len(family) - 1
    return count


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
        assert _family_count(new) <= 1, (level.id, sorted(new))
        seen |= types
    # Matches the table in docs/curriculum.md.
    assert new_per_level == {
        1: ["SyntaxError"],
        2: ["NameError"],
        3: [],
        4: ["IndexError"],
        5: ["TypeError", "ValueError"],
        6: [],
        7: [],
        8: [],
        9: [],
        10: ["Timeout"],
        11: [],
        12: [],
        13: ["KeyError"],
        14: ["RuntimeError"],
        15: [],
    }


# Level that introduces each feature (docs/curriculum.md). 99 = not taught in Levels 1-9.
INTRODUCED = {
    "print": 1,
    "type": 2,
    "round": 3,
    "upper": 4,
    "lower": 4,
    "strip": 4,
    "replace": 4,
    "str": 5,
    "split": 4,
    "len": 4,
    "compare": 6,
    "if": 6,
    "elif": 6,
    "else": 6,
    "and": 6,
    "or": 6,
    "not": 6,
    "bool": 5,
    "int": 5,
    "float": 5,
    "input": 5,
    "for": 10,
    "range": 10,
    "break": 10,
    "continue": 10,
    "list": 7,
    "index": 4,
    "append": 8,
    "insert": 8,
    "copy": 8,
    "pop": 9,
    "remove": 9,
    "clear": 9,
    "reverse": 9,
    "sort": 9,
    "fstring": 4,
    "augassign": 99,
    "tuple_unpack": 12,
    "enumerate": 12,
    "zip": 12,
    "def": 99,
    "while": 10,
    "slice": 4,
    "import": 99,
}


def _features(code: str) -> set[str]:
    import ast

    try:
        tree = ast.parse(code.replace("___", "x"))
    except SyntaxError:
        return set()
    found: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            name = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
            found.add(name)
        elif isinstance(n, ast.If):
            found.add("if")
        elif isinstance(n, ast.Compare):
            found.add("compare")
        elif isinstance(n, ast.For):
            found.add("for")
        elif isinstance(n, ast.While):
            found.add("while")
        elif isinstance(n, ast.List):
            found.add("list")
        elif isinstance(n, ast.Subscript):
            found.add("slice" if isinstance(n.slice, ast.Slice) else "index")
        elif isinstance(n, ast.JoinedStr):
            found.add("fstring")
        elif isinstance(n, ast.AugAssign):
            found.add("augassign")
        elif isinstance(n, ast.Assign) and any(isinstance(x, ast.Tuple) for x in n.targets):
            found.add("tuple_unpack")
        elif isinstance(n, ast.FunctionDef):
            found.add("def")
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            found.add("import")
        elif isinstance(n, ast.Constant) and isinstance(n.value, bool):
            found.add("bool")
        elif isinstance(n, ast.BoolOp):
            found.add("and" if isinstance(n.op, ast.And) else "or")
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            found.add("not")
        elif isinstance(n, ast.Break):
            found.add("break")
        elif isinstance(n, ast.Continue):
            found.add("continue")
    return found & set(INTRODUCED)


def test_no_level_teaches_or_requires_a_later_concept():
    """What a level shows or asks for was introduced in that level or an earlier one.

    Accepted alternative solutions may use more (a learner who already knows
    left, right = right, left is not marked wrong), so they are not checked.
    """
    problems = []
    for level in all_levels():
        shown = [c.code for c in level.lesson_cards] + [level.predict.setup, level.predict.code]
        required: set[str] = set()
        for ch in level.challenges:
            shown += [ch.setup, ch.starter, ch.hints.partial, ch.hints.solution]
            for check in ch.checks:
                required |= set(check.methods or []) | set(check.syntax or [])
        used = set().union(*(_features(code) for code in shown)) | (required & set(INTRODUCED))
        early = sorted(f for f in used if INTRODUCED[f] > level.number)
        if early:
            problems.append((level.id, early))
    assert problems == []


# ----- conformance with the specification in docs/curriculum.md ---------------------------
def _curriculum_tables() -> tuple[dict[int, dict[str, str]], dict[int, dict[str, str]]]:
    """Level rows (| # | Level | Concepts | ... | Scene |) and Fill/Fix/Write/Review rows."""
    text = (Path(__file__).resolve().parents[1] / "docs" / "curriculum.md").read_text(
        encoding="utf-8"
    )
    levels: dict[int, dict[str, str]] = {}
    tasks: dict[int, dict[str, str]] = {}
    header: list[str] = []
    for line in text.splitlines():
        if not line.startswith("|"):
            header = []
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells[0] == "#":
            header = cells
            continue
        if not header or set(cells[0]) <= set("-") or not cells[0].isdigit():
            continue
        row = dict(zip(header, cells))
        if "Level" in header and "Scene" in header:
            levels[int(cells[0])] = row
        elif "Review" in header:
            tasks[int(cells[0])] = row
    return levels, tasks


def test_built_levels_match_the_curriculum_specification():
    spec, tasks = _curriculum_tables()
    for level in all_levels():
        row = spec.get(level.number)
        assert row is not None, level.id
        assert level.title == row["Level"], (level.id, level.title, row["Level"])
        assert level.boss == row["Level"].startswith(("BOSS", "FINAL BOSS")), level.id
        scene = row["Scene"]
        if "letter boxes" in scene:
            assert level.scene_style == "letters", level.id
        if "gate lights" in scene:
            assert level.scene_style == "lights", level.id
        if level.number in tasks:
            review = tasks[level.number]["Review"]
            assert level.review == review, (level.id, level.review, review)
            titles = [card.title for card in level.lesson_cards]
            assert any(t.lower() == f"review: {review.lower()}" for t in titles), (
                level.id,
                titles,
            )
