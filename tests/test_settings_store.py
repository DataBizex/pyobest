from pyobest.data.progress import ProgressStore
from pyobest.data.settings import (
    AppSettings,
    load_settings,
    mark_onboarding_done,
    onboarding_done,
    save_settings,
)


def test_defaults_when_nothing_is_saved(tmp_path):
    store = ProgressStore(tmp_path / "p.db")
    s = load_settings(store)
    assert s == AppSettings()
    assert s.playtest_log is False  # opt-in only
    assert not onboarding_done(store)


def test_settings_persist_across_connections(tmp_path):
    path = tmp_path / "p.db"
    store = ProgressStore(path)
    save_settings(
        store,
        AppSettings(
            sound_on=False,
            volume=35,
            reduced_motion=True,
            replay_speed=2.0,
            text_size="large",
            playtest_log=True,
        ),
    )
    mark_onboarding_done(store)
    store.close()
    again = ProgressStore(path)
    s = load_settings(again)
    assert (s.sound_on, s.volume, s.reduced_motion, s.replay_speed) == (False, 35, True, 2.0)
    assert (s.text_size, s.playtest_log) == ("large", True)
    assert s.ui_point_size > AppSettings().ui_point_size
    assert onboarding_done(again)


def test_bad_values_fall_back_to_safe_ones(tmp_path):
    store = ProgressStore(tmp_path / "p.db")
    store.set_setting("setting.volume", 500)
    store.set_setting("setting.replay_speed", 7.0)
    store.set_setting("setting.text_size", "huge")
    s = load_settings(store)
    assert (s.volume, s.replay_speed, s.text_size) == (100, 1.0, "medium")


def test_reset_progress_keeps_nickname_and_settings(tmp_path):
    store = ProgressStore(tmp_path / "p.db")
    store.set_nickname("Ada")
    save_settings(store, AppSettings(volume=10))
    mark_onboarding_done(store)
    store.record_attempt("L01", "fill", True)
    store.record_level("L01", True, False, 100)
    store.reset_progress()
    assert store.total_xp() == 0 and store.attempt_count() == 0
    assert store.get_nickname() == "Ada"
    assert load_settings(store).volume == 10
    assert onboarding_done(store)
    # "Delete my data" still removes everything, settings included.
    store.delete_all()
    assert load_settings(store) == AppSettings() and not onboarding_done(store)
