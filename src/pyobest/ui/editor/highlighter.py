"""Pygments-based syntax highlighting for the code editor."""

from __future__ import annotations

from pygments.lexers import PythonLexer
from pygments.token import Comment, Keyword, Name, Number, Operator, String, _TokenType
from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat, QTextDocument

from pyobest.core import theme


def _fmt(color: str, bold: bool = False, italic: bool = False) -> QTextCharFormat:
    fmt = QTextCharFormat()
    fmt.setForeground(QColor(color))
    if bold:
        fmt.setFontWeight(QFont.Weight.Bold)
    fmt.setFontItalic(italic)
    return fmt


class PythonHighlighter(QSyntaxHighlighter):
    def __init__(self, document: QTextDocument) -> None:
        super().__init__(document)
        self._lexer = PythonLexer(stripnl=False, ensurenl=False)
        self._formats: list[tuple[_TokenType, QTextCharFormat]] = [
            (Comment, _fmt(theme.SYNTAX["comment"], italic=True)),
            (Keyword, _fmt(theme.SYNTAX["keyword"], bold=True)),
            (Name.Builtin, _fmt(theme.SYNTAX["name.builtin"])),
            (Name.Function, _fmt(theme.SYNTAX["name.function"])),
            (String, _fmt(theme.SYNTAX["string"])),
            (Number, _fmt(theme.SYNTAX["number"])),
            (Operator, _fmt(theme.SYNTAX["operator"])),
        ]

    def _format_for(self, token: _TokenType) -> QTextCharFormat | None:
        for base, fmt in self._formats:
            if token in base:
                return fmt
        return None

    def highlightBlock(self, text: str) -> None:  # noqa: N802 - Qt override
        pos = 0
        for token, value in self._lexer.get_tokens(text):
            length = len(value)
            fmt = self._format_for(token)
            if fmt is not None:
                self.setFormat(pos, length, fmt)
            pos += length
