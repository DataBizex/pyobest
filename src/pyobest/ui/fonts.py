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

# Current text sizes in points; changed by the Text size setting.
_sizes = {"ui": theme.UI_FONT_SIZE, "code": theme.CODE_FONT_SIZE}


def set_sizes(ui: int, code: int) -> None:
    _sizes["ui"], _sizes["code"] = ui, code


def ui_size() -> int:
    return _sizes["ui"]


def code_size() -> int:
    return _sizes["code"]


def _with_fallbacks(font: QFont, family: str) -> QFont:
    font.setFamilies([family, *SYMBOL_FALLBACKS])
    return font


def code_font(size: int | None = None) -> QFont:
    family = _first_installed(theme.CODE_FONTS)
    font = _with_fallbacks(QFont(family, size or code_size()), family)
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setFixedPitch(True)
    return font


def ui_font(size: int | None = None) -> QFont:
    family = _first_installed(theme.UI_FONTS)
    return _with_fallbacks(QFont(family, size or ui_size()), family)
