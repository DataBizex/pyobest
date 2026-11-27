import json

from pyobest.data.progress import ProgressStore


def test_profile_and_levels(tmp_path):
    store = ProgressStore(tmp_path / "p.db")
    assert store.get_nickname() is None
    store.set_nickname("  Ada  ")
    assert store.get_nickname() == "Ada"
    store.set_nickname("")
    assert store.get_nickname() == "Player"

    store.record_attempt("L09", "fill", False)
    store.record_attempt("L09", "fill", True, hint_level=1)
    assert store.attempt_count("L09") == 2

    store.record_level("L09", completed=True, solution_viewed=True, xp=90)
    status = store.level_status("L09")
    assert status["completed"] == 1 and status["solution_viewed"] == 1
    # A later incomplete session never removes the completion.
    store.record_level("L09", completed=False, solution_viewed=False, xp=10)
    assert store.level_status("L09")["completed"] == 1
    # A later clean completion clears the mark.
    store.record_level("L09", completed=True, solution_viewed=False, xp=60)
    status = store.level_status("L09")
    assert status["solution_viewed"] == 0 and status["best_xp"] == 90
    assert store.total_xp() == 90
    store.close()


def test_export_and_delete(tmp_path):
    store = ProgressStore(tmp_path / "p.db")
    store.set_nickname("Pixel fan")
    store.record_attempt("L09", "fix", True)
    out = store.export_json(tmp_path / "export.json")
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["nickname"] == "Pixel fan"
    assert len(data["attempts"]) == 1
    store.delete_all()
    assert store.get_nickname() is None
    assert store.attempt_count() == 0
    assert store.all_levels() == []
    store.close()


def test_data_dir_override(tmp_path, monkeypatch):
    monkeypatch.setenv("PYOBEST_DATA_DIR", str(tmp_path / "x"))
    store = ProgressStore()
    assert store.path.parent == tmp_path / "x"
    store.close()
