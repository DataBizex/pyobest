from pyobest.audio.service import EFFECTS, AudioService


def test_missing_files_never_raise(tmp_path):
    audio = AudioService(sounds_dir=tmp_path)
    assert audio.play_effect("success") is False
    assert audio.play_music("theme") is False
    assert audio.play_narration("intro") is False


def test_narration_channel_is_reserved_and_hidden():
    audio = AudioService()
    assert "narration" in audio.channels
    assert audio.channels["narration"].hidden
    assert not audio.channels["narration"].enabled
    assert "narration" not in [c.name for c in audio.visible_channels()]
    assert audio.play_narration("success") is False


def test_placeholder_effects_exist():
    audio = AudioService()
    for name in EFFECTS:
        assert audio.find(name) is not None, name


def test_volume_is_clamped():
    audio = AudioService()
    audio.set_volume("effects", 3)
    assert audio.channels["effects"].volume == 1.0
    audio.set_enabled("effects", False)
    assert audio.play_effect("success") is False
