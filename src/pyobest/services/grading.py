"""Grade a learner attempt at a challenge: run, evaluate, explain errors."""

from __future__ import annotations

from dataclasses import dataclass

from pyobest.content.models import BLANK, Challenge, Level
from pyobest.engine.errors import Explanation, translate
from pyobest.engine.errors.translator import BELT_VOCAB
from pyobest.engine.evaluator import Evaluation, evaluate
from pyobest.engine.sandbox import RunRequest, RunResult, run_code


@dataclass
class Grade:
    passed: bool
    goal_passed: bool
    concept_passed: bool
    feedback: str
    result: RunResult | None = None
    evaluation: Evaluation | None = None
    explanation: Explanation | None = None

    @property
    def extra_messages(self) -> list[str]:
        return self.evaluation.failed_messages if self.evaluation else []

    @property
    def full_feedback(self) -> str:
        if self.explanation is not None:
            return self.explanation.as_text()
        parts = [self.feedback]
        parts += [m for m in self.extra_messages if m not in self.feedback]
        return "\n".join(parts)


def vocab_for(level: Level) -> dict[str, str]:
    if level.vocab:
        return level.vocab
    return BELT_VOCAB if level.scene == "conveyor_belt" else {}


def request_for(challenge: Challenge, code: str) -> RunRequest:
    """The run request for an attempt: setup, simulated input and the checked calls."""
    return RunRequest(
        code=code,
        setup_code=challenge.setup,
        inputs=list(challenge.inputs),
        calls=challenge.calls(),
        files=dict(challenge.files),
        run_tests=challenge.runs_tests(),
        test_patches=challenge.test_patches(),
        test_prefix=challenge.test_prefix(),
    )


def run_attempt(challenge: Challenge, code: str) -> RunResult:
    return run_code(request_for(challenge, code))


def grade_result(level: Level, challenge: Challenge, code: str, result: RunResult) -> Grade:
    checks = [c.spec() for c in challenge.checks]
    evaluation = evaluate(checks, code, result, success_text=challenge.success_text)
    explanation = None
    if result.error is not None:
        explanation = translate(
            result.error, code, result.final_variables, vocab_for(level), list(result.files)
        )
    feedback = evaluation.summary
    if explanation is not None:
        feedback = f"{explanation.title} {explanation.friendly}".strip()
    return Grade(
        passed=evaluation.passed,
        goal_passed=evaluation.goal_passed,
        concept_passed=evaluation.concept_passed,
        feedback=feedback,
        result=result,
        evaluation=evaluation,
        explanation=explanation,
    )


def blank_feedback(code: str) -> Grade | None:
    if BLANK in code:
        return Grade(False, False, False, f"Fill in every {BLANK} blank first.")
    return None


def grade(level: Level, challenge: Challenge, code: str) -> Grade:
    early = blank_feedback(code)
    if early is not None:
        return early
    return grade_result(level, challenge, code, run_attempt(challenge, code))
