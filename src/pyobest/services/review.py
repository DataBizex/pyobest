"""Spaced review sessions: which items to ask, and what the answers do. No Qt.

A review unit is a concept from the inventory (``content/concepts.json``) introduced by
a level; a unit that introduces no concepts (a project) is reviewed as one unit named
after itself. A session asks 5 to 8 short items (predict, fill and fix) from the levels
whose units are due, longest overdue first. When fewer due items exist, it adds extra
practice from other demonstrated levels; those never move the schedule.

Reviews never remove a completion and never cost XP. Partial hints are free; viewing the
full solution means the item was not done alone, so its concepts come back sooner.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from typing import Literal

from pyobest.content.loader import all_content, load_concepts
from pyobest.content.models import Challenge, Level, Predict
from pyobest.data.progress import ProgressStore
from pyobest.data.review import ConceptState, ReviewSchedule

MIN_ITEMS, MAX_ITEMS = 5, 8
ItemKind = Literal["predict", "fill", "fix"]
KIND_TITLES = {
    "predict": "Predict the result",
    "fill": "Fill the blanks",
    "fix": "Fix Glitch's bug",
}


@lru_cache(maxsize=1)
def concept_names() -> dict[str, str]:
    return {c.id: c.name for c in load_concepts().concepts}


@lru_cache(maxsize=1)
def _units_by_level() -> dict[str, tuple[str, ...]]:
    units: dict[str, list[str]] = {}
    for concept in load_concepts().concepts:
        units.setdefault(concept.introduced, []).append(concept.id)
    return {k: tuple(v) for k, v in units.items()}


def review_units(level: Level) -> list[str]:
    """The concepts a level puts on the review schedule (the level itself if none)."""
    return list(_units_by_level().get(level.id, (level.id,)))


def unit_name(unit: str) -> str:
    if unit in concept_names():
        return concept_names()[unit]
    try:
        return next(lv.display_title for lv in all_content() if lv.id == unit)
    except StopIteration:
        return unit


@dataclass
class ReviewItem:
    kind: ItemKind
    level: Level
    units: list[str]  # the due concepts this item reviews (empty for extra practice)
    predict: Predict | None = None
    challenge: Challenge | None = None
    passed: bool | None = None  # None until answered (or skipped)
    solution_viewed: bool = False

    @property
    def counts(self) -> bool:
        """False for extra practice: it never changes the schedule."""
        return bool(self.units)

    @property
    def title(self) -> str:
        return KIND_TITLES[self.kind]

    @property
    def succeeded(self) -> bool:
        return bool(self.passed) and not self.solution_viewed


def _level_items(level: Level, units: list[str], turn: int = 0) -> list[ReviewItem]:
    """A level's review items: its fresh review questions, Fix, Fill, then its own Predict.

    The list is rotated by ``turn`` (the level's place in the session), so a session over
    many levels, which takes only the first item or two of each, still mixes the kinds.
    """
    items = [ReviewItem("predict", level, units, predict=q) for q in level.review_questions]
    for kind in ("fix", "fill"):
        for ch in level.challenges:
            if ch.kind == kind and not ch.carry_code:
                items.append(ReviewItem(kind, level, units, challenge=ch))
    items.append(ReviewItem("predict", level, units, predict=level.predict))
    shift = turn % len(items)
    return items[shift:] + items[:shift]


def _round_robin(groups: list[list[ReviewItem]], limit: int) -> list[ReviewItem]:
    picked: list[ReviewItem] = []
    queues = [list(g) for g in groups if g]
    while queues and len(picked) < limit:
        for queue in list(queues):
            if len(picked) >= limit:
                break
            picked.append(queue.pop(0))
            if not queue:
                queues.remove(queue)
    return picked


class ReviewService:
    def __init__(self, store: ProgressStore, levels: Iterable[Level] | None = None) -> None:
        self.store = store
        self.schedule = ReviewSchedule(store)
        self.levels = {lv.id: lv for lv in (levels if levels is not None else all_content())}

    # ----- level progress ------------------------------------------------------------
    def sync(self) -> None:
        """Schedule the concepts of levels demonstrated before reviews existed."""
        for level_id, level in self.levels.items():
            row = self.store.level_status(level_id)
            if row and row["demonstrated_at"]:
                self.schedule.demonstrate(level_id, review_units(level))
                self._update_level(level)

    def level_progress(self, level: Level, completed: bool, solution_viewed: bool) -> None:
        """After a level's progress was saved: schedule it, or count a clean replay.

        A clean replay of a whole level when its concepts are due is a review of them.
        """
        row = self.store.level_status(level.id)
        if not (row and row["demonstrated_at"]):
            return
        units = review_units(level)
        new = self.schedule.demonstrate(level.id, units)
        if completed and not solution_viewed and not new:
            for unit in units:
                self.schedule.record(unit, True)
        self._update_level(level)

    def _update_level(self, level: Level) -> bool:
        if self.schedule.all_retained(review_units(level)):
            return self.store.mark_retained(level.id)
        return False

    # ----- sessions ----------------------------------------------------------------------
    def due_units(self, now: datetime | None = None) -> list[ConceptState]:
        return [s for s in self.schedule.due(now) if s.level_id in self.levels]

    def build_session(self, now: datetime | None = None) -> list[ReviewItem]:
        """5 to 8 items for the due concepts (fewer only if too little is done yet)."""
        due = self.due_units(now)
        by_level: dict[str, list[str]] = {}
        for state in due:
            by_level.setdefault(state.level_id, []).append(state.concept_id)
        groups = [
            _level_items(self.levels[lid], units, turn)
            for turn, (lid, units) in enumerate(by_level.items())
        ]
        items = _round_robin(groups, MAX_ITEMS)
        if items and len(items) < MIN_ITEMS:
            done = [
                lv
                for lid, lv in self.levels.items()
                if lid not in by_level
                and (row := self.store.level_status(lid)) is not None
                and row["demonstrated_at"]
            ]
            extra = [_level_items(lv, [], turn) for turn, lv in enumerate(done)]
            items += _round_robin(extra, MIN_ITEMS - len(items))
        return items

    def finish(self, items: list[ReviewItem]) -> ReviewSummary:
        """Apply a finished session to the schedule. Skipped items change nothing."""
        outcome: dict[str, bool] = {}
        for item in items:
            if item.passed is None:
                continue
            for unit in item.units:
                outcome[unit] = outcome.get(unit, True) and item.succeeded
        summary = ReviewSummary()
        for unit, ok in outcome.items():
            before = self.schedule.state(unit)
            state = self.schedule.record(unit, ok)
            if state is None:
                continue
            if ok:
                summary.passed.append(state)
                if before is not None and not before.retained:
                    summary.newly_retained.append(unit)
            else:
                summary.again.append(state)
        for level in self.levels.values():
            if level.id in {s.level_id for s in summary.passed} and self._update_level(level):
                summary.retained_levels.append(level.id)
        summary.answered = sum(1 for i in items if i.passed is not None)
        summary.correct = sum(1 for i in items if i.succeeded)
        summary.next_due = self.schedule.next_due()
        return summary


@dataclass
class ReviewSummary:
    passed: list[ConceptState] = field(default_factory=list)
    again: list[ConceptState] = field(default_factory=list)
    newly_retained: list[str] = field(default_factory=list)
    retained_levels: list[str] = field(default_factory=list)
    answered: int = 0
    correct: int = 0
    next_due: datetime | None = None


def describe_wait(until: datetime, now: datetime) -> str:
    """'in 12 hours', 'in 3 days', 'now' in easy words."""
    seconds = (until - now).total_seconds()
    if seconds <= 0:
        return "now"
    hours = round(seconds / 3600)
    if hours < 1:
        return "in less than an hour"
    if hours < 36:
        return f"in {hours} hour{'s' if hours != 1 else ''}"
    days = round(hours / 24)
    return f"in {days} days"
