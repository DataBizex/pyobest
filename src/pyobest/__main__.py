"""Entry point: ``python -m pyobest`` (and ``Pyobest.exe`` in the frozen build).

Options (anything else is passed on to Qt):

``--self-test [--only L01,L02] [--report FILE]``
    Run every level's solutions and wrong attempts through the real worker process,
    without opening a window. Exit code 0 when everything passes, 1 otherwise.

``--smoke-test setup|verify --report FILE --data-dir DIR``
    Drive the real window through a short scripted session (used by the Windows build
    script to check the frozen app; ``setup`` and ``verify`` run in two separate
    launches to prove settings and progress survive a restart).

``multiprocessing.freeze_support()`` must run first: in the frozen build every worker
process is the same executable started again, and freeze_support() turns it into the
worker instead of a second copy of the app.
"""

from __future__ import annotations

import argparse
import multiprocessing
import sys
from pathlib import Path


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pyobest", add_help=True)
    p.add_argument("--self-test", action="store_true", help="check every level, no window")
    p.add_argument("--only", default="", help="comma-separated level ids for --self-test")
    p.add_argument("--report", type=Path, default=None, help="write a report to this file")
    p.add_argument("--smoke-test", choices=("setup", "verify"), default=None)
    p.add_argument("--data-dir", type=Path, default=None, help="data folder for --smoke-test")
    return p


def _print(text: str) -> None:
    # A windowed (no console) build has no sys.stdout; the report file still works.
    if sys.stdout is not None:
        print(text, flush=True)


def main(argv: list[str] | None = None) -> int:
    multiprocessing.freeze_support()
    multiprocessing.set_start_method("spawn", force=True)
    args, qt_args = _parser().parse_known_args(sys.argv[1:] if argv is None else argv)
    if args.self_test:
        from pyobest.services.selftest import run_self_test

        only = [x for x in args.only.split(",") if x.strip()] or None
        return run_self_test(only=only, report=args.report, out=_print)
    if args.smoke_test:
        from pyobest.ui.smoke import run_smoke_test

        return run_smoke_test(args.smoke_test, args.report, args.data_dir)
    from pyobest.ui.app import run_app

    return run_app(qt_args)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main())
