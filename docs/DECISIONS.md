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
