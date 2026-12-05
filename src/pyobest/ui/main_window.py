"""Main window: slim navigation bar on the left, screens on the right."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent, QKeyEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from pyobest.audio.service import AudioService
from pyobest.content.loader import all_content, all_levels, load_level
from pyobest.content.models import Level
from pyobest.data.progress import ProgressStore
from pyobest.data.settings import (
    AppSettings,
    load_settings,
    mark_onboarding_done,
    onboarding_done,
    save_settings,
    set_start_level,
    start_level,
)
from pyobest.services.level_session import LevelSession
from pyobest.services.playtest import PlaytestLog
from pyobest.services.ranks import RANK_SEEN_KEY, Rank, rank_for
from pyobest.services.review import ReviewService, describe_wait
from pyobest.ui.screens.completion_screen import CompletionScreen
from pyobest.ui.screens.home_screen import HomeScreen
from pyobest.ui.screens.learn_screen import LearnScreen
from pyobest.ui.screens.level_screen import LevelScreen
from pyobest.ui.screens.progress_screen import ProgressScreen
from pyobest.ui.screens.review_screen import ReviewScreen
from pyobest.ui.screens.settings_screen import SettingsScreen
from pyobest.ui.screens.start_check import StartCheckScreen
from pyobest.ui.screens.welcome_screen import WelcomeScreen
from pyobest.ui.shortcuts import ShortcutsDialog
from pyobest.ui.widgets.common import label
from pyobest.ui.widgets.rank_up import RankUpDialog

NAV_ITEMS = (
    ("home", "⌂  Home"),
    ("learn", "▶  Learn"),
    ("practice", "⚒  Practice Lab"),
    ("progress", "★  Progress"),
    ("settings", "⚙  Settings"),
)


def _placeholder(title: str, text: str) -> QWidget:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(24, 20, 24, 20)
    layout.addWidget(label(title, "Title"))
    layout.addWidget(label(text, "Muted"))
    layout.addStretch(1)
    return page


class MainWindow(QMainWindow):
    def __init__(self, store: ProgressStore | None = None) -> None:
        super().__init__()
        self.store = store or ProgressStore()
        self.setWindowTitle("Pyobest")
        self.resize(1360, 860)
        self.audio = AudioService()
        self.level_screen: LevelScreen | None = None
        self.settings_data = load_settings(self.store)
        self.playtest: PlaytestLog | None = None
        self.review = ReviewService(self.store)
        self.review.sync()
        self.rank_dialog: RankUpDialog | None = None

        root = QWidget()
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        nav = QFrame()
        nav.setObjectName("NavBar")
        nav.setFixedWidth(170)
        nl = QVBoxLayout(nav)
        nl.setContentsMargins(10, 16, 10, 16)
        brand = label("Pyobest", "Title", wrap=False)
        nl.addWidget(brand)
        nl.addSpacing(12)
        self.nav_group = QButtonGroup(self)
        self.nav_buttons: dict[str, QPushButton] = {}
        for key, text in NAV_ITEMS:
            btn = QPushButton(text)
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            # Reachable with Tab, but a mouse click does not leave a focus ring behind.
            btn.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            btn.clicked.connect(lambda _=False, k=key: self.navigate(k))
            self.nav_group.addButton(btn)
            self.nav_buttons[key] = btn
            nl.addWidget(btn)
        nl.addStretch(1)
        self.help_btn = QPushButton("⌨  Shortcuts (F1)")
        self.help_btn.setObjectName("NavButton")
        self.help_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.help_btn.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.help_btn.clicked.connect(self.show_shortcuts)
        nl.addWidget(self.help_btn)
        row.addWidget(nav)
        self.help_dialog: ShortcutsDialog | None = None
        help_key = QShortcut(QKeySequence("F1"), self)
        help_key.setContext(Qt.ShortcutContext.ApplicationShortcut)
        help_key.activated.connect(self.show_shortcuts)

        self.pages = QStackedWidget()
        row.addWidget(self.pages, 1)
        self.setCentralWidget(root)

        self.home = HomeScreen()
        self.home.continue_clicked.connect(self.continue_learning)
        self.home.review_clicked.connect(self.start_review)
        self.home.learn_clicked.connect(lambda: self.navigate("learn"))
        self.learn_stack = QStackedWidget()
        self.learn = LearnScreen()
        self.learn.open_level.connect(self.open_level)
        self.learn_stack.addWidget(self.learn)
        self.completion = CompletionScreen()
        self.completion.back_to_levels.connect(self.close_completion)
        self.learn_stack.addWidget(self.completion)
        self.practice = _placeholder(
            "Practice Lab",
            "⏳ Coming soon: a free editor to try any Python you like, with the same replay stage.",
        )
        self.progress_page = ProgressScreen(self.store)
        self.settings = SettingsScreen(self.settings_data, self.store.path.parent)
        self.settings.changed.connect(self.change_settings)
        self.settings.reset_progress.connect(self.reset_progress)
        self._pages = {
            "home": self.home,
            "learn": self.learn_stack,
            "practice": self.practice,
            "progress": self.progress_page,
            "settings": self.settings,
        }
        for page in self._pages.values():
            self.pages.addWidget(page)
        self.welcome = WelcomeScreen()
        self.welcome.finished.connect(self.finish_welcome)
        self.welcome.check_requested.connect(self.show_start_check)
        self.pages.addWidget(self.welcome)
        self.start_check = StartCheckScreen()
        self.start_check.finished.connect(self.finish_start_check)
        self.pages.addWidget(self.start_check)
        self.review_screen = ReviewScreen(self.review, self.audio, self.settings_data)
        self.review_screen.finished.connect(self._on_review_finished)
        self.review_screen.closed.connect(lambda: self.navigate("home"))
        self.pages.addWidget(self.review_screen)
        self._remember_rank()
        self.refresh_marks()
        self.apply_settings(self.settings_data)
        self.navigate("home")
        if not onboarding_done(self.store):
            self.show_welcome()

    # ----- first launch ------------------------------------------------------------------
    def show_welcome(self) -> None:
        self._clear_nav()
        self.welcome.show_card(0)
        self.pages.setCurrentWidget(self.welcome)

    def _clear_nav(self) -> None:
        checked = self.nav_group.checkedButton()
        if checked is not None:
            self.nav_group.setExclusive(False)
            checked.setChecked(False)
            self.nav_group.setExclusive(True)

    def finish_welcome(self, nickname: str, start_level: bool) -> None:
        """Skipping counts as finishing: the welcome is never shown again."""
        mark_onboarding_done(self.store)
        if nickname:
            self.store.set_nickname(nickname)
        if start_level:
            self.open_level("L01")
        else:
            self.navigate("home")

    def show_start_check(self, nickname: str = "") -> StartCheckScreen:
        """The optional starting-point check (from the last welcome card)."""
        mark_onboarding_done(self.store)
        if nickname:
            self.store.set_nickname(nickname)
        self._clear_nav()
        self.start_check.restart()
        self.pages.setCurrentWidget(self.start_check)
        return self.start_check

    def finish_start_check(self, number: int) -> None:
        """Open the levels before ``number`` (never complete them) and start there."""
        set_start_level(self.store, number)
        self.refresh_marks()
        level = next((lv for lv in all_levels() if lv.number == number), all_levels()[0])
        self.open_level(level.id)

    # ----- settings ----------------------------------------------------------------------
    def apply_settings(self, settings: AppSettings) -> None:
        from pyobest.ui.app import apply_text_size

        self.settings_data = settings
        if not settings.playtest_log:
            self.playtest = None  # stop recording; saved files stay until exported or deleted
        self.audio.set_enabled("effects", settings.sound_on)
        self.audio.set_volume("effects", settings.volume / 100)
        apply_text_size(settings.ui_point_size, settings.code_point_size)
        if self.level_screen is not None:
            self.level_screen.apply_settings(settings)
        if hasattr(self, "review_screen"):
            self.review_screen.settings = settings

    def change_settings(self, settings: AppSettings) -> None:
        save_settings(self.store, settings)
        self.apply_settings(settings)

    def record_activity(self, event: str, data: dict[str, object]) -> None:
        """Write to the playtest log, only when the learner turned it on."""
        if not self.settings_data.playtest_log:
            return
        if self.playtest is None:
            self.playtest = PlaytestLog(self.store.path.parent)
        self.playtest.record(event, data)

    def reset_progress(self) -> None:
        self.store.reset_progress()
        self.store.set_setting(RANK_SEEN_KEY, self.current_rank().index)
        self.refresh_marks()
        self.progress_page.refresh()

    def refresh_marks(self) -> None:
        """Completion marks and mastery from the store: Learn cards and the open level."""
        for level in all_content():
            row = self.store.level_status(level.id)
            self.learn.set_progress(
                level.id,
                bool(row and row["completed"]),
                bool(row and row["solution_viewed"]),
                self.store.mastery(level.id),
            )
        # Projects unlock when the core level they build on is completed, or when the
        # starting-point check opened the levels after it.
        start = start_level(self.store)
        core = {lv.number: lv.id for lv in all_levels()}
        for level in all_levels():
            row = self.store.level_status(level.id)
            self.learn.set_opened_by_check(
                level.id, level.number < start and not (row and row["completed"])
            )
        for level in all_content():
            if level.kind == "project":
                row = self.store.level_status(core.get(level.after, ""))
                self.learn.set_unlocked(
                    level.id, bool(row and row["completed"]) or level.after < start
                )
        if self.level_screen is not None:
            self.level_screen.set_mastery(self.store.mastery(self.level_screen.level.id))
        self.refresh_home()

    # ----- home, ranks and review --------------------------------------------------------
    def completed_core(self) -> int:
        done = self.store.completed_ids()
        return sum(1 for lv in all_levels() if lv.id in done)

    def current_rank(self) -> Rank:
        return rank_for(self.completed_core())

    def continue_target(self) -> Level | None:
        """The first unfinished core level from the starting point, else any unfinished."""
        done = self.store.completed_ids()
        start = start_level(self.store)
        open_levels = [lv for lv in all_levels() if lv.id not in done]
        later = [lv for lv in open_levels if lv.number >= start]
        return (later or open_levels or [None])[0]

    def refresh_home(self) -> None:
        core = all_levels()
        self.home.set_rank(self.current_rank(), self.completed_core(), len(core))
        target = self.continue_target()
        if target is None:
            self.home.set_continue("Replay any level ▶")
        elif not self.store.completed_ids() and target.number == 1:
            self.home.set_continue("Start learning ▶")
        else:
            self.home.set_continue(f"Continue: Level {target.number}, {target.title} ▶")
        now = self.store.clock()
        due = self.review.due_units(now)
        upcoming = self.review.schedule.next_due()
        self.home.set_review(len(due), describe_wait(upcoming, now) if upcoming else None)

    def continue_learning(self) -> None:
        target = self.continue_target()
        if target is None:
            self.navigate("learn")
        else:
            self.open_level(target.id)

    def _remember_rank(self) -> None:
        """The first time ranks are seen (or on an old progress file), no celebration."""
        if self.store.get_setting(RANK_SEEN_KEY) is None:
            self.store.set_setting(RANK_SEEN_KEY, self.current_rank().index)

    def check_rank(self) -> RankUpDialog | None:
        """Celebrate a rank reached for the first time (short and skippable)."""
        rank = self.current_rank()
        seen = int(self.store.get_setting(RANK_SEEN_KEY, 0) or 0)
        if rank.index <= seen:
            return None
        self.store.set_setting(RANK_SEEN_KEY, rank.index)
        self.audio.play_effect("rank_up")
        if self.rank_dialog is not None:
            self.rank_dialog.close()
        self.rank_dialog = RankUpDialog(rank, self.settings_data.reduced_motion, self)
        self.rank_dialog.show()
        return self.rank_dialog

    def start_review(self) -> ReviewScreen | None:
        items = self.review.build_session()
        if not items:
            self.refresh_home()
            return None
        self.close_level()
        self._clear_nav()
        self.review_screen.settings = self.settings_data
        self.review_screen.start(items)
        self.pages.setCurrentWidget(self.review_screen)
        self.record_activity("review_start", {"items": len(items)})
        return self.review_screen

    def _on_review_finished(self, summary: object) -> None:
        self.record_activity("review_done", {})
        self.refresh_marks()
        self.progress_page.refresh()

    def navigate(self, key: str) -> None:
        self.nav_buttons[key].setChecked(True)
        if key == "progress":
            self.progress_page.refresh()
        if key == "home":
            self.refresh_home()
            self.check_rank()
        self.pages.setCurrentWidget(self._pages[key])
        self.focus_page(self._pages[key])

    @staticmethod
    def focus_page(page: QWidget) -> None:
        """Move keyboard focus to the first control of the page that was opened."""
        start = page.focusWidget()
        if start is not None and start.isVisible() and page.isAncestorOf(start):
            start.setFocus(Qt.FocusReason.OtherFocusReason)
            return
        for child in page.findChildren(QWidget):
            if (
                child.isVisibleTo(page)
                and child.isEnabled()
                and child.focusPolicy() & Qt.FocusPolicy.TabFocus
            ):
                child.setFocus(Qt.FocusReason.OtherFocusReason)
                return

    def open_level(self, level_id: str) -> LevelScreen:
        self.close_level()
        screen = LevelScreen(load_level(level_id), self.audio)
        screen.apply_settings(self.settings_data)
        screen.set_mastery(self.store.mastery(level_id))
        screen.finished.connect(self.close_level)
        screen.progress.connect(self._on_progress)
        screen.attempt.connect(self.store.record_attempt)
        screen.prediction.connect(self.store.record_prediction)
        screen.activity.connect(self.record_activity)
        self.record_activity("level_start", {"level": level_id})
        following = self.next_level_after(level_id)
        if following is not None:
            screen.set_next_level(following.title)
            screen.next_level.connect(lambda lid=following.id: self.open_level(lid))
        elif screen.level.kind == "core" and all_levels()[-1].id == level_id:
            screen.set_finale()
            screen.next_level.connect(self.show_completion)
        self.level_screen = screen
        self.learn_stack.addWidget(screen)
        self.learn_stack.setCurrentWidget(screen)
        self.navigate("learn")
        return screen

    def show_completion(self) -> CompletionScreen:
        """The short summary after the last core level."""
        self.close_level()
        core = all_levels()
        done = sum(1 for lv in core if (row := self.store.level_status(lv.id)) and row["completed"])
        self.completion.set_stats(done, len(core), self.store.total_xp())
        self.learn_stack.setCurrentWidget(self.completion)
        self.navigate("learn")
        return self.completion

    def close_completion(self) -> None:
        self.learn_stack.setCurrentWidget(self.learn)

    @staticmethod
    def next_level_after(level_id: str) -> Level | None:
        """The next level with content, in curriculum order (by level number)."""
        levels = all_levels()
        ids = [lv.id for lv in levels]
        if level_id not in ids:
            return None
        i = ids.index(level_id)
        return levels[i + 1] if i + 1 < len(levels) else None

    def close_level(self) -> None:
        screen = self.level_screen
        if screen is None:
            return
        self.level_screen = None
        screen.shutdown()
        self.learn_stack.setCurrentWidget(self.learn)
        self.learn_stack.removeWidget(screen)
        screen.deleteLater()

    def _on_progress(self, session: LevelSession) -> None:
        # Save every change, so XP earned part way through a level is never lost and
        # the Progress page total always matches what the level header shows.
        self.store.record_level(
            session.level.id, session.completed, session.solution_viewed_any, session.xp
        )
        self.review.level_progress(session.level, session.completed, session.solution_viewed_any)
        self.refresh_marks()
        if session.completed and session.phase == "result":
            self.check_rank()

    # ----- help ----------------------------------------------------------------------------
    def show_shortcuts(self) -> ShortcutsDialog:
        if self.help_dialog is None:
            self.help_dialog = ShortcutsDialog(self)
        self.help_dialog.show()
        self.help_dialog.raise_()
        self.help_dialog.activateWindow()
        return self.help_dialog

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        # "?" reaches the window only when no text field used it (the editor types it).
        if event.text() == "?":
            self.show_shortcuts()
            event.accept()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self.level_screen is not None:
            self.level_screen.shutdown()
        self.review_screen.shutdown()
        self.store.close()
        super().closeEvent(event)
