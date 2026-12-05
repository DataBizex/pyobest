# Architecture

Layers, from top to bottom. A layer may only import layers below it.

| Layer | Package | Responsibility |
|-------|---------|----------------|
| ui | `pyobest.ui` | PySide6 widgets: main window, screens, code editor, stage, widgets. No game rules. |
| services | `pyobest.services`, `pyobest.audio` | Glue used by the UI: run service (background thread around the worker), level session state, audio. |
| core | `pyobest.core` | Plain Python: theme constants, paths, shared types. No Qt. |
| engine | `pyobest.engine` | Isolated worker for learner code (package `engine.sandbox`), tracer, events, evaluator, error translator, animation planning. No Qt. |
| content | `pyobest.content` | Pydantic level models and JSON level files. |
| data | `pyobest.data` | SQLite progress storage in the platformdirs data folder. |

## Run pipeline
1. UI collects code → `RunRequest` (code, setup code, inputs, watched names, limits, and
   the function calls a `call_returns` check needs; built by `services/grading.request_for`).
2. Run service calls `engine.sandbox.run_code` in a `QThread` worker, so the UI never blocks.
3. `run_code` starts a fresh `spawn` process (`python -m pyobest --worker` style entry via
   multiprocessing). On Windows the process is put in a Job Object (memory, CPU time,
   one active process) and the parent watches memory with psutil and enforces wall time.
4. Inside the worker: AST safety scan → compile with filename `<learner>` → run with
   restricted builtins and the tracer installed.
5. The tracer snapshots watched variables after each learner line, assigns run-local
   object IDs and emits events (`engine/events.py`, schema "2"). Only frames compiled as
   `<learner>` are traced, so library code never appears. Named learner functions also
   produce `call`, `return` and `local` events, and every snapshot lists the open
   function frames with their local names (`frames`); object ids are shared across
   frames, so a list passed into a function has one id in both. Snapshots are plain
   dicts built fresh each step and never changed afterwards. Recursion stays bounded: a
   snapshot keeps at most 8 frames (the first 2 and the newest 6, with `hidden_frames`
   counting the rest), and if the tracer itself runs out of depth it stops with a
   `call_depth` fallback so Python reports the RecursionError on the learner's line.
   Lambdas and comprehensions are not shown as frames.
5a. After the program, the worker calls the learner functions named by `call_returns`
   checks (untraced, same limits) and returns what each gave back and printed. Errors
   carry the learner's part of the traceback (`ErrorInfo.traceback`), which the
   translator prints the way Python does, under `File "<your code>"`. Checked calls run
   only after the final values are recorded, so they can never change what checks see.
5b. **Virtual lab files** (`engine/sandbox/vfs.py`): `open()` in learner code is a
   dictionary of text files that the challenge fills (`RunRequest.files`) and the worker
   sends back (`RunResult.files`); learner code never reaches the disk, and the audit-hook
   guard still refuses real file access. Snapshots carry the files and the imported tools
   (schema "3"); a `file` event marks each write.
5c. **Test Bench** (`engine/sandbox/testing.py`): before compiling, every `assert` is
   rewritten so a failing comparison records both sides (the real AssertionError and
   traceback are unchanged; `ErrorInfo.assertion` holds the values). With
   `RunRequest.run_tests` the worker runs the learner's `test_` functions after the
   program, then again after each `test_patches` entry replaces a function with a broken
   version; `RunResult.test_runs` feeds the `tests_pass` and `tests_catch` checks.
6. The result comes back as plain JSON-safe data (`RunResult`). Learner objects are never
   `repr()`-ed in the parent; serialization only walks safe built-in types. Instances of
   the learner's own classes are encoded as `{"t": "obj", "cls", "v": [[attribute,
   value]]}` from the instance dictionary (no learner method, property or `__repr__` runs);
   changes to them are `attribute` events (schema "4"), and method frames are named
   `Class.method`.
7. Evaluator checks the result against level checks; error translator explains errors.
8. Animator turns events into a list of stage actions; the stage plays them with
   `QPropertyAnimation`. Any animation failure hides the stage and leaves the text panel.

## Stages (scenes)

Every stage is an explanation of the recorded run; the Variables panel stays the source
of truth. A level picks its stage with `scene` in its JSON:

| Scene | Widget | Driven by | Draws |
|-------|--------|-----------|-------|
| `conveyor_belt` | `ui/stage/belt.py` | planner actions from events (`engine/animator/planner.py`) | one list (`stage_var`, default `crates`) as animated crates |
| `memory_vault` | `ui/stage/vault.py` | each step's snapshot | name tags with arrows to value boxes; `scene_style` `letters` (one cell per letter with its index) or `lights` (True/False as ON/OFF lights with words) |
| `cargo_grid` | `ui/stage/grid.py` | `ReplayController.step_shown` | lists of lists as grids with row and column numbers; tuples and lists of tuples as sealed boxes |
| `locker_wall` | `ui/stage/lockers.py` | `ReplayController.step_shown` | dicts as walls of lockers labeled by key; sets (and plain lists, for comparison) as token pools |
| `machine_forge`, `console`, `lab_shelves`, `lab_toolbox` | `ui/stage/frames.py` | `ReplayController.step_shown` | the call stack: the main program's names, then one card per open function call with its local names; the lab titles add the virtual files as shelves and the imported tools as a toolbox line |
| `blueprint_hall`, `city_core` | `ui/stage/objects.py` | `ReplayController.step_shown` | instances as boxes of attributes with name tags, lists of instances with their items, other names in a card; method calls as call-stack cards |

**Snapshot scenes (grid, lockers).** `ReplayController.step_shown(prev, snapshot,
events)` hands a scene the previous and current recorded snapshot and the versioned
events of the step. The scene keeps no model of its own: it draws the
current snapshot, uses the step's `binding`, `mutation` and `fallback` events (with an
object id) to know which objects changed, and compares only those objects between the two
recorded snapshots to mark changed cells or keys (lime border and a "◆"; "◆ new" for a
new key) and list removed keys. A brand-new object is not marked cell by cell. Objects
are grouped by object id, so two names sharing one container are drawn once and labeled
"a = b (shared)". Values a scene can not draw are listed as text under "Other values";
very large containers are cut (8 x 10 cells, 24 lockers) with a pointer to the Variables
tab. If drawing raises, the scene emits `failed`, stops drawing for that run, and the
workspace shows the "animation is off" note while the Variables panel goes on.

**Call-stack scene (Machine Forge, Lab console).** Built on the same snapshot-scene base.
The top card holds the global names; each frame in the snapshot's `frames` is a card
indented under its caller, titled with the function and its state ("running line 2",
"waiting at line 6", "◆ new frame" on the step with its `call` event). Local names
changed by a `local` event, by a `mutation` of their object, or arriving as parameters
are marked "◆". A list, dict or set whose object id appears in more than one card is
labeled "shared with ..." in every card (small numbers and text are not, although Python
shares them too, because that only confuses). On a step with a `return` event an orange
token "↩ f() gave back v" travels (450 ms, `QVariantAnimation`) from where the finished
frame was to just under the caller's card; with reduced motion or a jump it is placed
directly. On a step with an `exception` event the innermost card turns red ("✖ KeyError
here, line 2") and the exception path is written out ("Main program → report() →
read()"). Hidden recursion frames are counted on one line. The Variables panel shows
local names too (rows like `double() › x`), so the text fallback has everything the
scene draws.

**Object scene (Blueprint Hall, City core).** `ObjectStage` is a call-stack scene whose
main card is replaced: every instance of a learner class bound to a name is a box with
its class, object id and attributes, and the names pointing to it are pink tags on its
left with lines to the box, as in the Memory Vault ("(shared)" under two tags). An
instance only a frame can see yet (`self` inside `__init__`) gets a box tagged
`__init__() self`, so an object can be watched while it is built. Attributes changed by
this step's `attribute` events are marked "◆" ("◆ new" for a new one); a list of
instances is a box with one row per item, marked when an item changed. Method calls are
the call-stack cards, where `self` is labeled "shared with bolt". Values the scene does
not draw as boxes are listed in an "Other names" card; drawing errors fall back to the
Variables panel, and reduced motion hides it like every stage.

**Shared behavior.** Reduced motion hides every stage and shows the text note; the replay
controls (step, back, skip, jump to end) work the same for every scene because every
scene follows the replay controller. Instant results (a setting and a per-run box next to
Run) jump the replay to its last step after a run instead of playing it; the stage stays
visible and the controls replay the run afterwards. Boss levels show Glitch's health over any stage
(`boss` in the level JSON).

## Progress, review and ranks

`data/progress.py` keeps one SQLite file (`progress.db`): level progress, attempts,
predictions (`predictions`), settings, and the review schedule (`concept_review`, read and
written by `data/review.py`). The data layer knows no content: `services/review.py` maps
levels to their concepts (`content/concepts.json`), builds review sessions from the level
files (`review_questions`, `predict`, Fill and Fix) and marks a level Retained when all of
its concepts are. `services/ranks.py` turns completed core levels into a rank;
`ui/widgets/pixel.py` draws Pixel's form for it. The store's `clock` can be replaced, which
is how the tests move days forward.

| Piece | Module | Notes |
|-------|--------|-------|
| Review schedule | `data/review.py` | 1, 3, 7 days; a miss returns after 12 hours; extra practice never moves it |
| Review sessions | `services/review.py`, `ui/screens/review_screen.py` | 5 to 8 items, round robin over due levels |
| Ranks | `services/ranks.py`, `ui/widgets/rank_up.py` | 7 ranks, celebrated once (`rank_seen` setting) |
| Starting check | `content/start_check.json`, `ui/screens/start_check.py` | `start_level` setting, only moves forward |
| Home | `ui/screens/home_screen.py` | Pixel, rank, Continue, Review |

## Isolated execution for learning exercises

Learner code runs in isolated execution meant for learning exercises. It is built to
stop beginner mistakes (endless loops, huge output, runaway memory) and the obvious
ways out of an exercise. It is not a security sandbox for hostile code, and the app
and docs never call it one. The layers, each tested on its own in
`tests/test_isolation.py`:

| Layer | What it does |
|-------|--------------|
| Safety scan (AST) | Refuses imports outside the allow-list, dunder and `_private` attributes, frame attributes, `open`/`eval`/`exec`/`getattr` and similar names, attribute fields in format strings. Friendly messages. |
| Restricted builtins | Only a fixed list of builtins; `print` and `input` are replaced; `__import__` only allows math, random, statistics, string, collections, itertools, json. |
| Safe module views | `import` gives learner code a copy of an allowed module with only its public, non-module attributes, so `statistics.sys` or `json.codecs` do not exist. `string.Formatter` is left out because `get_field` reaches any attribute by name. |
| Audit-hook guard | Installed in the worker process only, just before learner code runs: refuses sockets, new processes, `ctypes`, registry access, any file change, and reading files or folders outside the Python installation. |
| Worker process | A fresh `spawn` process per run, results sent back as JSON (never pickle). Wall time 3 s, output 10,000 characters, recursion limit, ~256 MB memory watch with psutil; the whole process tree is killed on a limit. |
| Windows Job Object | One active process (no child processes), a hard memory limit (2 x the watch) and a CPU time limit; kill on close. |

What can not be enforced, and how it is mitigated:

- **No OS-level network or file system block.** Windows only offers that with admin
  rights (firewall rules) or AppContainer/low-integrity tokens, which a per-user app
  can not set up simply. Mitigation: the import allow-list, the safety scan, the safe
  module views and the audit-hook guard, each tested to block network connects, DNS,
  file writes, reads outside Python and folder listings.
- **Audit hooks are not a security boundary** in CPython's own terms: native code could
  skip them. Mitigation: learner code can not load native code (no `ctypes`, no
  imports outside the allow-list) and the other layers stand on their own.
- **The Job Object needs pywin32.** If it can not be created, runs continue with the
  psutil watch only (time, memory) and the in-process layers; child processes are
  then blocked by the guard and the safety scan, not by the OS.
- **Symbolic links** inside the Python installation are not resolved by the guard (it
  works on plain paths to avoid extra file system calls inside the hook).

## Process safety
- Restricted builtins: no `open`, `exec`, `eval`, `compile`; `__import__` only for the
  allow-list (math, random, statistics, string, collections, itertools, json).
- AST scan blocks dunder attribute access and forbidden names before running.
- Limits: 3 s wall time, 10,000 output chars, recursion limit, ~256 MB memory.
