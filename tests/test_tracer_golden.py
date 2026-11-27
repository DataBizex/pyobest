import json
from pathlib import Path

import pytest

from pyobest.engine import events as ev
from pyobest.engine.sandbox import RunRequest, run_code
from pyobest.engine.tracer import diff_list, infer_operation, line_methods

GOLDEN = Path(__file__).parent / "golden"
PROGRAMS = sorted(GOLDEN.glob("*.py"))


@pytest.mark.parametrize("program", PROGRAMS, ids=[p.stem for p in PROGRAMS])
def test_golden_events(program: Path):
    expected = json.loads(program.with_suffix(".json").read_text(encoding="utf-8"))
    result = run_code(RunRequest(code=program.read_text(encoding="utf-8")))
    assert result.schema_version == expected["schema_version"] == ev.SCHEMA_VERSION
    assert result.events == expected["events"]


def test_shared_list_has_one_id():
    result = run_code(RunRequest(code="a = [1]\nb = a\nc = list(a)\n"))
    assert result.object_ids["a"] == result.object_ids["b"]
    assert result.object_ids["c"] != result.object_ids["a"]
    last = result.snapshots[-1]
    assert last["bindings"]["a"] == last["bindings"]["b"]


def test_snapshots_cover_each_step():
    result = run_code(RunRequest(code="x = [1]\nx.append(2)\n"))
    assert [s["step"] for s in result.snapshots] == [0, 1, 2]
    assert result.snapshots[-1]["objects"]["obj_1"]["value"] == [1, 2]


def test_setup_values_are_baseline_not_events():
    result = run_code(RunRequest(code="crates.append('C')\n", setup_code="crates = ['A', 'B']\n"))
    kinds = [e["kind"] for e in result.events]
    assert "binding" not in kinds
    assert result.snapshots[0]["objects"]["obj_1"]["value"] == ["A", "B"]


def test_watch_limits_names():
    result = run_code(RunRequest(code="a = 1\nb = 2\n", watch=["b"]))
    assert set(result.final_variables) == {"b"}


def test_trace_limit_fallback():
    result = run_code(RunRequest(code="for i in range(5000):\n    pass\n", max_steps=50))
    assert result.ok
    assert result.events[-1]["kind"] == "fallback"
    assert result.events[-1]["reason"] == "trace_limit"


@pytest.mark.parametrize(
    ("before", "after", "expected"),
    [
        ([1, 2], [1, 2, 3], "append"),
        ([1, 3], [1, 2, 3], "insert"),
        ([1, 2, 3], [1, 3], "pop"),
        ([1, 2, 3], [], "clear"),
        ([1, 2, 3], [3, 2, 1], "reverse"),
        ([3, 1, 2], [1, 2, 3], "sort"),
        ([1, 2], [1, 2, 3, 4], "extend"),
    ],
)
def test_infer_operation(before, after, expected):
    assert infer_operation(before, after, diff_list(before, after)) == expected


def test_line_methods_from_ast():
    found = line_methods("a.append(1)\nb.pop()\ndel a[0]\nx = 1\n")
    assert found[1] == [("a", "append")]
    assert found[2] == [("b", "pop")]
    assert found[3] == [("a", "del")]
    assert 4 not in found


def test_changed_steps_helper():
    events = [
        {"kind": "step", "step": 1},
        {"kind": "binding", "step": 1},
        {"kind": "step", "step": 2},
        {"kind": "mutation", "step": 3},
    ]
    assert ev.changed_steps(events) == [1, 3]
