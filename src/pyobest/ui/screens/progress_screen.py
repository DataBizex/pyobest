"""Progress screen: nickname, level completion, export and delete."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pyobest.content.loader import all_levels
from pyobest.data.progress import MASTERY_LABELS, ProgressStore
from pyobest.services.ranks import progress_line, rank_for
from pyobest.ui.widgets.common import button, label
from pyobest.ui.widgets.pixel import PixelWidget


class ProgressScreen(QWidget):
    def __init__(self, store: ProgressStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.store = store
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 20, 24, 20)
        outer.addWidget(label("Progress", "Title"))
        outer.addWidget(label("Your progress is saved on this computer only.", "Muted"))

        row = QHBoxLayout()
        row.addWidget(label("Nickname:", wrap=False))
        self.nickname = QLineEdit()
        self.nickname.setMaxLength(40)
        self.nickname.setPlaceholderText("Pick a nickname")
        save = button("Save")
        row.addWidget(self.nickname, 1)
        row.addWidget(save)
        outer.addLayout(row)
        save.clicked.connect(self._save_nickname)

        rank_row = QHBoxLayout()
        self.pixel = PixelWidget(0, 64)
        rank_row.addWidget(self.pixel)
        self.rank = label("", "Heading")
        rank_row.addWidget(self.rank, 1)
        outer.addLayout(rank_row)
        self.summary = label("")
        outer.addWidget(self.summary)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Level", "Status", "Mastery", "Best XP", "Runs"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        outer.addWidget(self.table, 1)

        actions = QHBoxLayout()
        self.export_btn = button("Export my data…")
        self.delete_btn = button("✖ Delete my data")
        self.status = label("", "Muted", wrap=False)
        actions.addWidget(self.export_btn)
        actions.addWidget(self.delete_btn)
        actions.addWidget(self.status)
        actions.addStretch(1)
        outer.addLayout(actions)
        self.export_btn.clicked.connect(self._export)
        self.delete_btn.clicked.connect(self._delete)
        self.refresh()

    def refresh(self) -> None:
        self.nickname.setText(self.store.get_nickname() or "")
        levels = all_levels()
        self.table.setRowCount(len(levels))
        for r, level in enumerate(levels):
            status = self.store.level_status(level.id)
            if status and status["completed"]:
                text = "✔ Completed"
                if status["solution_viewed"]:
                    text += " (solution viewed)"
            elif self.store.attempt_count(level.id):
                text = "▶ Started"
            else:
                text = "○ Not started"
            cells = (
                f"{level.number}. {level.title}",
                text,
                MASTERY_LABELS[self.store.mastery(level.id)],
                str(status["best_xp"] if status else 0),
                str(self.store.attempt_count(level.id)),
            )
            for c, value in enumerate(cells):
                self.table.setItem(r, c, QTableWidgetItem(value))
        done = self.store.completed_ids()
        completed = sum(1 for lv in levels if lv.id in done)
        rank = rank_for(completed)
        self.pixel.set_form(rank.index)
        self.rank.setText(
            f"Rank: ★ {rank.title}   ·   {completed} of {len(levels)} levels completed. "
            f"{progress_line(completed)}"
        )
        self.summary.setText(f"★ {self.store.total_xp()} XP in total")

    def _save_nickname(self) -> None:
        self.store.set_nickname(self.nickname.text())
        self.nickname.setText(self.store.get_nickname() or "")
        self.status.setText("✔ Nickname saved")

    def _export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export my data", "pyobest_progress.json", "JSON files (*.json)"
        )
        if path:
            self.store.export_json(Path(path))
            self.status.setText("✔ Exported")

    def _delete(self) -> None:
        answer = QMessageBox.question(
            self,
            "Delete my data",
            "Delete your nickname, level progress and all runs from this computer? "
            "This can not be undone.",
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.store.delete_all()
            self.refresh()
            self.status.setText("✔ Deleted")
