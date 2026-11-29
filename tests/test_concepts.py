"""The concept inventory (content/concepts.json) agrees with itself and with the levels."""

from __future__ import annotations

from feature_scan import features
from pyobest.content.loader import all_content, all_levels, extra_levels, load_concepts

# A level's Review topic (docs/curriculum.md) and the concepts that reviewing it covers.
REVIEW_TOPICS = {
    "Math": ["NUM.ARITH"],
    "f-strings": ["STR.FSTRING"],
    "List methods": ["LIST.APPEND"],
    "for loops": ["LOOP.FOR"],
    "Lists": ["LIST.CREATE"],
    "Loops + if": ["LOOP.FOR", "FLOW.IF"],
    "Dicts": ["DICT.CREATE_READ"],
    "Loops": ["LOOP.FOR"],
    "Tuples": ["TUPLE.RECORD"],
    "Functions": ["FUNC.DEF"],
    "Comprehensions": ["COMP.LIST"],
    "if/else": ["FLOW.IF"],
    "Everything": ["FUNC.DEF", "LOOP.FOR", "DICT.CREATE_READ", "OOP.CLASS"],
}


def _number(level_id: str) -> float:
    """Core levels by number; an optional lesson sits just after the level it builds on."""
    if level_id.startswith("L"):
        return int(level_id[1:])
    extra = next(lv for lv in extra_levels() if lv.id == level_id)
    return extra.after + 0.5


def _level_code(level) -> list[str]:
    code = [card.code for card in level.lesson_cards] + [level.predict.setup, level.predict.code]
    for ch in level.challenges:
        code += [ch.setup, ch.starter, ch.hints.partial, ch.hints.solution, *ch.solutions]
    return code


def test_inventory_is_consistent():
    inventory = load_concepts()
    concepts = {c.id: c for c in inventory.concepts}
    assert len(concepts) == len(inventory.concepts), "concept ids must be unique"
    built = {lv.number for lv in all_levels()} | {_number(lv.id) for lv in extra_levels()}
    seen_features: dict[str, str] = {}
    for c in inventory.concepts:
        intro = _number(c.introduced)
        assert intro in built, (c.id, c.introduced)
        for req in c.requires:
            assert req in concepts, (c.id, req)
            assert _number(concepts[req].introduced) <= intro, (c.id, req)
        assert len(set(c.reviewed)) == len(c.reviewed), c.id
        for rev in c.reviewed:
            assert _number(rev) > intro, (c.id, rev)
            assert _number(rev) in built, (c.id, rev)
        for f in c.features:
            assert f not in seen_features, f"{f} is in {seen_features.get(f)} and {c.id}"
            seen_features[f] = c.id
        assert c.definition and c.mastery_evidence, c.id
    assert not set(inventory.not_taught) & set(seen_features)


def test_every_level_introduces_at_least_one_concept():
    introduced = {_number(c.introduced) for c in load_concepts().concepts}
    for level in all_levels():
        assert level.number in introduced, level.id


def test_review_topics_are_recorded_as_reviews():
    concepts = {c.id: c for c in load_concepts().concepts}
    for level in all_levels():
        if not level.review:
            continue
        assert level.review in REVIEW_TOPICS, (level.id, level.review)
        for cid in REVIEW_TOPICS[level.review]:
            assert level.id in concepts[cid].reviewed, (level.id, cid)


def test_concepts_really_appear_where_they_are_introduced():
    levels = {lv.id: lv for lv in all_content()}
    for c in load_concepts().concepts:
        if not c.features:
            continue
        used = set().union(*(features(code) for code in _level_code(levels[c.introduced])))
        assert used & set(c.features), (c.id, c.introduced, c.features)


def test_curriculum_table_matches_the_inventory():
    import subprocess
    import sys
    from pathlib import Path

    tool = Path(__file__).resolve().parents[1] / "tools" / "concept_table.py"
    out = subprocess.run([sys.executable, str(tool), "--check"], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout
