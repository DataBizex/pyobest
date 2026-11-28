"""SQLite progress storage in the platformdirs user data folder.

Stores a profile nickname, level completion and every run attempt. The learner can
export everything to JSON and delete everything.
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from platformdirs import user_data_dir

APP_NAME = "Pyobest"
DB_NAME = "progress.db"
ENV_DATA_DIR = "PYOBEST_DATA_DIR"

SCHEMA = """
CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    nickname TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS level_progress (
    level_id TEXT PRIMARY KEY,
    completed INTEGER NOT NULL DEFAULT 0,
    solution_viewed INTEGER NOT NULL DEFAULT 0,
    best_xp INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    level_id TEXT NOT NULL,
    challenge_id TEXT NOT NULL,
    passed INTEGER NOT NULL,
    hint_level INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
"""


def default_data_dir() -> Path:
    override = os.environ.get(ENV_DATA_DIR)
    if override:
        return Path(override)
    return Path(user_data_dir(APP_NAME, appauthor=False))


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class ProgressStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_data_dir() / DB_NAME
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path))
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # ----- profile -----------------------------------------------------------------
    def get_nickname(self) -> str | None:
        row = self._conn.execute("SELECT nickname FROM profile WHERE id = 1").fetchone()
        return str(row["nickname"]) if row else None

    def set_nickname(self, nickname: str) -> None:
        nickname = nickname.strip()[:40] or "Player"
        self._conn.execute(
            "INSERT INTO profile (id, nickname, created_at) VALUES (1, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET nickname = excluded.nickname",
            (nickname, _now()),
        )
        self._conn.commit()

    # ----- attempts and levels -----------------------------------------------------------
    def record_attempt(
        self, level_id: str, challenge_id: str, passed: bool, hint_level: int = 0
    ) -> None:
        self._conn.execute(
            "INSERT INTO attempts (level_id, challenge_id, passed, hint_level, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (level_id, challenge_id, int(passed), hint_level, _now()),
        )
        self._conn.commit()

    def record_level(self, level_id: str, completed: bool, solution_viewed: bool, xp: int) -> None:
        """Save a level's state. Called every time XP or completion may have changed.

        XP is stored as the best XP of any play-through of the level, so the total on the
        Progress page grows as XP is earned but replays never count twice.
        """
        row = self.level_status(level_id)
        best = max(xp, row["best_xp"] if row else 0)
        if row is not None and row["completed"] and not completed:
            # Never lose an earlier completion; an unfinished replay can only raise best XP.
            self._conn.execute(
                "UPDATE level_progress SET best_xp = ? WHERE level_id = ?", (best, level_id)
            )
            self._conn.commit()
            return
        viewed = solution_viewed
        if row is not None and row["completed"]:
            # A later clean completion clears the "solution viewed" mark.
            viewed = bool(row["solution_viewed"]) and solution_viewed
        self._conn.execute(
            "INSERT INTO level_progress (level_id, completed, solution_viewed, best_xp, "
            "completed_at) VALUES (?, ?, ?, ?, ?) ON CONFLICT(level_id) DO UPDATE SET "
            "completed = excluded.completed, solution_viewed = excluded.solution_viewed, "
            "best_xp = excluded.best_xp, completed_at = excluded.completed_at",
            (level_id, int(completed), int(viewed), best, _now() if completed else None),
        )
        self._conn.commit()

    def level_status(self, level_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM level_progress WHERE level_id = ?", (level_id,)
        ).fetchone()
        return dict(row) if row else None

    def all_levels(self) -> list[dict[str, Any]]:
        rows = self._conn.execute("SELECT * FROM level_progress ORDER BY level_id").fetchall()
        return [dict(r) for r in rows]

    def attempt_count(self, level_id: str | None = None) -> int:
        if level_id is None:
            row = self._conn.execute("SELECT COUNT(*) AS n FROM attempts").fetchone()
        else:
            row = self._conn.execute(
                "SELECT COUNT(*) AS n FROM attempts WHERE level_id = ?", (level_id,)
            ).fetchone()
        return int(row["n"])

    def total_xp(self) -> int:
        row = self._conn.execute("SELECT COALESCE(SUM(best_xp), 0) AS n FROM level_progress")
        return int(row.fetchone()["n"])

    # ----- settings and app state -----------------------------------------------------
    def get_setting(self, key: str, default: Any = None) -> Any:
        row = self._conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except ValueError:
            return default

    def set_setting(self, key: str, value: Any) -> None:
        self._conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, json.dumps(value)),
        )
        self._conn.commit()

    def all_settings(self) -> dict[str, Any]:
        rows = self._conn.execute("SELECT key, value FROM settings ORDER BY key").fetchall()
        return {r["key"]: json.loads(r["value"]) for r in rows}

    def reset_progress(self) -> None:
        """Forget level progress and runs. Keeps the nickname and the settings."""
        for table in ("attempts", "level_progress"):
            self._conn.execute(f"DELETE FROM {table}")  # noqa: S608 - fixed names
        self._conn.commit()

    # ----- export / delete ---------------------------------------------------------------
    def export_data(self) -> dict[str, Any]:
        attempts = self._conn.execute("SELECT * FROM attempts ORDER BY id").fetchall()
        return {
            "app": APP_NAME,
            "exported_at": _now(),
            "nickname": self.get_nickname(),
            "levels": self.all_levels(),
            "attempts": [dict(r) for r in attempts],
            "settings": self.all_settings(),
        }

    def export_json(self, target: Path) -> Path:
        target.write_text(json.dumps(self.export_data(), indent=2), encoding="utf-8")
        return target

    def delete_all(self) -> None:
        for table in ("attempts", "level_progress", "profile", "settings"):
            self._conn.execute(f"DELETE FROM {table}")  # noqa: S608 - fixed names
        self._conn.commit()
