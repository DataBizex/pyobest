from pyobest.engine.errors import POSSIBLE_CAUSE, translate
from pyobest.engine.errors.translator import BELT_VOCAB
from pyobest.engine.sandbox import RunRequest, run_code


def explain(code: str, setup: str = "", vocab: dict[str, str] | None = None):
    result = run_code(RunRequest(code=code, setup_code=setup))
    assert result.error is not None
    return translate(result.error, code, result.final_variables, vocab or BELT_VOCAB)


def test_syntax_error_unclosed_bracket():
    exp = explain("crates = ['A', 'B'\n")
    assert "could not read line 1" in exp.title
    assert "bracket" in (exp.possible_cause or "")
    assert exp.real.startswith("SyntaxError:")


def test_syntax_error_missing_colon():
    exp = explain("for c in [1]\n    print(c)\n")
    assert "colon" in (exp.possible_cause or "")


def test_indentation_error():
    exp = explain("x = 1\n    y = 2\n")
    assert "spaces" in (exp.possible_cause or "")
    assert exp.real.startswith("IndentationError")


def test_name_error_did_you_mean():
    exp = explain("crates = [1]\nprint(crate)\n")
    assert exp.possible_cause == "Did you mean 'crates'?"
    assert exp.real == "NameError: name 'crate' is not defined"
    assert f"{POSSIBLE_CAUSE}: Did you mean 'crates'?" in exp.as_text()


def test_index_error_uses_length():
    exp = explain("x = crates[7]\n", setup="crates = ['A', 'B', 'C', 'D', 'E']\n")
    assert exp.friendly == ("You asked for crate 7, but the belt has 5 crates (numbers 0 to 4).")
    assert exp.real == "IndexError: list index out of range"
    assert exp.line == 1


def test_index_error_with_variable_and_negative():
    exp = explain("i = 3\nx = crates[i]\n", setup="crates = ['A']\n")
    assert "crate 3" in exp.friendly and "1 crate " in exp.friendly
    exp = explain("x = crates[-4]\n", setup="crates = ['A', 'B']\n")
    assert "-2" in exp.friendly


def test_pop_from_empty():
    exp = explain("crates.pop()\n", setup="crates = []\n")
    assert "empty" in exp.title


def test_value_error_from_remove():
    exp = explain("crates.remove('Z')\n", setup="crates = ['A', 'B']\n")
    assert "'Z'" in exp.title
    assert "['A', 'B']" in exp.friendly
    assert exp.real == "ValueError: list.remove(x): x not in list"


def test_type_error_none_hint():
    exp = explain("crates = crates.sort()\ncrates.append('D')\n", setup="crates = ['B', 'A']\n")
    assert exp.real.startswith("AttributeError")
    assert "x = x.sort()" in (exp.possible_cause or "")
    exp = explain("crates = crates.sort()\nprint(crates[0])\n", setup="crates = ['B', 'A']\n")
    assert exp.real.startswith("TypeError")
    assert "None" in exp.title


def test_type_error_str_plus_int():
    exp = explain("x = 'crates: ' + 5\n")
    assert "str()" in (exp.possible_cause or "")


def test_limit_errors_pass_through():
    result = run_code(RunRequest(code="while True:\n    pass\n", time_limit_s=1))
    exp = translate(result.error, "", {})
    assert "seconds" in exp.friendly


def test_type_error_wrong_argument_count():
    exp = explain("crates.insert('A')\n", setup="crates = []\n")
    assert exp.title == "A function got the wrong number of values."


def test_index_error_on_text_uses_the_real_length():
    vocab = {"item": "letter", "items": "letters", "container": "word"}
    exp = explain("last = word[6]\n", setup="word = 'SENSOR'\n", vocab=vocab)
    assert exp.title == "That position is outside the word."
    assert exp.friendly == "You asked for letter 6, but the word has 6 letters (numbers 0 to 5)."


def test_index_error_resolves_len_expressions():
    exp = explain("x = crates[len(crates)]\n", setup="crates = ['A', 'B', 'C']\n")
    assert "has 3 crates (numbers 0 to 2)" in exp.friendly
    exp = explain("x = crates[len(crates) + 1]\n", setup="crates = ['A']\n")
    assert exp.friendly.startswith("You asked for crate 2,")


def test_index_error_fallback_never_invents_numbers():
    exp = explain("x = crates[n * 2]\n", setup="crates = ['A']\nn = 4\n")
    assert "3 " not in exp.friendly and "0, 1 and 2" not in exp.friendly
    assert "Variables tab" in exp.friendly
