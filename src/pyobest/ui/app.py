"""Qt application bootstrap."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from pyobest.core import theme
from pyobest.ui.fonts import ui_font


def create_app(argv: list[str] | None = None) -> QApplication:
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        app = QApplication([sys.argv[0], *(argv or [])])
    app.setApplicationName("Pyobest")
    app.setFont(ui_font())
    app.setStyleSheet(theme.stylesheet())
    return app


def run_app(argv: list[str] | None = None) -> int:
    from pyobest.ui.main_window import MainWindow

    app = create_app(argv)
    window = MainWindow()
    window.show()
    return app.exec()
