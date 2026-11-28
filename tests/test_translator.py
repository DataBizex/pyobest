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


def test_key_error_names_the_missing_key_and_the_real_keys():
    exp = explain("where = labs['s2']\n", setup="labs = {'S1': 'Lab B', 'S2': 'Lab C'}\n")
    assert exp.title == "There is no key 's2' in labs."
    assert exp.friendly.endswith("labs has: 'S1', 'S2'.")
    assert exp.real == "KeyError: 's2'"


def test_changing_a_dict_while_looping_explains_keys_versus_values():
    code = "for part in stock:\n    if stock[part] == 0:\n        del stock[part]\n"
    exp = explain(code, setup="stock = {'bolts': 0, 'nuts': 5}\n")
    assert exp.title == "The dictionary changed size while a loop was going through it."
    assert "Changing the value of a key that is already there is fine" in exp.friendly
    assert "copy()" in (exp.possible_cause or "")


def test_changing_values_while_looping_is_not_an_error():
    from pyobest.engine.sandbox import RunRequest, run_code

    code = "for part in stock:\n    stock[part] = stock[part] + 1\n"
    result = run_code(RunRequest(code=code, setup_code="stock = {'bolts': 0, 'nuts': 5}\n"))
    assert result.ok


def test_set_and_tuple_type_errors_explain_why():
    exp = explain("x = tags[0]\n", setup="tags = {'red'}\n")
    assert "A set has no positions" in (exp.possible_cause or "")
    exp = explain("dock[1] = 8\n", setup="dock = ('A', 7)\n")
    assert "A tuple is sealed" in (exp.possible_cause or "")


def test_index_error_on_a_loop_header_line_uses_the_real_values():
    # The error is on a for header line, which only parses with a placeholder body.
    exp = explain(
        "count = 0\nfor r in range(len(grid) + 1):\n    for c in range(len(grid[r])):\n"
        "        count = count + 1\n",
        setup="grid = [[1, 2], [3, 4], [5, 6]]\n",
        vocab={"item": "row", "items": "rows", "container": "grid"},
    )
    assert exp.friendly == "You asked for row 3, but the grid has 3 rows (numbers 0 to 2)."
