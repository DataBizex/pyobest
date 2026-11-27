"""Font helpers that pick installed fonts from the theme lists."""

from __future__ import annotations

from PySide6.QtGui import QFont, QFontDatabase

from pyobest.core import theme


def _first_installed(families: list[str]) -> str:
    installed = set(QFontDatabase.families())
    for name in families:
        if name in installed:
            return name
    return families[-1]


SYMBOL_FALLBACKS = ["Segoe UI Symbol", "Segoe UI Emoji", "DejaVu Sans"]


def _with_fallbacks(font: QFont, family: str) -> QFont:
    font.setFamilies([family, *SYMBOL_FALLBACKS])
    return font


def code_font(size: int = theme.CODE_FONT_SIZE) -> QFont:
    family = _first_installed(theme.CODE_FONTS)
    font = _with_fallbacks(QFont(family, size), family)
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setFixedPitch(True)
    return font


def ui_font(size: int = theme.UI_FONT_SIZE) -> QFont:
    family = _first_installed(theme.UI_FONTS)
    return _with_fallbacks(QFont(family, size), family)
