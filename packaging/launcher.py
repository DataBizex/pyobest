"""Entry script for the frozen Windows build (Pyobest.exe).

freeze_support() must run before anything else: every worker process for learner
code is this same executable started again by multiprocessing, and freeze_support()
turns that launch into the worker instead of a second copy of the app.
"""

import multiprocessing
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()
    from pyobest.__main__ import main

    sys.exit(main())
