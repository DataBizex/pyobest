"""About dialog. The version comes from pyobest.__version__ (the single source)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QVBoxLayout, QWidget

from pyobest import __version__
from pyobest.ui.widgets.common import button, label

APP_NAME = "Pyobest"


class AboutDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"About {APP_NAME}")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        self.name = label(APP_NAME, "Title")
        self.version = label(f"Version {__version__}")
        layout.addWidget(self.name)
        layout.addWidget(self.version)
        layout.addWidget(
            label(
                "A desktop game that teaches Python through real code and visual replays. "
                "Your code runs in isolated execution for learning exercises, in a separate "
                "process with time, memory and output limits.",
                "Muted",
            )
        )
        layout.addWidget(label("License: MIT. Your progress stays on this computer.", "Muted"))
        close = button("Close", primary=True)
        close.setDefault(True)
        close.clicked.connect(self.accept)
        layout.addWidget(close, 0, Qt.AlignmentFlag.AlignRight)
