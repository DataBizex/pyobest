# Pyobest

Pyobest is a Windows desktop game that teaches Python to beginners with real code.
You write Python in a built-in editor, and the game replays every change to your
variables as an animation, step by step. A text panel always shows the exact values;
the animation only explains them.

| Home | Level 2 after a run | Level 9 after a run |
|------|---------------------|---------------------|
| ![Home](docs/screenshots/01_home.png) | ![Level 2](docs/screenshots/03_level2_after_run.png) | ![Level 9](docs/screenshots/04_level9_after_run.png) |

More in [docs/screenshots](docs/screenshots/).

## Key features

- Real Python in an editor with highlighting, run with Ctrl+Enter.
- Step-by-step replay: name tags and values in the Memory Vault, crates on a conveyor belt,
  grids, lockers, the call stack with every function's local names, virtual lab files,
  and objects as boxes of attributes with name tags pointing to them.
- Each level: lesson cards, a prediction, Fill / Fix / Write challenges, "In real Python".
- Four free hint steps from Byte; feedback quotes your real values in plain English, shows
  the real traceback and asks a question that points at the cause.
- A Test Bench: write assert-based tests; Pyobest shows which assertion failed with which
  values, and checks that your tests catch broken versions of the code.
- Two optional extra lessons and four practical projects, each exportable as a .py file.
- Mastery per level: Not yet, Developing, Demonstrated, Retained.
- Spaced review from Home: short sets of predict, fill and fix items after 1, 3 and 7
  days; a concept becomes Retained when a later review succeeds.
- Ranks from New Bot to Glitch Breaker, with a new look for Pixel at every rank.
- Optional starting-point check on first run for learners who know some Python.
- Settings: sound, reduced motion, instant results, replay speed, text size; keyboard
  shortcuts (F1).
- Learner code runs in isolated execution for learning exercises: a separate worker
  process with time, memory and output limits.
- Progress stays on your computer; an opt-in playtest log can be exported.

## The levels

| # | Level | What it teaches |
|---|-------|-----------------|
| 1 | Hello, Pixel | `print()`, strings, comments, reading output |
| 2 | Memory Vault | Variables as name tags, reassignment, `type()` |
| 3 | Number Forge | int and float math, `//`, `%`, `round()`, operator order |
| 4 | Text Lab | Indexing, slicing, `len()`, string methods, `split()`, f-strings |
| 5 | BOSS: Type Glitch | `type()`, `int()`, `float()`, `str()`, `bool()`, `input()` |
| 6 | Logic Gates | Comparisons, `and` / `or` / `not`, `if` / `else` |
| 7 | Stack the Belt | Lists, indexes from 0, negative indexes, `len()` |
| 8 | Cargo Train | `append()`, `insert()`, shared lists versus `copy()` |
| 9 | Crate Smasher | `pop()`, `remove()`, `clear()`, `reverse()`, `sort()` |
| 10 | BOSS: Loop Overlord | `for`, `range()`, `while`, `break`, `continue`, counters and totals |
| 11 | Stack Master | Lists of lists, rows and columns, nested loops |
| 12 | Sealed Boxes | Tuples, unpacking, `enumerate()`, `zip()` |
| 13 | Locker Room | Dictionaries: read, add, update, `del`, KeyError |
| 14 | Locker Scan | `.get()`, `.keys()`, `.values()`, `.items()`, counting with a dictionary |
| 15 | BOSS: Memory Beast | Sets, set operations, removing duplicates, choosing a structure |
| 16 | First Machine | `def`, calling, `return` versus `print()`, `None`, call frames |
| 17 | Machine Settings | Parameters, default values, keyword arguments, returning several values |
| 18 | Private Rooms | Local and global names, why UnboundLocalError happens, docstrings |
| 19 | Quick Tools | `lambda`, `sorted(key=)`, `min`/`max` with a key, `map()`, `filter()`, `any()`, `all()` |
| 20 | BOSS: Forge Flood | List, dict and set comprehensions |
| 21 | Read the Red | Reading a full traceback; debugging with `print()` |
| 22 | Safety Net | `try`, `except`, `else`, `finally`, `raise` |
| 23 | Lab Notebook | `with open()`, text files, the `csv` and `json` modules (virtual lab files) |
| 24 | Toolbox | `import`, `from ... import`, `math`, `random` with a seed, `datetime`, `statistics` |
| 25 | BOSS: Messy Data | A text cleaning pipeline, validation, a list of dictionaries |
| 26 | Blueprints | `class`, instances, attributes, a first method and `self` |
| 27 | Robot Brains | `__init__`, methods that change an object's state |
| 28 | Robot Teams | Objects in lists and dicts, one object using another, `__str__` |
| 29 | Test Bench | `assert`, test functions, edge cases, reading a failed test |
| 30 | FINAL BOSS: Glitch Prime | A small complete program with tests; several bugs at once |

After Level 30 a short completion screen sums up what the 30 levels covered: Python
foundations plus a selection of intermediate skills.

Optional extra lessons (they never block progression): **Robot Families** (inheritance,
`super()`) and **Robot Manners** (`__repr__`, `__eq__`, `__len__`, `@property`).

Practical projects (each unlocks after the level it builds on): **Sensor Log Check**
(after Level 20), **Lab Data Cleaner** and **Expense Tracker** (after Level 25) and
**Survey Summarizer** (after Level 30).

## Install (Windows)

1. Run `Pyobest-0.1.0-setup.exe`. No administrator rights are needed; Pyobest installs
   for your user only.
2. **Windows SmartScreen warning:** the installer is not code-signed, so Windows may show
   "Windows protected your PC". Click **More info**, then **Run anyway**.
3. Start Pyobest from the Start menu (a desktop shortcut is optional during setup).

Requirements: Windows 10 or 11, 64-bit. Your progress and settings are stored in
`%LOCALAPPDATA%\Pyobest`. Uninstalling asks before deleting them.

## Run from source

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e .[dev]
.venv\Scripts\python -m pyobest
```

Build the Windows app and installer (needs `pip install -e .[build]`; the installer
step needs Inno Setup 6):

```powershell
powershell -ExecutionPolicy Bypass -File tools\build_windows.ps1
```

## Run the tests

```powershell
.venv\Scripts\python -m pytest
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m mypy
.venv\Scripts\python tools\run_solutions.py
.venv\Scripts\python -m pyobest --self-test
```

## Project structure

- `src/pyobest/engine` – isolated worker for learner code, tracer, evaluator, error translator
- `src/pyobest/content` – level models, the level JSON files (`levels/`), optional lessons
  and projects (`extras/`) and the concept inventory
- `src/pyobest/ui` – PySide6 screens, code editor and stages (belt, vault, grid, lockers,
  call stack, objects)
- `src/pyobest/services` – runs, grading, sessions, self-test, logs
- `src/pyobest/data` – SQLite progress and settings
- `packaging/`, `installer/`, `tools/` – PyInstaller spec, Inno Setup script, build tools
- `docs/` – product, architecture, curriculum, decisions, progress, release notes

## License

Code: MIT, see [LICENSE](LICENSE). Original art and media (sounds, screenshots):
CC BY-NC 4.0, see [LICENSE-ART.md](LICENSE-ART.md).
