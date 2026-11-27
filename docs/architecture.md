# Architecture

Layers, from top to bottom. A layer may only import layers below it.

| Layer | Package | Responsibility |
|-------|---------|----------------|
| ui | `pyobest.ui` | PySide6 widgets: main window, screens, code editor, stage, widgets. No game rules. |
| services | `pyobest.services`, `pyobest.audio` | Glue used by the UI: run service (background thread around the worker), level session state, audio. |
| core | `pyobest.core` | Plain Python: theme constants, paths, shared types. No Qt. |
| engine | `pyobest.engine` | Sandbox worker, tracer, events, evaluator, error translator, animation planning. No Qt. |
| content | `pyobest.content` | Pydantic level models and JSON level files. |
| data | `pyobest.data` | SQLite progress storage in the platformdirs data folder. |

## Run pipeline
1. UI collects code → `RunRequest` (code, setup code, inputs, watched names, limits).
2. Run service calls `engine.sandbox.run_code` in a `QThread` worker, so the UI never blocks.
3. `run_code` starts a fresh `spawn` process (`python -m pyobest --worker` style entry via
   multiprocessing). On Windows the process is put in a Job Object (memory, CPU time,
   one active process) and the parent watches memory with psutil and enforces wall time.
4. Inside the worker: AST safety scan → compile with filename `<learner>` → run with
   restricted builtins and the tracer installed.
5. The tracer snapshots watched variables after each learner line, assigns run-local
   object IDs and emits events (`engine/events.py`, schema "1").
6. The result comes back as plain JSON-safe data (`RunResult`). Learner objects are never
   `repr()`-ed in the parent; serialization only walks safe built-in types.
7. Evaluator checks the result against level checks; error translator explains errors.
8. Animator turns events into a list of stage actions; the stage plays them with
   `QPropertyAnimation`. Any animation failure hides the stage and leaves the text panel.

## Process safety
- Restricted builtins: no `open`, `exec`, `eval`, `compile`; `__import__` only for the
  allow-list (math, random, statistics, string, collections, itertools, json).
- AST scan blocks dunder attribute access and forbidden names before running.
- Limits: 3 s wall time, 10,000 output chars, recursion limit, ~256 MB memory.
