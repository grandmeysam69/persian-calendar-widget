"""A compact month-calendar popup (used from the tray double-click)."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QVBoxLayout, QWidget

import theme
from calendarview import CalendarView


class MonthPopup(QWidget):
    def __init__(self, snapshot, family: str, palette: theme.Palette | None = None, parent=None):
        super().__init__(parent)
        self.pal = palette or theme.DARK
        self.setWindowFlags(
            Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        self.view = CalendarView(snapshot, family, self.pal, with_occasions=False, with_event_dots=False)
        lay.addWidget(self.view)
        self.setFixedSize(348, 342)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)
        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0, theme.qc(self.pal.bg_top))
        grad.setColorAt(1, theme.qc(self.pal.bg_bottom))
        p.setBrush(grad)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(rect, 16, 16)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(theme.qc(self.pal.border), 1.0))
        p.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), 15.5, 15.5)
        p.end()

    def keyPressEvent(self, event):  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)
