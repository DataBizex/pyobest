from pyobest.core import theme


def test_theme_has_no_beige_or_brown():
    assert theme.BG == "#14122B"
    assert theme.PANEL in theme.stylesheet()


def test_window_title(qtbot):
    from pyobest.ui.main_window import MainWindow

    w = MainWindow()
    qtbot.addWidget(w)
    assert w.windowTitle() == "Pyobest"
