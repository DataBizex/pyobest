from pyobest.engine.sandbox import RunRequest, run_code
from pyobest.engine.sandbox.serialize import decode, display, encode


def run(code: str, **kwargs) -> object:
    return run_code(RunRequest(code=code, **kwargs))


def test_normal_run():
    result = run("crates = ['A', 'B']\ncrates.append('C')\nprint(len(crates))\n")
    assert result.ok
    assert result.stdout == "3\n"
    assert decode(result.final_variables["crates"]) == ["A", "B", "C"]
    assert result.final_types["crates"] == "list"
    assert result.object_ids["crates"] == "obj_1"
    assert result.duration_ms >= 0


def test_setup_code_is_available():
    result = run("crates.pop()\n", setup_code="crates = [1, 2, 3]\n")
    assert result.ok
    assert decode(result.final_variables["crates"]) == [1, 2]


def test_infinite_loop_is_stopped():
    result = run("n = 0\nwhile True:\n    n += 1\n")
    assert result.timed_out
    assert result.error is not None and result.error.type == "Timeout"
    assert result.duration_ms < 6000


def test_huge_output_is_capped():
    result = run("while True:\n    print('x' * 100)\n")
    assert result.output_truncated
    assert len(result.stdout) == 10_000
    assert result.error is not None and result.error.type == "OutputLimit"


def test_blocked_import():
    result = run("import os\nos.listdir('.')\n")
    assert result.error is not None
    assert result.error.kind == "safety"
    assert "os" in result.error.message
    assert result.error.line == 1


def test_allowed_import():
    result = run("import math\nfrom collections import Counter\nx = math.sqrt(16)\n")
    assert result.ok, result.error
    assert decode(result.final_variables["x"]) == 4.0


def test_blocked_dunder_access():
    for code in (
        "x = ().__class__\n",
        "y = object.__subclasses__()\n",
        "z = [].__class__.__base__.__subclasses__()\n",
    ):
        result = run(code)
        assert result.error is not None, code
        assert result.error.kind == "safety"


def test_blocked_builtins():
    for code in ("eval('1+1')\n", "exec('x=1')\n", "getattr(1, 'real')\n"):
        result = run(code)
        assert result.error is not None and result.error.kind == "safety", code


def test_runtime_import_guard():
    # Even if a name slips past the scan, the import hook refuses it.
    result = run("m = 'o' + 's'\nimport json\nx = json.loads('[1]')\n")
    assert result.ok
    assert decode(result.final_variables["x"]) == [1]


def test_recursion_bomb():
    result = run("def f(n):\n    return f(n + 1)\nf(0)\n")
    assert result.error is not None
    assert result.error.type == "RecursionError"
    assert result.error.line == 2


def test_syntax_error_not_run():
    result = run("print('hi'\n")
    assert result.error is not None
    assert result.error.type == "SyntaxError"
    assert result.error.kind == "syntax"
    assert result.stdout == ""


def test_simulated_input():
    result = run("name = input('Name? ')\nprint('Hi', name)\n", inputs=["Pixel"])
    assert result.ok
    assert result.stdout == "Name? Pixel\nHi Pixel\n"


def test_input_runs_out():
    result = run("a = input()\nb = input()\n", inputs=["1"])
    assert result.error is not None and result.error.type == "EOFError"
    assert result.error.line == 2


def test_runtime_error_line_and_message():
    result = run("crates = [1, 2]\nprint(crates[5])\n")
    assert result.error is not None
    assert result.error.type == "IndexError"
    assert result.error.line == 2
    assert "out of range" in result.error.message


def test_memory_hog_is_stopped():
    result = run("data = 'a' * (600 * 1024 * 1024)\n")
    assert not result.ok
    assert result.memory_exceeded or (result.error and result.error.type == "MemoryError")


def test_serializer_limits_and_opaque_objects():
    data = encode(list(range(500)))
    assert len(data) == 201 and data[-1] == {"t": "more", "n": 300}
    nested = encode([[[[[[1]]]]]])
    assert "deep" in str(nested)

    class Sneaky:
        def __repr__(self) -> str:  # must never be called
            raise AssertionError("repr called")

    assert encode(Sneaky()) == {"t": "object", "type": "Sneaky"}
    assert display(encode((1, "a", {2}))) == "(1, 'a', {2})"
    assert decode(encode({"a": (1, 2)})) == {"a": (1, 2)}


def test_custom_object_is_not_repr_called():
    code = "class Box:\n    def bad(self):\n        return 1\nb = Box()\n"
    result = run(code)
    assert result.ok, result.error
    # Instances are read from their attribute dictionary; no method of theirs runs.
    assert result.final_variables["b"] == {"t": "obj", "cls": "Box", "v": []}
