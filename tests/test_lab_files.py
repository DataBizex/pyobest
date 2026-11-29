"""Virtual lab files, file checks, call_raises, tools in snapshots and Zone 4 errors."""

from pyobest.engine.errors import translate
from pyobest.engine.evaluator import evaluate
from pyobest.engine.sandbox import RunRequest, run_code


def run(code, files=None, calls=None):
    return run_code(RunRequest(code=code, files=files or {}, calls=calls or []))


def test_reading_writing_and_appending_lab_files():
    code = (
        "with open('notes.txt', 'w') as f:\n"
        "    f.write('A\\n')\n"
        "with open('notes.txt', 'a') as f:\n"
        "    f.write('B\\n')\n"
        "with open('data.csv') as f:\n"
        "    first = f.readline().strip()\n"
    )
    result = run(code, {"data.csv": "x,y\n1,2\n"})
    assert result.ok, result.error
    assert result.files == {"data.csv": "x,y\n1,2\n", "notes.txt": "A\nB\n"}
    assert result.final_variables["first"] == "x,y"


def test_csv_and_json_modules_work_with_lab_files():
    code = (
        "import csv\nimport json\n"
        "with open('data.csv') as f:\n"
        "    rows = list(csv.reader(f))\n"
        "with open('out.json', 'w') as f:\n"
        "    json.dump({'rows': len(rows)}, f)\n"
    )
    result = run(code, {"data.csv": "a,b\n1,2\n3,4\n"})
    assert result.ok, result.error
    assert result.files["out.json"] == '{"rows": 3}'


def test_missing_file_and_binary_mode():
    result = run("f = open('resluts.csv')\n", {"results.csv": "x\n"})
    assert result.error.type == "FileNotFoundError"
    exp = translate(result.error, "f = open('resluts.csv')\n", {}, None, list(result.files))
    assert exp.title == "There is no lab file called 'resluts.csv'."
    assert exp.possible_cause == "Did you mean 'results.csv'? File names must match exactly."
    assert "'results.csv'" in exp.friendly
    result = run("f = open('x.txt', 'wb')\n")
    assert result.error.type == "ValueError"


def test_files_appear_in_snapshots_and_events():
    result = run("with open('log.txt', 'w') as f:\n    f.write('hi\\n')\nn = 1\n")
    file_events = [e for e in result.events if e["kind"] == "file"]
    assert file_events[-1]["name"] == "log.txt" and file_events[-1]["text"] == "hi\n"
    assert result.snapshots[-1]["files"] == {"log.txt": "hi\n"}


def test_tools_are_listed_in_snapshots():
    result = run("import math\nfrom statistics import mean\nx = mean([1, 3])\n")
    assert result.snapshots[-1]["tools"] == ["math", "mean (statistics)"]


def test_file_checks_quote_what_the_file_holds():
    code = "import json\nwith open('s.json', 'w') as f:\n    json.dump({'S1': 2}, f)\n"
    result = run(code)
    ok = {"type": "file_equals", "file": "s.json", "value": {"S1": 2}}
    bad = {"type": "file_equals", "file": "s.json", "value": {"S1": 3}}
    missing = {"type": "file_equals", "file": "t.json", "value": {}}
    assert evaluate([ok], code, result).passed
    ev = evaluate([bad], code, result)
    assert '\'s.json\' should hold {"S1": 3}, but it holds {"S1": 2}.' in ev.summary
    assert "There is no file called 't.json' yet." in evaluate([missing], code, result).summary
    contains = {"type": "file_contains", "file": "s.json", "text": "S2"}
    assert "'s.json' should contain 'S2'" in evaluate([contains], code, result).summary


def test_call_raises():
    code = (
        "def parse(t):\n    v = float(t)\n    if v < 0:\n"
        "        raise ValueError('bad')\n    return v\n"
    )
    calls = [{"function": "parse", "args": ["-1"]}, {"function": "parse", "args": ["2"]}]
    result = run(code, calls=calls)
    raises = {"type": "call_raises", "name": "parse", "args": ["-1"], "text": "ValueError"}
    assert evaluate([raises], code, result).passed
    no_raise = {"type": "call_raises", "name": "parse", "args": ["2"], "text": "ValueError"}
    ev = evaluate([no_raise], code, result)
    assert "parse('2') should raise ValueError, but it gives back 2.0." in ev.summary


def test_import_of_a_name_the_module_does_not_have():
    code = "from math import square_root\n"
    result = run(code)
    assert result.error.type == "ImportError"
    exp = translate(result.error, code)
    assert exp.title == "The module math has no 'square_root'."


def test_named_except_syntax():
    named = "try:\n    x = int('a')\nexcept ValueError:\n    x = 0\n"
    bare = "try:\n    x = int('a')\nexcept:\n    x = 0\n"
    check = [{"type": "required_syntax", "syntax": ["except_named"]}]
    assert evaluate(check, named, run(named)).passed
    assert not evaluate(check, bare, run(bare)).concept_passed


def test_datetime_formatting_works_and_shows_readably():
    code = (
        "from datetime import datetime, timedelta\n"
        "start = datetime(2026, 3, 14, 9, 0)\n"
        "stamp = (start + timedelta(minutes=25)).strftime('%H:%M')\n"
    )
    result = run(code)
    assert result.ok, result.error
    assert result.final_variables["stamp"] == "09:25"
    assert result.final_variables["start"] == {"t": "datetime", "r": "datetime(2026, 3, 14, 9, 0)"}


def test_learner_code_still_can_not_import_library_internals():
    result = run("import time\n")
    assert result.error is not None and result.error.kind == "safety"


def test_file_checks_ignore_windows_line_endings():
    code = "import csv\nwith open('o.csv', 'w') as f:\n    csv.writer(f).writerow(['a', 1])\n"
    result = run(code)
    check = {"type": "file_equals", "file": "o.csv", "value": "a,1\n"}
    assert evaluate([check], code, result).passed
