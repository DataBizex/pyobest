"""Opt-in, local-only playtest log (off by default).

Supports the "First 10 minutes" playtest: when the learner (or the person running the
playtest) turns it on in Settings, each app session writes one JSON file into
``<data folder>/playtest/``. It records what happened and when, never the learner's
code or output. Nothing is ever sent anywhere: this module only writes local files.
"""

from __future__ import annotations

import json
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pyobest import __version__
from pyobest.services.level_session import HINT_SOLUTION

FORMAT = 1
FOLDER = "playtest"


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, UTC).isoformat(timespec="seconds")


class PlaytestLog:
    def __init__(self, data_dir: Path, clock: Any = time.time) -> None:
        self.clock = clock
        self.folder = data_dir / FOLDER
        started = clock()
        stamp = datetime.fromtimestamp(started, UTC).strftime("%Y%m%d-%H%M%S")
        self.path = self.folder / f"session-{stamp}.json"
        n = 1
        while self.path.exists():
            n += 1
            self.path = self.folder / f"session-{stamp}-{n}.json"
        self.events: list[dict[str, Any]] = []
        self.levels: dict[str, dict[str, Any]] = {}
        self.started = started

    # ----- recording ---------------------------------------------------------------------
    def record(self, event: str, data: dict[str, Any] | None = None) -> None:
        data = dict(data or {})
        now = self.clock()
        self.events.append({"time": _iso(now), "event": event, **data})
        level_id = data.get("level")
        if isinstance(level_id, str):
            self._update(level_id, event, data, now)
        self.save()

    def _level(self, level_id: str, now: float) -> dict[str, Any]:
        return self.levels.setdefault(
            level_id,
            {
                "started_at": _iso(now),
                "_started": now,
                "completed_at": None,
                "seconds_to_complete": None,
                "runs": 0,
                "hints_used": 0,
                "error_types": Counter(),
                "solution_viewed": False,
                "predict_correct": None,
                "challenges": {},
            },
        )

    def _update(self, level_id: str, event: str, data: dict[str, Any], now: float) -> None:
        level = self._level(level_id, now)
        challenge_id = data.get("challenge")
        challenge = None
        if isinstance(challenge_id, str):
            challenge = level["challenges"].setdefault(
                challenge_id,
                {
                    "_started": now,
                    "started_at": _iso(now),
                    "passed_at": None,
                    "seconds": None,
                    "runs": 0,
                    "hints_used": 0,
                    "error_types": Counter(),
                    "solution_viewed": False,
                },
            )
        if event == "predict":
            level["predict_correct"] = bool(data.get("correct"))
        elif event == "run" and challenge is not None:
            level["runs"] += 1
            challenge["runs"] += 1
            error = data.get("error_type")
            if error:
                level["error_types"][error] += 1
                challenge["error_types"][error] += 1
        elif event == "hint" and challenge is not None:
            level["hints_used"] += 1
            challenge["hints_used"] += 1
            if data.get("hint_level") == HINT_SOLUTION:
                level["solution_viewed"] = True
                challenge["solution_viewed"] = True
        elif event == "challenge_passed" and challenge is not None:
            if challenge["passed_at"] is None:
                challenge["passed_at"] = _iso(now)
                challenge["seconds"] = round(now - challenge["_started"], 1)
        elif event == "level_complete":
            if level["completed_at"] is None:
                level["completed_at"] = _iso(now)
                level["seconds_to_complete"] = round(now - level["_started"], 1)
            level["solution_viewed"] = level["solution_viewed"] or bool(data.get("solution_viewed"))

    # ----- output ------------------------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        def clean(obj: Any) -> Any:
            if isinstance(obj, Counter):
                return dict(obj)
            if isinstance(obj, dict):
                return {k: clean(v) for k, v in obj.items() if not k.startswith("_")}
            if isinstance(obj, list):
                return [clean(v) for v in obj]
            return obj

        return {
            "app": "Pyobest",
            "version": __version__,
            "format": FORMAT,
            "session_started": _iso(self.started),
            "levels": clean(self.levels),
            "events": clean(self.events),
        }

    def save(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        tmp.replace(self.path)


def session_files(data_dir: Path) -> list[Path]:
    return sorted((data_dir / FOLDER).glob("session-*.json"))


def export_logs(data_dir: Path, target: Path) -> int:
    """Write every saved session into one JSON file. Returns the number of sessions."""
    sessions = []
    for path in session_files(data_dir):
        try:
            sessions.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    payload = {
        "app": "Pyobest",
        "version": __version__,
        "format": FORMAT,
        "exported_at": _iso(time.time()),
        "sessions": sessions,
    }
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return len(sessions)
