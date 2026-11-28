"""Qt application bootstrap."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from pyobest.core import theme
from pyobest.ui import fonts
from pyobest.ui.fonts import ui_font


def create_app(argv: list[str] | None = None) -> QApplication:
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        app = QApplication([sys.argv[0], *(argv or [])])
    app.setApplicationName("Pyobest")
    app.setFont(ui_font())
    app.setStyleSheet(theme.stylesheet())
    return app


def apply_text_size(ui_pt: int, code_pt: int) -> None:
    """Change the interface and editor text size at once, without a restart."""
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        return
    fonts.set_sizes(ui_pt, code_pt)
    app.setFont(ui_font())
    app.setStyleSheet(theme.stylesheet(ui_pt))
    for widget in app.allWidgets():
        refresh = getattr(widget, "apply_text_size", None)
        if callable(refresh):
            refresh()


def run_app(argv: list[str] | None = None) -> int:
    from pyobest.services.applog import install_qt_message_handler, setup_logging
    from pyobest.ui.main_window import MainWindow

    setup_logging()
    app = create_app(argv)
    install_qt_message_handler()
    window = MainWindow()
    window.show()
    return app.exec()
