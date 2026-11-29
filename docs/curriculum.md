# Pyobest Curriculum

This is the authoritative curriculum for Pyobest: the v0.1 path (Levels 1, 2, 3, 7, 8
and 9) and the specification for every level after it (Levels 4 to 30), the practical
projects, the graduation mission and the concept inventory rules.

Each level: Learn cards → Predict → Observe → Fill → Fix (Glitch's bug) → Write →
In Real Python → result. Hints from Byte, in four free steps: clue (a gentle nudge),
where to look (points at the line or the concept), partial code (a near-solution with
one gap), full solution (marks the challenge "solution viewed").

## Rules that apply to every level

- **One new concept group and at most one new error type per level.** The error type
  is the one the learner is expected to meet and read for the first time (in the Fix
  challenge or a planted wrong attempt).
- **No level uses a concept before it is introduced.** A level may reuse anything taught
  in an earlier level (by number), never anything from a later one.
- **Fill, Fix (Glitch's bug) and Write challenges, plus a short review** of an earlier
  concept (Levels 4 to 30; the Review column below).
- **Fix challenges contain exactly one bug,** except Level 30, the only multi-bug
  challenge. The bug follows the level's main mistake pattern.
- **Write checks:** in Zone 1 (Levels 1 to 10), Write challenges check the exact
  required approach; from Zone 2 (Level 11) onward, any correct solution passes.
- **Write challenges accept at least two reasonable solutions,** and every solution and
  planted wrong attempt is checked by `tools/run_solutions.py`.
- **Feedback quotes the learner's real values,** in the style
  `'energy' should be 5, but it is 10.`
- **Byte's voice:** warm, short, adult. No baby talk, no sarcasm about mistakes. Glitch
  may tease; Byte never does.

---

## Zone 1: Boot Factory (Beginner, Levels 1 to 10)

Goal: write and run simple programs, store and change data, make decisions, use lists
and loops. By the end, learners can read a 10-line program and predict its result.
Zone 1 uses only the Memory Vault and the Conveyor Belt scenes.

| # | Level | Concepts | Learning objective | Scene |
|---|---|---|---|---|
| 1 | Hello, Pixel | `print()`, strings, comments, reading output | Show text and read output | Memory Vault (control room) |
| 2 | Memory Vault | Variables as name tags, reassignment, `type()` | Store values by name | Memory Vault |
| 3 | Number Forge | int and float math, `//`, `%`, `round()`, operator order | Calculate with numbers | Memory Vault (forge) |
| 4 | Text Lab | Indexing, slicing, len(), upper/lower/strip/replace/split, f-strings | Work with text | Memory Vault (letter boxes) |
| 5 | BOSS: Type Glitch | type(), int(), float(), str(), bool, input() (simulated) | Convert between data types | Memory Vault + boss |
| 6 | Logic Gates | == != < > <= >=, True/False, and, or, not | Build true/false tests | Memory Vault (gate lights) |
| 7 | Stack the Belt | Lists as ordered crates: create, index from 0, negative index, `len()` | Store items in order | Conveyor Belt |
| 8 | Cargo Train | `append()`, `insert()`, `len()`; two names, one list (`b = a`) versus `.copy()` | Grow lists and share them safely | Conveyor Belt |
| 9 | Crate Smasher | `pop()`, `remove()`, `clear()`, `reverse()`, `sort()`; in-place methods return `None` | Remove and reorder items | Conveyor Belt |
| 10 | BOSS: Loop Overlord | for, range(), while, break, continue, counter and total patterns | Repeat actions automatically | Conveyor Belt + boss overlay |

| # | Fill | Fix (Glitch's bug) | Write mission | Review |
|---|---|---|---|---|
| 4 | `code[___:___]` slice | IndexError on a 6-letter word | Clean messy sample IDs from a lab scanner: strip, upper, slice the first 3 letters, report with an f-string | Math |
| 5 | `int(___)` conversion | TypeError (`"5" + 5`) and ValueError (`int("five")`) | Read two simulated inputs, print their sum in a sentence; defeat Glitch | f-strings |
| 6 | `energy ___ 50` comparison | `=` used instead of `==` | Goal picture: only gates with enough energy AND a key open (method not named) | Math |
| 10 | `for c in ___:` | Infinite while loop (stopped by the 3-second limit) | Scan 30 sensor readings, count values above the limit, compute their average, stop at the first faulty reading; defeat Glitch | List methods |

Note for Level 5: the TypeError and the ValueError are taught as one conversion-error
family; if this breaks the one-new-error-type rule in practice, split them across the
Fix challenge and a second Fix challenge in the same level.

---

## Zone 2: Data Docks (Intermediate, Levels 11 to 15)

Goal: choose and use the right data structure. Theme: containers, ships and lab
samples arriving at the harbor.

| # | Level | Concepts | Learning objective | Scene |
|---|---|---|---|---|
| 11 | Stack Master | Nested loops, lists of lists (grids), row and column access | Work with 2D data | Cargo Grid |
| 12 | Sealed Boxes | Tuples, immutability, unpacking, enumerate(), zip() | Use fixed records and pair data | Cargo Grid |
| 13 | Locker Room | Dictionaries: create, read, add, update, del, KeyError | Store data by name (key) | Locker Wall |
| 14 | Locker Scan | .get(), .keys(), .values(), .items(), looping, counting with a dict | Summarize data with dictionaries | Locker Wall |
| 15 | BOSS: Memory Beast | Sets, add, union, intersection, difference, de-duplication, shared references and copies of collections, choosing a structure | Remove duplicates and compare groups | Boss arena + lockers |

| # | Fill | Fix (Glitch's bug) | Write mission | Review |
|---|---|---|---|---|
| 11 | `grid[___][___]` | Off-by-one range() | Build a 3 x 4 container grid; count blue containers | for loops |
| 12 | `for i, ship in ___(ships):` | TypeError: tuple item assignment | Pair ships with docks using zip(); print a numbered list | f-strings |
| 13 | `samples["___"] = "Lab A"` | KeyError | Store 5 samples with their labs; update one; delete one | Lists |
| 14 | `counts.get(lab, ___)` | RuntimeError: dictionary changed size during iteration. The bug must really add or remove keys inside the loop; changing existing values does not raise this error, and the lesson must say so | Count samples per lab (research data theme) | Loops + if |
| 15 | `set(___)` | TypeError: 'set' object is not subscriptable | Remove duplicate sample IDs keeping order; find samples present in both labs | Dicts |

---

## Zone 3: Function Forge (Intermediate, Levels 16 to 20)

Goal: write reusable code. Machines in the forge represent functions: input goes in,
output comes out.

| # | Level | Concepts | Learning objective | Scene |
|---|---|---|---|---|
| 16 | First Machine | def, calling, return vs print, None, call frames | Create reusable actions | Machine Forge + call frames |
| 17 | Machine Settings | Parameters, default values, keyword arguments, returning several values | Make functions flexible | Machine Forge |
| 18 | Private Rooms | Local names inside functions, global names, then assigning to a name inside a function (why UnboundLocalError happens); docstrings as a separate second goal | Understand where variables live | Machine Forge + call frames |
| 19 | Quick Tools | lambda, sorted(key=), min/max with key, map(), filter(), any(), all() | Use small functions as tools | Machine Forge |
| 20 | BOSS: Forge Flood | List, dict and set comprehensions, conditional comprehensions | Write compact, readable transformations | Boss arena + forge |

| # | Fill | Fix (Glitch's bug) | Write mission | Review |
|---|---|---|---|---|
| 16 | `___ double(x):` | Missing return gives None | Build double_energy(); use it on 5 robots | Lists |
| 17 | `make_robot(name, color=___)` | TypeError: missing required argument | make_robot() with default color and keyword calls | Dicts |
| 18 | Predict which name a function uses | UnboundLocalError (only after the local and global lesson) | Replace three repeated code blocks with one documented function | Loops |
| 19 | `sorted(robots, key=___)` | Wrong sort key | Rank robots by battery, then by name | Tuples |
| 20 | `[x * 2 for x in ___]` | Misplaced if/else in a comprehension | Turn a 10-line loop into a single comprehension within the line limit | Functions |

Mini project after Zone 3: Sensor Log Check (see Practical projects).

---

## Zone 4: Glitch Labs (Intermediate, Levels 21 to 25)

Goal: write robust programs that handle errors, read and write data files, and use
modules. Strong research theme: sensors, samples, CSV results.

| # | Level | Concepts | Learning objective | Scene |
|---|---|---|---|---|
| 21 | Read the Red | Reading a full traceback: the last line, the line number, the call path; debugging with print | Read any error calmly | Lab console + exception path |
| 22 | Safety Net | try, except, else, finally, raise, multiple except blocks | Keep programs running when data is bad | Lab console |
| 23 | Lab Notebook | with open(), read and write text, csv module, json module (virtual files) | Save and load data | Lab shelves |
| 24 | Toolbox | import, from ... import, math, random (seeded), datetime, statistics; what pip is | Use Python's standard library | Lab toolbox |
| 25 | BOSS: Messy Data | String cleaning pipeline: split, join, strip, replace, lower, validation; list of dicts | Clean a real-looking dataset | Boss arena + lab |

| # | Fill | Fix (Glitch's bug) | Write mission | Review |
|---|---|---|---|---|
| 21 | Point to the line the traceback names | One error raised two calls deep | Read a traceback, find the real cause and fix it | Functions |
| 22 | `except ___:` | A bare except hiding a real bug | Process sensor readings, skip bad values, report how many were skipped | Loops |
| 23 | `with open("results.csv") as ___:` | FileNotFoundError (path typo) | Read results.csv, compute mean per sample, write summary.json | Dicts |
| 24 | `from statistics import ___` | ModuleNotFoundError / wrong import name | Timestamped random lab test with a fixed seed; mean and standard deviation | Functions |
| 25 | `line.___().split(",")` | Wrong order of chained methods | Clean a messy lab report into a tidy list of dictionaries | Comprehensions |

Level 21 teaches one skill only: reading a traceback. It has one bug, like every other
level. Files in Level 23 are virtual files inside the isolated worker, never the
learner's real disk.

---

## Zone 5: Robot Academy (Intermediate, Levels 26 to 30)

Goal: model the world with classes, test code before trusting it, and combine everything
in a final project. Inheritance and special methods (`__repr__`, `__len__`, `__eq__`,
`@property`) are two optional extra lessons, Robot Families and Robot Manners, so the
core path stays manageable. Optional lessons never block progression.

| # | Level | Concepts | Learning objective | Scene |
|---|---|---|---|---|
| 26 | Blueprints | class, objects (instances), attributes | Create your own data types | Blueprint Hall |
| 27 | Robot Brains | `__init__`, self, methods, changing object state | Give objects behavior | Blueprint Hall |
| 28 | Robot Teams | Objects inside lists and dicts, one object using another, `__str__` for readable printing | Combine objects into a working system | Blueprint Hall |
| 29 | Test Bench | assert, small test functions, edge cases, reading a failed test | Check that code works before trusting it | Lab console + test results |
| 30 | FINAL BOSS: Glitch Prime | Everything combined; breaking a problem into functions and classes; multi-bug debugging as the capstone | Design, test and debug a small complete program | City core finale |

| # | Fill | Fix (Glitch's bug) | Write mission | Review |
|---|---|---|---|---|
| 26 | `class ___:` | Missing self parameter | Robot class with 3 instances of different colors | Dicts |
| 27 | `self.battery ___ 10` | Method called without () | Add move() and charge() with battery limits | if/else |
| 28 | `fleet.___(robot)` | AttributeError: method called on the list instead of a robot | A Fleet holding robots; report total battery and the weakest robot | Dicts |
| 29 | `assert total(___) == 0` | A test that passes for the wrong reason (missing edge case) | Write three tests for a lab-average function, including an empty list | Functions |
| 30 | Three-stage mission | Several bugs from all zones (the only multi-bug challenge) | Inventory and lab-report system in 3 sub-missions, with tests; defeat Glitch | Everything |

---

## Practical projects

Each project is written, tested and explained by the learner, then exported as a
normal Python project ("In Real Python" export).

| Project | What the learner builds | Skills combined | Unlocks after |
|---|---|---|---|
| Sensor Log Check (mini project) | Reads a short sensor log, removes faulty readings, summarizes the rest with functions, and includes two tests | Lists, dicts, functions, simple tests | Zone 3 |
| Lab Data Cleaner | Reads a messy CSV of samples, fixes IDs and missing values, writes a clean file and a short report | Strings, lists, dicts, files, exceptions, tests | Zone 4 |
| Expense Tracker | Records expenses, totals them by category and month, saves to JSON | Dicts, functions, files, testing | Zone 4 |
| Survey Summarizer | Counts answers, finds the most common responses, prints a summary table | Collections, comprehensions, classes, tests | Zone 5 |

---

How they are built: projects are content files in `src/pyobest/content/extras/` with three
stages each (every stage starts from the learner's own code of the stage before), staged
checks, four hint steps and two accepted solutions per stage, and the "Save as .py"
export. Projects that come before Level 29 (where assert is taught) use check_ functions
that give back True instead of assert tests; Pyobest runs them against broken versions of
the learner's code too.

## Graduation mission (after Level 30)

An epilogue mission takes the learner out of the game: install Python and VS Code, open
the exported final project, run it, change one feature, and read one real traceback
without the translator. Completing it awards Pixel's Graduate form and the Intermediate
certificate.

---

## Mistake patterns and new error types (Levels 1 to 30)

| # | Main mistake pattern (Fix / wrong attempts) | New error type met |
|---|---------------------------------------------|--------------------|
| 1 | Text without quotes; a needed line hidden behind `#` | SyntaxError |
| 2 | Swapping two names with `a = b; b = a` | NameError (text without quotes) |
| 3 | Dividing before adding (`a + b / 2`); `/` versus `//` | – |
| 4 | Reading one letter past the end of a word; slice ends | IndexError |
| 5 | `"5" + 5`; `int("five")` | TypeError and ValueError (one conversion-error family) |
| 6 | `=` instead of `==` in a condition; `and` versus `or` | – |
| 7 | Counting from 1; `crates[len(crates)]` | – |
| 8 | `backup = crates` is not a copy | – |
| 9 | `crates = crates.sort()`; `remove()` of a value that is not there | – |
| 10 | A while loop whose condition never becomes False | Timeout (the 3-second limit) |
| 11 | Off-by-one `range()` over rows and columns | – |
| 12 | Changing an item of a tuple | – |
| 13 | Reading a key that is not there | KeyError |
| 14 | Adding or removing keys while looping over a dict (changing values is fine) | RuntimeError |
| 15 | Indexing a set | – |
| 16 | A function that prints instead of returning (it gives back None); a function name used without ( ) | – |
| 17 | A call with a missing or extra argument; a default placed before a parameter without one | – (TypeError, met in Level 5, with an argument-count message) |
| 18 | Assigning to a global name inside a function without passing it in | UnboundLocalError |
| 19 | A sort key that compares the wrong part; `.sort()` where `sorted()` is needed | – |
| 20 | A choosing `if`/`else` placed at the end of a comprehension; filtering where every item must stay | – |
| 21 | Fixing the line Python stopped on instead of the caller that passed the bad value | – |
| 22 | A bare `except:` that hides a real bug; catching the wrong error type | – |
| 23 | A misspelled file name; mode `"w"` where reading was meant; the header line read as data | FileNotFoundError |
| 24 | Importing a name the module does not have; forgetting to import a tool; no seed for random | ImportError |
| 25 | Chained methods in the wrong order (`replace` before `strip`); values used without checking | – |
| 26 | A method without `self`; a class name with the wrong capital letters | – (TypeError, with its own explanation) |
| 27 | A method named without `( )`; a state change with no limit check | – |
| 28 | A method called on the list instead of each object in it; a misspelled attribute | AttributeError |
| 29 | A test that passes for the wrong reason because an edge case (the empty list) is missing; a test expecting the wrong value | AssertionError |
| 30 | Several bugs from all zones at once: a missing `self`, `>` instead of `>=` at a limit, a function without `return` | – |

---

## Concept inventory

All concepts live in one structured file (content/concepts.json) and in
docs/curriculum.md. Each concept has an ID, a short definition, prerequisites, the level
where it is introduced, the levels where it is reviewed, its misconception patterns and
its mastery evidence. About 80 unique concepts, each introduced once and reviewed several
times. Example:

```json
{"id": "LIST.POP", "name": "list.pop()", "requires": ["LIST.INDEX"],
 "introduced": "L09", "reviewed": ["L10", "L11", "L15"],
 "misconceptions": ["POP_BY_VALUE", "SORT_RETURNS_NONE"]}
```

<!-- concept table: generated by tools/concept_table.py -->
| ID | Concept | Introduced | Reviewed in | Misconceptions |
|---|---|---|---|---|
| `OUT.PRINT` | print() | L01 | L02, L04, L05 | `TEXT_WITHOUT_QUOTES` |
| `STR.LITERAL` | String literals | L01 | L04 | `TEXT_WITHOUT_QUOTES`, `MISSING_CLOSING_QUOTE` |
| `SYNTAX.COMMENT` | # comments | L01 | – | `NEEDED_LINE_COMMENTED_OUT` |
| `VAR.ASSIGN` | Variables as name tags | L02 | L03, L04 | `SWAP_OVERWRITES` |
| `VAR.REASSIGN` | Reassignment moves the tag | L02 | L08 | `SWAP_OVERWRITES` |
| `TYPE.CHECK` | type() | L02 | L05 | `NUMBER_IN_QUOTES` |
| `NUM.ARITH` | Arithmetic | L03 | L04, L06, L10 | `DIVIDE_BEFORE_ADD` |
| `NUM.FLOORDIV_MOD` | // and % | L03 | – | `SLASH_FOR_REMAINDER` |
| `NUM.ROUND` | round() | L03 | L10 | `ROUND_WITHOUT_DIGITS` |
| `STR.INDEX` | Indexing text | L04 | L07, L11 | `INDEX_PAST_END`, `COUNT_FROM_ONE` |
| `STR.SLICE` | Slicing | L04 | – | `SLICE_STOP_INCLUDED` |
| `STR.LEN` | len() | L04 | L07, L08, L10, L11 | `LEN_IS_LAST_INDEX` |
| `STR.METHODS` | String methods | L04 | – | `METHOD_RESULT_NOT_KEPT` |
| `STR.SPLIT` | split() | L04 | – | – |
| `STR.FSTRING` | f-strings | L04 | L05, L10, L12, L14 | `PLUS_INSTEAD_OF_FSTRING` |
| `TYPE.CONVERT` | int(), float() and str() | L05 | L10, L14 | `TEXT_PLUS_NUMBER`, `INT_OF_NON_NUMBER` |
| `TYPE.BOOL` | bool() | L05 | L06 | – |
| `IO.INPUT` | input() | L05 | – | `INPUT_IS_TEXT` |
| `BOOL.COMPARE` | Comparisons | L06 | L10, L11, L14 | `ASSIGN_IN_CONDITION`, `BOUNDARY_GT_VS_GE` |
| `BOOL.LOGIC` | and, or, not | L06 | L10 | `AND_VS_OR` |
| `FLOW.IF` | if and else | L06 | L10, L11, L13, L14, L15, L27 | `ASSIGN_IN_CONDITION` |
| `LIST.CREATE` | Lists | L07 | L08, L09, L10, L11, L13, L16 | – |
| `LIST.INDEX` | List indexing | L07 | L11 | `COUNT_FROM_ONE`, `INDEX_PAST_END` |
| `LIST.APPEND` | append() | L08 | L10, L11, L13, L15 | – |
| `LIST.INSERT` | insert() | L08 | – | `POSITIONS_SHIFT` |
| `LIST.ALIAS_COPY` | Shared lists and copy() | L08 | L11, L14, L15 | `ALIAS_IS_NOT_COPY` |
| `LIST.POP` | pop() | L09 | L10 | `POP_BY_VALUE` |
| `LIST.REMOVE` | remove() and clear() | L09 | – | `REMOVE_MISSING_VALUE` |
| `LIST.REORDER` | sort() and reverse() | L09 | – | `SORT_RETURNS_NONE` |
| `LOOP.FOR` | for loops | L10 | L11, L13, L14, L15, L18, L22, L30 | `QUOTED_LIST_NAME` |
| `LOOP.RANGE` | range() | L10 | L11, L12 | `RANGE_STOP_INCLUDED` |
| `LOOP.WHILE` | while loops | L10 | – | `LOOP_NEVER_ENDS` |
| `LOOP.BREAK_CONTINUE` | break and continue | L10 | – | `NO_BREAK_AT_FAULT` |
| `LOOP.COUNTER_TOTAL` | Counters and totals | L10 | L11, L14, L15 | `RESET_INSIDE_LOOP` |
| `GRID.LIST_OF_LISTS` | Lists of lists | L11 | – | `SHARED_ROWS` |
| `GRID.ROW_COL` | grid[row][col] | L11 | – | `ROW_COL_SWAPPED` |
| `LOOP.NESTED` | Nested loops | L11 | – | `ONLY_FIRST_ROW` |
| `TUPLE.RECORD` | Tuples | L12 | L15, L19 | `TUPLE_ITEM_ASSIGN`, `LIST_FOR_TUPLE` |
| `TUPLE.UNPACK` | Unpacking | L12 | L14 | – |
| `ITER.ENUMERATE` | enumerate() | L12 | – | `NUMBER_FROM_ZERO` |
| `ITER.ZIP` | zip() | L12 | – | `ZIP_ORDER_SWAPPED` |
| `DICT.CREATE_READ` | Dictionaries | L13 | L14, L15, L17, L23, L26, L28, L30 | `KEY_CASE`, `POSITION_FOR_KEY` |
| `DICT.ADD_UPDATE_DEL` | Add, update and del | L13 | L14 | `UPDATE_ADDS_NEW_KEY` |
| `DICT.GET` | .get() | L14 | L15 | `GET_DEFAULT_ONE` |
| `DICT.VIEWS` | keys(), values(), items() | L14 | L15 | – |
| `DICT.COUNT` | Counting with a dictionary | L14 | L15 | `SET_INSTEAD_OF_ADD` |
| `DICT.CHANGE_WHILE_LOOPING` | Changing a dictionary while looping | L14 | – | `DICT_SIZE_CHANGE_IN_LOOP`, `KEYS_VIEW_IS_NOT_COPY` |
| `SET.BASICS` | Sets | L15 | – | `SET_INDEX` |
| `SET.OPS` | Set operations | L15 | – | `UNION_FOR_INTERSECTION` |
| `SET.DEDUP` | De-duplication | L15 | – | `ALIAS_IS_NOT_COPY` |
| `COLL.SHARED_COPY` | Shared references and copies | L15 | – | `ALIAS_IS_NOT_COPY` |
| `COLL.CHOOSE` | Choosing a structure | L15 | – | – |
| `FUNC.DEF` | Defining and calling a function | L16 | L20, L21, L24, L29, L30 | `FUNCTION_WITHOUT_CALL` |
| `FUNC.RETURN` | return versus print | L16 | – | `PRINT_IS_RETURN` |
| `FUNC.NONE` | None from a function | L16 | – | `PRINT_IS_RETURN` |
| `FUNC.FRAMES` | Call frames | L16 | – | – |
| `FUNC.PARAMS` | Several parameters | L17 | – | `ARGUMENT_COUNT` |
| `FUNC.DEFAULTS` | Default values | L17 | – | `ARGUMENT_COUNT`, `DEFAULT_BEFORE_REQUIRED` |
| `FUNC.KEYWORDS` | Keyword arguments | L17 | – | `POSITION_FILLS_WRONG_PARAMETER` |
| `FUNC.MULTI_RETURN` | Returning several values | L17 | – | – |
| `SCOPE.LOCAL` | Local names | L18 | – | `LOCAL_CHANGES_GLOBAL` |
| `SCOPE.GLOBAL` | Global names | L18 | – | `LOCAL_CHANGES_GLOBAL` |
| `SCOPE.UNBOUND` | Why UnboundLocalError happens | L18 | – | `READ_GLOBAL_THEN_ASSIGN` |
| `FUNC.DOCSTRING` | Docstrings | L18 | – | – |
| `FUNC.LAMBDA` | lambda | L19 | – | – |
| `SORT.KEY` | sorted() with key= | L19 | – | `WRONG_SORT_KEY`, `SORT_RETURNS_NONE` |
| `SORT.MINMAX_KEY` | min() and max() with key= | L19 | – | `WRONG_SORT_KEY` |
| `ITER.MAP_FILTER` | map() and filter() | L19 | – | – |
| `BOOL.ANY_ALL` | any() and all() | L19 | – | `AND_VS_OR` |
| `COMP.LIST` | List comprehensions | L20 | L25 | – |
| `COMP.FILTER` | Filtering in a comprehension | L20 | – | `COMPREHENSION_IF_ELSE_PLACE` |
| `COMP.CHOOSE` | Choosing a value in a comprehension | L20 | – | `COMPREHENSION_IF_ELSE_PLACE` |
| `COMP.DICT_SET` | Dict and set comprehensions | L20 | – | – |
| `DEBUG.TRACEBACK` | Reading a traceback | L21 | – | `FIRST_LINE_OF_TRACEBACK` |
| `DEBUG.CALL_PATH` | The call path | L21 | – | `FIX_WHERE_IT_STOPPED` |
| `DEBUG.PRINT` | Debugging with print() | L21 | – | – |
| `EXC.TRY_EXCEPT` | try and except | L22 | – | `WRONG_ERROR_CAUGHT` |
| `EXC.MULTI` | Several except blocks | L22 | – | – |
| `EXC.ELSE_FINALLY` | else and finally | L22 | – | – |
| `EXC.RAISE` | raise | L22 | – | – |
| `EXC.NAMED` | Naming the expected error | L22 | – | `BARE_EXCEPT_HIDES_BUGS` |
| `FILE.WITH_OPEN` | with open() | L23 | – | `FILE_NAME_TYPO` |
| `FILE.READ_WRITE` | Reading and writing text | L23 | – | `W_MODE_ERASES` |
| `IMPORT.MODULE` | import | L23 | – | – |
| `FILE.CSV` | The csv module | L23 | – | `HEADER_READ_AS_DATA` |
| `FILE.JSON` | The json module | L23 | – | – |
| `IMPORT.FROM` | from ... import | L24 | – | `IMPORT_WRONG_NAME` |
| `LIB.MATH` | math | L24 | – | – |
| `LIB.RANDOM_SEED` | random with a seed | L24 | – | `NO_SEED` |
| `LIB.DATETIME` | datetime | L24 | – | – |
| `LIB.STATISTICS` | statistics | L24 | – | – |
| `LIB.PIP` | What pip is | L24 | – | – |
| `CLEAN.PIPELINE` | A cleaning pipeline | L25 | – | – |
| `CLEAN.ORDER` | Order of chained methods | L25 | – | `REPLACE_BEFORE_STRIP` |
| `STR.JOIN` | join() | L25 | – | – |
| `CLEAN.VALIDATE` | Validating values | L25 | – | – |
| `DATA.RECORDS` | A list of dictionaries | L25 | – | – |
| `OOP.CLASS` | Classes | L26 | L30 | `CLASS_NAME_CASE` |
| `OOP.INSTANCE` | Instances | L26 | – | `ALIAS_IS_NOT_COPY` |
| `OOP.ATTRIBUTE` | Attributes | L26 | – | – |
| `OOP.CLASS_ATTR` | Class attributes | L26 | – | – |
| `OOP.SELF` | Methods and self | L26 | – | `MISSING_SELF` |
| `OOP.INIT` | __init__ | L27 | – | `INIT_ARGUMENT_COUNT` |
| `OOP.STATE` | Methods that change state | L27 | – | `METHOD_WITHOUT_CALL` |
| `OOP.COLLECTIONS` | Objects in lists and dicts | L28 | – | `METHOD_ON_THE_LIST` |
| `OOP.COMPOSITION` | One object using another | L28 | – | – |
| `OOP.STR` | __str__ | L28 | – | – |
| `TEST.ASSERT` | assert | L29 | – | – |
| `TEST.FUNCTIONS` | Test functions | L29 | – | `TEST_PASSES_FOR_WRONG_REASON` |
| `TEST.EDGE` | Edge cases | L29 | – | `MISSING_EDGE_CASE` |
| `TEST.READ_FAIL` | Reading a failed test | L29 | – | – |
| `DESIGN.DECOMPOSE` | Breaking a problem down | L30 | – | – |
| `DEBUG.MULTI` | Debugging several bugs | L30 | – | `MISSING_SELF`, `BOUNDARY_GT_VS_GE` |
| `OPT.INHERIT` | Inheritance (optional) | X1 | – | – |
| `OPT.SUPER` | super().__init__() (optional) | X1 | – | `MISSING_SUPER_INIT` |
| `OPT.OVERRIDE` | Overriding and isinstance() (optional) | X1 | – | – |
| `OPT.SPECIAL` | __repr__, __eq__ and __len__ (optional) | X2 | – | `EQ_COMPARES_THE_WRONG_THING` |
| `OPT.PROPERTY` | @property (optional) | X2 | – | – |

118 concepts in Levels 1 to 2. Definitions, prerequisites, the code features each concept unlocks and its mastery evidence are in `src/pyobest/content/concepts.json`.
<!-- end of concept table -->
