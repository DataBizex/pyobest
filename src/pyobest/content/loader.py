"""Load level JSON files."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pyobest.content.models import ConceptInventory, Level

LEVELS_DIR = Path(__file__).parent / "levels"
CONCEPTS_FILE = Path(__file__).parent / "concepts.json"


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


def load_concepts() -> ConceptInventory:
    """The concept inventory: every concept, where it is introduced and reviewed."""
    data = json.loads(CONCEPTS_FILE.read_text(encoding="utf-8"))
    return ConceptInventory.model_validate(data)
