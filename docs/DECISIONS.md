# Decisions

Short log of choices made during development.

1. **Python version.** The brief asks for Python 3.12, but only Python 3.11 is installed
   on the build machine (`py -3.12` not found). The venv was created with
   `python -m venv .venv` (3.11.4). The code avoids 3.12-only features and
   `requires-python` is `>=3.11`.
2. **Services package.** Added `pyobest.services` for the background run service and the
   level session, matching the "services" layer in the architecture document.
