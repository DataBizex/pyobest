# Pyobest

Pyobest is a Windows desktop game that teaches Python with real code.
You write Python in a built-in editor, the code runs in isolated execution for
learning exercises (a separate worker process with limits), and the game replays every change to your variables as an
animation on a game stage. The text variable panel is always the source of
truth; the animation only explains it.

Playable now, in order: Level 1 "Hello, Pixel" (print, strings, comments), Level 2
"Memory Vault" (variables as name tags), Level 3 "Number Forge" (int and float math),
Level 4 "Text Tools" (string methods), Level 5 "Decision Gate" (comparisons and if),
Level 6 "Loop Line" (for and range), Level 7 "Stack the Belt" (list indexes), Level 8
"Cargo Train" (adding to lists, shared lists) and Level 9 "Crate Smasher" (removing and
reordering). Each level tracks mastery: Not yet, Developing, Demonstrated, Retained.

Also included: a short first-launch welcome, a Settings screen (sound, reduced motion,
replay speed, text size, reset progress), keyboard shortcuts (F1 lists them), an opt-in
local playtest log, and an application log for crashes in the user data folder.

| Home | Level 2 after a run | Level 9 after a run |
|------|---------------------|---------------------|
| ![Home](docs/screenshots/01_home.png) | ![Level 2](docs/screenshots/03_level2_after_run.png) | ![Level 9](docs/screenshots/04_level9_after_run.png) |

More in [docs/screenshots](docs/screenshots/).

## Run

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e .[dev]
.venv\Scripts\python -m pyobest
```

## Test

```powershell
.venv\Scripts\python -m pytest
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m mypy
```

Check that every level solution passes and every planted wrong answer fails:

```powershell
.venv\Scripts\python tools\run_solutions.py
```

Progress is saved in `progress.db` in your user data folder
(`%LOCALAPPDATA%\Pyobest` on Windows). Set `PYOBEST_DATA_DIR` to use another folder.

Regenerate the placeholder sound effects with `.venv\Scripts\python tools\make_sounds.py`.

## Project layout

- `src/pyobest/engine` – isolated worker for learner code, tracer, events, evaluator, error translator
- `src/pyobest/content` – level models and level JSON files
- `src/pyobest/ui` – PySide6 screens, code editor and game stages (belt, vault)
- `src/pyobest/services` – background runs, grading, level session state
- `src/pyobest/data` – SQLite progress storage
- `src/pyobest/audio` – sound service (effects, music, reserved narration channel)
- `docs/` – product, architecture, curriculum and design decisions

## License

MIT, see `LICENSE`.
