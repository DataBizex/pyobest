"""Settings screen: every setting is applied at once, saved, and survives a restart."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from pyobest.data.progress import ProgressStore
from pyobest.data.settings import AppSettings, load_settings
from pyobest.ui import fonts
from pyobest.ui.editor.code_editor import CodeEditor
from pyobest.ui.main_window import MainWindow

RUN_TIMEOUT = 20_000


@pytest.fixture
def db(tmp_path):
    return tmp_path / "progress.db"


@pytest.fixture
def window(qtbot, db):
    w = MainWindow(ProgressStore(db))
    qtbot.addWidget(w)
    w.show()
    yield w
    if w.level_screen is not None:
        w.level_screen.shutdown()
    # Later tests start from the default text size.
    w.apply_settings(AppSettings())


def idle(qtbot, screen):
    qtbot.waitUntil(lambda: not screen.runner.busy, timeout=RUN_TIMEOUT)


def test_settings_are_saved_and_loaded_again(qtbot, window, db):
    s = window.settings
    s.sound_on.setChecked(False)
    s.volume.setValue(30)
    s.reduced_motion.setChecked(True)
    s.replay_speed.setCurrentIndex(s.replay_speed.findData(2.0))
    s.text_size.setCurrentIndex(s.text_size.findData("large"))
    saved = load_settings(window.store)
    assert saved == AppSettings(
        sound_on=False, volume=30, reduced_motion=True, replay_speed=2.0, text_size="large"
    )
    assert "Saved" in s.status.text()
    window.store.close()

    again = MainWindow(ProgressStore(db))
    qtbot.addWidget(again)
    assert again.settings.volume.value() == 30
    assert not again.settings.sound_on.isChecked()
    assert again.settings.reduced_motion.isChecked()
    assert again.settings.text_size.currentData() == "large"
    assert again.settings.replay_speed.currentData() == 2.0


def test_sound_switch_and_volume_reach_the_audio_service(window):
    window.settings.volume.setValue(40)
    assert window.audio.channels["effects"].volume == pytest.approx(0.4)
    window.settings.sound_on.setChecked(False)
    assert not window.audio.channels["effects"].enabled
    assert not window.settings.volume.isEnabled()
    assert window.audio.play_effect("success") is False  # muted: nothing plays
    window.settings.sound_on.setChecked(True)
    assert window.audio.channels["effects"].enabled


@pytest.mark.parametrize("size", ["small", "medium", "large", "extra_large"])
def test_text_size_applies_without_restart(qtbot, window, size):
    screen = window.open_level("L09")
    window.settings.text_size.setCurrentIndex(window.settings.text_size.findData(size))
    expected = AppSettings(text_size=size)
    app = QApplication.instance()
    assert app.font().pointSize() == expected.ui_point_size
    assert fonts.code_size() == expected.code_point_size
    assert f"font-size: {expected.ui_point_size + 8}pt" in app.styleSheet()
    editors = [w for w in app.allWidgets() if isinstance(w, CodeEditor)]
    assert editors and all(e.font().pointSize() == expected.code_point_size for e in editors)
    assert screen.workspace.editor.font().pointSize() == expected.code_point_size
    # A level opened later uses the new size too.
    later = window.open_level("L01")
    assert later.workspace.editor.font().pointSize() == expected.code_point_size


def test_default_replay_speed_is_used_by_levels(window):
    window.settings.replay_speed.setCurrentIndex(window.settings.replay_speed.findData(0.5))
    screen = window.open_level("L09")
    assert screen.workspace.controls.speed.currentData() == 0.5
    assert screen.workspace.replay.speed == 0.5


def test_reset_progress_asks_first_and_cancel_keeps_everything(qtbot, window):
    window.store.record_level("L01", True, False, 100)
    window.refresh_marks()
    assert "Completed" in window.learn.status_text("L01")
    seen = {}

    def answer_dialog():
        box = QApplication.activeModalWidget()
        assert isinstance(box, QMessageBox)
        seen["buttons"] = sorted(b.text() for b in box.buttons())
        seen["default"] = box.defaultButton().text()
        seen["text"] = box.informativeText()
        box.defaultButton().click()  # the safe choice

    QTimer.singleShot(200, answer_dialog)
    window.settings.reset_btn.click()
    assert seen["buttons"] == ["Cancel", "Reset progress"]
    assert seen["default"] == "Cancel"
    assert "can not be undone" in seen["text"]
    assert window.store.total_xp() == 100
    assert "Nothing was changed" in window.settings.status.text()


def test_reset_progress_after_confirming(window, monkeypatch):
    window.store.set_nickname("Ada")
    window.store.record_attempt("L01", "fill", True)
    window.store.record_level("L01", True, False, 100)
    window.refresh_marks()
    assert "Completed" in window.learn.status_text("L01")
    monkeypatch.setattr(window.settings, "confirm_reset", lambda: True)
    window.settings.reset_btn.click()
    assert window.store.total_xp() == 0
    assert window.store.attempt_count() == 0
    assert window.store.get_nickname() == "Ada"
    assert window.learn.status_text("L01") == "○ Not yet"
    assert window.progress_page.summary.text().endswith("0 XP in total")


def play_level_reduced(qtbot, window, level_id):
    screen = window.open_level(level_id)
    ws = screen.workspace
    assert ws.reduced_motion
    for _ in screen.level.lesson_cards:
        screen.lesson.next_btn.click()
    screen.predict.choose(screen.level.predict.answer)
    screen.predict.continue_btn.click()
    screen.run_current()
    idle(qtbot, screen)
    assert ws.next_btn.isEnabled()
    ws.next_btn.click()
    for ch in screen.level.challenges:
        idle(qtbot, screen)
        # Text panel only: no stage, no animation, a note explains why.
        assert not ws.stage.isVisibleTo(ws) and not ws.vault.isVisibleTo(ws)
        assert ws.motion_off.isVisibleTo(ws)
        ws.editor.set_code(ch.solutions[0])
        screen.run_current()
        idle(qtbot, screen)
        assert screen.last_grade.passed, (level_id, ch.id)
        assert not ws.stage.animating
        assert not ws.replay.playing
        assert ws.replay.index == ws.replay.total  # straight to the final state
        if screen.level.scene == "conveyor_belt" or ws.variables.rowCount():
            assert ws.tabs.currentWidget() is ws.variables
        # Step and Back still move through the run in the text panel.
        if ws.replay.total:
            ws.controls.back_btn.click()
            assert ws.replay.index == ws.replay.total - 1
            ws.controls.step_btn.click()
            assert ws.replay.index == ws.replay.total
            assert not ws.stage.animating
        ws.next_btn.click()
    assert screen.phase == "real_python"
    screen.real_python.continue_btn.click()
    assert screen.phase == "result"
    assert window.store.level_status(level_id)["completed"] == 1


def test_reduced_motion_completes_level_1_and_level_9(qtbot, window):
    window.settings.reduced_motion.setChecked(True)
    play_level_reduced(qtbot, window, "L01")
    screen = window.level_screen
    screen.result_page.back_to_levels.emit()
    play_level_reduced(qtbot, window, "L09")
    # The final belt is exact in the text panel.
    rows = window.level_screen.workspace.variables.rows()
    assert any(r[0].lstrip("◆ ") == "crates" for r in rows)


def test_turning_reduced_motion_on_in_an_open_level(qtbot, window):
    screen = window.open_level("L09")
    screen.start_challenges()
    idle(qtbot, screen)
    assert screen.workspace.stage.isVisibleTo(screen.workspace)
    window.settings.reduced_motion.setChecked(True)
    assert not screen.workspace.stage.isVisibleTo(screen.workspace)
    assert screen.workspace.motion_off.isVisibleTo(screen.workspace)
    window.settings.reduced_motion.setChecked(False)
    assert screen.workspace.stage.isVisibleTo(screen.workspace)
