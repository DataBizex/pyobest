from pyobest.content.loader import load_level
from pyobest.engine.animator.planner import describe_step, plan_list_change, plan_step
from pyobest.engine.events import events_by_step
from pyobest.engine.sandbox import RunRequest, run_code
from pyobest.services.level_session import XP_CHALLENGE, LevelSession


def plans_for(code: str, setup: str = "", name: str = "crates"):
    result = run_code(RunRequest(code=code, setup_code=setup))
    by_step = events_by_step(result.events)
    snaps = result.snapshots
    plans = []
    for prev, snap in zip(snaps, snaps[1:]):
        plans.append(plan_step(by_step.get(snap["step"], []), name, prev, snap))
    return [p for p in plans if p is not None]


def test_append_drops_one_crate():
    (plan,) = plans_for("crates.append('C')\n", "crates = ['A', 'B']\n")
    assert plan.operation == "append"
    assert plan.entering == [(2, "drop")]
    assert plan.moves == [(0, 0), (1, 1)]


def test_pop_bursts_and_returns():
    (plan,) = plans_for("x = crates.pop(0)\n", "crates = ['A', 'B']\n")
    assert plan.leaving == [(0, "burst")]
    assert plan.moves == [(1, 0)]
    assert plan.return_value == "A"


def test_remove_clear_reverse_sort():
    plans = plans_for(
        "crates.remove('B')\ncrates.reverse()\ncrates.sort()\ncrates.clear()\n",
        "crates = ['C', 'B', 'A', 'D']\n",
    )
    assert [p.operation for p in plans] == ["remove", "reverse", "sort", "clear"]
    assert plans[0].leaving == [(1, "scan_fade")]
    assert plans[1].moves == [(0, 2), (1, 1), (2, 0)]
    assert sorted(plans[2].moves) == [(0, 2), (1, 0), (2, 1)]
    assert plans[3].leaving == [(0, "slide_off"), (1, "slide_off"), (2, "slide_off")]


def test_sort_then_none_is_two_phases():
    (plan,) = plans_for("crates = crates.sort()\n", "crates = ['B', 'A']\n")
    assert plan.operation == "sort"
    assert plan.then is not None and plan.then.label == "crates = None"


def test_new_list_drops_in():
    (plan,) = plans_for("crates = ['A', 'B']\n")
    assert plan.operation == "create"
    assert len(plan.entering) == 2


def test_unknown_change_fades():
    plan = plan_list_change([1, 2, 3], [9, 8], "change", "inferred")
    assert plan.fade_all


def test_describe_step_mentions_return_value():
    result = run_code(RunRequest(code="x = crates.pop()\n", setup_code="crates = ['A']\n"))
    text = " ".join(describe_step(result.events))
    assert "pop()" in text and "gave back 'A'" in text


def test_session_rewards_do_not_punish_help():
    session = LevelSession(load_level("L09"))
    assert session.answer_predict(session.level.predict.answer)
    assert session.next_hint() == 1
    assert session.next_hint() == 2
    assert session.next_hint() == 3
    # Clue, where to look and partial code are not the solution.
    assert not session.current.solution_viewed
    assert session.next_hint() == 4
    assert session.current.solution_viewed
    assert session.next_hint() == 4  # stays on the last step
    session.record_attempt("code", passed=True)
    assert session.xp == 10 + XP_CHALLENGE
    assert session.advance_challenge()
    session.record_attempt("x", passed=False)
    assert not session.completed
    assert session.solution_viewed_any
