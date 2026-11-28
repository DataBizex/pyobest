# Curriculum – first release

| # | Title | Scene | Goal |
|---|-------|-------|------|
| 1 | Hello, Pixel | Control room (Memory Vault stage) | Use `print()`, strings and comments. Read output. |
| 2 | Memory Vault | Vault of name tags | Variables are name tags pointing to values; reassignment moves the tag. `type()`. |
| 3 | Number Forge | Forge (Memory Vault stage) | int and float math, `//`, `%`, `round()`, operator order. |
| 4 | Text Tools | Workshop (Memory Vault stage) | String methods (`upper()`, `lower()`, `strip()`, `replace()`) give back a *new* string; join text with `+`, turn numbers into text with `str()`, `len()` of a string. |
| 5 | Decision Gate | Gate (Memory Vault stage) | `True`/`False`, comparisons (`==`, `!=`, `<`, `>`, `<=`, `>=`) and `if` / `elif` / `else` with indented blocks. |
| 6 | Loop Line | Assembly line (Memory Vault stage) | Repeat with `for` and `range()`: `range(stop)`, `range(start, stop)` (stop is not included), a running total. |
| 7 | Stack the Belt | Conveyor belt | Lists as ordered crates: create, index from 0, negative index, `len()`. |
| 8 | Cargo Train | Conveyor belt | `append()`, `insert()`, `len()`; two names, one list (`b = a`) versus `.copy()`. |
| 9 | Crate Smasher | Conveyor belt | Removing and reordering: `pop()`, `remove()`, `clear()`, `reverse()`, `sort()`; in-place methods return `None`. |

Each level: Learn cards → Predict → Observe → Fill → Fix (Glitch's bug) → Write →
In Real Python → result. Hints from Byte, in four free steps: clue (a gentle nudge),
where to look (points at the line or the concept), partial code (a near-solution with
one gap), full solution (marks the challenge "solution viewed").

## Authoring rules

- **One new concept per level.** A level may reuse anything taught in an earlier level
  (by number), never anything from a later one.
- **At most one new error type per level** that the learner is expected to meet and
  read (the error the Fix challenge or a planted wrong attempt produces for the first
  time).
- **Fix is Glitch's bug,** built on the level's main mistake pattern (below).
- **Write challenges accept at least two reasonable solutions,** and every solution and
  planted wrong attempt is checked by `tools/run_solutions.py`.
- **Feedback quotes the learner's real values,** in the style
  `'energy' should be 5, but it is 10.`
- **Byte's voice:** warm, short, adult. No baby talk, no sarcasm about mistakes. Glitch
  may tease; Byte never does.

## Mistake patterns and new error types

| # | Main mistake pattern (Fix / wrong attempts) | New error type met |
|---|---------------------------------------------|--------------------|
| 1 | Text without quotes; a needed line hidden behind `#` | SyntaxError |
| 2 | Swapping two names with `a = b; b = a` | NameError (text without quotes) |
| 3 | Dividing before adding (`a + b / 2`); `/` versus `//` | – |
| 4 | Calling a method without keeping the result (`name.upper()`); `"text" + 3` | TypeError |
| 5 | `=` instead of `==` in a condition; `>` versus `>=` at the boundary | IndentationError (a kind of SyntaxError) |
| 6 | Off-by-one `range()` (stop is not included); resetting a total inside the loop | – |
| 7 | Counting from 1; `crates[len(crates)]` | IndexError |
| 8 | `backup = crates` is not a copy | – |
| 9 | `crates = crates.sort()`; `remove()` of a value that is not there | ValueError |
