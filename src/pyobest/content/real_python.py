"""Build the "In Real Python" script: a normal .py file that runs outside Pyobest."""

from __future__ import annotations

from pyobest.content.models import Challenge, Level
from pyobest.engine.sandbox.models import call_text


def make_script(level: Level, challenge: Challenge, code: str) -> str:
    lines = [
        f"# {level.title} - {challenge.title}",
        "# This is a normal Python script. Save it as a .py file and run it with:",
        "#     python my_script.py",
    ]
    if challenge.inputs:
        # In Pyobest the challenge typed the answers; outside it, the user types them.
        answers = ", then ".join(challenge.inputs)
        lines.append(f"# It asks for {len(challenge.inputs)} answers: type {answers}.")
    lines += [
        "",
    ]
    if challenge.files:
        lines.append(
            "# Lab files (Pyobest kept these for you; this creates them next to the script)"
        )
        for name, text in challenge.files.items():
            lines.append(f'with open({name!r}, "w") as lab_file:')
            lines.append(f"    lab_file.write({text!r})")
        lines.append("")
    setup = challenge.setup.strip()
    if setup:
        lines += ["# Starting values (Pyobest set these up for you)", setup, ""]
    lines += ["# Your code", code.rstrip(), ""]
    # Without a print(), show the values the challenge checks (what the learner built),
    # then any starting values, so the script never runs silently.
    checked = [c.name for c in challenge.checks if c.type == "var_equals" and c.name]
    watched = list(dict.fromkeys(checked + _setup_names(challenge.setup)))
    if watched and "print(" not in code:
        lines += ["# Show the result"] + [f"print({name!r}, {name})" for name in watched] + [""]
    calls = [
        call_text(c.name, c.args, c.kwargs)
        for c in challenge.checks
        if c.type == "call_returns" and c.name
    ]
    if calls:
        lines += ["# Try your functions"] + [f"print({text!r}, {text})" for text in calls] + [""]
    if challenge.runs_tests():
        prefix = challenge.test_prefix()
        tests = _defined_functions(code, prefix)
        if tests:
            lines.append("# Run your tests (an AssertionError stops at the first one that fails)")
            for name in tests:
                if prefix == "test_":
                    lines += [f"{name}()", f"print({name + ' passed'!r})"]
                else:
                    lines.append(f"print({name!r}, {name}())")
            lines.append("")
    checked_files = list(
        dict.fromkeys(c.file for c in challenge.checks if c.type.startswith("file_") and c.file)
    )
    for name in checked_files:
        lines += [
            f"# Show the file your code made: {name}",
            f"with open({name!r}) as lab_file:",
            f"    print({name + ':'!r}, lab_file.read())",
            "",
        ]
    return "\n".join(lines)


def _setup_names(setup: str) -> list[str]:
    import ast

    try:
        tree = ast.parse(setup)
    except SyntaxError:
        return []
    names: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id not in names:
                    names.append(target.id)
    return names


def _defined_functions(code: str, prefix: str) -> list[str]:
    import ast

    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []
    return [
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name.startswith(prefix)
    ]
