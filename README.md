# Pyobest

Pyobest is a Windows desktop game that teaches Python with real code.
You write Python in a built-in editor, the code runs in a separate, locked-down
worker process, and the game replays every change to your variables as an
animation on a game stage. The text variable panel is always the source of
truth; the animation only explains it.

The first scene is a conveyor belt of crates that teaches Python lists.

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

## Project layout

- `src/pyobest/engine` – sandboxed worker, tracer, events, evaluator, error translator
- `src/pyobest/content` – level models and level JSON files
- `src/pyobest/ui` – PySide6 screens, code editor and game stage
- `docs/` – product, architecture, curriculum and design decisions

## License

MIT, see `LICENSE`.
