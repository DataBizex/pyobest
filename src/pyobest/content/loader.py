"""Load level JSON files."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pyobest.content.models import Level

LEVELS_DIR = Path(__file__).parent / "levels"


def level_files() -> list[Path]:
    return sorted(LEVELS_DIR.glob("L*.json"))


def load_level_file(path: Path) -> Level:
    return Level.model_validate(json.loads(path.read_text(encoding="utf-8")))


@lru_cache(maxsize=32)
def load_level(level_id: str) -> Level:
    path = LEVELS_DIR / f"{level_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"No level called {level_id}")
    return load_level_file(path)


def all_levels() -> list[Level]:
    return sorted((load_level_file(p) for p in level_files()), key=lambda lv: lv.number)
