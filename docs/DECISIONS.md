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
21. **Scenes for Levels 1 and 3.** The curriculum names a "Control room" (Level 1) and a
    "Forge" (Level 3), but only two stages exist: the conveyor belt and the Memory Vault.
    Building two new stages was out of scope, so both levels use the Memory Vault scene,
    which fits their content best (Level 3's boxes show `int` versus `float`; Level 1's
    story calls the room the control room). Level 7 uses the conveyor belt with the
    `crates` variable, as the curriculum says. When a run creates no variables (most of
    Level 1), the vault now says "No name tags yet. Printed text is in the Output tab."
22. **Level 1 checks.** There is no check type for comments, so comments are taught
    through the Fix challenge (a needed line hidden behind `#`) and the Predict question,
    not by grading a learner's own comment. `stdout_contains` checks that must match a
    whole value end with a newline (`"Energy: 3\n"`), so `Energy: 30` does not pass.
23. **Level 3 float example.** The Write challenge uses `2.15 * 3`, which is
    `6.449999999999999` as a float, so `round(..., 2)` really changes the result.
    (`3 * 4.99` was considered but is exactly `14.97` as a float.)
24. **Next level.** The result screen has a "Next level" button that opens the next level
    with content, ordered by level number (1, 2, 3, 7, 8, 9). It is hidden after the last
    level. Levels stay unlocked; the order is a suggestion, not a gate.
25. **Play again resets Predict.** "Play again" used to leave the Predict buttons disabled
    from the first play, so Predict XP could not be earned on a replay. The page is now
    reset with the new session.

## 2026-11-28 – Playtest readiness

26. **Python 3.12 still not available.** `py -3.12` finds no runtime, and installing
    system software was out of scope, so decision 1 stays open (venv on 3.11.4).
27. **Routes out of the allowed modules are closed.** An escape test showed that learner
    code could reach `os` through `statistics.sys.modules` and write files through
    `json.codecs.open`, and that `string.Formatter().get_field` reaches any attribute by
    name (skipping the dunder scan). `import` now hands learner code a *view* of each
    allowed module: public, non-module attributes only, `string.Formatter` left out.
    Submodules such as `collections.abc` get their own view.
28. **Audit-hook guard in the worker only.** A second, independent layer: the worker
    installs a `sys.addaudithook` guard after pre-importing the allowed modules and just
    before learner code runs. It refuses `socket.*`, `subprocess.*`, `os.system`/`spawn`/
    `exec`/`startfile`, `ctypes.*`, `winreg.*`, every file change, and reading files or
    listing folders outside the Python installation (and the pyobest package). It is
    never installed in the app or test process, because audit hooks can not be removed.
    Paths are compared as plain strings (no `realpath`) so the hook makes no file system
    calls of its own. Results carry `guarded=True` so tests can prove the hook was on.
29. **Job Object tests use the base interpreter.** In a venv on Windows,
    `.venv\Scripts\python.exe` is a launcher that starts the real interpreter as a
    child, so a Job Object on the launcher's PID does not cover the code. multiprocessing
    already starts `sys._base_executable` (the worker's PID is the real interpreter,
    checked by hand), and the isolation tests now do the same.
30. **What can not be enforced is written down,** in `docs/architecture.md` (no OS-level
    network/file block without admin rights; audit hooks are not a boundary on their own;
    the Job Object needs pywin32). Wording everywhere is "isolated execution for learning
    exercises", never "secure sandbox".
31. **A crashed worker is reported as a crash.** It used to be reported as a memory
    problem. Polling a pipe whose worker was killed raised `BrokenPipeError` out of
    `run_code`; that now gives a `WorkerCrash` result ("The code runner stopped
    unexpectedly ... Press Run to try again") and is written to the app log.
32. **`input()` in a challenge without input.** No current level uses `input()`, so a
    challenge without planned answers explains "This challenge does not use input()" and
    suggests putting the value in the code. Challenges with planned answers say when the
    code asks for more answers than there are.
33. **Limit messages keep the exact numbers** (seconds, characters, MB) from the runner
    and put the likely cause on the "Possible cause" line.
34. **Starting state.** Challenges with setup code already ran it once to show the
    starting values; the stage now says "Loading the starting values…" for that moment,
    then shows the values with "These are the starting values for this challenge. Press
    Run to see what your code does." Stages that really start empty say what the code
    will do instead of "Run some code!".
35. **Reduced motion** hides the stage (belt and vault) and shows a note; nothing
    animates, runs jump straight to the final state, the Variables tab comes to the
    front, and Step/Back still move through the run in the text panel. Turning it on in
    an open level applies at once.
36. **Text size** has four steps (small, medium, large, extra large) that change the
    interface font, headings (stylesheet) and every code editor without a restart. The
    stage drawings are not resized: they already scale with the window.
37. **Settings storage.** A key/value `settings` table in `progress.db` (JSON values,
    bad values fall back to defaults). "Reset all progress" (Settings) clears levels and
    runs but keeps the nickname and settings; "Delete my data" (Progress) still removes
    everything, settings and the first-launch flag included. The reset dialog uses the
    words "Reset progress" / "Cancel" and Cancel is the default button.
38. **First launch.** Three Byte cards at most; the nickname is optional and only on
    the last card; "Start Level 1" opens Level 1. "Skip intro" also counts as finished,
    so the welcome is never shown again either way.
39. **Shortcuts.** Ctrl+Enter or F5 run, Alt+Right/Left step, Alt+P play/pause,
    Alt+Down skip to the next change, Ctrl+H hint, Ctrl+Shift+Enter next challenge, F1 or
    "?" help. Ctrl+Left/Right were avoided because the editor uses them to move by word.
    Tab indents in the editor, so Ctrl+Tab leaves it. "?" opens help only when no text
    field takes it. The shortcuts are window-wide but only while the workspace is shown.
    One table feeds both the key bindings and the help list.
40. **Focus.** Every focusable control gets a 2 px cyan ring. Opening a page moves focus
    to its first control, and the nav buttons take focus from Tab only, so a mouse click
    does not leave a ring on the nav bar.
41. **Playtest log.** Off by default. One JSON file per app session in
    `<data folder>/playtest/`, rewritten after each event (so a crash loses nothing):
    a per-level summary (start and complete times, runs, hints, error types, Predict
    answer, solution viewed, per-challenge times) plus the raw event list. It never
    stores code or output and has no network code; a test checks its imports.
42. **App log.** `<data folder>/logs/pyobest.log`, rotated at 512 KB with 3 backups.
    It records start-up, uncaught exceptions (main thread and other threads), Qt
    warnings and code runner crashes, never learner code.
43. **Version.** `pyobest.__version__` is the only place the version is written;
    `pyproject.toml` reads it as a dynamic version. Re-running the editable install
    offline fails in this venv (setuptools 65 without `wheel`), which does not affect
    running the code; setuptools' config reader confirms the version resolves.
44. **Screenshots** come from a pytest-qt test. It writes to a temporary folder by
    default (so `pytest` never changes tracked files) and to `docs/screenshots/` only
    with `PYOBEST_SCREENSHOTS=1`; the committed images were taken with the real Windows
    platform.

## 2026-11-28 – Levels 4 to 6, content pass and mastery

45. **Levels 4, 5 and 6 were not in the curriculum.** `docs/curriculum.md` only listed
    Levels 1, 2, 3, 7, 8 and 9, and it had no mistake-pattern list, error-type rule or
    concept inventory. With the product owner's agreement the gap was filled with the
    usual next steps between numbers and lists: 4 "Text Tools" (string methods give a
    new string, `+`, `str()`, `len()`), 5 "Decision Gate" (comparisons and
    `if`/`elif`/`else`) and 6 "Loop Line" (`for` with `range()`). All three use the
    Memory Vault stage, because lists (and the belt) only start in Level 7. The authoring
    rules (one new concept, at most one new error type, two solutions for every Write,
    feedback with real values, Byte's voice) and the mistake patterns were written into
    `docs/curriculum.md` first, then the levels were built and reviewed against them.
46. **Concept order is checked by a test.** `test_no_level_teaches_or_requires_a_later_concept`
    parses everything a level shows (cards, predict, setup, starters, partial and full
    hints) and everything it requires (required_methods / required_syntax) and fails if
    any feature comes from a later level. Accepted alternative solutions are not checked:
    Level 2 accepts `left, right = right, left` for the swap, which is never taught, so a
    learner who already knows it is not marked wrong.
47. **Mastery states.** Agreed rules: *Not yet* = no challenge passed; *Developing* = a
    challenge passed, or the level completed with a solution viewed; *Demonstrated* = the
    level completed without viewing any solution in that play-through; *Retained* =
    another clean completion at least 24 hours after the first one (a later session, not
    an immediate replay). Mastery only goes up: a later look at a solution never lowers it
    and never removes a completion mark. Stored as `demonstrated_at` and `retained_at` in
    `level_progress`; older `progress.db` files get the columns when opened. A level that
    was completed before mastery existed shows as Developing until it is completed
    cleanly once more. Shown with an icon and a word on the Learn cards, in a new Mastery
    column on the Progress page and next to the mastery goal in the level header.

## 2026-11-28 – Windows build 0.1.0

48. **PyInstaller was installed into the project venv.** The release brief said not to
    install software, but PyInstaller was not available to this project, so no frozen
    build would have been possible. With the product owner's approval it was installed
    with `pip install pyinstaller` (6.22.3) into `.venv` only, nothing system-wide, and
    is listed as the `build` extra (`pip install -e .[build]`). Inno Setup was not
    installed (see the build script and release notes).
49. **The frozen worker may read Pyobest.exe.** In a PyInstaller one-folder build the
    Python modules are stored inside the executable, and PyInstaller opens that file again
    for every module it imports. The worker's audit-hook guard only allowed reads inside
    the Python folder (`_internal`), so any module imported for the first time after the
    guard is installed would fail. When frozen, the guard now also allows *reading*
    exactly `sys.executable`; its folder, other files in it and every write stay blocked.
50. **Self-test and smoke test ship inside the app.** A frozen exe can not be driven by
    pytest, so `--self-test` (levels and worker checks, no window) and `--smoke-test
    setup|verify` (scripted window session in two launches) are part of the program. The
    smoke test only ever uses the folder given with `--data-dir`, never the learner's
    data, and writes a JSON report and screenshots. The exe is a window app without a
    console, so both report through an exit code and a report file.
51. **Clean-checkout build used the existing venv.** A fresh `git clone` has no venv, and
    creating one would download dependencies, which the brief did not allow. The clone
    was built with `-Python` pointing at the existing interpreter; the build tables show
    that the clone's own `src/` (modules and level files) was bundled, not the original.
52. **"Original art" for CC BY-NC 4.0.** The project has no drawn artwork yet. The
    license covers the sound effects, the screenshots and any future art or audio assets;
    level content stays with the code under MIT, because the program needs it to work.
    `LICENSE-ART.md` links the license instead of copying its legal text.
53. **The installer was not compiled.** Inno Setup is not installed on the build machine
    and the brief did not allow installing it. `installer/pyobest.iss` is complete and the
    build script compiles it automatically once `iscc` is present; until then it prints
    `iscc /DAppVersion=0.1.0 installer\pyobest.iss`.

## 2026-11-28 – Curriculum specification, Levels 4 to 6 realigned

54. **The full curriculum specification is now docs/curriculum.md.** It was merged in
    from a separate specification file (then removed). It replaces the Levels 4 to 6
    written in decision 45: Text Lab, BOSS: Type Glitch and Logic Gates. Loops move to
    Level 10. The merged rules keep the earlier authoring rules (hint ladder, Byte's
    voice, value-quoting feedback, two Write solutions).
55. **`if` and `else` are taught in Level 6.** The specification never lists `if`, but
    Level 10's mission ("stop at the first faulty reading") and Level 14's review ("Loops
    + if") need it, and Zone 1's goal includes "make decisions". Logic Gates builds
    true/false tests, so `if`/`else` is taught there as the way to act on a test.
56. **`split()` in Level 4 is shown, not required.** It gives back a list, and lists start
    in Level 7, so Text Lab shows split() on a lesson card with a note and no challenge
    needs it.
57. **Level 5's conversion-error family.** TypeError (`"5" + 5`, the Fix challenge) and
    ValueError (`int("text")`, a planted Fill attempt) are taught as one family, as the
    specification's note allows; the error-type test counts the family as one new type.
58. **Review.** Every level from 4 on (except the v0.1 levels 7 to 9) has a `review` field
    and a lesson card "Review: <topic>" for the curriculum's Review concept, and its
    challenges reuse it (for example `len(code) - len(lab)` in Level 4). A test checks
    titles, boss flags, vault styles and review cards against the curriculum tables.
59. **Boss levels and scene styles.** "Memory Vault + boss" and "boss overlay" are a boss
    banner over the stage with Glitch's health (one heart per challenge). "Letter boxes"
    and "gate lights" are vault styles chosen per level (`scene_style`).
60. **Level 1's Fix has two bugs.** The specification says one bug per Fix (except Level
    30), but Level 1 is part of the v0.1 path and outside this realignment; its Fix (a
    missing quote and a hidden line) is left as it is and listed as a known deviation.

## 2026-11-28 – Levels 10 to 15, new scenes, concept inventory

61. **Levels 10 to 15 follow docs/curriculum.md.** Level 10 (BOSS: Loop Overlord) is the
    Conveyor Belt with the boss banner; the belt shows `readings` instead of `crates`
    (new `stage_var` field). Levels 11 and 12 use the new Cargo Grid, Levels 13 to 15 the
    new Locker Wall; "Boss arena + lockers" for Level 15 is the Locker Wall with the boss
    banner, not a separate arena.
62. **Snapshot scenes.** The Cargo Grid and the Locker Wall draw the recorded snapshot of
    each replay step and use the step's versioned events (binding, mutation, and fallback
    with an object id) to know which objects changed; which cells or keys changed comes
    from comparing those objects between the two recorded snapshots. Dictionary changes
    reach the scene as `fallback` events with reason `container_changed` (the tracer only
    labels list operations), which is enough to know the object changed. A brand-new
    object is not marked cell by cell. See architecture.md, "Stages (scenes)".
63. **Zone 2 Write checks are result-only.** As the curriculum says ("from Zone 2 onward,
    any correct solution passes"), Write challenges from Level 11 on have no
    required_methods or required_syntax checks; Fill and Fix may still ask for the tool
    they teach.
64. **Level 14's dictionary correction.** Glitch's bug really deletes keys inside the
    loop (RuntimeError). The lesson card says that changing existing values while looping
    is fine; the Predict step doubles every value in a loop without an error; a planted
    wrong attempt that sets values to None runs and is told the keys are still there; the
    translator says "adding or removing keys is not [fine]; changing values is".
65. **Tuples and sets in checks.** JSON has no tuples or sets, so `var_equals` takes
    `value_type: "tuple" | "set"`. Sets are always shown sorted (the serializer sorts
    them), so feedback that quotes a set is the same on every run; planted wrong attempts
    never quote `list(set(...))`, whose order changes with Python's hash seed.
66. **Concept inventory location and use.** The curriculum names `content/concepts.json`;
    it lives in the content package, `src/pyobest/content/concepts.json`, so it ships
    with the levels. Each concept lists the code features that show it in use; the
    concept-order test reads its "introduced in level N" table from there. It covers the
    52 concepts of Levels 1 to 15; later levels add theirs.
67. **A running app was not stopped.** During the final build a `Pyobest.exe` started
    from Explorer (no arguments) was holding files in `dist\`. It was left running, and
    the build was verified in a fresh clone of the same commit instead.

## 2026-11-29 – Levels 16 to 21 and the call-stack scene

68. **Event schema 2.** Function calls needed new events, so the schema went from "1" to
    "2": `call`, `return` and `local` events, and snapshots carry the open `frames`. Old
    event kinds are unchanged, and every existing golden trace kept the same events (only
    the version number in the files changed). Lambdas and comprehensions are not drawn as
    frames: they would add a frame per item and hide the lesson.
69. **Bounded recursion.** A snapshot keeps at most 8 frames, the first 2 and the newest
    6, and counts the rest (`hidden_frames`); tracebacks keep 6 frames at each end. When
    the tracer itself runs out of depth (its own work uses stack too), tracing stops with
    a `call_depth` fallback, so Python still raises the RecursionError on the learner's
    line and the existing explanation applies.
70. **Checking functions, not only variables.** Zone 3 Write missions are result-only,
    but a learner could type a function's expected result instead of writing the
    function. The new `call_returns` check calls the learner's function after the program
    with other arguments (untraced, under the same limits) and quotes what it gave back,
    including "it printed 14 but gave back None". Output printed by these calls is kept
    out of the program's own output.
71. **The traceback in feedback.** Errors keep only the learner's frames, printed the way
    Python prints them, with the file shown as `"<your code>"` (the exported script is
    `my_script.py`, but its line numbers differ because of the header and setup lines).
    Every explanation now ends with an "Ask yourself" question; an error inside a
    function asks whether the value was wrong when it came in.
72. **Mistake patterns as translator rules.** The patterns of Levels 16 to 21 are in the
    translator, worded with the learner's own names: missing return (None), a function
    used without brackets, missing or extra arguments and unknown keywords, a default
    before a required parameter, UnboundLocalError with the line that makes the name local
    and the full fixed call, a local name used outside its function, if/else in the wrong
    place in a comprehension, and text that looks like a number added to a number.
73. **Level 18's order.** The cards teach local names, reading globals and "assigning
    makes a name local" before any challenge can raise UnboundLocalError (the Fix). The
    curriculum's Fill ("Predict which name a function uses") is a fill-in-the-numbers
    prediction. `global` is explained and accepted, but the taught fix is a parameter and
    return. The docstring is the "separate second goal": a concept-axis check, so working
    code passes the goal first and is then asked for a docstring.
74. **Level 20's line limit is a goal.** "Within the line limit" is part of the Write
    mission, so its `max_lines` check is on the goal axis (2 lines: the comprehension and
    the print). Other Zone 2+ Write checks stay result-only.
75. **Level 21 has one bug, two calls deep.** The Fix is a KeyError raised in
    battery_of() whose cause is the misspelled name one call up; hiding it with
    `.get(name, 0)` where Python stopped is a planted wrong attempt. Level 21 introduces no
    new error type: it reuses KeyError and TypeError, so the only new skill is reading the
    traceback. Its scene ("Lab console + exception path") is the call-stack scene titled
    "Lab console: exception path", which marks the failing frame and writes the path.
76. **"Shared with" only for containers.** Python shares small ints and short strings
    between names too, but labeling `x = 3` as shared with another frame confused more than
    it taught, so the call-stack scene marks sharing only for lists, dicts and sets (the
    case Level 16's "a function changes the list you passed in" is about). The Variables
    panel still shows every object id.
77. **Error types for Levels 16 to 21.** Only Level 18 adds one (UnboundLocalError). Level
    17's missing argument is a TypeError, a type met in Level 5, with its own explanation.
    The mistake-pattern table in curriculum.md now covers Levels 1 to 21.
78. **The Sensor Log Check mini project** (after Zone 3) is not part of this task and is not
    built yet.

## 2026-11-29 – Levels 22 to 30, optional lessons, projects

79. **Virtual lab files.** Level 23 needs files, but learner code must never touch the
    disk. `open()` in the worker is a dictionary of text files the challenge provides and
    the run returns (`engine/sandbox/vfs.py`); a missing name raises a real
    FileNotFoundError. The open file shows as a `LabFile` object. The exported script
    first creates the lab files next to itself, so it runs as plain Python.
80. **import before Level 24.** Level 23's spec uses the csv and json modules, but Level 24
    teaches import. Level 23 introduces the plain `import name` form to use those two
    tools; Level 24 teaches importing in full (`from ... import`, the standard library,
    what pip is). In the inventory, `import` belongs to Level 23 and `from ... import` to 24.
81. **Library-internal imports.** `datetime.strftime()` imports `time` by itself, through
    the learner's restricted `__import__`. The runtime hook allows `time` and `_strptime`
    for that; learner source still can only import the allowed modules (the safety scan
    checks every import statement). csv and datetime joined the allowed modules.
82. **Level 25's "wrong order of chained methods".** The obvious chain bug,
    `raw.split(",").strip()`, raises AttributeError, which the curriculum introduces in
    Level 28. The Fix uses `replace(" ", "-")` before `strip()` instead: a real ordering
    bug with no error, so AttributeError stays new in Level 28.
83. **self in Level 26.** Level 26's specified Fix is "missing self parameter", while
    self is listed under Level 27. Level 26 introduces self in its simplest form (a
    method that reads attributes); Level 27 adds `__init__` and methods that change state.
84. **Objects are read, never asked.** Instances of learner classes are encoded from
    their instance dictionary with `object.__getattribute__`, so recording a value never
    runs a learner method, property or `__repr__` (a test checks this). Attribute changes
    are `attribute` events (schema 4). A class body is not shown as a call; method frames
    are named `Robot.charge`. Two harmless dunder methods per call site (`__init__`,
    `__str__`, `__repr__`, `__eq__`, `__len__`) may be used as attributes so
    `super().__init__()` works.
85. **Checked calls run after the final values.** A `call_returns` check on a method
    (`bolt.charge(1)`) changes the object, so checked calls now run only after the final
    variables are recorded.
86. **The Test Bench.** asserts are rewritten before compiling so a failing comparison
    keeps both sides' values; the real AssertionError, message and traceback are
    unchanged. The learner's `test_` functions run after the program, and again with
    "broken versions" of the code (`tests_catch`): a test only counts when it fails on a
    real bug, so a test that always passes, or one missing the empty-list case, is caught.
87. **Level 29's single bug.** "A test that passes for the wrong reason" is a test with
    the empty-list case missing; the learner adds the case and then fixes average().
    Counted as one bug (the missing edge case), as the curriculum asks.
88. **Level 30 is the only multi-bug Fix** (missing self, `>` instead of `>=` at a limit,
    a missing return), as the curriculum says.
89. **Optional lessons and projects live in content/extras/.** They have `kind` and
    `after`, never join the Next level chain and appear in two labeled sections in Learn.
    Optional lessons are always playable ("best after Level 28") and never block
    anything. Projects unlock when the level they build on is completed, as the
    curriculum's "Unlocks after" column says. Their ids are X1, X2 and P1 to P4.
90. **Checks before assert.** Sensor Log Check (after Level 20), Lab Data Cleaner and
    Expense Tracker (after Level 25) come before assert is taught, so their "tests" are
    `check_` functions that give back True when the code works; the same runner checks
    them against broken versions. Survey Summarizer (after Level 30) uses assert tests.
91. **Project stages carry the learner's code.** Each project has three write stages; a
    stage starts from the learner's own code of the stage before (`carry_code`), so a
    project grows like a real program. Each stage still has two accepted solutions and
    four hint steps.
92. **Concepts of the optional lessons.** They are in the inventory as introduced by X1
    and X2. The core path treats them as never taught, and an optional lesson may use
    everything up to Level 28 plus its own features.
93. **The completion screen** says what the 30 levels covered as "Python foundations"
    and "Selected intermediate skills", and names what is still ahead (packages and
    virtual environments, larger codebases, a debugger, decorators, generators, type
    hints) and the graduation mission outside the game, instead of claiming mastery of
    the language.
94. **File checks ignore line endings.** csv.writer writes `\r\n`; a file check compares
    text with `\r\n` and `\n` treated the same.


## 2026-12-05 – Feature audit, spaced review, ranks, starting check, instant results, sound

95. **Feature audit first.** `docs/FEATURE_AUDIT.md` compares the PRD and the architecture
    with the code. Ranks, the starting-point check and instant results were not in the PRD
    at all, so the PRD now has a section for each (written to match this log).
96. **Review schedule: 1 day, then 3, then 7.** A concept joins the schedule when the
    level that introduces it is demonstrated (`data/review.py`). Each successful review
    of a due concept moves it one step; after the 7-day review it is settled and never
    asked again. A miss steps it back one interval and brings it back after 12 hours,
    sooner than any success would. Retained, once earned, is never taken away, the same
    rule as every other mastery mark.
97. **Retained means a later review.** Before, Retained was any clean replay 24 hours
    after the first clean completion. Now a concept is retained after its first
    successful review once due, and a level is Retained when every concept it introduces
    is. A clean replay of a whole level when its concepts are due counts as their review
    (it asks the same predict, fill and fix items and more), so the old path still works;
    an immediate replay still does not. Levels already marked Retained keep the mark.
98. **What a review unit is.** The concepts of the inventory (`concepts.json`) grouped
    by the level that introduces them. A project introduces no concept of its own, so it
    is one unit named after itself and is reviewed with its predict questions only.
99. **Review items come from the levels.** Each level has one review-only Predict
    question (`review_questions`, validated like `predict` and checked against the real
    output and the concept order by the level tests) so a review does not only repeat
    the question already answered. Then the level's Fix, Fill and own Predict, rotated
    per level so a session mixes kinds. Write challenges and project stages are not used:
    they are too long for a short review. A session takes up to 8 items round robin from
    the due levels, longest overdue first. With fewer than 5 due items it adds extra
    practice from other demonstrated levels, labeled as such, which never moves the
    schedule. With nothing completed yet, a session can be shorter than 5.
100. **What counts as success in a review.** A predict item: the first answer. A fill or
    fix item: a passing run without the full solution. Partial hints are free. Viewing
    the full solution, or trying and then skipping, counts as a miss (back sooner, nothing
    else). Skipping without trying changes nothing. A concept passes only if every item
    covering it in the session passed. Reviews never give or take XP and never change a
    completion mark.
101. **Ranks follow the boss levels.** Seven ranks, one per five completed core levels
    (0, 5, 10, 15, 20, 25, 30): New Bot, Apprentice, Loop Runner, Data Keeper, Function
    Smith, Lab Engineer, Glitch Breaker. Count-based rather than "boss beaten", so a
    learner who replays out of order or uses the starting check is not held back; levels
    opened by the check do not count, only completions. Ranks never lock anything.
102. **Pixel is drawn in code.** `ui/widgets/pixel.py` paints one form per rank with
    QPainter in the theme colors: the same square head and box body, plus one new part
    per rank (antenna, arms, chest light and visor, shoulder plates, boosters, a star).
    No image files. The rank title is always written next to the drawing.
103. **Rank-up celebration.** A non-modal dialog with Pixel's new form, the title and one
    Continue button (Esc works too); it never closes by itself and never blocks a lesson.
    Pixel pops in once (600 ms) unless reduced motion is on. It shows after the result
    page, not in the middle of the last challenge. The last rank seen is stored
    (`rank_seen`), so a rank is celebrated once; on the first launch with this version,
    existing progress is recorded silently instead of celebrated. Reset all progress
    lowers it, so ranks can be celebrated again.
104. **Starting-point check.** Core levels have never been locked, so "unlocking" means:
    the check records a starting level, Home's Continue button starts there, the Learn
    cards before it say "Opened by your starting check (not marked complete)", and the
    projects whose base level is before it unlock. Five questions, one per block of five
    levels (`content/start_check.json`, answers checked against the real output by a test
    and by the frozen self-test); the check stops at the first miss and the learner starts
    at the level the last right answer opened, so at most Level 26: classes are always
    played. The start level only ever moves forward (Reset all progress keeps it; Delete
    my data removes it with everything else). Offered on the last welcome card; skipping
    starts Level 1.
105. **Instant results keep the stage.** Reduced motion hides the stage; instant results
    only skip the animation and jump to the final step, so the stage shows the end state.
    The Settings value presets a per-run "⚡ Instant result" box next to Run; changing the
    box does not change the setting. Back, Step and Play work afterwards as usual.
106. **Sounds are synthesized.** `tools/make_sounds.py` now adds a soft second harmonic
    and a decay, and two new effects: `rank_up` and `review_done`. A test checks that
    every `play_effect` name in the code has a file. `level_complete` only plays when the
    level is complete. The Predict comparison after the replay plays `success` or
    `almost` (never the error sound).
107. **Prediction before the replay.** The Predict page no longer tells the answer at
    once: it locks the choice in, saves it (`predictions` table, in the export, cleared by
    a reset) and, after the Observe run, compares it with what the run showed in a kind
    message ("You predicted B ... The run shows C ..."), shown as Careful, never as a
    Problem. The XP for a right guess still shows in the header straight away, so the
    header always matches the stored total (decision 20).
108. **The concept inventory ships with the build.** The review needs `concepts.json` at
    run time; it was not in the PyInstaller data list. It and `start_check.json` are now,
    and the frozen self-test runs the review questions and the starting check through the
    worker, so a missing file fails the build.
