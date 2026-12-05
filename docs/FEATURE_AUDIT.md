# Feature audit

Everything specified in `docs/PRD.md` and `docs/architecture.md`, compared with what the
code actually does. Status is **done**, **partial** or **missing**. The audit was taken on
2026-12-05 before this round of work and updated at its end: rows that changed say
"was partial" or "was missing" with what was built. The final summary is at the bottom.

## PRD

| Feature | Specified where | Status | Main file(s) | Notes |
|---------|-----------------|--------|--------------|-------|
| Window titled "Pyobest" in the theme colors (`python -m pyobest`) | PRD acceptance 1 | done | `__main__.py`, `ui/app.py`, `core/theme.py` | `test_app_essentials.py` |
| Learner code in a separate process: 3 s, 10,000 chars, ~256 MB, blocked builtins and imports, dunder access rejected | PRD acceptance 2 | done | `engine/sandbox/*` | `test_sandbox.py`, `test_isolation.py` |
| Versioned event list with stable object ids and labeled list mutations | PRD acceptance 3 | done | `engine/tracer.py`, `engine/events.py` | The PRD says schema "1"; the code is at schema "4" (frames, files, objects were added on top). Doc wording only. |
| Evaluator with two axes (goal, concept) and friendly text | PRD acceptance 4 | done | `engine/evaluator/checks.py` | |
| Errors in easy English, real message kept | PRD acceptance 5 | done | `engine/errors/translator.py` | |
| Every solution passes, every planted wrong attempt fails with its feedback | PRD acceptance 6 | done | `services/selftest.py`, `tools/run_solutions.py` | 625 attempts, 0 problems |
| Level 9 playable end to end, UI never freezes, text panel survives animation failure | PRD acceptance 7 | done | `ui/screens/level_screen.py`, `services/run_service.py` | `test_ui_smoke.py` |
| Status colors always paired with an icon or text | PRD acceptance 8 | done | `core/theme.py` (`STATUS`), `ui/widgets/common.py` | |
| Text variable panel (name, type, value, object id) as the source of truth | PRD summary | done | `ui/widgets/common.py` (`VariablesTable`) | |
| Easy English interface, sound effects only, hidden narration channel | PRD summary | done | `audio/service.py` | |
| Characters Pixel, Byte, Glitch | PRD characters | done (was partial) | `ui/widgets/common.py` (`SpeakerLine`), `ui/widgets/pixel.py` | Story lines as before; Pixel is now drawn on Home, Progress and the rank-up dialog. |
| Level loop: Learn cards → Predict → Observe → Fill → Fix → Write → In Real Python → result | PRD level loop | done | `ui/screens/level_screen.py`, `level_pages.py` | |
| Predict before the replay, prediction compared with the real result | PRD level loop; PRD "Instant results and prediction" | done (was partial) | `ui/screens/level_pages.py`, `level_screen.py`, `data/progress.py` | All 36 units ask first (tested). The choice is locked in, saved in `predictions` and compared with the run's result after the replay in a kind message. |
| Four free hint steps; full solution marks "solution viewed", never lowers mastery | PRD level loop | done | `services/level_session.py` | |
| All 30 core levels, completion screen, optional lessons, projects that unlock after their level | PRD first-release scope | done | `content/levels`, `content/extras`, `ui/screens/completion_screen.py` | |
| Mastery state per level: Not yet, Developing, Demonstrated, Retained | PRD first-release scope | done (was partial) | `data/progress.py`, `services/review.py` | Retained now comes from a later successful review of every concept the level introduces. |
| Spaced review that moves a concept from Demonstrated to Retained | PRD "Spaced review" | done (was missing) | `data/review.py`, `services/review.py`, `ui/screens/review_screen.py` | 1, 3, 7 days; 5 to 8 items; misses return after 12 h; time-travel test. |
| Rank titles from progress, Pixel's evolving look, rank-up celebration | PRD "Ranks and Pixel" | done (was missing) | `services/ranks.py`, `ui/widgets/pixel.py`, `ui/widgets/rank_up.py` | 7 ranks, one per five levels; shown on Home and Progress; celebrated once, skippable, reduced motion respected. |
| Optional starting-point check for experienced learners | PRD "Starting point" | done (was missing) | `content/start_check.json`, `ui/screens/start_check.py` | Five questions; sets the start level, opens earlier levels and projects without completing them. |
| Instant-result mode (setting and per-run toggle) | PRD "Instant results and prediction" | done (was missing) | `ui/screens/workspace.py`, `settings_screen.py` | Setting presets a per-run box; the stage shows the end state and the replay still works. |
| A sound for every key event (run, success, failure, hint, level complete, rank up, review done) | PRD "Sound" | done (was partial) | `audio/service.py`, `tools/make_sounds.py` | rank_up and review_done added, all synthesized; every effect the code plays has a file (tested); level_complete only for a completed level. |
| Graduation mission described on the completion screen | PRD first-release scope | done | `ui/screens/completion_screen.py` | |

## Architecture

| Feature | Specified where | Status | Main file(s) | Notes |
|---------|-----------------|--------|--------------|-------|
| Layering: ui → services/audio → core → engine → content → data | architecture, layers | done | `src/pyobest/*` | |
| Run pipeline: RunRequest, QThread run service, spawn worker, JSON results | architecture, run pipeline 1–3, 6 | done | `services/run_service.py`, `engine/sandbox/runner.py` | |
| Windows Job Object with psutil fallback | architecture, run pipeline 3 | done | `engine/sandbox/runner.py` | |
| Tracer: learner frames only, frames, bounded recursion, call/return/local events | architecture, run pipeline 5 | done | `engine/tracer.py` | |
| Checked calls after final values; learner traceback | architecture 5a | done | `engine/sandbox/worker.py` | |
| Virtual lab files | architecture 5b | done | `engine/sandbox/vfs.py` | |
| Test Bench (assert rewrite, tests_pass, tests_catch) | architecture 5c | done | `engine/sandbox/testing.py` | |
| Learner objects encoded without running learner code, attribute events | architecture 6 | done | `engine/sandbox/serialize.py` | |
| Animator plans stage actions; failure falls back to the text panel | architecture 8 | done | `engine/animator/planner.py`, `ui/stage/belt.py` | |
| Scenes: belt, vault, grid, lockers, call stack (forge, console, lab shelves, toolbox), objects (Blueprint Hall, City core) | architecture, stages | done | `ui/stage/*` | |
| Snapshot scene rules (changed marks, shared objects, size cuts, failure note) | architecture, snapshot scenes | done | `ui/stage/snapshot_scene.py` | |
| Call-stack scene (cards, shared labels, return token, exception path) | architecture, call-stack scene | done | `ui/stage/frames.py` | |
| Object scene | architecture, object scene | done | `ui/stage/objects.py` | |
| Reduced motion hides every stage; replay controls shared by every scene; boss health | architecture, shared behavior | done | `ui/screens/workspace.py` | |
| Isolation layers (scan, builtins, module views, audit hook, worker, Job Object) | architecture, isolated execution | done | `engine/sandbox/*` | `test_isolation.py` |
| SQLite progress in the platformdirs folder | architecture, data layer | done | `data/progress.py` | |

## Outside both documents

| Feature | Where it shows | Status | Notes |
|---------|----------------|--------|-------|
| Practice Lab | navigation bar | missing (placeholder) | Not specified in the PRD or architecture; left as "coming soon". |

## Plan for this round

Tasks 2 to 7 of the brief matched the missing and partial rows: spaced review and
Retained (Task 2), ranks and Pixel (Task 3), the starting-point check (Task 4),
instant results (Task 5), the sound pass (Task 6) and prediction before the replay
(Task 7). None of them was already done.

## Final status (end of this round)

| Status | Rows |
|--------|------|
| done | every PRD and architecture row |
| partial | none |
| missing | Practice Lab (not specified; still a placeholder) |

Found on the way: `concepts.json` was not packaged in the frozen build (the review needs
it at run time); it now is, with `start_check.json`, and the frozen self-test runs the
review and starting-check questions. The PRD still names event schema "1" while the code
is at "4" (wording only, left as is).
