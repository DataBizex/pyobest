"""Application log file for crashes and errors, in the user data folder.

The log stays on this computer. It records app errors (uncaught exceptions, a code
runner that stopped unexpectedly, Qt warnings), never the learner's code or output.
"""

from __future__ import annotations

import logging
import sys
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType

from pyobest.data.progress import default_data_dir

LOGGER_NAME = "pyobest"
LOG_FILE = "pyobest.log"
MAX_BYTES = 512 * 1024
BACKUPS = 3

log = logging.getLogger(LOGGER_NAME)
_state: dict[str, object] = {}


def log_dir() -> Path:
    return default_data_dir() / "logs"


def log_path() -> Path:
    return log_dir() / LOG_FILE


def setup_logging(directory: Path | None = None) -> Path:
    """Write the app log to ``directory`` (default: <data folder>/logs). Safe to call twice."""
    folder = directory or log_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / LOG_FILE
    old = _state.get("handler")
    if isinstance(old, logging.Handler):
        log.removeHandler(old)
        old.close()
    handler = RotatingFileHandler(path, maxBytes=MAX_BYTES, backupCount=BACKUPS, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False
    _state["handler"] = handler
    _state["path"] = path
    _install_hooks()
    from pyobest import __version__

    log.info("Pyobest %s started (Python %s)", __version__, sys.version.split()[0])
    return path


def _install_hooks() -> None:
    if _state.get("hooked"):
        return
    previous = sys.excepthook

    def excepthook(
        exc_type: type[BaseException],
        exc: BaseException,
        tb: TracebackType | None,
    ) -> None:
        log.critical("Uncaught error", exc_info=(exc_type, exc, tb))
        previous(exc_type, exc, tb)

    def thread_hook(args: threading.ExceptHookArgs) -> None:
        if args.exc_value is not None:
            log.critical(
                "Uncaught error in a thread",
                exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
            )

    _state["previous_hooks"] = (sys.excepthook, threading.excepthook)
    sys.excepthook = excepthook
    threading.excepthook = thread_hook
    _state["hooked"] = True


def stop_logging() -> None:
    """Detach the log file and restore the previous exception hooks."""
    handler = _state.pop("handler", None)
    if isinstance(handler, logging.Handler):
        log.removeHandler(handler)
        handler.close()
    hooks = _state.pop("previous_hooks", None)
    if isinstance(hooks, tuple):
        sys.excepthook, threading.excepthook = hooks
    _state.pop("hooked", None)
    _state.pop("path", None)


def install_qt_message_handler() -> None:
    """Send Qt warnings and errors to the log too."""
    from PySide6.QtCore import QtMsgType, qInstallMessageHandler

    levels = {
        QtMsgType.QtWarningMsg: logging.WARNING,
        QtMsgType.QtCriticalMsg: logging.ERROR,
        QtMsgType.QtFatalMsg: logging.CRITICAL,
    }

    def handler(mode: QtMsgType, _context: object, message: str) -> None:
        level = levels.get(mode)
        if level is not None:
            log.log(level, "Qt: %s", message)

    qInstallMessageHandler(handler)
