"""App settings, stored as key/value rows in the local SQLite store (no Qt here)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from typing import Any

from pyobest.data.progress import ProgressStore

TEXT_SIZES: dict[str, tuple[int, int]] = {
    # name: (interface point size, editor point size)
    "small": (9, 11),
    "medium": (10, 12),
    "large": (12, 14),
    "extra_large": (14, 17),
}
TEXT_SIZE_LABELS = {
    "small": "Small",
    "medium": "Medium",
    "large": "Large",
    "extra_large": "Extra large",
}
REPLAY_SPEEDS = (0.5, 1.0, 1.5, 2.0, 3.0)

ONBOARDING_KEY = "onboarding_done"
# The level the optional starting-point check unlocked (1 when skipped).
START_LEVEL_KEY = "start_level"
PREFIX = "setting."


@dataclass
class AppSettings:
    sound_on: bool = True
    volume: int = 70  # 0-100, sound effects
    reduced_motion: bool = False
    replay_speed: float = 1.0
    text_size: str = "medium"
    playtest_log: bool = False  # opt-in, off by default
    # Skip the replay animation and show the final state and output at once.
    instant_results: bool = False

    def normalized(self) -> AppSettings:
        return AppSettings(
            sound_on=bool(self.sound_on),
            volume=max(0, min(100, int(self.volume))),
            reduced_motion=bool(self.reduced_motion),
            replay_speed=self.replay_speed if self.replay_speed in REPLAY_SPEEDS else 1.0,
            text_size=self.text_size if self.text_size in TEXT_SIZES else "medium",
            playtest_log=bool(self.playtest_log),
            instant_results=bool(self.instant_results),
        )

    @property
    def ui_point_size(self) -> int:
        return TEXT_SIZES[self.text_size][0]

    @property
    def code_point_size(self) -> int:
        return TEXT_SIZES[self.text_size][1]


def load_settings(store: ProgressStore) -> AppSettings:
    defaults = AppSettings()
    values: dict[str, Any] = {}
    for f in fields(AppSettings):
        values[f.name] = store.get_setting(PREFIX + f.name, getattr(defaults, f.name))
    try:
        return AppSettings(**values).normalized()
    except (TypeError, ValueError):
        return defaults


def save_settings(store: ProgressStore, settings: AppSettings) -> None:
    for key, value in asdict(settings.normalized()).items():
        store.set_setting(PREFIX + key, value)


def onboarding_done(store: ProgressStore) -> bool:
    return bool(store.get_setting(ONBOARDING_KEY, False))


def mark_onboarding_done(store: ProgressStore) -> None:
    store.set_setting(ONBOARDING_KEY, True)


def start_level(store: ProgressStore) -> int:
    """Where the starting-point check put the learner (1 if it was skipped)."""
    try:
        return max(1, int(store.get_setting(START_LEVEL_KEY, 1)))
    except (TypeError, ValueError):
        return 1


def set_start_level(store: ProgressStore, number: int) -> None:
    """Only ever moves forward: nothing that was opened is locked again."""
    store.set_setting(START_LEVEL_KEY, max(start_level(store), int(number)))
