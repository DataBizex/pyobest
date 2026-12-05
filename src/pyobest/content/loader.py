"""Load level JSON files."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pyobest.content.models import ConceptInventory, Level, StartCheck

LEVELS_DIR = Path(__file__).parent / "levels"
# Optional lessons and practical projects (they never join the core 1-to-30 path).
EXTRAS_DIR = Path(__file__).parent / "extras"
CONCEPTS_FILE = Path(__file__).parent / "concepts.json"
START_CHECK_FILE = Path(__file__).parent / "start_check.json"


def level_files() -> list[Path]:
    return sorted(LEVELS_DIR.glob("L*.json"))


def load_level_file(path: Path) -> Level:
    return Level.model_validate(json.loads(path.read_text(encoding="utf-8")))


@lru_cache(maxsize=48)
def load_level(level_id: str) -> Level:
    for folder in (LEVELS_DIR, EXTRAS_DIR):
        path = folder / f"{level_id}.json"
        if path.exists():
            return load_level_file(path)
    raise FileNotFoundError(f"No level called {level_id}")


def all_levels() -> list[Level]:
    """The core levels, in curriculum order."""
    return sorted((load_level_file(p) for p in level_files()), key=lambda lv: lv.number)


def extra_levels() -> list[Level]:
    """Optional lessons and projects, ordered by the core level they build on."""
    extras = [load_level_file(p) for p in sorted(EXTRAS_DIR.glob("*.json"))]
    return sorted(extras, key=lambda lv: (lv.after, lv.kind, lv.id))


def all_content() -> list[Level]:
    """Every playable unit: the core levels, then the optional lessons and projects."""
    return all_levels() + extra_levels()


def load_concepts() -> ConceptInventory:
    """The concept inventory: every concept, where it is introduced and reviewed."""
    data = json.loads(CONCEPTS_FILE.read_text(encoding="utf-8"))
    return ConceptInventory.model_validate(data)


def load_start_check() -> StartCheck:
    """The optional starting-point check for learners who know some Python already."""
    return StartCheck.model_validate(json.loads(START_CHECK_FILE.read_text(encoding="utf-8")))
