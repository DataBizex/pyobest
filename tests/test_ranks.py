"""Ranks from progress, Pixel's forms and the rank-up celebration."""

from __future__ import annotations

import pytest
from PySide6.QtGui import QImage, QPainter

from pyobest.content.loader import all_levels
from pyobest.data.progress import ProgressStore
from pyobest.data.settings import AppSettings
from pyobest.services.ranks import RANK_SEEN_KEY, RANKS, next_rank, progress_line, rank_for
from pyobest.ui.main_window import MainWindow
from pyobest.ui.widgets.pixel import MAX_FORM, PixelWidget
from pyobest.ui.widgets.rank_up import RankUpDialog


def test_ranks_follow_the_boss_levels():
    assert [r.levels for r in RANKS] == [0, 5, 10, 15, 20, 25, 30]
    assert [r.index for r in RANKS] == list(range(len(RANKS)))
    assert len({r.title for r in RANKS}) == len(RANKS)
    bosses = sorted(lv.number for lv in all_levels() if lv.boss)
    assert [r.levels for r in RANKS[1:]] == bosses
    assert rank_for(0).title == "New Bot"
    assert rank_for(4) == RANKS[0] and rank_for(5) == RANKS[1]
    assert rank_for(29) == RANKS[5] and rank_for(30) == RANKS[6]
    assert next_rank(RANKS[-1]) is None
    assert progress_line(4) == "1 more level to Apprentice."
    assert progress_line(10) == "5 more levels to Data Keeper."
    assert progress_line(30).startswith("Top rank reached")


def _render(form: int) -> QImage:
    image = QImage(100, 100, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    PixelWidget.draw(painter, form)
    painter.end()
    return image


def test_every_rank_has_its_own_pixel_form(qtbot):
    assert len(RANKS) - 1 == MAX_FORM
    images = [_render(form) for form in range(MAX_FORM + 1)]
    for a, b in zip(images, images[1:]):
        assert a != b  # each rank adds something visible
    widget = PixelWidget(99)
    qtbot.addWidget(widget)
    assert widget.form == MAX_FORM
    assert "form 7 of 7" in widget.accessibleName()


@pytest.fixture
def window(qtbot, tmp_path):
    w = MainWindow(ProgressStore(tmp_path / "progress.db"))
    qtbot.addWidget(w)
    w.show()
    yield w
    if w.level_screen is not None:
        w.level_screen.shutdown()


def _complete(window, count):
    for level in all_levels()[:count]:
        window.store.record_level(level.id, True, False, 100)


def test_rank_shows_on_home_and_progress(window):
    _complete(window, 6)
    window.navigate("home")
    assert window.home.rank_title.text() == "★ Apprentice"
    assert window.home.pixel.form == 1
    assert "6 of 30 levels completed" in window.home.rank_progress.text()
    window.navigate("progress")
    assert window.progress_page.rank.text().startswith("Rank: ★ Apprentice")
    assert window.progress_page.pixel.form == 1


def test_new_rank_is_celebrated_once(qtbot, window, monkeypatch):
    sounds = []
    monkeypatch.setattr(window.audio, "play_effect", sounds.append)
    assert window.store.get_setting(RANK_SEEN_KEY) == 0
    assert window.check_rank() is None
    _complete(window, 5)
    dialog = window.check_rank()
    assert isinstance(dialog, RankUpDialog) and dialog.isVisible()
    assert not dialog.isModal()  # never blocks a lesson
    assert dialog.title.text() == "Your new rank: Apprentice"
    assert dialog.pixel.form == 1
    assert sounds == ["rank_up"]
    dialog.continue_btn.click()  # skippable at once
    assert not dialog.isVisible()
    assert window.check_rank() is None  # not twice
    assert window.store.get_setting(RANK_SEEN_KEY) == 1


def test_existing_progress_is_not_celebrated_on_first_launch(qtbot, tmp_path):
    store = ProgressStore(tmp_path / "old.db")
    for level in all_levels()[:12]:
        store.record_level(level.id, True, False, 100)
    w = MainWindow(store)
    qtbot.addWidget(w)
    assert store.get_setting(RANK_SEEN_KEY) == 2
    assert w.check_rank() is None


def test_celebration_respects_reduced_motion(qtbot):
    calm = RankUpDialog(RANKS[2], reduced_motion=True)
    qtbot.addWidget(calm)
    assert calm.animation is None
    moving = RankUpDialog(RANKS[2], reduced_motion=False)
    qtbot.addWidget(moving)
    moving.show()
    assert moving.animation is not None
    qtbot.waitUntil(lambda: moving.pixel.scale == pytest.approx(1.0), timeout=3000)


def test_reaching_a_rank_by_playing_shows_the_celebration_after_the_result(qtbot, window):
    _complete(window, 4)
    window.settings_data = AppSettings(reduced_motion=True)
    screen = window.open_level(all_levels()[4].id)  # Level 5, the first boss
    screen.session.phase = "result"
    for state in screen.session.challenges.values():
        state.passed = True
    screen.progress.emit(screen.session)
    assert window.rank_dialog is not None and window.rank_dialog.isVisible()
    assert window.rank_dialog.animation is None
    assert window.home.rank_title.text() == "★ Apprentice"
