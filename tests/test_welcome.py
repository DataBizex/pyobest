"""First launch: a short welcome, an optional nickname, then Level 1. Shown only once."""

import pytest

from pyobest.data.progress import ProgressStore
from pyobest.data.settings import onboarding_done
from pyobest.ui.main_window import MainWindow
from pyobest.ui.screens.welcome_screen import CARDS


@pytest.fixture
def db(tmp_path):
    return tmp_path / "progress.db"


def make_window(qtbot, db):
    w = MainWindow(ProgressStore(db))
    qtbot.addWidget(w)
    w.show()
    return w


def close(w):
    if w.level_screen is not None:
        w.level_screen.shutdown()
    w.store.close()


def test_first_launch_shows_a_short_welcome(qtbot, db):
    w = make_window(qtbot, db)
    assert w.pages.currentWidget() is w.welcome
    assert 2 <= len(CARDS) <= 3
    assert w.welcome.skip_btn.isVisible()
    assert not w.welcome.nickname.isVisible()  # only on the last card
    close(w)


def test_finishing_saves_the_nickname_and_opens_level_1(qtbot, db):
    w = make_window(qtbot, db)
    for _ in range(len(CARDS) - 1):
        w.welcome.next_btn.click()
    assert w.welcome.nickname.isVisible()
    assert w.welcome.next_btn.text().startswith("Start Level 1")
    w.welcome.nickname.setText("  Ada  ")
    w.welcome.next_btn.click()
    assert w.level_screen is not None and w.level_screen.level.id == "L01"
    assert w.store.get_nickname() == "Ada"
    assert onboarding_done(w.store)
    close(w)
    # Never shown again.
    again = make_window(qtbot, db)
    assert again.pages.currentWidget() is not again.welcome
    assert again.nav_buttons["home"].isChecked()
    close(again)


def test_nickname_is_optional(qtbot, db):
    w = make_window(qtbot, db)
    for _ in range(len(CARDS)):
        w.welcome.next_btn.click()
    assert w.level_screen is not None and w.level_screen.level.id == "L01"
    assert w.store.get_nickname() is None
    close(w)


def test_skip_goes_home_and_counts_as_done(qtbot, db):
    w = make_window(qtbot, db)
    w.welcome.next_btn.click()
    w.welcome.skip_btn.click()
    assert w.pages.currentWidget() is w.home
    assert w.level_screen is None
    assert onboarding_done(w.store)
    close(w)
    again = make_window(qtbot, db)
    assert again.pages.currentWidget() is again.home
    close(again)


def test_back_button_and_delete_my_data_brings_it_back(qtbot, db):
    w = make_window(qtbot, db)
    w.welcome.next_btn.click()
    w.welcome.back_btn.click()
    assert w.welcome.index == 0 and not w.welcome.back_btn.isEnabled()
    w.welcome.skip_btn.click()
    w.store.delete_all()  # "Delete my data" removes the flag too
    close(w)
    again = make_window(qtbot, db)
    assert again.pages.currentWidget() is again.welcome
    close(again)
