"""Code editor: line numbers, highlighting, 4-space indents, line markers."""

from __future__ import annotations

from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QKeyEvent,
    QPainter,
    QPaintEvent,
    QResizeEvent,
    QTextCursor,
    QTextFormat,
)
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit, QWidget

from pyobest.core import theme
from pyobest.ui.editor.highlighter import PythonHighlighter
from pyobest.ui.fonts import code_font

INDENT = "    "


class _LineNumberArea(QWidget):
    def __init__(self, editor: CodeEditor) -> None:
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.editor.line_number_width(), 0)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        self.editor.paint_line_numbers(event)


class CodeEditor(QPlainTextEdit):
    run_requested = Signal()

    def __init__(self, parent: QWidget | None = None, read_only: bool = False) -> None:
        super().__init__(parent)
        self.setFont(code_font())
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self.setReadOnly(read_only)
        self.highlighter = PythonHighlighter(self.document())
        self._numbers = _LineNumberArea(self)
        self.error_line: int | None = None
        self.exec_line: int | None = None
        self.blockCountChanged.connect(self._update_margin)
        self.updateRequest.connect(self._update_numbers)
        self.cursorPositionChanged.connect(self._refresh_selections)
        self._update_margin()
        self._refresh_selections()

    def apply_text_size(self) -> None:
        """Pick up the current editor text size (Settings > Text size)."""
        self.setFont(code_font())
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self._update_margin()
        self._numbers.update()

    # ----- markers ----------------------------------------------------------------
    def set_error_line(self, line: int | None) -> None:
        self.error_line = line
        self._refresh_selections()
        self._numbers.update()

    def set_exec_line(self, line: int | None) -> None:
        self.exec_line = line
        self._refresh_selections()
        self._numbers.update()

    def _line_selection(self, line: int, color: str, alpha: int) -> QTextEdit.ExtraSelection:
        sel = QTextEdit.ExtraSelection()
        c = QColor(color)
        c.setAlpha(alpha)
        sel.format.setBackground(c)
        sel.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        block = self.document().findBlockByNumber(line - 1)
        cursor = QTextCursor(block)
        sel.cursor = cursor
        return sel

    def _refresh_selections(self) -> None:
        selections = []
        if not self.isReadOnly() or self.exec_line is None:
            current = self.textCursor().blockNumber() + 1
            selections.append(self._line_selection(current, theme.RAISED, 255))
        if self.exec_line is not None:
            selections.append(self._line_selection(self.exec_line, theme.CYAN, 60))
        if self.error_line is not None:
            selections.append(self._line_selection(self.error_line, theme.ERROR, 70))
        self.setExtraSelections(selections)

    # ----- line numbers -------------------------------------------------------------
    def line_number_width(self) -> int:
        digits = max(2, len(str(self.blockCount())))
        return 22 + self.fontMetrics().horizontalAdvance("9") * digits

    def _update_margin(self, _count: int = 0) -> None:
        self.setViewportMargins(self.line_number_width(), 0, 0, 0)

    def _update_numbers(self, rect: QRect, dy: int) -> None:
        if dy:
            self._numbers.scroll(0, dy)
        else:
            self._numbers.update(0, rect.y(), self._numbers.width(), rect.height())

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._numbers.setGeometry(QRect(cr.left(), cr.top(), self.line_number_width(), cr.height()))

    def paint_line_numbers(self, event: QPaintEvent) -> None:
        painter = QPainter(self._numbers)
        painter.fillRect(event.rect(), QColor(theme.PANEL))
        block = self.firstVisibleBlock()
        number = block.blockNumber() + 1
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())
        height = self.fontMetrics().height()
        width = self._numbers.width()
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                if number == self.error_line:
                    painter.setPen(QColor(theme.ERROR))
                    painter.drawText(2, top, 14, height, Qt.AlignmentFlag.AlignLeft, "✖")
                elif number == self.exec_line:
                    painter.setPen(QColor(theme.CYAN))
                    painter.drawText(2, top, 14, height, Qt.AlignmentFlag.AlignLeft, "▶")
                painter.setPen(QColor(theme.MUTED))
                painter.drawText(
                    0, top, width - 6, height, Qt.AlignmentFlag.AlignRight, str(number)
                )
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            number += 1
        painter.end()

    def move_focus(self, forward: bool = True) -> None:
        """Move keyboard focus out of the editor.

        QPlainTextEdit refuses focusNextPrevChild while it is editable (Tab indents),
        so walk the focus chain by hand.
        """
        widget: QWidget = self
        for _ in range(500):
            widget = widget.nextInFocusChain() if forward else widget.previousInFocusChain()
            if widget is self:
                return
            if (
                widget.isVisible()
                and widget.isEnabled()
                and widget.focusPolicy() & Qt.FocusPolicy.TabFocus
            ):
                reason = (
                    Qt.FocusReason.TabFocusReason if forward else Qt.FocusReason.BacktabFocusReason
                )
                widget.setFocus(reason)
                return

    # ----- typing ------------------------------------------------------------------
    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        key = event.key()
        mods = event.modifiers()
        ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
        if key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab) and ctrl:
            # Tab indents code, so Ctrl+Tab / Ctrl+Shift+Tab move the keyboard focus.
            backwards = key == Qt.Key.Key_Backtab or bool(mods & Qt.KeyboardModifier.ShiftModifier)
            self.move_focus(forward=not backwards)
            return
        if (
            key in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
            and ctrl
            and not mods & Qt.KeyboardModifier.ShiftModifier
        ):
            self.run_requested.emit()
            return
        if self.isReadOnly():
            super().keyPressEvent(event)
            return
        cursor = self.textCursor()
        if key == Qt.Key.Key_Tab and not cursor.hasSelection():
            cursor.insertText(INDENT)
            return
        if key == Qt.Key.Key_Backtab or (key == Qt.Key.Key_Tab and cursor.hasSelection()):
            self._shift_lines(dedent=key == Qt.Key.Key_Backtab)
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            line = cursor.block().text()[: cursor.positionInBlock()]
            indent = line[: len(line) - len(line.lstrip(" "))]
            if line.rstrip().endswith(":"):
                indent += INDENT
            cursor.insertText("\n" + indent)
            self.ensureCursorVisible()
            return
        if key == Qt.Key.Key_Backspace and not cursor.hasSelection():
            before = cursor.block().text()[: cursor.positionInBlock()]
            if before and before.strip() == "" and len(before) % 4 == 0:
                for _ in range(4):
                    cursor.deletePreviousChar()
                return
        super().keyPressEvent(event)

    def _shift_lines(self, dedent: bool) -> None:
        cursor = self.textCursor()
        start = self.document().findBlock(cursor.selectionStart()).blockNumber()
        end = self.document().findBlock(cursor.selectionEnd()).blockNumber()
        cursor.beginEditBlock()
        for n in range(start, end + 1):
            block = self.document().findBlockByNumber(n)
            c = QTextCursor(block)
            if dedent:
                text = block.text()
                spaces = len(text) - len(text.lstrip(" "))
                for _ in range(min(4, spaces)):
                    c.deleteChar()
            else:
                c.insertText(INDENT)
        cursor.endEditBlock()

    def code(self) -> str:
        return self.toPlainText()

    def set_code(self, text: str) -> None:
        self.setPlainText(text)
        self.set_error_line(None)
        self.set_exec_line(None)
