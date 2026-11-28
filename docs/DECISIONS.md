# Decisions

Short log of choices made during development.

1. **Python version.** The brief asks for Python 3.12, but only Python 3.11 is installed
   on the build machine (`py -3.12` not found). The venv was created with
   `python -m venv .venv` (3.11.4). The code avoids 3.12-only features and
   `requires-python` is `>=3.11`.
2. **Services package.** Added `pyobest.services` for the background run service and the
   level session, matching the "services" layer in the architecture document.
3. **Worker transport.** The worker sends its result back as JSON text over a
   multiprocessing pipe, never pickle, so the parent never unpickles data produced
   next to learner code. Process start-up time is not counted in the 3 s limit: the
   worker signals "ready", is placed in the Job Object, and only then gets the request.
4. **Job Object limits.** Per-process memory limit is twice the psutil soft limit
   (512 MB hard vs. ~256 MB watched), CPU time is the wall limit + 2 s, active process
   limit 1, kill-on-close. If pywin32 fails, the run continues with psutil limits only.
5. **Safety scan is stricter than "dunder only".** It also blocks attributes that start
   with a single underscore (e.g. `random._os`), frame/code attributes (`gi_frame`,
   `f_globals`, ...), and format strings with attribute fields (`"{0.x}"`). The process
   isolation is the real boundary; the scan gives friendly early messages.
6. **Output limit.** When output passes 10,000 characters the run stops with an
   "OutputLimit" error and the first 10,000 characters are kept.
7. **Tracing scope.** Only module-level (global) learner variables are watched. Locals
   inside learner functions are not shown in this release. Tracing stops after 2,000
   steps (a `fallback` event with reason `trace_limit`) but the code keeps running.
8. **Object IDs for every value.** Every bound value gets a run-local ID, including
   ints and strings. This mirrors real Python identity (`a is b`), so small cached ints
   can share an ID.
9. **Grading lives in services.** `services/grading.py` joins the engine (run, evaluate,
   translate) with level content, so `content` stays free of engine imports.
10. **Stage variable.** The conveyor-belt stage always shows the variable `crates`.
    Levels on that scene use that name. Other variables are still in the Variables tab.
11. **Animation planning is Qt-free.** `engine/animator/planner.py` turns events and
    snapshots into crate moves (leave / move / enter). The stage snaps to the recorded
    "after" state at the end of every animation, so it can never drift from the text panel.
    Unknown changes fade. If building an animation raises, the stage is hidden for the
    run and a note points to the Variables tab.
12. **`crates = crates.sort()` replay.** Shown in two phases: the sort happens on the belt,
    then the crates fade and the stage shows `crates = None`.
13. **Starting belt.** When a challenge opens, its setup code runs once in the worker
    (no learner code) so the stage and Variables tab show the starting crates.
14. **Fonts.** Symbol fallbacks (Segoe UI Symbol / Emoji) are added to every font so status
    icons render on all Windows installs.
15. **Rewards.** Predict (first answer right) +10 XP; each challenge +30 XP and +5 coins,
    the same with or without hints. Viewing the full solution only adds a
    "solution viewed" mark.
16. **Placeholder sounds.** `tools/make_sounds.py` writes short sine-tone `.wav` blips
    with the standard library (no third-party audio, no license questions). The audio
    service plays a file only if it exists and never raises.
17. **mypy scope.** mypy runs on `core` and `engine` (as the brief asks). The UI is
    covered by pytest-qt tests instead.
18. **Progress storage.** SQLite file `progress.db` in `platformdirs.user_data_dir("Pyobest")`.
    The `PYOBEST_DATA_DIR` environment variable overrides the folder; tests set it to a
    temporary folder so they never touch real data. A completion is never lost by a later
    incomplete session; a later clean completion clears "solution viewed".
19. **Memory Vault.** Built as a second stage (`ui/stage/vault.py`) drawn straight from
    snapshots: one box per object ID, so shared objects get several arrows. A short
    Level 2 "Memory Vault" was added so the view is reachable from the Learn screen.
    Changed tags get a lime border plus a "◆" mark (never color alone).

## 2026-11-28 – XP fix and Levels 1, 3, 7

20. **XP is saved as it is earned.** Before, `MainWindow` wrote a level's XP only when
    the level was fully completed or the result page opened, and Predict never sent a
    progress signal at all, so the Progress page stayed at 0 XP while the level header
    already showed XP. Now every progress signal (Predict answer, every graded run, the
    result page) calls `ProgressStore.record_level`. The store is still keyed by
    `level_id` with one `best_xp` per level, and the lifetime total is
    `SUM(best_xp)`: XP grows as it is earned, an unfinished level keeps its XP, and
    replaying a level never counts its XP twice. No schema change was needed. An
    unfinished replay of a completed level keeps the completion and can only raise
    `best_xp`.
