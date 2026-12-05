"""Instant results, the sound pass and the prediction made before the replay."""

from __future__ import annotations

import re
import wave
from pathlib import Path

import pytest

from pyobest.audio.service import EFFECTS, AudioService
from pyobest.content.loader import all_content
from pyobest.data.progress import ProgressStore
from pyobest.data.settings import AppSettings, load_settings, save_settings
from pyobest.ui.main_window import MainWindow
from pyobest.ui.screens.level_pages import prediction_message

RUN_TIMEOUT = 20_000
SRC = Path(__file__).resolve().parents[1] / "src" / "pyobest"


@pytest.fixture
def window(qtbot, tmp_path):
    w = MainWindow(ProgressStore(tmp_path / "progress.db"))
    qtbot.addWidget(w)
    w.show()
    yield w
    if w.level_screen is not None:
        w.level_screen.shutdown()


def wait_idle(qtbot, screen):
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)


def to_first_challenge(qtbot, screen):
    for _ in screen.level.lesson_cards:
        screen.lesson.next_btn.click()
    screen.predict.choose(screen.level.predict.answer)
    screen.predict.continue_btn.click()
    screen.run_current()
    wait_idle(qtbot, screen)
    screen.workspace.next_btn.click()
    wait_idle(qtbot, screen)


# ----- instant results ---------------------------------------------------------------------
def test_instant_results_setting_is_saved(tmp_path):
    store = ProgressStore(tmp_path / "p.db")
    assert load_settings(store).instant_results is False
    save_settings(store, AppSettings(instant_results=True))
    assert load_settings(store).instant_results is True
    store.close()


def test_instant_result_skips_the_animation_and_keeps_the_replay(qtbot, window):
    window.settings.instant_results.setChecked(True)  # Settings preset
    assert window.settings_data.instant_results
    screen = window.open_level("L09")
    ws = screen.workspace
    assert ws.instant.isChecked()
    to_first_challenge(qtbot, screen)
    ws.editor.set_code(screen.current_challenge.solutions[0])
    screen.run_current()
    wait_idle(qtbot, screen)
    replay = ws.replay
    assert replay.total > 1
    assert replay.index == replay.total and not replay.playing  # final state at once
    assert ws.stage.isVisible()  # the stage stays, unlike reduced motion
    assert ws.output.toPlainText()
    replay.step_back()  # the replay is still there
    assert replay.index == replay.total - 1
    replay.play()
    assert replay.playing
    replay.pause()


def test_instant_result_is_a_per_run_choice(qtbot, window):
    screen = window.open_level("L09")
    ws = screen.workspace
    assert not ws.instant.isChecked()
    to_first_challenge(qtbot, screen)
    ws.instant.setChecked(True)  # this run only; the setting stays off
    ws.editor.set_code(screen.current_challenge.solutions[0])
    screen.run_current()
    wait_idle(qtbot, screen)
    assert ws.replay.index == ws.replay.total
    assert window.settings_data.instant_results is False
    ws.instant.setChecked(False)
    screen.run_current()
    wait_idle(qtbot, screen)
    assert ws.replay.playing or ws.replay.index < ws.replay.total
    ws.replay.pause()


# ----- sounds ------------------------------------------------------------------------------
def test_every_key_event_has_a_generated_sound():
    for event in ("run", "success", "error", "hint", "level_complete", "rank_up", "review_done"):
        assert event in EFFECTS
    audio = AudioService()
    for name in EFFECTS:
        path = audio.find(name)
        assert path is not None, name
        with wave.open(str(path)) as wav:
            seconds = wav.getnframes() / wav.getframerate()
        assert 0.02 <= seconds <= 1.0, name  # short effects only


def test_every_sound_the_code_plays_exists():
    used = set()
    for path in SRC.rglob("*.py"):
        used |= set(re.findall(r'play_effect\("([a-z_]+)"\)', path.read_text(encoding="utf-8")))
    assert used and used <= set(EFFECTS), used - set(EFFECTS)


def test_missing_or_broken_audio_never_blocks(tmp_path, monkeypatch):
    (tmp_path / "success.wav").write_bytes(b"not a wave file")
    audio = AudioService(sounds_dir=tmp_path)
    for name in EFFECTS:
        audio.play_effect(name)  # never raises
    import PySide6.QtMultimedia as qm

    def broken(*_a, **_k):
        raise RuntimeError("no audio device")

    monkeypatch.setattr(qm, "QSoundEffect", broken)
    assert AudioService().play_effect("success") is False


def test_sound_follows_the_settings_volume_and_mute(window):
    window.change_settings(AppSettings(sound_on=True, volume=30))
    assert window.audio.channels["effects"].volume == pytest.approx(0.3)
    window.change_settings(AppSettings(sound_on=False, volume=30))
    assert window.audio.play_effect("success") is False


def test_level_complete_sound_only_for_a_completed_level(window, monkeypatch):
    screen = window.open_level("L02")
    sounds = []
    monkeypatch.setattr(screen.audio, "play_effect", sounds.append)
    screen.show_result()
    assert "level_complete" not in sounds
    for state in screen.session.challenges.values():
        state.passed = True
    screen.show_result()
    assert sounds[-1] == "level_complete"


# ----- prediction before the replay ----------------------------------------------------------
def test_every_unit_asks_for_a_prediction_before_the_replay(qtbot, tmp_path):
    w = MainWindow(ProgressStore(tmp_path / "p.db"))
    qtbot.addWidget(w)
    for level in all_content():
        screen = w.open_level(level.id)
        for _ in level.lesson_cards:
            screen.lesson.next_btn.click()
        assert screen.phase == "predict", level.id
        assert not screen.predict.continue_btn.isEnabled(), level.id  # no replay first
        for choice in range(len(level.predict.options)):
            status, text = prediction_message(level.predict, choice)
            assert f"You predicted {chr(65 + choice)}" in text
            assert status == ("success" if choice == level.predict.answer else "warning")
            assert level.predict.options[level.predict.answer] in text
    w.close_level()


def test_prediction_is_saved_and_compared_after_the_replay(qtbot, window, monkeypatch):
    screen = window.open_level("L07")
    sounds = []
    monkeypatch.setattr(screen.audio, "play_effect", sounds.append)
    for _ in screen.level.lesson_cards:
        screen.lesson.next_btn.click()
    wrong = 0 if screen.level.predict.answer else 1
    screen.predict.choose(wrong)
    saved = window.store.predictions("L07")
    assert [(p["choice"], p["correct"]) for p in saved] == [(wrong, 0)]
    assert "The run shows" not in screen.predict.feedback.text()  # not revealed yet
    screen.predict.continue_btn.click()
    screen.run_current()
    wait_idle(qtbot, screen)
    feedback = screen.workspace.feedback
    assert feedback.status == "warning"  # kind, never "Problem"
    assert f"You predicted {chr(65 + wrong)}" in feedback.text()
    assert "The run shows" in feedback.text()
    assert sounds[-1] == "almost"
    screen.workspace.replay.pause()
    assert window.store.export_data()["predictions"][0]["level_id"] == "L07"
