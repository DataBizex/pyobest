"""State of one play-through of a level. No Qt code."""

from __future__ import annotations

from dataclasses import dataclass, field

from pyobest.content.models import Level

PHASES = ("lesson", "predict", "observe", "challenge", "real_python", "result")

XP_PREDICT = 10

HINT_CLUE, HINT_POINTER, HINT_PARTIAL, HINT_SOLUTION = 1, 2, 3, 4
XP_CHALLENGE = 30
COINS_CHALLENGE = 5


@dataclass
class ChallengeState:
    attempts: int = 0
    passed: bool = False
    hint_level: int = 0  # 0 none, 1 clue, 2 where to look, 3 partial, 4 full solution
    solution_viewed: bool = False
    last_code: str = ""


@dataclass
class LevelSession:
    level: Level
    phase: str = "lesson"
    challenge_index: int = 0
    predict_answer: int | None = None
    xp: int = 0
    coins: int = 0
    challenges: dict[str, ChallengeState] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for ch in self.level.challenges:
            self.challenges.setdefault(ch.id, ChallengeState())

    # ----- predict ----------------------------------------------------------------
    def answer_predict(self, index: int) -> bool:
        first = self.predict_answer is None
        self.predict_answer = index
        correct = index == self.level.predict.answer
        if correct and first:
            self.xp += XP_PREDICT
        return correct

    # ----- challenges -------------------------------------------------------------
    @property
    def current_challenge_id(self) -> str:
        return self.level.challenges[self.challenge_index].id

    @property
    def current(self) -> ChallengeState:
        return self.challenges[self.current_challenge_id]

    def record_attempt(self, code: str, passed: bool) -> None:
        state = self.current
        state.attempts += 1
        state.last_code = code
        if passed and not state.passed:
            state.passed = True
            # Help is never punished: the same reward with or without hints.
            self.xp += XP_CHALLENGE
            self.coins += COINS_CHALLENGE

    def next_hint(self) -> int:
        state = self.current
        if state.hint_level < HINT_SOLUTION:
            state.hint_level += 1
        if state.hint_level == HINT_SOLUTION:
            state.solution_viewed = True
        return state.hint_level

    def advance_challenge(self) -> bool:
        """Move to the next challenge. Returns False when there are no more."""
        if self.challenge_index + 1 < len(self.level.challenges):
            self.challenge_index += 1
            return True
        return False

    # ----- summary -----------------------------------------------------------------
    @property
    def completed(self) -> bool:
        return all(s.passed for s in self.challenges.values())

    @property
    def solution_viewed_any(self) -> bool:
        return any(s.solution_viewed for s in self.challenges.values())

    @property
    def hints_used(self) -> int:
        return sum(min(s.hint_level, HINT_PARTIAL) for s in self.challenges.values())

    @property
    def total_attempts(self) -> int:
        return sum(s.attempts for s in self.challenges.values())
