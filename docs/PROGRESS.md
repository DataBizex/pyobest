# Progress report

Date: 2026-11-28

## Summary

All required milestones (M0 to M6) are finished, plus all three "if time remains"
items (SQLite progress, Level 8 "Cargo Train", Memory Vault view). As a bonus, Level 2
"Memory Vault" content was added so the vault view can be played.

- Tests: **92 passed** (`pytest`, about 16 s)
- Level check: **49 attempts checked, 0 problems** (`tools/run_solutions.py`)
- `ruff check .`: clean. `ruff format` is used as the formatter.
- `mypy` (core and engine): no issues in 18 source files

## Finished

| Milestone | What is in it |
|-----------|---------------|
| M0 Setup | `pyproject.toml` (src layout, deps, ruff/mypy/pytest config), `.gitignore`, MIT `LICENSE`, README, PRD, architecture, curriculum, decisions log, themed window. |
| M1 Worker | `RunRequest`/`RunResult`; fresh `spawn` process per run; JSON (not pickle) back to the parent; 3 s wall time (start-up not counted), 10,000-char output cap, recursion limit, psutil memory watch (~256 MB); Windows Job Object (memory, CPU time, one active process, kill on close) with whole-tree kill; restricted builtins; import allow-list; simulated `input()`; AST safety scan; safe serializer (200 items, depth 4, never calls `repr()` on learner objects). |
| M2 Tracer | `sys.settrace` on `<learner>` frames only; snapshots per line; stable `obj_N` IDs with strong references; shared lists share an ID; schema "1" events (step, binding, mutation, output, exception, fallback); list operations labeled from the AST (exact) or from `difflib` (inferred); 8 golden programs in `tests/golden/`. |
| M3 Evaluator + errors | Checks `var_equals`, `stdout_contains`, `required_methods`, `forbidden_methods`, `max_lines`, `no_reassign`; two axes (goal / concept) with friendly summaries. Translator for SyntaxError/IndentationError, NameError (did-you-mean), IndexError (uses the real list length), ValueError from `remove`, TypeError, AttributeError on None, ZeroDivisionError, RecursionError. Real message always kept; guesses labeled "Possible cause". |
| M4 Content | Pydantic level models with validation; `L09.json` "Crate Smasher" (pop, remove, clear, reverse, sort; Fix = `crates = crates.sort()`; Write = match the target belt); `tools/run_solutions.py` and its pytest test; predict answers are checked against real output. |
| M5 Level screen | Nav bar (Home, Learn, Practice Lab, Progress, Settings); header with goal, mastery, XP and coins; code editor (line numbers, Pygments highlighting, 4-space indent, auto-indent after `:`, current-line, error-line and executing-line markers, Ctrl+Enter); runs on a background thread; conveyor-belt stage with crates (index pill + value letter, color never the only cue); animations for append, insert, extend, pop, del, remove, clear, reverse, sort, unknown (fade), rebind to None; replay controls (back, play/pause, step, speed 0.5x–3x, skip to changes); fallback hides the stage and keeps the text panel; dock tabs Output, Errors, Variables (name, type, value, object ID, "(shared)"), Explanation; full flow Learn cards → Predict → Observe → Fill → Fix → Write → In Real Python (copy / save .py) → result; three-step hints, "solution viewed" mark, no XP penalty for help. |
| M6 Quality | pytest-qt smoke tests (window, L09 flow, correct Fill run passes, blank template not run, replay step/back/skip, animation failure fallback, hints); ruff clean; mypy clean for core and engine; audio service with effects, music and hidden narration channels; placeholder `.wav` blips made by `tools/make_sounds.py`; missing files never raise. |
| Extra a | SQLite progress in the platformdirs data folder: nickname, level completion (with "solution viewed"), attempts; export to JSON and delete-all on the Progress screen. |
| Extra b | `L08.json` "Cargo Train": create, index, len, append, insert; `spare = crates` vs `.copy()`. |
| Extra c | Memory Vault stage: name tags with arrows to value boxes, one box per object ID; `L02.json` "Memory Vault" (assignment, swap bug, `type()`). |

## Partial

- **Practice Lab** is a placeholder ("coming soon"). Settings was built on 2026-11-28.
- **Levels 1, 3 and 7** were added on 2026-11-28 (see the update below). Levels 1 and 3
  use the Memory Vault stage, because the "Control room" and "Forge" stages are not built.
- **Local variables** inside learner functions are not traced; only module-level names
  are shown (see DECISIONS 7).
- **Memory Vault** redraws per step without motion animation (the belt is animated).
- **Sounds** are simple sine-tone placeholders.

## Next

1. Own stages for the "Control room" (Level 1) and the "Forge" (Level 3).
2. Done 2026-11-28: Settings screen (see the update at the end).
3. Practice Lab: free editor using the same run service and stages.
4. Trace function locals (frames) and show them in a call-stack section.
5. Packaging with PyInstaller (`--worker` flag and `freeze_support()` are already wired).
6. Real sound design and character art for Pixel, Byte and Glitch.

## Commands

From `D:\portfolio\pyobest`:

```powershell
# one-time setup
python -m venv .venv
.venv\Scripts\python -m pip install -e .[dev]

# run the app
.venv\Scripts\python -m pyobest

# tests and checks
.venv\Scripts\python -m pytest
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m mypy
.venv\Scripts\python tools\run_solutions.py

# maintenance
.venv\Scripts\python tools\update_golden.py   # only after an intended event-format change
.venv\Scripts\python tools\make_sounds.py
```

## Test results

```
92 passed in 15.64s
49 attempts checked, 0 problems
ruff: All checks passed!
mypy: Success: no issues found in 18 source files
```

| File | Covers |
|------|--------|
| `test_sandbox.py` | normal run, setup code, infinite loop, output cap, blocked import, allowed import, dunder access, blocked builtins, recursion bomb, syntax error, simulated input, memory hog, serializer limits, no `repr()` on learner objects |
| `test_tracer_golden.py` | 8 golden event files, shared IDs, snapshots, setup baseline, watch list, trace limit, operation inference |
| `test_evaluator.py`, `test_translator.py` | both axes, every check type, every translated error type |
| `test_levels.py` | all levels load, invalid levels rejected, solutions pass, wrong attempts fail with feedback, predict answers match output, "In Real Python" script runs with plain Python |
| `test_planner_session.py` | animation plans per operation, two-phase `sort` + `None`, rewards and hints |
| `test_ui_smoke.py` | window, L09 flow, Fill pass, replay controls, animation fallback, hints, progress saving, L08 shared IDs, Memory Vault |
| `test_progress.py`, `test_audio.py` | SQLite store, export/delete, data-dir override; audio channels and missing files |

## Known problems

- **Python 3.11, not 3.12.** Python 3.12 is not installed on this machine, so the venv
  uses 3.11.4 (see DECISIONS 1). Nothing is 3.12-specific; recreate the venv with
  `py -3.12 -m venv .venv` once 3.12 is installed. Checked again on 2026-11-28:
  `py -3.12` still reports "No suitable Python runtime found" (only 3.11 is installed),
  so the venv stays on 3.11.4. No system software was installed.
- Each run starts a fresh process (about 0.2–0.5 s on this machine). That is fine for
  lessons, but a warm worker pool would make runs feel instant.
- The safety scan blocks format strings like `"{0.x}"` and any attribute starting with `_`.
  This can reject rare legitimate code; the message explains why.
- Small ints are cached by Python, so `a = 1; b = 1` share one object ID. This is real
  Python behavior, but may surprise learners (DECISIONS 8).
- UI tests run with Qt's offscreen platform. The app was also launched on the real
  Windows platform, but animation timing was only checked from screenshots, not by eye.

## Update 2026-11-28: XP fix and Levels 1, 3, 7

### What was wrong with XP

The level screen kept XP in memory and only saved it when the whole level was finished
(or the result page opened). Answering Predict did not save anything at all. So if a
player earned XP and then opened the Progress page, left the level, or had not passed every
challenge yet, the Progress page still showed 0 XP. The real progress database on this
machine showed exactly that: two L02 runs were saved, but no level row and no XP.

### What changed

- Every progress signal now saves the level row: the Predict answer, every graded run and
  the result page (`MainWindow._on_progress`). Predict now sends a progress signal and
  updates the header straight away.
- `ProgressStore.record_level` keeps one best XP per level; the total is the sum of those.
  An unfinished replay of a completed level keeps the completion and can only raise the
  best XP. No schema change (DECISIONS 20).
- "Play again" now resets the Predict question, so its XP can be earned on a replay
  (DECISIONS 25).
- Regression tests in `tests/test_xp_persistence.py` play L02, L08 and L09 through the UI
  and check the stored total after every step, including after leaving a level half way.
  They fail on the old code (stored total 0, expected 10) and pass now.
- Checked by hand in the real app (native Windows platform, fresh data folder): after
  L02, L08 and L09 the Progress page showed 100, 200 and 300 XP; after also playing
  L01, L03 and L07 it showed 600 XP with all six levels "Completed".

### Levels

| Level | Title | Stage | Status |
|-------|-------|-------|--------|
| 1 | Hello, Pixel | Memory Vault | New: `print()`, strings, numbers, `#` comments, reading output. Fix: missing quote and a line hidden behind `#`. |
| 2 | Memory Vault | Memory Vault | Done (unchanged). |
| 3 | Number Forge | Memory Vault | New: int and float, `/`, `//`, `%`, `round()`, operator order. Fix: average without parentheses. |
| 7 | Stack the Belt | Conveyor belt | New: list literals, index 0, negative index, `len()`. Fix: Glitch's off-by-one (`crates[len(crates)]`). |
| 8 | Cargo Train | Conveyor belt | Done (unchanged). |
| 9 | Crate Smasher | Conveyor belt | Done (unchanged). |

All six levels are on the Learn screen (no "coming soon" cards left). The result screen
has a "Next level" button, so a player can go 1, 2, 3, 7, 8, 9 in order. Each new level
has lesson cards, Predict, Observe, Fill, Fix, Write, three hints per challenge, In Real
Python and the result screen.

New tests: `tests/test_level_playthrough.py` plays every level end to end through the
level screen (wrong Predict answer, Observe replay, a planted wrong attempt, all three
hints, the solution, replay controls, In Real Python, result), runs every level's In Real
Python script with plain Python, checks the L07 belt, and follows the Next level chain
from Level 1 to Level 9.

### Results

```
pytest: 110 passed
tools/run_solutions.py: 104 attempts checked, 0 problems
  (L01 17, L02 15, L03 19, L07 19, L08 17, L09 17)
ruff check .: All checks passed!
mypy (core and engine): Success: no issues found in 18 source files
```

## Update 2026-11-28: ready for the first beginner playtest

### What changed

- **Python 3.12:** still not installed (`py -3.12`: "No suitable Python runtime found").
  Nothing was installed; the venv stays on 3.11.4 (DECISIONS 1 and 26).
- **Isolation (escape tests):** a new suite found two real ways out of the exercises
  (`statistics.sys.modules["os"]` and `json.codecs.open`), plus a getattr gadget
  (`string.Formatter.get_field`). All three are closed with safe module views, and a
  second layer, an audit-hook guard in the worker, now refuses network, processes,
  native code and file access. `tests/test_isolation.py` checks each layer on its own,
  including the Windows Job Object on an unrestricted process (child processes blocked
  with Windows error 1816, memory capped, CPU time killed). What can not be enforced is
  documented in `docs/architecture.md` (DECISIONS 27-30).
- **Robust runs:** friendly, accurate messages for timeouts, huge output, `input()` in a
  challenge without input, syntax errors (line marked, real error kept), a killed or
  crashed worker (the app recovers; this was a real bug), deep recursion and memory-hungry
  code. Each has a UI test that also checks the event loop keeps running.
- **Starting state:** the stage shows each challenge's starting values before the first
  run, with "Press Run to see what your code does."
- **First launch:** three short cards from Byte, an optional nickname, then Level 1.
  Skippable, shown once (flag in the local store).
- **Settings screen:** sound on/off and volume, reduced motion (text panel only, fully
  playable), default replay speed, text size in four steps applied without restart,
  reset all progress behind a confirmation, the playtest log switch and export, the
  data folder link and About.
- **Keyboard and accessibility:** shortcuts for run, replay step/back/play/skip, hint and
  next challenge; F1 or "?" lists them; Ctrl+Tab leaves the editor; explicit tab order;
  cyan focus rings; focus moves into each opened page; pass/fail always has an icon and
  a word.
- **Playtest log:** opt-in (off by default), local JSON per session with level start and
  complete times, runs, hints, error types, time per challenge and whether a solution
  was viewed; "Export playtest log" writes all sessions to one file. No network, ever.
  This supports the **First-10-Minutes playtest script** in the blueprint: turn the log
  on before each session, export it afterwards, and compare it with the observer notes.
- **App essentials:** About dialog (name and version from the single source
  `pyobest.__version__`), an application log for crashes and errors in the data folder,
  and screenshots in `docs/screenshots/` for the README.

### Test results

```
pytest: 188 passed
tools/run_solutions.py: 104 attempts checked, 0 problems
  (L01 17, L02 15, L03 19, L07 19, L08 17, L09 17)
ruff check .: All checks passed!   ruff format --check: all files formatted
mypy (core and engine): Success: no issues found in 19 source files
```

New test files: `test_isolation.py` (20), `test_robustness.py` (10),
`test_settings_ui.py` (11), `test_keyboard.py` (9), `test_app_essentials.py` (8),
`test_playtest_log.py` (6), `test_welcome.py` (5), `test_settings_store.py` (4),
`test_stage_start.py` (4), `test_screenshots.py` (1). Reduced motion is tested by playing
Level 1 and Level 9 end to end with it on.

### Known issues

- Python 3.11 instead of 3.12 (see above).
- There is no OS-level network or file block for learner code; Windows needs admin
  rights for that. The in-process layers block it and are tested (architecture.md).
- `pip install -e .` can not be re-run offline in this venv (no `wheel` package); the
  existing editable install works and the version resolves from `__version__`.
- The first run of a challenge with setup code shows "Loading the starting values…" for
  about half a second while a worker starts.
- Focus rings also appear after mouse clicks on buttons inside pages (Qt style sheets
  have no `:focus-visible`).
- Screenshots and animation timing were checked on this machine only.

### Left for the playtest

1. Before each session: fresh data folder (or Delete my data), turn on the playtest log,
   text size as the player prefers.
2. Run the First-10-Minutes script; observe the welcome, Level 1 and the first Fix.
3. After each session: Export playtest log, save it with the observer notes.
4. Watch especially: whether the starting state and "Press Run" line are understood,
   whether hints are found without prompting (Ctrl+H / the button), and how players
   react to the Glitch bug messages and the IndexError wording on the belt.
5. Practice Lab is still a placeholder; Levels 4-6 are not built (no new levels in
   this round).

## Update 2026-11-28: Levels 4 to 6, content pass, mastery

### Summary

- **The curriculum had no Levels 4, 5 and 6.** `docs/curriculum.md` listed only 1, 2, 3,
  7, 8 and 9, and the mistake-pattern list, error-type rule and concept inventory the
  brief referred to did not exist either. With the product owner's agreement they were
  written first (DECISIONS 45), then the levels were built against them.
- **New levels**, all on the Memory Vault stage (lists start in Level 7):
  4 "Text Tools" (string methods give a new string, `+`, `str()`, `len()`),
  5 "Decision Gate" (comparisons, `if`/`elif`/`else`),
  6 "Loop Line" (`for` with `range()`, running totals). Each has lesson cards, Predict,
  Fill, Fix (Glitch's bug), Write, four hint steps, wrong attempts and a real-Python tip,
  plus a golden trace test (`string_methods`, `if_branch`, `for_range_total`).
- **Progression:** Levels 1 to 9 with no gap; the Learn screen lists all nine and the
  Next level button chains them.
- **Mastery:** Not yet, Developing, Demonstrated and Retained per level (agreed rules in
  DECISIONS 47), stored in `progress.db`, shown on the Learn cards, the Progress page
  and the level header. Mastery only goes up; viewing a solution never removes a
  completion mark.
- **Engine:** a `required_syntax` check (`if`, `elif`, `else`, `for`, `while`,
  comparisons) so Levels 5 and 6 can not be passed by typing in the answer; output
  feedback now quotes what the program printed; plural "the tools from this lesson".
- **Hint ladder:** four free steps for every challenge: clue (a nudge), where to look
  (the line or the concept), partial code (one gap), full solution (marks "solution
  viewed").

### Quality checklist: what changed per level

| Level | Changes |
|-------|---------|
| 1 Hello, Pixel | Where-to-look hints; Fix and Write clues made gentler; second Write solution (single quotes); the NameError wrong attempt became a missing-quote SyntaxError (one new error type per level); new wrong attempt "Score: 10"; output feedback now quotes the printed lines. |
| 2 Memory Vault | Where-to-look hints; Fix clue made gentler (follow the arrows); second Write solution; new wrong attempt with a lower-case "pixel"; "forgot to print" now says the program printed nothing. |
| 3 Number Forge | Where-to-look hints; new wrong attempt `/` instead of `%` ("'left' should be 2, but it is 3.4"); "forgot to print" quotes the empty output. |
| 4 Text Tools | New level (19 checked attempts). |
| 5 Decision Gate | New level (19 checked attempts). |
| 6 Loop Line | New level (19 checked attempts). |
| 7 Stack the Belt | Where-to-look hints; all three clues made gentler; Byte's outro calmer ("Nice work."); new wrong attempt with the crates in the wrong order; "forgot to print" quotes the empty output. |
| 8 Cargo Train | Where-to-look hints; Fill and Write clues made gentler; expected feedback now pins the real values ("..., but it is ['coal', 'gold', 'wood', 'iron']"). |
| 9 Crate Smasher | Where-to-look hints; Fill and Write clues made gentler; new wrong attempt removing the bomb instead of the junk; expected feedback pins the real values in all three challenges. |

Checked for every level by tests (`tests/test_levels.py`): a Predict step and a
real-Python tip; Fill, Fix, Write; four distinct hint steps whose full solution passes;
at least two Write solutions; at least two wrong attempts per challenge; at most one new
error type per level, in the curriculum's order (SyntaxError, NameError, –, TypeError,
IndentationError, –, IndexError, –, ValueError); and nothing shown or required before
the level that teaches it. Byte's voice was reviewed by reading every Byte line and hint
together; only Level 7's "Great stacking!" was changed.

### Results

```
All 168 attempts and 215 tests pass.
  tools/run_solutions.py: 168 attempts checked, 0 problems
  (L01 19, L02 17, L03 20, L04 19, L05 19, L06 19, L07 20, L08 17, L09 18)
  pytest: 215 passed
ruff check .: All checks passed!   ruff format --check: all files formatted
mypy (core and engine): Success: no issues found in 19 source files
```

`tests/test_xp_persistence.py::test_levels_1_to_9_in_order_are_reachable_and_completable`
plays Levels 1 to 9 in order through the real worker process, reaching each level only
with the Next level button, and checks the stored XP after every step (900 XP at the end,
every level completed and demonstrated). Screenshots of Levels 4, 5 and 6 were added to
`docs/screenshots/` and the others retaken.

### Known issues

- Levels 4 to 6 follow a curriculum written in this round (agreed with the product
  owner), not an earlier specification; they have not been playtested yet.
- `required_syntax` can not tell `elif` from an `else:` block that only holds an `if`
  (Python builds the same tree for both); both count as `elif`.
- Retained is time-based (24 hours after the first clean completion), so it does not
  know about sessions as such.
- A level completed before mastery existed shows as Developing until it is completed
  cleanly once more (there is no record of whether a solution was viewed back then).
- Python 3.11 instead of 3.12 (unchanged).


## Update 2026-11-28: Windows build 0.1.0

### What changed

- **Version** 0.1.0 comes only from `pyobest.__version__`: `pyproject.toml` (dynamic
  version), the About dialog, the exe's Windows file details (written by the spec) and
  the installer (`/DAppVersion`, passed by the build script) all read it.
- **PyInstaller** (6.22.3) installed into `.venv` only, with approval (DECISIONS 48);
  listed as the `build` extra.
- **`packaging/pyobest.spec`**: one-folder window app `dist\Pyobest\Pyobest.exe` with the
  level JSON and sounds; `packaging/launcher.py` calls `freeze_support()` first so each
  worker process (the exe started again by multiprocessing, spawn) becomes the worker.
- **Frozen worker fix**: the guard now allows reading exactly the running exe, where
  PyInstaller stores the modules (DECISIONS 49).
- **`--self-test`**: worker checks (runs, guard on, module route and blocked import
  refused, endless loop stopped, lazy import, error line, recursion) and every level's
  solutions and wrong attempts, no window, exit code 0 only on success.
- **`--smoke-test setup|verify`**: scripted window session in two launches (DECISIONS 50).
- **`tools/build_windows.ps1`**: clean, build, self-test, smoke test, installer when Inno
  Setup is present. The build only succeeds when the self-test and smoke test pass.
- **`installer/pyobest.iss`**: per-user, no admin rights, Start menu and optional desktop
  shortcut, uninstaller that asks before deleting `%LOCALAPPDATA%\Pyobest` (default No;
  a silent uninstall keeps it).
- **Docs**: README rewritten, `CHANGELOG.md`, `docs/RELEASE_NOTES_v0.1.0.md`,
  `LICENSE-ART.md` (CC BY-NC 4.0 for original art and media; code stays MIT).

### Build results

`tools/build_windows.ps1` ran successfully in the working tree and in a fresh `git clone`
of commit 455a7be (with `-Python` pointing at the existing interpreter, DECISIONS 51):
150.2 MB in `dist\Pyobest`, exit code 0, "BUILD SUCCEEDED". The only PyInstaller warning
is the unused optional `tzdata` module.

### Self-test results (frozen exe)

```
Pyobest 0.1.0 self-test (frozen build)
Levels: L01, L02, L03, L04, L05, L06, L07, L08, L09
168 attempts and 8 worker checks, 0 problems (20.2 s)
SELF-TEST PASSED
```

### Smoke-test results (frozen exe, native Windows window)

All 22 checks passed. Setup launch: welcome on first launch, Home opens, settings saved,
Level 1 runs code and shows its output, the replay plays to the end, Level 1 completed,
progress saved, the Level 9 belt shows its starting crates, crates animate and end in the
right state, app log written. Verify launch (restart): no welcome, settings persist and
large text is applied at start, the Settings screen shows the saved values, progress and
XP persist, the Progress page and Learn card show them, playtest log export works, app log
written. The screenshots the exe took of itself were reviewed by eye.

### Tests

```
All 168 attempts and 223 tests pass.
ruff check .: All checks passed!   ruff format --check: all files formatted
mypy (core and engine): Success: no issues found in 19 source files
```

### Known issues

- **Installer not compiled**: Inno Setup is not installed on the build machine. Once it is:
  `iscc /DAppVersion=0.1.0 installer\pyobest.iss` (the build script then does it itself).
  The script has not been through the compiler yet.
- **Unsigned**: Windows SmartScreen warns on first run ("More info", then "Run anyway").
- The exe has no custom icon yet (Windows default).
- Network and file access for learner code are blocked inside Python, not by the OS.
- Python 3.11 instead of 3.12 (unchanged).

## Update 2026-11-28: curriculum specification merged, Levels 4 to 6 realigned

The full curriculum specification (Levels 4 to 30, practical projects, graduation
mission, concept inventory rules) is now in `docs/curriculum.md`. No playtest notes or
playtest logs exist in `docs/playtest/`, so there were no playtest findings to fix.

### Levels 4 to 6: what differed from the specification and what changed

| Level | Built earlier | Specification | Changes |
|-------|---------------|---------------|---------|
| 4 | Text Tools: upper/strip/lower/replace, `+`, `str()`, `len()`; Fix `name.upper()` on its own line; TypeError | Text Lab: indexing, slicing, len(), upper/lower/strip/replace/split, f-strings; Fill `code[___:___]`; Fix IndexError on a 6-letter word; Write: clean scanner IDs with strip, upper, a slice and an f-string; Review: math; letter boxes | Rebuilt as Text Lab to the specification. New error type IndexError (was TypeError). The vault draws text as letter boxes with indexes. `split()` is shown on a card only (DECISIONS 56). |
| 5 | Decision Gate: comparisons, if/elif/else; Fix `if code = 42`; IndentationError | BOSS: Type Glitch: type(), int(), float(), str(), bool, input(); Fill `int(___)`; Fix TypeError and ValueError; Write: two inputs, their sum in a sentence; Review: f-strings; boss | Rebuilt as a boss level: Fill `int(text)`, Fix `coins + 5` with text coins (TypeError), planted `int("text")` (ValueError), Write reads two simulated inputs. Glitch's health bar is shown. |
| 6 | Loop Line: for and range(); Fix range(1, 10) | Logic Gates: comparisons, True/False, and, or, not; Fill `energy ___ 50`; Fix `=` for `==`; Write: goal picture, energy AND key; Review: math; gate lights | Rebuilt as Logic Gates with `if`/`else` (DECISIONS 55). The vault shows True/False as ON/OFF lights. Loops move to Level 10. |

Related fixes found while realigning: IndexError feedback now uses the real length for
text and `len()` expressions instead of a made-up example; the TypeError hint for text +
number names both int() and str(); exported scripts that use input() say what to type.
`tools/run_solutions.py`: 170 attempts, 0 problems after the realignment.

## Update 2026-11-28: Levels 10 to 15, Cargo Grid and Locker Wall

### What was built

- **Levels 10 to 15**, as specified in `docs/curriculum.md`: 10 BOSS: Loop Overlord
  (for, range, while, break, continue, counters and totals; Conveyor Belt with boss
  banner), 11 Stack Master (lists of lists, nested loops), 12 Sealed Boxes (tuples,
  unpacking, enumerate, zip), 13 Locker Room (dictionaries, KeyError), 14 Locker Scan
  (.get, .keys/.values/.items, counting; RuntimeError only when keys are added or removed
  while looping, with values-are-fine taught explicitly), 15 BOSS: Memory Beast (sets,
  set operations, de-duplication, shared references and copies, choosing a structure).
  Each has Fill, Fix (one bug), Write (two solutions, any correct solution passes in
  Zone 2), four hint steps, value-quoting wrong attempts, Predict, review card and
  real-Python tip. New error types in order: Timeout (10), KeyError (13), RuntimeError (14).
- **Two new scenes** inside the replay architecture: Cargo Grid (grids with row and
  column numbers, tuples as sealed boxes) and Locker Wall (dictionaries as labeled
  lockers, sets as token pools, shared containers labeled). Both draw recorded snapshots
  with the step's events, fall back to the Variables panel if drawing fails, respect
  reduced motion and the replay controls; rendering tests and golden traces added.
- **Concept inventory**: `src/pyobest/content/concepts.json` (52 concepts) with tests,
  and a generated summary table in `docs/curriculum.md`.
- **Progression**: Levels 1 to 15 in order; the play-through test plays all 15 through the
  real worker with the Next level button (15 x 100 XP, every level completed and
  Demonstrated). The Learn screen now scrolls.

### Problems found and fixed along the way

- IndexError feedback used a made-up example instead of the real length for text,
  `len()` expressions and errors on `for`/`if` header lines.
- The TypeError hint for text + number only suggested str().
- Exported "In Real Python" scripts now say what to type for input() and print the checked
  values when the code prints nothing.
- KeyError, changing a dictionary while looping, indexing a set and changing a tuple item
  now have plain-English explanations.
- The Cargo Grid colored a container labeled 'red' green (now matches color names), the
  scene caption could run off the edge, and 15 Learn cards stretched the window.

### Test results

```
All 272 attempts and 278 tests pass.
  tools/run_solutions.py: 272 attempts checked, 0 problems
  (L01 19, L02 17, L03 20, L04 21, L05 19, L06 19, L07 20, L08 17, L09 18,
   L10 17, L11 16, L12 17, L13 17, L14 17, L15 18)
ruff check .: All checks passed!   ruff format --check: all files formatted
mypy (core and engine): Success: no issues found in 19 source files
tools/build_windows.ps1 (fresh clone): BUILD SUCCEEDED; frozen --self-test:
  Levels L01 to L15, 272 attempts and 8 worker checks, 0 problems (39.7 s);
  window smoke test: all checks passed
```

### Known issues

- Level 1's Fix still has two bugs (DECISIONS 60).
- Zone 2 Write challenges check results only, as specified, so a learner who types the
  exact expected output can pass; the Fill and Fix challenges still check the tool.
- The boss "arena" is a banner with Glitch's health over the normal scene, not separate art.
- `concepts.json` covers Levels 1 to 15 (52 of the planned ~80 concepts).
- The `dist\` folder in the working tree still holds the earlier build, because a running
  Pyobest.exe (started from Explorer) was not stopped; rebuild after closing it.
- Python 3.11 instead of 3.12 (unchanged).

## Update 2026-11-29: Levels 16 to 21, functions and the call-stack scene

### What was built

- **Tracer (event schema 2):** `call`, `return` and `local` events and the open function
  frames in every snapshot, with object ids shared across frames. Only learner code is
  traced; snapshots stay immutable; recursion is bounded (8 frames per snapshot, a
  `call_depth` stop that keeps the RecursionError on the learner's line). Golden traces
  for nested calls, recursion, a function changing a list passed in, a missing return,
  local versus global and an error two calls deep.
- **Call-stack scene** for the Machine Forge (Levels 16 to 20) and the Lab console (Level
  21): one card per frame with its local names, shared lists labeled in both frames, the
  return value travelling back to the caller, and the failing frame and exception path
  on an error. Falls back to the Variables panel (which now lists local names), hidden in
  reduced motion, follows the replay controls. Documented in architecture.md.
- **Function checks:** `call_returns` calls the learner's function with other arguments
  and quotes what it gave back; a name pointing to a function is named as such.
- **Error feedback:** the real traceback of the learner's code, an "Ask yourself"
  question on every explanation, and the mistake patterns of Levels 16 to 21.
- **Levels 16 to 21**, as specified in `docs/curriculum.md`: 16 First Machine, 17 Machine
  Settings, 18 Private Rooms (local and global taught before UnboundLocalError; docstring
  as a second goal), 19 Quick Tools, 20 BOSS: Forge Flood, 21 Read the Red (one bug, two
  calls deep). Each has Fill, Fix (one bug), Write (two solutions), four hint steps,
  value-quoting wrong attempts, Predict, review card and real-Python tip. New error type:
  UnboundLocalError (Level 18) only.
- **Integration:** progression and the Learn screen go to Level 21; the play-through test
  plays Levels 1 to 21 in order through the real worker with the Next level button; 24
  new concepts in `concepts.json` (76 in total) and the generated table and mistake-pattern
  table in `docs/curriculum.md`; screenshots 16 to 21.

### Problems found and fixed along the way

- With the call tracer, deep recursion failed inside the tracer and the error pointed at
  the def line; the tracer now stops cleanly and Python reports the learner's line.
- `RunResult.schema_version` was a separate "1" constant; it now follows `events.py`.
- Error texts suggested `color="red"` for a missing `battery`, a fix call without the
  function's other parameter, and `double(5)` when the learner's function had another
  name; all now use the learner's own names.
- Long values in call frames ran into the id column; they wrap to their own line now.

### Test results

```
All 376 attempts and 334 tests pass.
  tools/run_solutions.py: 376 attempts checked, 0 problems
  (L01 19, L02 17, L03 20, L04 21, L05 19, L06 19, L07 20, L08 17, L09 18, L10 17,
   L11 16, L12 17, L13 17, L14 17, L15 18, L16 17, L17 17, L18 18, L19 17, L20 17, L21 18)
pytest: 334 passed (including the Level 1 to 21 play-through)
ruff check .: All checks passed!   ruff format --check: 137 files already formatted
mypy (core and engine): Success: no issues found in 19 source files
tools/build_windows.ps1 (fresh clone of c119d5f): BUILD SUCCEEDED; frozen --self-test:
  Levels L01 to L21, 376 attempts and 8 worker checks, 0 problems (50.2 s);
  window smoke test passed
```

### Known issues

- The `dist\` folder in the working tree still holds an older build: a Pyobest.exe
  started from Explorer was running again and was not stopped. The build was verified in
  a fresh clone; close the app and rerun `tools\build_windows.ps1` to refresh `dist\`.
- The return token animation has a fixed length (450 ms) and does not follow the replay
  speed setting.
- Generator functions (yield) would show a new frame each time they resume; no level uses
  them.
- The Sensor Log Check mini project (after Zone 3) and Levels 22 to 30 are not built.
- Level 1's Fix still has two bugs (DECISIONS 60); Python 3.11 instead of 3.12 (unchanged).

## Update 2026-11-29: Levels 22 to 30, optional lessons, projects, completion

Everything in the priority list is built: the 9 remaining core levels with the Test Bench,
both optional lessons and all four practical projects, plus the completion screen.

### What was built

- **Zone 4 engine:** virtual lab files (`open()` is an in-memory store the challenge fills
  and the run returns; learner code never touches the disk), csv and datetime allowed,
  file and tool snapshots and `file` events (schema 3), `file_contains`, `file_equals`
  and `call_raises` checks, and explanations for FileNotFoundError, ImportError and
  float() of text.
- **Zone 5 engine:** instances of learner classes encoded from their attribute dictionary
  (no learner code runs while values are recorded), `attribute` events (schema 4),
  method frames named `Robot.charge`, checks on paths (`fleet[0].battery`) and methods,
  `super`, `property` and `repr`. Mistake patterns: forgetting self, calling a method on
  the class, missing `__init__` values, a misspelled attribute, a method called on a list
  of objects, a missing `super().__init__()`, and a method named without `( )`.
- **Test Bench engine:** asserts keep the values of both sides when they fail; the
  learner's `test_` (or `check_`) functions run after the program and against broken
  versions of the code (`tests_pass`, `tests_catch`), so feedback names the failing
  assert with its values, and tests that would not catch a bug do not count.
- **Scenes:** the Lab console, Lab shelves (virtual files) and Lab toolbox reuse the
  call-stack scene; the new Blueprint Hall object scene draws instances as boxes of
  attributes with name tags, marks changed attributes and shows method calls as frames.
  The Variables panel lists frame locals and lab files as the text fallback.
- **Levels 22 to 30**, as specified: 22 Safety Net, 23 Lab Notebook, 24 Toolbox, 25 BOSS:
  Messy Data, 26 Blueprints, 27 Robot Brains, 28 Robot Teams, 29 Test Bench, 30 FINAL
  BOSS: Glitch Prime (the only multi-bug Fix). New error types in order: FileNotFoundError
  (23), ImportError (24), AttributeError (28), AssertionError (29).
- **Optional lessons** Robot Families (inheritance) and Robot Manners (special methods,
  @property), labeled optional, outside the Next level chain, never blocking anything.
- **Practical projects** Sensor Log Check, Lab Data Cleaner, Expense Tracker and Survey
  Summarizer, three stages each that carry the learner's code forward, staged checks,
  hints, learner-written checks or tests, and the Save as .py export. Each unlocks when
  the level it builds on is completed.
- **Completion screen** after Level 30: Python foundations plus selected intermediate
  skills, what is still ahead, and the graduation mission outside the game.
- **Integration:** progression to Level 30, Learn sections for optional lessons and
  projects, mastery, completion marks and XP for every unit; the play-through plays
  Levels 1 to 30 with the Next level button and ends on the completion screen; extras
  are played end to end in their own tests. 37 new concepts for Levels 22 to 30 and 5
  for the optional lessons in `concepts.json` (118 in total), the generated table and
  the mistake-pattern table (Levels 1 to 30) in `docs/curriculum.md`; screenshots 21 to 32.

### Problems found and fixed along the way

- `datetime.strftime()` failed inside learner code (it imports `time` itself).
- A checked method call could change the values the checks then read.
- The exported scripts of file and test missions ran silently; they now show the files
  and run the tests. The export tests wrote lab files into the working directory.
- A class body was shown as a function call; an object changed inside a list was
  reported as an inferred list operation.
- A failing top-level assert with no global names left the stage empty; the shelf note
  for long files pointed to the Output tab, which does not show files.
- A staging script changed "(Levels 1 to 10)" in a curriculum rule; restored.

### Test results

```
All 625 attempts and 421 tests pass.
  tools/run_solutions.py: 625 attempts checked, 0 problems
  (L01 19, L02 17, L03 20, L04 21, L05 19, L06 19, L07 20, L08 17, L09 18, L10 17,
   L11 16, L12 17, L13 17, L14 17, L15 18, L16 17, L17 17, L18 18, L19 17, L20 17,
   L21 18, L22 17, L23 17, L24 17, L25 17, L26 17, L27 18, L28 17, L29 18, L30 17,
   X1 17, X2 17, P1 15, P2 15, P3 15, P4 15)
pytest: 421 passed (including the Level 1 to 30 play-through and every extra)
ruff check .: All checks passed!   ruff format --check: 149 files already formatted
mypy (core and engine): Success: no issues found in 21 source files
tools/build_windows.ps1 (fresh clone of 9a7ad4e): BUILD SUCCEEDED; frozen --self-test:
  L01 to L30, X1, X2, P1 to P4: 625 attempts and 8 worker checks, 0 problems (77.1 s);
  window smoke test passed
```

### What is left

Nothing from this task's priority list. Outside it: the graduation mission is described
on the completion screen but happens outside the game, and the Practice Lab is still a
placeholder.

### Known issues

- `test_huge_output_is_cut_with_a_clear_notice` failed once during a full run on a busy
  machine (a timing-sensitive responsiveness check) and passed in every rerun.
- The full test suite now takes about ten minutes.
- An open lab file shows as a `LabFile` object rather than Python's own file type name.
- Projects check results and learner checks, not code style; a learner can pass a stage
  with a different design than the hints suggest (intended: any correct solution).
- The return-value animation does not follow the replay speed; Level 1's Fix still has
  two bugs (DECISIONS 60); Python 3.11 instead of 3.12 (unchanged).


## Update 2026-12-05: feature audit, spaced review, ranks, starting check, instant results

### What was built

- **Feature audit** (`docs/FEATURE_AUDIT.md`): every PRD and architecture item with its
  status and files, written before any building and updated at the end. All rows are now
  done; only the Practice Lab (never specified) is still a placeholder.
- **Spaced review and Retained.** A concept joins a review schedule when its level is
  demonstrated: due after 1 day, then 3, then 7, then settled. A miss steps it back and
  brings it back after 12 hours. A level is Retained once every concept it introduces
  passed a later review (a clean replay of the whole level once due also counts). Home has
  a Review box; a session asks 5 to 8 predict, fill and fix items from due levels, with
  labeled extra practice when too little is due. Reviews never cost XP or remove a
  completion; partial hints are free. Each core level and optional lesson has a new
  review-only Predict question (32 in all), checked against the real output. Stored in
  `progress.db` (`concept_review`), with a time-travel test that moves the clock over
  120 days.
- **Ranks and Pixel.** Seven ranks, one per five completed core levels (New Bot to
  Glitch Breaker), on Home and Progress. Pixel is drawn in code with a new part at every
  rank. A short, skippable, non-modal celebration shows once per rank after the result
  page; Pixel pops in unless reduced motion is on.
- **Starting-point check.** Optional on the last welcome card: five predict questions,
  one per block of five levels, stopping at the first miss. The start level opens the
  earlier levels (marked "Opened by your starting check", never complete) and the
  projects before it; Home's Continue starts there. It only ever moves forward.
- **Instant results.** A setting and a per-run "⚡ Instant result" box next to Run: the
  replay jumps to the end, the stage shows the final state and the replay still works.
- **Sound pass.** Softer synthesized tones and two new effects (`rank_up`,
  `review_done`); every effect the code plays has a file (tested); level complete only
  plays for a completed level; volume and mute apply to all of them.
- **Prediction before the replay.** The Predict page locks the guess in without showing
  the answer, saves it (`predictions` table) and compares it with the run's result after
  the Observe replay in a kind message. Every one of the 36 units asks first (tested).
- **Packaging.** `concepts.json` was missing from the frozen build (the review needs it);
  it ships now with `start_check.json`, and the frozen self-test also runs the 32 review
  questions and the 5 starting-check questions through the worker.

### Problems found and fixed along the way

- The concept inventory was not in the PyInstaller data list.
- Deferring the Predict XP in the header until after the replay broke the rule that the
  header always matches the stored total (DECISIONS 20); the XP shows at once again.
- With eight or more levels due, a review session was all predict questions (each level
  started with its review question); each level's items are now rotated by its place in
  the session, with a test.
- Pixel's chest light had a tiny "{}" glyph that drew as a box; it is a drawn core now.
  The review screen's reassurance note wrapped into a narrow column; it moved under the
  heading. Both were found by rendering the screens, not by tests.
- A stray, never-committed file (`tatus`, a saved `git log`) was staged in the working
  tree at the start; it was unstaged and removed before the precheck.

### Test results

```
All 625 attempts and 465 tests pass.
  tools/run_solutions.py: 625 attempts checked, 0 problems (per level as in the update
  of 2026-11-29; no solution or wrong attempt changed)
pytest: 465 passed (421 before; new: test_review.py 19, test_ranks.py 7,
  test_start_check.py 6, test_instant_sound_predict.py 12, plus additions to
  test_levels, test_mastery and test_selftest)
  The spaced-review time-travel test
  (test_review.py::test_time_travel_from_demonstrated_to_retained_over_eleven_days) passes.
ruff check .: All checks passed!   ruff format --check: all files formatted
mypy (core and engine): Success: no issues found in 21 source files
tools/build_windows.ps1 -SkipInstaller: BUILD SUCCEEDED; frozen --self-test:
  625 attempts, 37 questions and 8 worker checks, 0 problems (93.3 s);
  window smoke test passed (including "home shows the rank and Pixel")
```

### Known issues

- The starting-point check is offered on the first run only; there is no way to take it
  later from Settings.
- Pixel's forms and the new screens were checked by tests and by rendering them offscreen
  (layout only, the offscreen platform has no fonts), not yet on the real Windows window
  or with learners. The sounds are simple synthesized tones, not designed sound.
- The XP for a right prediction appears in the header before the replay, which hints that
  the guess was right (kept on purpose, DECISIONS 107).
- The screenshots in `docs/screenshots/` do not show the new Home, Review or starting
  check yet (they need a run on the real Windows platform, `PYOBEST_SCREENSHOTS=1`).
- The full test suite now takes about fifteen minutes; the timing-sensitive output test
  noted on 2026-11-29 did not fail this time.
- Unchanged: the PRD names event schema "1" while the code is at "4"; Practice Lab is a
  placeholder; Python 3.11 instead of 3.12.
