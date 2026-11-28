"""Keyboard use and accessibility basics."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from pyobest.core import theme
from pyobest.data.progress import ProgressStore
from pyobest.data.settings import mark_onboarding_done
from pyobest.ui.main_window import MainWindow
from pyobest.ui.shortcuts import GENERAL_SHORTCUTS, WORKSPACE_SHORTCUTS

RUN_TIMEOUT = 20_000
CTRL = Qt.KeyboardModifier.ControlModifier
ALT = Qt.KeyboardModifier.AltModifier
SHIFT = Qt.KeyboardModifier.ShiftModifier


@pytest.fixture
def window(qtbot, tmp_path):
    store = ProgressStore(tmp_path / "progress.db")
    mark_onboarding_done(store)
    w = MainWindow(store)
    qtbot.addWidget(w)
    w.show()
    w.activateWindow()
    qtbot.waitUntil(lambda: QApplication.activeWindow() is w, timeout=5000)
    yield w
    if w.level_screen is not None:
        w.level_screen.shutdown()
    if w.help_dialog is not None:
        w.help_dialog.close()


@pytest.fixture
def screen(qtbot, window):
    s = window.open_level("L09")
    s.start_challenges()
    qtbot.waitUntil(lambda: not s.runner.busy, timeout=RUN_TIMEOUT)
    s.workspace.editor.setFocus()
    return s


def idle(qtbot, s):
    qtbot.waitUntil(lambda: not s.runner.busy, timeout=RUN_TIMEOUT)


def test_ctrl_enter_and_f5_run_the_code(qtbot, screen):
    screen.workspace.editor.set_code('crates.remove("junk")\ncrates.pop()\n')
    QTest.keyClick(screen.workspace.editor, Qt.Key.Key_Return, CTRL)
    assert screen.runner.busy
    idle(qtbot, screen)
    assert screen.last_grade.passed
    screen.workspace.feedback.clear_status()
    QTest.keyClick(screen.workspace.editor, Qt.Key.Key_F5)
    assert screen.runner.busy
    idle(qtbot, screen)
    assert screen.workspace.feedback.status == "success"


def test_replay_shortcuts_step_and_go_back(qtbot, screen):
    ws = screen.workspace
    ws.editor.set_code('crates.remove("junk")\ncrates.pop()\n')
    screen.run_current()
    idle(qtbot, screen)
    ws.replay.pause()
    ws.replay.index = 0
    ws.replay._show_instant()
    ws.run_btn.setFocus()  # works wherever the focus is in the window
    QTest.keyClick(ws.run_btn, Qt.Key.Key_Right, ALT)
    assert ws.replay.index == 1
    QTest.keyClick(ws.run_btn, Qt.Key.Key_Left, ALT)
    assert ws.replay.index == 0
    QTest.keyClick(ws.run_btn, Qt.Key.Key_P, ALT)
    assert ws.replay.playing
    QTest.keyClick(ws.run_btn, Qt.Key.Key_P, ALT)
    assert not ws.replay.playing


def test_hint_and_next_challenge_shortcuts(qtbot, screen):
    ws = screen.workspace
    QTest.keyClick(ws.editor, Qt.Key.Key_H, CTRL)
    assert screen.session.current.hint_level == 1
    assert ws.hint_box.isVisibleTo(ws)
    # Next is locked until the challenge passes.
    QTest.keyClick(ws.editor, Qt.Key.Key_Return, CTRL | SHIFT)
    assert screen.session.challenge_index == 0
    assert not screen.runner.busy  # and it did not run the code either
    ws.editor.set_code('crates.remove("junk")\ncrates.pop()\n')
    screen.run_current()
    idle(qtbot, screen)
    QTest.keyClick(ws.editor, Qt.Key.Key_Return, CTRL | SHIFT)
    assert screen.session.challenge_index == 1


def test_f1_and_question_mark_open_the_shortcut_list(qtbot, window, screen):
    QTest.keyClick(screen.workspace.run_btn, Qt.Key.Key_F1)
    dialog = window.help_dialog
    assert dialog is not None and dialog.isVisible()
    texts = " ".join(t for row in dialog.rows() for t in row)
    for sc in WORKSPACE_SHORTCUTS + GENERAL_SHORTCUTS:
        assert sc.text in texts
    assert "Ctrl+Enter" in texts
    dialog.close()
    # "?" on a button opens the list ...
    QTest.keyClicks(screen.workspace.run_btn, "?")
    assert dialog.isVisible()
    dialog.close()
    # ... but in the editor it is just a character.
    screen.workspace.editor.set_code("")
    screen.workspace.editor.setFocus()
    QTest.keyClicks(screen.workspace.editor, "?")
    assert screen.workspace.editor.code() == "?"
    assert not dialog.isVisible()


def test_help_button_in_the_nav_bar(window):
    window.help_btn.click()
    assert window.help_dialog.isVisible()


def test_ctrl_tab_leaves_the_editor_and_tab_order_is_logical(qtbot, screen):
    ws = screen.workspace
    ws.editor.setFocus()
    QTest.keyClick(ws.editor, Qt.Key.Key_Tab)  # plain Tab indents
    assert ws.editor.code().startswith("    ")
    QTest.keyClick(ws.editor, Qt.Key.Key_Tab, CTRL)
    assert QApplication.focusWidget() is ws.run_btn
    order = [ws.run_btn, ws.hint_btn, ws.reset_btn, ws.next_btn, ws.controls.back_btn]
    for first, second in zip(order, order[1:]):
        nxt = first.nextInFocusChain()
        while (
            not nxt.isVisible()
            or not nxt.isEnabled()
            or nxt.focusPolicy() == Qt.FocusPolicy.NoFocus
        ):
            nxt = nxt.nextInFocusChain()
        if first is ws.reset_btn and not ws.next_btn.isEnabled():
            continue  # a disabled button is skipped, which is correct
        assert nxt is second, (first.text(), nxt)


def test_focus_ring_is_in_the_style_sheet():
    css = theme.stylesheet()
    for selector in (
        "QPushButton:focus",
        "QPushButton#Primary:focus",
        "QPushButton#NavButton:focus",
        "QComboBox:focus",
        "QLineEdit:focus",
        "QCheckBox:focus",
        "QPlainTextEdit:focus",
    ):
        assert selector in css
    assert f"border: 2px solid {theme.FOCUS}" in css


def test_status_is_never_shown_by_color_alone(qtbot, screen):
    ws = screen.workspace
    for status, (_color, icon, word) in theme.STATUS.items():
        ws.feedback.show_status(status, "message")
        assert ws.feedback.text().startswith(f"{icon}  {word}:")
    ws.editor.set_code("crates.pop(\n")
    screen.run_current()
    idle(qtbot, screen)
    assert ws.feedback.text().startswith("✖  Problem:")
    ws.editor.set_code('crates.remove("junk")\ncrates.pop()\n')
    screen.run_current()
    idle(qtbot, screen)
    assert ws.feedback.text().startswith("✔  Passed:")
    # Result rows carry a mark and a word, not just a color.
    screen.show_result()
    rows = [
        screen.result_page.inner.itemAt(i).widget()
        for i in range(screen.result_page.inner.count())
        if screen.result_page.inner.itemAt(i).widget() is not None
    ]
    texts = [w.text() for w in rows if isinstance(w, QLabel)]
    assert any(t.startswith("✔ Passed") for t in texts)
    assert any(t.startswith("✖ Not passed yet") for t in texts)


def test_opening_a_page_moves_focus_into_it(window):
    for key in ("home", "learn", "progress", "settings"):
        window.navigate(key)
        focused = QApplication.focusWidget()
        assert focused is not None
        assert window.pages.currentWidget().isAncestorOf(focused), (key, focused)
    assert not any(b.hasFocus() for b in window.nav_buttons.values())
