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

- **Practice Lab and Settings** screens are placeholders ("coming soon").
- **Levels 1, 3 and 7** of the first release have no content yet; they show as
  "coming soon" on the Learn screen.
- **Local variables** inside learner functions are not traced; only module-level names
  are shown (see DECISIONS 7).
- **Memory Vault** redraws per step without motion animation (the belt is animated).
- **Sounds** are simple sine-tone placeholders.

## Next

1. Content for Levels 1 ("Hello, Pixel"), 3 ("Number Forge") and 7 ("Stack the Belt").
2. Settings screen (volumes per visible audio channel, default replay speed, font size).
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
  `py -3.12 -m venv .venv` once 3.12 is installed.
- Each run starts a fresh process (about 0.2–0.5 s on this machine). That is fine for
  lessons, but a warm worker pool would make runs feel instant.
- The safety scan blocks format strings like `"{0.x}"` and any attribute starting with `_`.
  This can reject rare legitimate code; the message explains why.
- Small ints are cached by Python, so `a = 1; b = 1` share one object ID. This is real
  Python behavior, but may surprise learners (DECISIONS 8).
- UI tests run with Qt's offscreen platform. The app was also launched on the real
  Windows platform, but animation timing was only checked from screenshots, not by eye.
