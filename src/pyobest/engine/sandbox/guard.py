"""Second line of defense inside the worker process: a Python audit hook.

The guard is installed in the worker process just before learner code runs, and
never in the app process (an audit hook can not be removed again). It refuses:

- network sockets (any ``socket.*`` event),
- new processes (``subprocess``, ``os.system``, ``os.spawn*``, ``os.startfile``, ...),
- loading native code (``ctypes``) and registry access (``winreg``),
- changing files or folders (writes, deletes, renames, new folders),
- reading files or listing folders outside the Python installation.

Python's documentation is clear that audit hooks are not a security boundary on their
own. Here they back up the import allow-list, the safe module views, the restricted
builtins, the safety scan and the Windows Job Object. See docs/DECISIONS.md.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Iterable
from typing import Any

BLOCKED_PREFIXES = (
    "socket.",
    "subprocess.",
    "ctypes.",
    "winreg.",
    "_winapi.CreateProcess",
    "os.system",
    "os.exec",
    "os.spawn",
    "os.posix_spawn",
    "os.startfile",
    "os.fork",
    "os.kill",
    "os.remove",
    "os.rmdir",
    "os.rename",
    "os.mkdir",
    "os.chmod",
    "os.chown",
    "os.truncate",
    "os.symlink",
    "os.link",
    "os.utime",
    "os.chdir",
    "os.putenv",
    "os.unsetenv",
    "os.add_dll_directory",
    "shutil.",
    "webbrowser.",
    "urllib.",
    "http.",
    "ftplib.",
    "smtplib.",
    "poplib.",
    "imaplib.",
    "telnetlib.",
    "sqlite3.",
    "msvcrt.",
)

# Events that read a path: allowed only inside the Python installation (imports
# and standard-library data files need this).
PATH_EVENTS = {"os.listdir", "os.scandir"}

_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC


class GuardError(PermissionError):
    """Raised when learner code tries something the worker does not allow."""


def _norm(path: str) -> str:
    # Pure string work: calling the file system here would raise more audit events.
    return os.path.normcase(os.path.abspath(path))


def default_read_roots() -> list[str]:
    import pyobest

    roots = {sys.prefix, sys.base_prefix, sys.exec_prefix, sys.base_exec_prefix}
    roots.add(os.path.dirname(os.path.dirname(os.path.abspath(pyobest.__file__))))
    return sorted(_norm(r) for r in roots if r)


def default_read_files() -> list[str]:
    """Single files that may be read outside the read roots.

    In the frozen (PyInstaller) build the Python modules are stored inside the
    executable itself, and PyInstaller opens that file again for every module it
    imports. Allow reading exactly that one file, not its folder.
    """
    if getattr(sys, "frozen", False):
        return [_norm(sys.executable)]
    return []


class Guard:
    def __init__(self, read_roots: Iterable[str], read_files: Iterable[str] = ()) -> None:
        # Normalized here, so callers may pass plain paths in any letter case.
        self.read_roots = [_norm(r).rstrip("\\/") + os.sep for r in read_roots]
        self.read_files = {_norm(f) for f in read_files}
        self.active = True

    def _readable(self, path: Any) -> bool:
        if isinstance(path, int):  # an already open file descriptor
            return True
        try:
            text = _norm(os.fsdecode(path))
        except (TypeError, ValueError):
            return False
        if text in self.read_files:
            return True
        return any(text.startswith(root) or text + os.sep == root for root in self.read_roots)

    def __call__(self, event: str, args: tuple[Any, ...]) -> None:
        if not self.active:
            return
        if event == "open":
            path, mode, flags = (tuple(args) + (None, None, 0))[:3]
            if mode is None:
                writing = bool((flags or 0) & _WRITE_FLAGS)
            else:
                writing = any(c in str(mode) for c in "wax+")
            if writing:
                raise GuardError("Learner code can not write files.")
            if not self._readable(path):
                raise GuardError("Learner code can not read files.")
            return
        if event in PATH_EVENTS:
            if args and not self._readable(args[0]):
                raise GuardError("Learner code can not look at folders.")
            return
        if event.startswith(BLOCKED_PREFIXES):
            raise GuardError(f"This is not available in Pyobest exercises ({event}).")


def install(read_roots: Iterable[str] | None = None) -> Guard:
    """Install the guard for the rest of this process's life."""
    guard = Guard(
        read_roots if read_roots is not None else default_read_roots(),
        default_read_files(),
    )
    sys.addaudithook(guard)
    return guard
