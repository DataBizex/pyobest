"""Virtual lab files for learner code.

Learner code never touches the real disk. ``open()`` inside the worker is replaced by
``VirtualFiles.open``: files live in a plain ``{name: text}`` dict that the challenge
fills before the run (``RunRequest.files``) and the worker sends back afterwards
(``RunResult.files``). Only text files are supported, with the modes r, w, a and x
(plus "t" and "+"); paths are plain names such as ``"results.csv"`` or
``"lab/notes.txt"``.
"""

from __future__ import annotations

import io
from typing import Any

MAX_FILES = 50
MAX_FILE_CHARS = 200_000


class LabFile(io.StringIO):
    """A text file in the virtual lab: a StringIO that saves itself on every write."""

    def __init__(self, store: VirtualFiles, name: str, initial: str, writable: bool) -> None:
        super().__init__(initial)
        self._store = store
        self._name = name
        self._writable = writable
        self.name = name

    def write(self, text: str) -> int:
        if not self._writable:
            raise io.UnsupportedOperation("not writable")
        n = super().write(text)
        self._store.save(self._name, self.getvalue())
        return n

    def writelines(self, lines: Any) -> None:
        for line in lines:
            self.write(line)

    def writable(self) -> bool:
        return self._writable

    def close(self) -> None:
        if not self.closed and self._writable:
            self._store.save(self._name, self.getvalue())
        super().close()


class VirtualFiles:
    def __init__(self, files: dict[str, str] | None = None) -> None:
        self.files: dict[str, str] = dict(files or {})

    def save(self, name: str, text: str) -> None:
        if name not in self.files and len(self.files) >= MAX_FILES:
            raise OSError(f"The lab only has room for {MAX_FILES} files.")
        if len(text) > MAX_FILE_CHARS:
            raise OSError(
                f"The file '{name}' is too big for the lab ({MAX_FILE_CHARS} characters)."
            )
        self.files[name] = text

    def open(
        self,
        file: Any,
        mode: str = "r",
        buffering: int = -1,
        encoding: str | None = None,
        errors: str | None = None,
        newline: str | None = None,
        closefd: bool = True,
        opener: Any = None,
    ) -> LabFile:
        if type(file) is not str:
            raise TypeError('open() needs the file name as text, for example open("results.csv")')
        name = file.replace("\\", "/")
        if name.startswith("./"):
            name = name[2:]
        if type(mode) is not str or "b" in mode:
            raise ValueError("Lab files are text files: use the mode 'r', 'w' or 'a' without 'b'.")
        kind = mode.replace("t", "").replace("+", "")
        if kind not in ("r", "w", "a", "x"):
            raise ValueError(f"invalid mode: '{mode}'")
        exists = name in self.files
        if kind == "r":
            if not exists:
                raise FileNotFoundError(2, "No such file or directory", file)
            return LabFile(self, name, self.files[name], "+" in mode)
        if kind == "x" and exists:
            raise FileExistsError(17, "File exists", file)
        initial = self.files.get(name, "") if kind == "a" else ""
        handle = LabFile(self, name, initial, True)
        handle.seek(0, io.SEEK_END)
        self.save(name, initial)
        return handle
