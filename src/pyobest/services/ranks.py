"""Rank titles from progress, and the matching form of Pixel. No Qt.

A rank comes from the number of core levels completed (unlocked-but-unplayed levels do
not count). The thresholds follow the boss levels, every five levels, so each rank
marks a zone milestone. Ranks only describe progress: nothing is locked behind them.
"""

from __future__ import annotations

from dataclasses import dataclass

RANK_SEEN_KEY = "rank_seen"


@dataclass(frozen=True)
class Rank:
    index: int  # also Pixel's form (0 to 6)
    levels: int  # core levels completed to reach it
    title: str
    text: str  # one short line about what the learner can do now


RANKS = (
    Rank(0, 0, "New Bot", "Fresh out of the box, ready to run your first program."),
    Rank(1, 5, "Apprentice", "You can store values, do maths with them and change their type."),
    Rank(2, 10, "Loop Runner", "You can make decisions, fill lists and repeat work with loops."),
    Rank(3, 15, "Data Keeper", "You can pick the right structure: grids, tuples, dicts and sets."),
    Rank(4, 20, "Function Smith", "You can build your own functions and quick tools."),
    Rank(5, 25, "Lab Engineer", "You can read errors, handle them, and work with files and tools."),
    Rank(6, 30, "Glitch Breaker", "You built classes, tested them and beat Glitch Prime."),
)


def rank_for(completed_core_levels: int) -> Rank:
    reached = [r for r in RANKS if completed_core_levels >= r.levels]
    return reached[-1]


def next_rank(rank: Rank) -> Rank | None:
    return RANKS[rank.index + 1] if rank.index + 1 < len(RANKS) else None


def progress_line(completed_core_levels: int) -> str:
    """'3 more levels to Apprentice' or the top-rank note, for Home and Progress."""
    rank = rank_for(completed_core_levels)
    following = next_rank(rank)
    if following is None:
        return "Top rank reached. Every level is yours to replay and review."
    left = following.levels - completed_core_levels
    return f"{left} more level{'s' if left != 1 else ''} to {following.title}."
