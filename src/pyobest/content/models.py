"""Pydantic models for level content files (content/levels/*.json)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Speaker = Literal["Pixel", "Byte", "Glitch"]
ChallengeKind = Literal["fill", "fix", "write"]
CheckType = Literal[
    "var_equals",
    "stdout_contains",
    "required_methods",
    "forbidden_methods",
    "max_lines",
    "no_reassign",
    "required_syntax",
    "call_returns",
    "file_contains",
    "file_equals",
    "call_raises",
    "tests_pass",
    "tests_catch",
]
SyntaxName = Literal[
    "if",
    "elif",
    "else",
    "for",
    "while",
    "compare",
    "and",
    "or",
    "not",
    "slice",
    "index",
    "fstring",
    "break",
    "continue",
    "def",
    "return",
    "lambda",
    "comprehension",
    "global",
    "docstring",
    "try",
    "except_named",
    "raise",
    "finally",
    "with",
    "import",
    "class",
    "assert",
]

BLANK = "___"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StoryLine(_Strict):
    speaker: Speaker
    text: str


class Story(_Strict):
    intro: list[StoryLine]
    outro: list[StoryLine] = Field(default_factory=list)


class LessonCard(_Strict):
    title: str
    text: str
    code: str = ""


class Predict(_Strict):
    setup: str = ""
    code: str
    question: str
    options: list[str] = Field(min_length=2)
    answer: int
    explanation: str = ""

    @model_validator(mode="after")
    def _answer_in_range(self) -> Predict:
        if not 0 <= self.answer < len(self.options):
            raise ValueError("predict.answer must be an index into options")
        return self


class Check(_Strict):
    type: CheckType
    name: str | None = None
    value: Any = None
    text: str | None = None
    methods: list[str] | None = None
    count: int | None = None
    syntax: list[SyntaxName] | None = None
    # var_equals only: compare as a tuple or a set (JSON can only write lists).
    value_type: Literal["tuple", "set", "tuple_list"] | None = None
    message: str | None = None
    axis: Literal["goal", "concept"] | None = None
    # file_contains / file_equals only: the virtual lab file to check.
    file: str | None = None
    # tests_catch only: code that replaces a function with a broken version; at least one
    # of the learner's tests must fail against it. ``text`` says what is broken.
    patch: str | None = None
    # call_returns only: the learner's function ``name`` is called with these.
    args: list[Any] | None = None
    kwargs: dict[str, Any] | None = None

    @model_validator(mode="after")
    def _fields_for_type(self) -> Check:
        needed = {
            "var_equals": ["name"],
            "stdout_contains": ["text"],
            "required_methods": ["methods"],
            "forbidden_methods": ["methods"],
            "max_lines": ["count"],
            "no_reassign": ["name"],
            "required_syntax": ["syntax"],
            "call_returns": ["name"],
            "call_raises": ["name", "text"],
            "tests_pass": ["count"],
            "tests_catch": ["patch", "text"],
            "file_contains": ["file", "text"],
            "file_equals": ["file"],
        }[self.type]
        missing = [f for f in needed if getattr(self, f) is None]
        if missing:
            raise ValueError(f"check '{self.type}' needs: {', '.join(missing)}")
        return self

    def spec(self) -> dict[str, Any]:
        return self.model_dump(exclude_none=True) | (
            {"value": self.value}
            if self.type in ("var_equals", "call_returns", "file_equals")
            else {}
        )


class Hints(_Strict):
    """Byte's four free hint steps, from a nudge to the full solution."""

    clue: str  # 1: a gentle nudge
    pointer: str  # 2: where to look (the line or the concept)
    partial: str  # 3: a near-solution with one gap
    solution: str  # 4: one full solution (marks "solution viewed")


class WrongAttempt(_Strict):
    code: str
    expected_feedback: str
    note: str = ""


class Challenge(_Strict):
    id: str
    kind: ChallengeKind
    title: str
    instructions: str
    setup: str = ""
    starter: str
    checks: list[Check] = Field(min_length=1)
    hints: Hints
    solutions: list[str] = Field(min_length=1)
    wrong_attempts: list[WrongAttempt] = Field(default_factory=list)
    success_text: str = "Correct!"
    inputs: list[str] = Field(default_factory=list)
    # Project stages: start from the learner's code of the previous stage.
    carry_code: bool = False
    # Virtual lab files the challenge starts with: {name: text}.
    files: dict[str, str] = Field(default_factory=dict)

    def calls(self) -> list[dict[str, Any]]:
        """The function calls the worker makes for call_returns and call_raises checks."""
        return [
            {"function": c.name, "args": list(c.args or []), "kwargs": dict(c.kwargs or {})}
            for c in self.checks
            if c.type in ("call_returns", "call_raises")
        ]

    def runs_tests(self) -> bool:
        return any(c.type in ("tests_pass", "tests_catch") for c in self.checks)

    def test_prefix(self) -> str:
        """test_, or the prefix a tests_ check names (check_ in early projects)."""
        names = [c.name for c in self.checks if c.type in ("tests_pass", "tests_catch") and c.name]
        return names[0] if names else "test_"

    def test_patches(self) -> list[str]:
        return [c.patch for c in self.checks if c.type == "tests_catch" and c.patch]

    @model_validator(mode="after")
    def _fill_has_blanks(self) -> Challenge:
        if self.kind == "fill" and BLANK not in self.starter:
            raise ValueError(f"fill challenge '{self.id}' needs {BLANK} blanks in its starter")
        return self


class Level(_Strict):
    id: str
    number: int
    title: str
    objective: str
    concepts: list[str]
    scene: Literal[
        "conveyor_belt",
        "memory_vault",
        "cargo_grid",
        "locker_wall",
        "machine_forge",
        "console",
        "lab_shelves",
        "lab_toolbox",
        "blueprint_hall",
        "city_core",
    ]
    story: Story
    lesson_cards: list[LessonCard] = Field(min_length=1)
    predict: Predict
    # Extra Predict questions used only in spaced review (never in the level itself), so
    # a review does not just repeat the question the learner already answered.
    review_questions: list[Predict] = Field(default_factory=list)
    challenges: list[Challenge] = Field(min_length=1)
    real_python_tip: str
    vocab: dict[str, str] = Field(default_factory=dict)
    mastery_text: str = ""
    # How the Memory Vault draws values: plain boxes, one cell per letter for short
    # strings (Text Lab), or ON/OFF lights for True/False (Logic Gates).
    scene_style: Literal["plain", "letters", "lights"] = "plain"
    # The variable the conveyor belt shows (belt scenes only).
    stage_var: str = "crates"
    # A boss level: Glitch's health (one heart per challenge) is shown over the stage.
    boss: bool = False
    # The earlier concept this level reviews (docs/curriculum.md, Review column).
    review: str = ""
    # "core" levels form the path from 1 to 30; "optional" lessons and "projects" sit
    # beside it (content/extras/) and never block progression. ``after`` is the core
    # level they build on (projects unlock when it is completed).
    kind: Literal["core", "optional", "project"] = "core"
    after: int = 0

    @property
    def display_title(self) -> str:
        if self.kind == "optional":
            return f"Optional lesson: {self.title}"
        if self.kind == "project":
            return f"Project: {self.title}"
        return f"Level {self.number}: {self.title}"

    def challenge(self, kind_or_id: str) -> Challenge:
        for ch in self.challenges:
            if ch.id == kind_or_id or ch.kind == kind_or_id:
                return ch
        raise KeyError(kind_or_id)


class Concept(_Strict):
    """One entry of the concept inventory (content/concepts.json)."""

    id: str
    name: str
    definition: str
    requires: list[str] = Field(default_factory=list)
    introduced: str
    reviewed: list[str] = Field(default_factory=list)
    misconceptions: list[str] = Field(default_factory=list)
    # Code features that show the concept is used (see tests/feature_scan.py).
    features: list[str] = Field(default_factory=list)
    mastery_evidence: str


class ConceptInventory(_Strict):
    about: str = ""
    # Features no level in the curriculum so far teaches.
    not_taught: list[str] = Field(default_factory=list)
    concepts: list[Concept] = Field(min_length=1)


class StartQuestion(_Strict):
    """One question of the starting-point check (content/start_check.json)."""

    # The level a learner may start at when this and every earlier question is right.
    opens: int = Field(ge=2, le=30)
    covers: str  # the levels the question stands for, in words
    predict: Predict


class StartCheck(_Strict):
    about: str = ""
    questions: list[StartQuestion] = Field(min_length=1)

    @model_validator(mode="after")
    def _forward_only(self) -> StartCheck:
        opens = [q.opens for q in self.questions]
        if opens != sorted(set(opens)):
            raise ValueError("start check questions must open later and later levels")
        return self
