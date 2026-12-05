"""SQLite progress storage in the platformdirs user data folder.

Stores a profile nickname, level completion, every run attempt, every prediction and
the spaced-review schedule of each concept (see ``data/review.py``). The learner can
export everything to JSON and delete everything.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Callable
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
    completed_at TEXT,
    demonstrated_at TEXT,
    retained_at TEXT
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
CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    level_id TEXT NOT NULL,
    choice INTEGER NOT NULL,
    correct INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS concept_review (
    concept_id TEXT PRIMARY KEY,
    level_id TEXT NOT NULL,
    step INTEGER NOT NULL DEFAULT 0,
    due_at TEXT,
    demonstrated_at TEXT NOT NULL,
    retained_at TEXT,
    last_review_at TEXT,
    lapses INTEGER NOT NULL DEFAULT 0
);
"""

# Tables that hold learning progress (cleared by Reset all progress).
PROGRESS_TABLES = ("attempts", "level_progress", "predictions", "concept_review")


# Mastery of a level, from weakest to strongest.
NOT_YET, DEVELOPING, DEMONSTRATED, RETAINED = "not_yet", "developing", "demonstrated", "retained"
MASTERY_STATES = (NOT_YET, DEVELOPING, DEMONSTRATED, RETAINED)
MASTERY_LABELS = {
    NOT_YET: "○ Not yet",
    DEVELOPING: "◐ Developing",
    DEMONSTRATED: "● Demonstrated",
    RETAINED: "★ Retained",
}
# Retained is earned in spaced review (data/review.py), never by an immediate replay.

# Columns added after the first release; older progress.db files get them on open.
_ADDED_COLUMNS = {"demonstrated_at": "TEXT", "retained_at": "TEXT"}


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
        self._migrate()
        self._conn.commit()
        # Replaceable in tests, to check mastery and reviews over days without waiting.
        self.clock: Callable[[], datetime] = lambda: datetime.now(UTC)

    @property
    def conn(self) -> sqlite3.Connection:
        """The open database, for the review schedule that shares this file."""
        return self._conn

    def _migrate(self) -> None:
        have = {r["name"] for r in self._conn.execute("PRAGMA table_info(level_progress)")}
        for name, kind in _ADDED_COLUMNS.items():
            if name not in have:
                self._conn.execute(f"ALTER TABLE level_progress ADD COLUMN {name} {kind}")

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
        stamp = self.clock().isoformat(timespec="seconds")
        demonstrated = row["demonstrated_at"] if row else None
        retained = row["retained_at"] if row else None
        if completed and not solution_viewed and demonstrated is None:
            # The first clean completion (no solution viewed in this play-through).
            demonstrated = stamp
        self._conn.execute(
            "INSERT INTO level_progress (level_id, completed, solution_viewed, best_xp, "
            "completed_at, demonstrated_at, retained_at) VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(level_id) DO UPDATE SET "
            "completed = excluded.completed, solution_viewed = excluded.solution_viewed, "
            "best_xp = excluded.best_xp, completed_at = excluded.completed_at, "
            "demonstrated_at = excluded.demonstrated_at, retained_at = excluded.retained_at",
            (
                level_id,
                int(completed),
                int(viewed),
                best,
                stamp if completed else None,
                demonstrated,
                retained,
            ),
        )
        self._conn.commit()

    def mark_retained(self, level_id: str) -> bool:
        """Mark a demonstrated level as retained (every concept passed a spaced review).

        Returns True when the level was not retained before.
        """
        row = self.level_status(level_id)
        if row is None or not row["demonstrated_at"] or row["retained_at"]:
            return False
        stamp = self.clock().isoformat(timespec="seconds")
        self._conn.execute(
            "UPDATE level_progress SET retained_at = ? WHERE level_id = ?", (stamp, level_id)
        )
        self._conn.commit()
        return True

    def record_prediction(self, level_id: str, choice: int, correct: bool) -> None:
        """Save the learner's Predict answer (made before the replay is shown)."""
        self._conn.execute(
            "INSERT INTO predictions (level_id, choice, correct, created_at) VALUES (?, ?, ?, ?)",
            (level_id, choice, int(correct), self.clock().isoformat(timespec="seconds")),
        )
        self._conn.commit()

    def predictions(self, level_id: str | None = None) -> list[dict[str, Any]]:
        query = "SELECT * FROM predictions"
        args: tuple[str, ...] = ()
        if level_id is not None:
            query += " WHERE level_id = ?"
            args = (level_id,)
        return [dict(r) for r in self._conn.execute(query + " ORDER BY id", args)]

    def completed_ids(self) -> set[str]:
        rows = self._conn.execute("SELECT level_id FROM level_progress WHERE completed = 1")
        return {str(r["level_id"]) for r in rows}

    def mastery(self, level_id: str) -> str:
        """Not yet, Developing, Demonstrated or Retained (see MASTERY_STATES).

        It only ever goes up: viewing a solution later never lowers it.
        """
        row = self.level_status(level_id)
        if row is not None and row["retained_at"]:
            return RETAINED
        if row is not None and row["demonstrated_at"]:
            return DEMONSTRATED
        passed = self._conn.execute(
            "SELECT COUNT(*) AS n FROM attempts WHERE level_id = ? AND passed = 1", (level_id,)
        ).fetchone()["n"]
        if (row is not None and row["completed"]) or passed:
            return DEVELOPING
        return NOT_YET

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
        """Forget level progress, runs, predictions and reviews. Keeps nickname and settings."""
        for table in PROGRESS_TABLES:
            self._conn.execute(f"DELETE FROM {table}")  # noqa: S608 - fixed names
        self._conn.commit()

    # ----- export / delete ---------------------------------------------------------------
    def export_data(self) -> dict[str, Any]:
        attempts = self._conn.execute("SELECT * FROM attempts ORDER BY id").fetchall()
        reviews = self._conn.execute("SELECT * FROM concept_review ORDER BY concept_id")
        return {
            "app": APP_NAME,
            "exported_at": _now(),
            "nickname": self.get_nickname(),
            "levels": self.all_levels(),
            "attempts": [dict(r) for r in attempts],
            "predictions": self.predictions(),
            "concept_reviews": [dict(r) for r in reviews],
            "settings": self.all_settings(),
        }

    def export_json(self, target: Path) -> Path:
        target.write_text(json.dumps(self.export_data(), indent=2), encoding="utf-8")
        return target

    def delete_all(self) -> None:
        for table in (*PROGRESS_TABLES, "profile", "settings"):
            self._conn.execute(f"DELETE FROM {table}")  # noqa: S608 - fixed names
        self._conn.commit()
