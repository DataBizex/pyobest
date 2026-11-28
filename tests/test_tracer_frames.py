"""Function frames in the trace: call, return and local events, and snapshot frames."""

import copy
import time

from pyobest.engine.sandbox import RunRequest, run_code
from pyobest.engine.tracer import MAX_SNAPSHOT_FRAMES


def kinds(result, kind):
    return [e for e in result.events if e["kind"] == kind]


def test_nested_calls_show_both_frames():
    code = (
        "def double(x):\n"
        "    return x * 2\n"
        "\n"
        "def quad(x):\n"
        "    y = double(x)\n"
        "    return double(y)\n"
        "\n"
        "result = quad(3)\n"
    )
    result = run_code(RunRequest(code=code))
    assert result.ok
    calls = kinds(result, "call")
    assert [(c["function"], c["depth"]) for c in calls] == [
        ("quad", 1),
        ("double", 2),
        ("double", 2),
    ]
    deepest = [s for s in result.snapshots if len(s.get("frames", [])) == 2]
    assert deepest, "a step inside double() shows quad's frame under it"
    outer, inner = deepest[0]["frames"]
    assert (outer["function"], inner["function"]) == ("quad", "double")
    assert outer["line"] == 5  # quad waits on the line that called double()
    assert inner["line"] == 2
    returns = kinds(result, "return")
    assert [r["value"] for r in returns] == [6, 12, 12]
    assert returns[-1]["line"] == 8  # the value goes back to the caller's line
    assert "frames" not in result.snapshots[-1]  # every frame is gone at the end


def test_return_value_arrives_in_the_callers_name():
    result = run_code(RunRequest(code="def f():\n    return 7\n\nn = f()\n"))
    ret = kinds(result, "return")[0]
    binding = [b for b in kinds(result, "binding") if b["name"] == "n"][0]
    assert ret["step"] == binding["step"]
    assert ret["object_id"] == binding["object_id"]


def test_missing_return_gives_none():
    result = run_code(RunRequest(code="def show(x):\n    print(x)\n\nr = show(5)\n"))
    ret = kinds(result, "return")[0]
    assert ret["value"] is None and ret["type_name"] == "NoneType"
    assert result.final_variables["r"] is None


def test_function_that_changes_a_list_shows_one_shared_id():
    code = (
        "def charge(batteries):\n    batteries.append(100)\n\nlevels = [40, 75]\ncharge(levels)\n"
    )
    result = run_code(RunRequest(code=code))
    call = kinds(result, "call")[0]
    assert call["args"][0][:2] == ["batteries", result.object_ids["levels"]]
    inside = [s for s in result.snapshots if s.get("frames")][0]
    assert inside["frames"][0]["locals"]["batteries"] == inside["bindings"]["levels"]
    mutation = kinds(result, "mutation")[0]
    assert mutation["names"] == ["batteries", "levels"]
    assert mutation["confidence"] == "exact"
    assert result.final_variables["levels"] == [40, 75, 100]


def test_local_name_does_not_touch_the_global():
    code = "energy = 10\n\ndef boost():\n    energy = 99\n    return energy\n\nnew = boost()\n"
    result = run_code(RunRequest(code=code))
    local = kinds(result, "local")[0]
    assert (local["function"], local["name"], local["value"]) == ("boost", "energy", 99)
    assert local["object_id"] != result.object_ids["energy"]
    assert result.final_variables["energy"] == 10


def test_recursion_keeps_snapshots_small():
    code = "def down(n):\n    if n == 0:\n        return 0\n    return down(n - 1)\n\ndown(30)\n"
    result = run_code(RunRequest(code=code))
    assert result.ok
    deepest = max(
        result.snapshots, key=lambda s: len(s.get("frames", [])) + s.get("hidden_frames", 0)
    )
    assert len(deepest["frames"]) == MAX_SNAPSHOT_FRAMES
    assert deepest["hidden_frames"] == 31 - MAX_SNAPSHOT_FRAMES
    depths = [f["depth"] for f in deepest["frames"]]
    assert depths[:2] == [1, 2] and depths[-1] == 31  # the first and the newest frames
    assert max(c["depth"] for c in kinds(result, "call")) == 31


def test_endless_recursion_stops_within_the_step_limit():
    start = time.monotonic()
    result = run_code(RunRequest(code="def loop(n):\n    return loop(n + 1)\n\nloop(0)\n"))
    assert time.monotonic() - start < 20
    assert result.error is not None and result.error.type == "RecursionError"
    assert result.error.line == 2  # the learner's line, not the tracer's
    assert kinds(result, "fallback")[-1]["reason"] == "call_depth"
    assert all(len(s.get("frames", [])) <= MAX_SNAPSHOT_FRAMES for s in result.snapshots)


def test_snapshots_do_not_change_after_they_are_recorded():
    code = "def grow(items):\n    items.append(1)\n    items.append(2)\n\nbox = []\ngrow(box)\n"
    result = run_code(RunRequest(code=code))
    first_inside = [s for s in result.snapshots if s.get("frames")][0]
    frozen = copy.deepcopy(first_inside)
    assert result.final_variables["box"] == [1, 2]
    assert first_inside == frozen
    values = [
        s["objects"][s["bindings"]["box"]]["value"]
        for s in result.snapshots
        if "box" in s["bindings"]
    ]
    assert values[0] == [] and values[-1] == [1, 2]


def test_error_two_calls_deep_keeps_the_frames():
    code = (
        "def read(robots, name):\n"
        "    return robots[name]\n"
        "\n"
        "def report(robots):\n"
        "    return read(robots, 'Zip')\n"
        "\n"
        "fleet = {'Bolt': 80}\n"
        "report(fleet)\n"
    )
    result = run_code(RunRequest(code=code))
    assert result.error is not None and result.error.type == "KeyError"
    assert kinds(result, "return") == []  # no value comes back when an error leaves a frame
    path = [s for s in result.snapshots if len(s.get("frames", [])) == 2][-1]
    assert [f["function"] for f in path["frames"]] == ["report", "read"]
    assert [f["line"] for f in path["frames"]] == [5, 2]


def test_handled_error_inside_a_function_still_returns():
    code = (
        "def safe(d):\n"
        "    try:\n"
        "        return d['x']\n"
        "    except KeyError:\n"
        "        return 0\n"
        "\n"
        "v = safe({})\n"
    )
    result = run_code(RunRequest(code=code))
    assert result.ok
    assert [r["value"] for r in kinds(result, "return")] == [0]
    assert result.final_variables["v"] == 0


def test_lambdas_and_comprehensions_are_not_frames():
    code = (
        "robots = [3, 1, 2]\n"
        "ranked = sorted(robots, key=lambda r: -r)\n"
        "squares = [r * r for r in robots]\n"
    )
    result = run_code(RunRequest(code=code))
    assert kinds(result, "call") == []
    assert result.final_variables["ranked"] == [3, 2, 1]


def test_only_learner_functions_are_traced():
    # sorted() calling the learner's key function from inside the library is fine, but
    # library code itself never shows up as a frame.
    code = "import_free = sorted(['b', 'a'])\ntext = ', '.join(import_free)\n"
    result = run_code(RunRequest(code=code))
    assert kinds(result, "call") == []
    code = "def key(r):\n    return -r\n\nranked = sorted([1, 2], key=key)\n"
    result = run_code(RunRequest(code=code))
    assert [c["function"] for c in kinds(result, "call")] == ["key", "key"]
    assert all(c["caller_line"] == 4 for c in kinds(result, "call"))
