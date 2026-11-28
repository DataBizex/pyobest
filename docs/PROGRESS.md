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
