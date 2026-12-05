"""Settings: sound, motion, replay speed, text size, data. Every change is saved at once."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QMessageBox,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from pyobest import __version__
from pyobest.data.progress import default_data_dir
from pyobest.data.settings import REPLAY_SPEEDS, TEXT_SIZE_LABELS, TEXT_SIZES, AppSettings
from pyobest.services.playtest import export_logs
from pyobest.ui.about import AboutDialog
from pyobest.ui.widgets.common import button, label, panel


def _section(title: str, text: str = "") -> tuple[QWidget, QVBoxLayout]:
    box = panel()
    layout = QVBoxLayout(box)
    layout.setContentsMargins(18, 14, 18, 14)
    layout.addWidget(label(title, "Heading"))
    if text:
        layout.addWidget(label(text, "Muted"))
    return box, layout


class SettingsScreen(QWidget):
    changed = Signal(object)  # AppSettings
    reset_progress = Signal()

    def __init__(
        self,
        settings: AppSettings,
        data_dir: Path | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.settings = settings
        self.data_dir = data_dir or default_data_dir()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 20, 24, 20)
        outer.addWidget(label("Settings", "Title"))
        outer.addWidget(label("Changes are saved on this computer straight away.", "Muted"))
        inner = QWidget()
        self.body = QVBoxLayout(inner)
        self.body.setContentsMargins(0, 8, 0, 8)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)
        self.status = label("", "Muted", wrap=False)
        outer.addWidget(self.status)

        # Sound.
        box, lay = _section("Sound")
        self.sound_on = QCheckBox("Sound effects on")
        self.sound_on.setAccessibleName("Sound effects on")
        row = QHBoxLayout()
        row.addWidget(label("Volume:", wrap=False))
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setSingleStep(5)
        self.volume.setPageStep(10)
        self.volume.setAccessibleName("Sound volume")
        self.volume_text = label("", wrap=False)
        self.volume_text.setMinimumWidth(48)
        row.addWidget(self.volume, 1)
        row.addWidget(self.volume_text)
        lay.addWidget(self.sound_on)
        lay.addLayout(row)
        self.body.addWidget(box)

        # Motion and replay.
        box, lay = _section("Motion and replay")
        self.reduced_motion = QCheckBox(
            "Reduced motion: no animation. The stage is hidden and the Variables tab shows "
            "every step."
        )
        self.reduced_motion.setAccessibleName("Reduced motion")
        self.instant_results = QCheckBox(
            "Instant results: skip the replay animation and show the final values and "
            "output at once. You can still step through the replay afterwards."
        )
        self.instant_results.setAccessibleName("Instant results")
        grid = QGridLayout()
        grid.addWidget(label("Default replay speed:", wrap=False), 0, 0)
        self.replay_speed = QComboBox()
        for speed in REPLAY_SPEEDS:
            self.replay_speed.addItem(f"{speed:g}x", speed)
        self.replay_speed.setAccessibleName("Default replay speed")
        grid.addWidget(self.replay_speed, 0, 1)
        grid.setColumnStretch(2, 1)
        lay.addWidget(self.reduced_motion)
        lay.addWidget(self.instant_results)
        lay.addLayout(grid)
        self.body.addWidget(box)

        # Text size.
        box, lay = _section("Text size", "For the code editor and the whole interface.")
        self.text_size = QComboBox()
        for key in TEXT_SIZES:
            self.text_size.addItem(TEXT_SIZE_LABELS[key], key)
        self.text_size.setAccessibleName("Text size")
        row = QHBoxLayout()
        row.addWidget(self.text_size)
        row.addStretch(1)
        lay.addLayout(row)
        self.body.addWidget(box)

        # Progress.
        box, lay = _section(
            "Progress",
            "Reset all progress clears completed levels, XP and runs. Your nickname and "
            "these settings stay.",
        )
        self.reset_btn = button("✖ Reset all progress…")
        lay.addWidget(self.reset_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self.body.addWidget(box)
        # Playtest log (opt-in).
        box, lay = _section(
            "Playtest log",
            "Off unless you turn it on. When on, Pyobest saves a log on this computer: when "
            "each level and challenge starts and ends, how many runs and hints, which kinds "
            "of errors appeared and whether a solution was viewed. It never saves your code, "
            "and nothing is ever sent anywhere.",
        )
        self.playtest_log = QCheckBox("Record a playtest log on this computer")
        self.playtest_log.setAccessibleName("Record a playtest log")
        row = QHBoxLayout()
        self.export_log_btn = button("Export playtest log…")
        row.addWidget(self.export_log_btn)
        row.addStretch(1)
        lay.addWidget(self.playtest_log)
        lay.addLayout(row)
        self.body.addWidget(box)

        # Files and about.
        box, lay = _section(
            "Files and about",
            "Your progress (progress.db) and the app log (logs/pyobest.log, for crashes and "
            "errors) are kept in this folder:",
        )
        self.data_path = label(str(self.data_dir))
        self.data_path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        row = QHBoxLayout()
        self.open_folder_btn = button("Open data folder")
        self.about_btn = button(f"About Pyobest (version {__version__})")
        row.addWidget(self.open_folder_btn)
        row.addWidget(self.about_btn)
        row.addStretch(1)
        lay.addWidget(self.data_path)
        lay.addLayout(row)
        self.body.addWidget(box)
        self.about: AboutDialog | None = None
        self.body.addStretch(1)

        self._loading = False
        self.load(settings)
        self.sound_on.toggled.connect(self._emit)
        self.volume.valueChanged.connect(self._emit)
        self.reduced_motion.toggled.connect(self._emit)
        self.instant_results.toggled.connect(self._emit)
        self.replay_speed.currentIndexChanged.connect(self._emit)
        self.text_size.currentIndexChanged.connect(self._emit)
        self.playtest_log.toggled.connect(self._emit)
        self.export_log_btn.clicked.connect(self._export_log)
        self.reset_btn.clicked.connect(self._reset)
        self.open_folder_btn.clicked.connect(self.open_data_folder)
        self.about_btn.clicked.connect(self.show_about)

    def add_section(self, widget: QWidget) -> None:
        """Add a section above the bottom stretch."""
        self.body.insertWidget(self.body.count() - 1, widget)

    def load(self, settings: AppSettings) -> None:
        self._loading = True
        self.settings = settings
        self.sound_on.setChecked(settings.sound_on)
        self.volume.setValue(settings.volume)
        self.volume_text.setText(f"{settings.volume}%")
        self.volume.setEnabled(settings.sound_on)
        self.reduced_motion.setChecked(settings.reduced_motion)
        self.instant_results.setChecked(settings.instant_results)
        self.replay_speed.setCurrentIndex(max(0, self.replay_speed.findData(settings.replay_speed)))
        self.text_size.setCurrentIndex(max(0, self.text_size.findData(settings.text_size)))
        self.playtest_log.setChecked(settings.playtest_log)
        self._loading = False

    def current(self) -> AppSettings:
        return replace(
            self.settings,
            sound_on=self.sound_on.isChecked(),
            volume=self.volume.value(),
            reduced_motion=self.reduced_motion.isChecked(),
            instant_results=self.instant_results.isChecked(),
            replay_speed=float(self.replay_speed.currentData()),
            text_size=str(self.text_size.currentData()),
            playtest_log=self.playtest_log.isChecked(),
        )

    def _emit(self, *_: object) -> None:
        if self._loading:
            return
        self.settings = self.current().normalized()
        self.volume_text.setText(f"{self.settings.volume}%")
        self.volume.setEnabled(self.settings.sound_on)
        self.status.setText("✔ Saved")
        self.changed.emit(self.settings)

    # ----- playtest log ------------------------------------------------------------------
    def _export_log(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export playtest log", "pyobest_playtest_log.json", "JSON files (*.json)"
        )
        if path:
            count = export_logs(self.data_dir, Path(path))
            self.status.setText(f"✔ Exported {count} session(s)")

    # ----- files and about --------------------------------------------------------------
    def open_data_folder(self) -> bool:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        return QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.data_dir)))

    def show_about(self) -> AboutDialog:
        if self.about is None:
            self.about = AboutDialog(self)
        self.about.show()
        self.about.raise_()
        return self.about

    # ----- reset ---------------------------------------------------------------------
    def confirm_reset(self) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Reset all progress?")
        box.setText("Reset all progress?")
        box.setInformativeText(
            "This clears every completed level, all XP and all runs on this computer. "
            "It can not be undone. Your nickname and settings stay."
        )
        reset = box.addButton("Reset progress", QMessageBox.ButtonRole.DestructiveRole)
        cancel = box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel)
        box.setEscapeButton(cancel)
        box.exec()
        return box.clickedButton() is reset

    def _reset(self) -> None:
        if self.confirm_reset():
            self.reset_progress.emit()
            self.status.setText("✔ Progress reset")
        else:
            self.status.setText("Nothing was changed.")
