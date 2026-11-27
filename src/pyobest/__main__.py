"""Entry point: ``python -m pyobest``.

``--worker`` is reserved for frozen builds where multiprocessing re-launches the
executable; the normal spawn machinery handles the worker in source runs.
"""

from __future__ import annotations

import multiprocessing
import sys


def main(argv: list[str] | None = None) -> int:
    multiprocessing.freeze_support()
    args = sys.argv[1:] if argv is None else argv
    if "--worker" in args:
        # Workers are started by multiprocessing; nothing to do in the parent path.
        return 0
    from pyobest.ui.app import run_app

    return run_app(args)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main())
