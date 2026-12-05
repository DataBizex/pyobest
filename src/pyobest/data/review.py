"""Spaced review: when each concept is due again and when it counts as retained. No Qt.

A concept joins the schedule when the level that introduces it is demonstrated (a clean
completion). It is due again after ``INTERVALS[0]`` (1 day). Each successful review of a
due concept moves it one step along ``INTERVALS`` (then 3 days, then 7 days); the first
success makes it *retained*, and after the last step it is settled (no more reviews). A
failed review never removes anything: the concept steps back one interval and is due
again after ``RETRY_AFTER``, sooner than any success would schedule it. A review of a
concept that is not due yet (extra practice) changes nothing.

Rows live in the ``concept_review`` table of ``progress.db`` (see ``data/progress.py``).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from pyobest.data.progress import ProgressStore

INTERVALS = (timedelta(days=1), timedelta(days=3), timedelta(days=7))
RETRY_AFTER = timedelta(hours=12)


def _stamp(when: datetime) -> str:
    return when.isoformat(timespec="seconds")


def _parse(text: str | None) -> datetime | None:
    return datetime.fromisoformat(text) if text else None


@dataclass(frozen=True)
class ConceptState:
    concept_id: str
    level_id: str
    step: int  # successful delayed reviews so far (0 to len(INTERVALS))
    due_at: datetime | None  # None once settled
    demonstrated_at: datetime
    retained_at: datetime | None
    last_review_at: datetime | None
    lapses: int

    @property
    def retained(self) -> bool:
        return self.retained_at is not None

    @property
    def settled(self) -> bool:
        return self.due_at is None

    def is_due(self, now: datetime) -> bool:
        return self.due_at is not None and self.due_at <= now

    @classmethod
    def from_row(cls, row: Any) -> ConceptState:
        demonstrated = _parse(row["demonstrated_at"])
        assert demonstrated is not None
        return cls(
            concept_id=str(row["concept_id"]),
            level_id=str(row["level_id"]),
            step=int(row["step"]),
            due_at=_parse(row["due_at"]),
            demonstrated_at=demonstrated,
            retained_at=_parse(row["retained_at"]),
            last_review_at=_parse(row["last_review_at"]),
            lapses=int(row["lapses"]),
        )


class ReviewSchedule:
    """The review schedule of every concept, stored next to the level progress."""

    def __init__(self, store: ProgressStore) -> None:
        self.store = store

    def now(self) -> datetime:
        return self.store.clock()

    # ----- reading ---------------------------------------------------------------------
    def state(self, concept_id: str) -> ConceptState | None:
        row = self.store.conn.execute(
            "SELECT * FROM concept_review WHERE concept_id = ?", (concept_id,)
        ).fetchone()
        return ConceptState.from_row(row) if row else None

    def states(self) -> list[ConceptState]:
        rows = self.store.conn.execute("SELECT * FROM concept_review ORDER BY concept_id")
        return [ConceptState.from_row(r) for r in rows]

    def due(self, now: datetime | None = None) -> list[ConceptState]:
        """Concepts due for review, the longest overdue first."""
        when = now or self.now()
        due = [s for s in self.states() if s.is_due(when)]
        return sorted(due, key=lambda s: (s.due_at or when, s.concept_id))

    def next_due(self) -> datetime | None:
        dates = [s.due_at for s in self.states() if s.due_at is not None]
        return min(dates) if dates else None

    def all_retained(self, concept_ids: Iterable[str]) -> bool:
        ids = list(concept_ids)
        states = [self.state(c) for c in ids]
        return bool(ids) and all(s is not None and s.retained for s in states)

    # ----- changing --------------------------------------------------------------------
    def demonstrate(self, level_id: str, concept_ids: Iterable[str]) -> list[str]:
        """Put a demonstrated level's concepts on the schedule (first review in 1 day).

        Concepts already on the schedule keep their place. Returns the new ones.
        """
        now = self.now()
        added = []
        for cid in concept_ids:
            cursor = self.store.conn.execute(
                "INSERT OR IGNORE INTO concept_review (concept_id, level_id, step, due_at, "
                "demonstrated_at) VALUES (?, ?, 0, ?, ?)",
                (cid, level_id, _stamp(now + INTERVALS[0]), _stamp(now)),
            )
            if cursor.rowcount:
                added.append(cid)
        self.store.conn.commit()
        return added

    def record(self, concept_id: str, passed: bool) -> ConceptState | None:
        """Record one review of a concept. Only a due concept moves; returns its new state.

        Returns None when the concept is not on the schedule or not due yet, so extra
        practice never changes the schedule.
        """
        state = self.state(concept_id)
        now = self.now()
        if state is None or not state.is_due(now):
            return None
        step, retained, lapses = state.step, state.retained_at, state.lapses
        if passed:
            step = min(step + 1, len(INTERVALS))
            retained = retained or now
            due: datetime | None = now + INTERVALS[step] if step < len(INTERVALS) else None
        else:
            step = max(step - 1, 0)
            lapses += 1
            due = now + RETRY_AFTER
        self.store.conn.execute(
            "UPDATE concept_review SET step = ?, due_at = ?, retained_at = ?, "
            "last_review_at = ?, lapses = ? WHERE concept_id = ?",
            (
                step,
                _stamp(due) if due else None,
                _stamp(retained) if retained else None,
                _stamp(now),
                lapses,
                concept_id,
            ),
        )
        self.store.conn.commit()
        return self.state(concept_id)
