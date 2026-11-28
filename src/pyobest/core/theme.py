"""All colors and font choices for Pyobest live here and only here."""

from __future__ import annotations

BG = "#14122B"
PANEL = "#231F45"
RAISED = "#2E2860"
PURPLE = "#8B5CF6"
PINK = "#FF4FA3"
CYAN = "#22D3EE"
LIME = "#A3E635"
ORANGE = "#FF9F1C"
SUCCESS = "#34D399"
ERROR = "#FB7185"
WARNING = "#FBBF24"
TEXT = "#F5F3FF"
MUTED = "#A5A3C9"
FOCUS = "#22D3EE"  # keyboard focus ring (same as CYAN, named for its job)

# Crate colors cycle through the accent palette. A letter label is always drawn
# as well, so color is never the only cue.
CRATE_COLORS = [PURPLE, PINK, CYAN, LIME, ORANGE, WARNING]

# Status colors always come with an icon or a word.
STATUS = {
    "success": (SUCCESS, "✔", "Passed"),
    "error": (ERROR, "✖", "Problem"),
    "warning": (WARNING, "⚠", "Careful"),
    "info": (CYAN, "ℹ", "Info"),
}

CODE_FONTS = ["JetBrains Mono", "Consolas"]
UI_FONTS = ["Segoe UI", "Nunito"]
CODE_FONT_SIZE = 12
UI_FONT_SIZE = 10

# Syntax highlight colors keyed by pygments token family.
SYNTAX = {
    "keyword": PINK,
    "name.builtin": CYAN,
    "name.function": LIME,
    "string": ORANGE,
    "number": WARNING,
    "comment": MUTED,
    "operator": PURPLE,
}


def stylesheet(ui_size: int = UI_FONT_SIZE) -> str:
    """Return the global Qt style sheet built from the palette.

    Headings scale with the interface text size so the Text size setting keeps
    the same hierarchy at every size.
    """
    title_size, heading_size = ui_size + 8, ui_size + 3
    return f"""
    QWidget {{ background: {BG}; color: {TEXT}; }}
    QMainWindow, QDialog {{ background: {BG}; }}
    QFrame#Panel, QWidget#Panel {{ background: {PANEL}; border-radius: 10px; }}
    QFrame#NavBar {{ background: {PANEL}; }}
    QLabel {{ background: transparent; }}
    QLabel#Muted {{ color: {MUTED}; }}
    QLabel#Title {{ font-size: {title_size}pt; font-weight: 600; }}
    QLabel#Heading {{ font-size: {heading_size}pt; font-weight: 600; }}
    QPushButton {{
        background: {RAISED}; color: {TEXT}; border: 1px solid {PURPLE};
        border-radius: 8px; padding: 6px 14px;
    }}
    QPushButton:hover {{ background: {PURPLE}; }}
    QPushButton:disabled {{ color: {MUTED}; border-color: {RAISED}; }}
    QPushButton#Primary {{ background: {PURPLE}; border-color: {PURPLE}; font-weight: 600; }}
    QPushButton#Primary:hover {{ background: {PINK}; border-color: {PINK}; }}
    QPushButton#NavButton {{
        background: transparent; border: none; border-radius: 8px;
        padding: 10px 6px; text-align: left; color: {MUTED};
    }}
    QPushButton#NavButton:checked {{ background: {RAISED}; color: {TEXT}; }}
    QPushButton#NavButton:hover {{ background: {RAISED}; }}
    QPushButton#Option {{ text-align: left; padding: 10px 14px; }}
    QPlainTextEdit, QTextEdit, QTextBrowser {{
        background: {PANEL}; color: {TEXT}; border: 1px solid {RAISED};
        border-radius: 8px; selection-background-color: {PURPLE};
    }}
    QTabWidget::pane {{ border: 1px solid {RAISED}; border-radius: 8px; background: {PANEL}; }}
    QTabBar::tab {{
        background: {PANEL}; color: {MUTED}; padding: 6px 14px;
        border-top-left-radius: 6px; border-top-right-radius: 6px;
    }}
    QTabBar::tab:selected {{ background: {RAISED}; color: {TEXT}; }}
    QTableWidget {{
        background: {PANEL}; gridline-color: {RAISED}; border: none;
        selection-background-color: {RAISED};
    }}
    QHeaderView::section {{ background: {RAISED}; color: {TEXT}; border: none; padding: 4px; }}
    QGraphicsView {{ background: {BG}; border: 1px solid {RAISED}; border-radius: 10px; }}
    QComboBox {{ background: {RAISED}; border: 1px solid {PURPLE}; border-radius: 6px;
        padding: 3px 8px; }}
    QComboBox QAbstractItemView {{ background: {PANEL}; selection-background-color: {PURPLE}; }}
    QSlider::groove:horizontal {{ background: {RAISED}; height: 6px; border-radius: 3px; }}
    QSlider::handle:horizontal {{ background: {CYAN}; width: 14px; margin: -5px 0;
        border-radius: 7px; }}
    QScrollBar:vertical {{ background: {PANEL}; width: 10px; }}
    QScrollBar::handle:vertical {{ background: {RAISED}; border-radius: 5px; }}
    QToolTip {{ background: {RAISED}; color: {TEXT}; border: 1px solid {PURPLE}; }}
    QCheckBox {{ background: transparent; spacing: 8px; padding: 3px;
        border: 2px solid transparent; border-radius: 6px; }}

    /* Keyboard focus: a cyan ring on everything that can take focus. */
    QPushButton:focus, QPushButton#Primary:focus, QPushButton#NavButton:focus,
    QPushButton#Option:focus {{ border: 2px solid {FOCUS}; }}
    QComboBox:focus, QLineEdit:focus, QCheckBox:focus, QSlider:focus {{
        border: 2px solid {FOCUS}; border-radius: 6px;
    }}
    QPlainTextEdit:focus, QTextEdit:focus, QTextBrowser:focus, QTableWidget:focus,
    QGraphicsView:focus {{ border: 2px solid {FOCUS}; }}
    QTabBar::tab:focus {{ border: 2px solid {FOCUS}; }}
    QLineEdit {{ background: {PANEL}; border: 1px solid {RAISED}; border-radius: 6px;
        padding: 4px 8px; }}
    """
