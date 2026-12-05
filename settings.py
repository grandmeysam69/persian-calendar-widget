"""Settings window: calendar, designer, position and app options.

Everything applies instantly; there is no OK button.
"""
from __future__ import annotations

import math

from PySide6.QtCore import (
    QByteArray,
    QEasingCurve,
    QEvent,
    QMimeData,
    QSize,
    Property,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    Qt,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QCursor,
    QColor,
    QDesktopServices,
    QDrag,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QRadialGradient,
    QPen,
    QPixmap,
    QShortcut,
    QKeySequence,
)
from PySide6.QtWidgets import (
    QBoxLayout,
    QGridLayout,
    QGraphicsOpacityEffect,
    QSizePolicy,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QToolTip,
    QApplication,
    QTabBar,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtWidgets import QSystemTrayIcon

import datasource
import hijri
import jalali
import layout as layout_mod
from layout import Layout
import market_weather
import reminders as rem_mod
import richwidgets
import styles
import textfix
import theme
import time
from calendarview import CalendarView
from reminder_ui import ReminderDialog, UpcomingRemindersPanel
from uikit import ChipButton, FlowLayout, GButton, Spinner, StudioIconButton, svg_qicon

GREG_MONTHS = [
    "ژانویه", "فوریه", "مارس", "آوریل", "مه", "ژوئن",
    "ژوئیه", "اوت", "سپتامبر", "اکتبر", "نوامبر", "دسامبر",
]
from board import Board, item_from_json, item_json, rotated_bounds
from designer import DesignerCanvas
from worldclock import DEFAULT_CLOCK_IDS, WorldClockTab


# --------------------------------------------------------------------------- #
#  small widgets
# --------------------------------------------------------------------------- #
class Swatch(QWidget):
    clicked = Signal(str)

    def __init__(self, key: str, color: str, ring: str, name: str, custom: bool = False, parent=None):
        super().__init__(parent)
        self.key = key
        self.color = color
        self.ring = ring
        self.name = name
        self.custom = custom
        self.selected = False
        self.hover = False
        self.setFixedSize(30, 30)
        self.setToolTip(name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_color(self, color: str) -> None:
        self.color = color
        self.update()

    def set_selected(self, value: bool) -> None:
        if value != self.selected:
            self.selected = value
            self.update()

    def enterEvent(self, event):  # noqa: N802
        self.hover = True
        self.update()

    def leaveEvent(self, event):  # noqa: N802
        self.hover = False
        self.update()

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.key)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        inner = QRectF(6, 6, 18, 18)
        if self.custom:
            grad = QLinearGradient(inner.topLeft(), inner.bottomRight())
            for i, hue in enumerate(("#FF6B6B", "#FFD166", "#4ADE80", "#38BDF8", "#A78BFA")):
                grad.setColorAt(i / 4.0, QColor(hue))
            p.setBrush(grad)
            p.setPen(QPen(theme.qc(self.color), 2.0))
        else:
            p.setBrush(theme.qc(self.color))
            p.setPen(QPen(theme.qc(self.ring), 1.2))
        p.drawEllipse(inner)
        if self.selected or self.hover:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(theme.qc(self.ring, 210 if self.selected else 110), 1.4))
            p.drawEllipse(QRectF(1.5, 1.5, 27, 27))
        p.end()


SVG_ICONS = {
    "sun": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><circle cx="24" cy="24" r="9" fill="{c}"/><g stroke="{c}" stroke-width="2.6" stroke-linecap="round"><path d="M24 5v6M24 37v6M5 24h6M37 24h6M10.6 10.6l4.2 4.2M33.2 33.2l4.2 4.2M37.4 10.6l-4.2 4.2M14.8 33.2l-4.2 4.2"/></g></svg>',
    "sunrise": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="M8 34h32" stroke="{c}" stroke-width="2.6" stroke-linecap="round"/><path d="M14 34a10 10 0 0 1 20 0" fill="none" stroke="{c}" stroke-width="2.6"/><g stroke="{c}" stroke-width="2.4" stroke-linecap="round"><path d="M24 12v6M10 24l4 3M38 24l-4 3"/></g><path d="M24 40l6-6h-12z" fill="{c}"/></svg>',
    "sunset": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="M8 34h32" stroke="{c}" stroke-width="2.6" stroke-linecap="round"/><path d="M14 34a10 10 0 0 1 20 0" fill="none" stroke="{c}" stroke-width="2.6"/><g stroke="{c}" stroke-width="2.4" stroke-linecap="round"><path d="M10 24l4 3M38 24l-4 3"/></g><path d="M24 12l-6 6h12z" fill="{c}"/></svg>',
    "moon": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="M33 10a16 16 0 1 0 6 22A13 13 0 0 1 33 10z" fill="{c}"/><circle cx="16" cy="14" r="1.8" fill="{c}"/><circle cx="12" cy="24" r="1.3" fill="{c}"/></svg>',
    "mosque": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="M24 8c5 5 8 9 8 13H16c0-4 3-8 8-13z" fill="{c}"/><rect x="12" y="23" width="24" height="16" rx="3" fill="none" stroke="{c}" stroke-width="2.4"/><path d="M20 39v-8a4 4 0 0 1 8 0v8" fill="{c}"/><path d="M8 39h32" stroke="{c}" stroke-width="2.6" stroke-linecap="round"/></svg>',
    "calendar": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><rect x="8" y="11" width="32" height="29" rx="5" fill="none" stroke="{c}" stroke-width="2.4"/><path d="M8 20h32" stroke="{c}" stroke-width="2.4"/><g stroke="{c}" stroke-width="2.6" stroke-linecap="round"><path d="M17 7v7M31 7v7"/></g><circle cx="17" cy="28" r="2" fill="{c}"/><circle cx="24" cy="28" r="2" fill="{c}"/><circle cx="31" cy="28" r="2" fill="{c}"/><circle cx="17" cy="35" r="2" fill="{c}"/><circle cx="24" cy="35" r="2" fill="{c}"/></svg>',
    "globe": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><circle cx="24" cy="24" r="15" fill="none" stroke="{c}" stroke-width="2.4"/><ellipse cx="24" cy="24" rx="6" ry="15" fill="none" stroke="{c}" stroke-width="2"/><path d="M9 24h30M12 15h24M12 33h24" stroke="{c}" stroke-width="1.8"/></svg>',
    "star": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="M24 6l5.4 11.2 12.3 1.7-9 8.6 2.2 12.2L24 34.9 13.1 39.7l2.2-12.2-9-8.6 12.3-1.7z" fill="{c}"/></svg>',
    "location": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="M24 42s13-13.6 13-23A13 13 0 0 0 11 19c0 9.4 13 23 13 23z" fill="none" stroke="{c}" stroke-width="2.4"/><circle cx="24" cy="19" r="5" fill="{c}"/></svg>',
    "info": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><circle cx="24" cy="24" r="16" fill="none" stroke="{c}" stroke-width="2.4"/><circle cx="24" cy="16" r="2.4" fill="{c}"/><path d="M24 23v11" stroke="{c}" stroke-width="2.8" stroke-linecap="round"/></svg>',
    "plus": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="M24 9v30M9 24h30" stroke="{c}" stroke-width="4" stroke-linecap="round"/></svg>',
    "copy": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><rect x="16" y="9" width="23" height="27" rx="4" fill="none" stroke="{c}" stroke-width="2.6"/><path d="M9 16v22a4 4 0 0 0 4 4h20" fill="none" stroke="{c}" stroke-width="2.6"/></svg>',
    "trash": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="M11 14h26M18 14V9h12v5M14 14l2 25h16l2-25M21 21v11M27 21v11" fill="none" stroke="{c}" stroke-width="2.6" stroke-linecap="round"/></svg>',
    "undo": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="M16 20H30a10 10 0 0 1 0 20H18" fill="none" stroke="{c}" stroke-width="3" stroke-linecap="round"/><path d="M22 13l-8 7 8 7" fill="none" stroke="{c}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "redo": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="M32 20H18a10 10 0 0 0 0 20h12" fill="none" stroke="{c}" stroke-width="3" stroke-linecap="round"/><path d="M26 13l8 7-8 7" fill="none" stroke="{c}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "all": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><rect x="7" y="7" width="15" height="15" rx="2" fill="none" stroke="{c}" stroke-width="2.6"/><rect x="26" y="7" width="15" height="15" rx="2" fill="{c}"/><rect x="7" y="26" width="15" height="15" rx="2" fill="{c}"/><rect x="26" y="26" width="15" height="15" rx="2" fill="none" stroke="{c}" stroke-width="2.6"/></svg>',
    "link": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="M20 28l8-8M17 20l-3 3a7 7 0 0 0 10 10l3-3M31 28l3-3a7 7 0 0 0-10-10l-3 3" fill="none" stroke="{c}" stroke-width="3" stroke-linecap="round"/></svg>',
    "unlink": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="M18 30l12-12M15 21l-3 3a7 7 0 0 0 10 10l3-3M33 27l3-3a7 7 0 0 0-10-10l-3 3M11 11l26 26" fill="none" stroke="{c}" stroke-width="2.8" stroke-linecap="round"/></svg>',
    "code": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="M18 14L8 24l10 10M30 14l10 10-10 10" fill="none" stroke="{c}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "glitch": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="M9 16h22l-6 6h14M9 26h16l8 6H13" fill="none" stroke="{c}" stroke-width="3" stroke-linejoin="round"/><path d="M6 12h6M36 34h6" stroke="{c}" stroke-width="2" stroke-linecap="round"/></svg>',
    "hourglass": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" fill="none" stroke="{c}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M14 7h20M14 41h20M16 7c0 8 8 10 8 17s-8 9-8 17M32 7c0 8-8 10-8 17s8 9 8 17"/><path d="M20 14h8" opacity="0.55"/></svg>',
    "leaf": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="M41 7C21 7 8 17 8 32c0 5 3 9 9 9 15 0 24-14 24-34z" fill="{c}"/><path d="M8 41C17 29 27 19 41 7" stroke="#FFFFFF" stroke-opacity="0.55" stroke-width="2" stroke-linecap="round"/></svg>',
    "sliders": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" fill="none" stroke="{c}" stroke-width="2.8" stroke-linecap="round"><path d="M8 14h32M8 24h32M8 34h32"/><circle cx="18" cy="14" r="4" fill="{c}" stroke="none"/><circle cx="31" cy="24" r="4" fill="{c}" stroke="none"/><circle cx="21" cy="34" r="4" fill="{c}" stroke="none"/></svg>',
    "refresh": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" fill="none" stroke="{c}" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"><path d="M39 20a15 15 0 1 0 1 9"/><path d="M39 8v12H27"/></svg>',
}


class HeroCard(QWidget):
    """Dusk scene: sky, stars, moon, city skyline - with the date on top."""

    STAR = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40">'
        '<path d="M20 6l3.4 10.6L34 20l-10.6 3.4L20 34l-3.4-10.6L6 20l10.6-3.4z" '
        'fill="#FFFFFF"/></svg>'
    )
    MOON = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">'
        '<path d="M33 10a16 16 0 1 0 6 22A13 13 0 0 1 33 10z" fill="#F4E3B2"/></svg>'
    )

    def __init__(self, family: str, pal: theme.Palette | None = None, parent=None):
        super().__init__(parent)
        self.family = family
        self.pal = pal or theme.DARK
        self.weekday = ""
        self.day = ""
        self.month_year = ""
        self.lunar = ""
        self.greg = ""
        self.setFixedHeight(258)
        from PySide6.QtSvg import QSvgRenderer

        self._star = QSvgRenderer(QByteArray(self.STAR.encode("utf-8")))
        self._moon = QSvgRenderer(QByteArray(self.MOON.encode("utf-8")))

    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def set_values(self, weekday: str, day: str, month_year: str, lunar: str, greg: str) -> None:
        self.weekday = weekday
        self.day = day
        self.month_year = month_year
        self.lunar = lunar
        self.greg = greg
        self.update()

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        w, h = self.width(), self.height()
        rect = QRectF(0.5, 0.5, w - 1, h - 1)

        p.save()
        clip = QPainterPath()
        clip.addRoundedRect(rect, 18, 18)
        p.setClipPath(clip)

        col_a = QColor(self.pal.header_a)
        col_b = QColor(self.pal.header_b)
        col_c = QColor(self.pal.header_c)
        orb_c = theme.qc(self.pal.orb)

        sky = QLinearGradient(0, 0, w * 0.25, h)
        sky.setColorAt(0.0, col_a)
        sky.setColorAt(0.48, col_b)
        sky.setColorAt(1.0, col_c)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(sky)
        p.drawRect(rect)

        horizon = QRectF(-w * 0.2, h * 0.42, w * 1.4, h * 0.9)
        glow = QRadialGradient(QPointF(w * 0.22, h * 0.80), w * 0.55)
        glow.setColorAt(0.0, QColor(orb_c.red(), orb_c.green(), orb_c.blue(), 115))
        glow.setColorAt(0.45, QColor(orb_c.red(), orb_c.green(), orb_c.blue(), 36))
        glow.setColorAt(1.0, QColor(orb_c.red(), orb_c.green(), orb_c.blue(), 0))
        p.setBrush(glow)
        p.drawEllipse(horizon)

        stars = ((0.12, 0.18, 12), (0.20, 0.34, 8), (0.33, 0.14, 10), (0.42, 0.30, 7),
                 (0.52, 0.16, 9), (0.61, 0.33, 7), (0.70, 0.20, 11), (0.80, 0.36, 8),
                 (0.88, 0.15, 9), (0.28, 0.46, 6), (0.74, 0.47, 6), (0.47, 0.44, 5))
        for fx, fy, size in stars:
            p.setOpacity(0.35 + (size % 3) * 0.18)
            self._star.render(p, QRectF(w * fx, h * fy, size, size))
        p.setOpacity(1.0)

        moon_size = 54
        self._moon.render(p, QRectF(w - moon_size - 26, 22, moon_size, moon_size))

        base = h - 54
        p.setBrush(col_a.darker(125))
        p.setPen(Qt.PenStyle.NoPen)

        dome = QPainterPath()
        dome.addRect(QRectF(0, base + 26, w, 60))
        p.drawPath(dome)

        def _dome(cx, width, height):
            path = QPainterPath()
            r = width / 2
            path.moveTo(cx - r, base + 26)
            path.lineTo(cx - r, base + 8)
            path.arcTo(QRectF(cx - r, base + 8 - height, width, height * 2), 180, -180)
            path.lineTo(cx + r, base + 26)
            path.closeSubpath()
            p.drawPath(path)
            tip = QPainterPath()
            tip.moveTo(cx, base + 8 - height - 12)
            tip.lineTo(cx + 4, base + 8 - height)
            tip.lineTo(cx - 4, base + 8 - height)
            tip.closeSubpath()
            p.drawPath(tip)

        _dome(w * 0.20, 96, 46)
        _dome(w * 0.52, 130, 62)
        _dome(w * 0.82, 74, 36)

        for mx in (w * 0.36, w * 0.68):
            p.drawRect(QRectF(mx - 5, base - 54, 10, 82))
            p.drawEllipse(QPointF(mx, base - 56), 7, 9)

        p.setBrush(QColor(255, 255, 255, 26))
        for i in range(9):
            p.drawRoundedRect(QRectF(w * 0.07 + i * (w * 0.10), base + 6, 5, 8), 2, 2)

        p.restore()

        p.setPen(QColor(240, 250, 244, 215))
        font = QFont(self.family)
        font.setPixelSize(14)
        p.setFont(font)
        p.drawText(QRectF(28, 22, w - 120, 24),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute, self.weekday)

        font.setPixelSize(64)
        font.setWeight(QFont.Weight.Black)
        p.setFont(font)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(28, 44, w - 120, 74),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute, self.day)

        font.setPixelSize(21)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.setPen(QColor("#F2E4C4"))
        p.drawText(QRectF(28, 116, w - 120, 30),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute,
                   "\u200f" + self.month_year)

        from PySide6.QtGui import QFontMetricsF

        font.setPixelSize(12)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        metrics = QFontMetricsF(font)

        badges = (
            ("\u200f" + self.lunar, QColor(38, 66, 110, 210), QColor("#C7D8FF")),
            ("\u200f" + self.greg, QColor(84, 58, 26, 210), QColor("#F3D7A4")),
        )
        x_right = w - 28
        for text, bg, fg in badges:
            if not text:
                continue
            width = metrics.horizontalAdvance(text) + 22
            box = QRectF(x_right - width, 176, width, 24)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bg)
            p.drawRoundedRect(box, 7, 7)
            p.setPen(fg)
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
            x_right -= width + 8
        p.end()


class SeasonArtCard(QWidget):
    """One transparent seasonal illustration: blossom, green tree, autumn tree or snowman."""

    def __init__(self, family: str, pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.family = family
        self.pal = pal
        self.snap = None
        self.stats: dict[str, str] = {}
        self.season = 2
        self.season_name = "پاییز"
        self._phase = 0.0
        self.setMinimumHeight(230)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAutoFillBackground(False)
        self._timer = QTimer(self)
        self._timer.setInterval(55)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        self._timer.start()

    def hideEvent(self, event):  # noqa: N802
        self._timer.stop()
        super().hideEvent(event)

    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def set_data(self, snap, stats: dict[str, str]) -> None:
        self.snap = snap
        self.stats = dict(stats or {})
        jm = int(getattr(snap, "jm", 9) or 9)
        self.season = (jm - 1) // 3
        self.season_name = ("بهار", "تابستان", "پاییز", "زمستان")[self.season]
        self.update()

    def _tick(self) -> None:
        self._phase += 0.035
        self.update()

    def _tree(self, p: QPainter, cx: float, base: float, s: float,
              colors: tuple[str, str, str], fruit: bool = False) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 22))
        p.drawEllipse(QPointF(cx, base + 5), 58 * s, 10 * s)

        # tapered trunk
        trunk_path = QPainterPath()
        trunk_path.moveTo(cx - 8 * s, base)
        trunk_path.cubicTo(cx - 5 * s, base - 28 * s, cx - 4 * s, base - 54 * s, cx - 3 * s, base - 76 * s)
        trunk_path.lineTo(cx + 3 * s, base - 76 * s)
        trunk_path.cubicTo(cx + 4 * s, base - 54 * s, cx + 5 * s, base - 28 * s, cx + 8 * s, base)
        trunk_path.closeSubpath()
        p.setBrush(QColor("#5B3A29"))
        p.drawPath(trunk_path)

        # visible branches, drawn before the canopy
        branches = (
            (cx - 2 * s, base - 62 * s, cx - 36 * s, base - 92 * s, 6.4),
            (cx + 2 * s, base - 66 * s, cx + 34 * s, base - 98 * s, 6.0),
            (cx - 1 * s, base - 74 * s, cx - 18 * s, base - 108 * s, 5.2),
            (cx + 1 * s, base - 72 * s, cx + 16 * s, base - 106 * s, 5.0),
        )
        for x1, y1, x2, y2, width in branches:
            pen = QPen(QColor("#5B3A29"), width * s)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # one cohesive lobed canopy, then a few soft volume patches
        canopy = QPainterPath()
        canopy.moveTo(cx - 52 * s, base - 76 * s)
        canopy.cubicTo(cx - 68 * s, base - 106 * s, cx - 34 * s, base - 132 * s, cx - 8 * s, base - 124 * s)
        canopy.cubicTo(cx + 8 * s, base - 148 * s, cx + 50 * s, base - 136 * s, cx + 58 * s, base - 104 * s)
        canopy.cubicTo(cx + 78 * s, base - 86 * s, cx + 66 * s, base - 56 * s, cx + 40 * s, base - 58 * s)
        canopy.cubicTo(cx + 22 * s, base - 42 * s, cx - 16 * s, base - 42 * s, cx - 30 * s, base - 58 * s)
        canopy.cubicTo(cx - 56 * s, base - 54 * s, cx - 72 * s, base - 62 * s, cx - 52 * s, base - 76 * s)
        canopy.closeSubpath()
        grad = QLinearGradient(0, base - 142 * s, 0, base - 42 * s)
        grad.setColorAt(0.0, QColor(colors[0]).lighter(116))
        grad.setColorAt(0.55, QColor(colors[0]))
        grad.setColorAt(1.0, QColor(colors[2]).darker(108))
        p.setBrush(grad)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(canopy)

        for dx, dy, r, tint in (
            (-28, -94, 26, colors[1]), (8, -112, 28, colors[0]),
            (32, -86, 22, colors[2]), (-4, -74, 21, colors[1]),
        ):
            col = QColor(tint)
            center = QPointF(cx + dx * s, base + dy * s)
            rg = QRadialGradient(center, r * s)
            rg.setColorAt(0.0, QColor(col.red(), col.green(), col.blue(), 115))
            rg.setColorAt(1.0, QColor(col.red(), col.green(), col.blue(), 0))
            p.setBrush(rg)
            p.drawEllipse(center, r * s, r * s)

        # leafy texture inside the canopy
        for i in range(34):
            ang = i * 2.399
            rad = math.sqrt((i + 1) / 34.0) * 0.88
            lx = cx + math.cos(ang) * rad * 56 * s
            ly = base - 92 * s + math.sin(ang) * rad * 46 * s
            col = QColor(colors[i % len(colors)])
            p.setBrush(col.lighter(106) if i % 3 == 0 else col.darker(104))
            p.save()
            p.translate(lx, ly)
            p.rotate((i * 47) % 360)
            p.drawEllipse(QPointF(0, 0), 4.2 * s, 2.6 * s)
            p.restore()

        # small leaf flecks around the silhouette edge
        flecks = (
            (-62, -84), (-52, -108), (-34, -126), (-8, -138), (18, -132), (42, -116),
            (60, -94), (64, -72), (44, -54), (18, -44), (-10, -44), (-36, -52),
            (-58, -64), (4, -118), (28, -104), (-24, -104),
        )
        for i, (dx, dy) in enumerate(flecks):
            col = QColor(colors[i % len(colors)])
            p.setBrush(col.darker(108) if i % 2 else col.lighter(108))
            p.drawEllipse(QPointF(cx + dx * s, base + dy * s), 3.4 * s, 2.4 * s)

        if fruit:
            p.setBrush(QColor("#D9534F"))
            for dx, dy in ((-30, -84), (6, -104), (34, -78), (-8, -68)):
                p.drawEllipse(QPointF(cx + dx * s, base + dy * s), 3.4 * s, 3.4 * s)

    def _blossom_branch(self, p: QPainter, cx: float, base: float, s: float) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 20))
        p.drawEllipse(QPointF(cx + 18 * s, base + 4), 48 * s, 8 * s)
        branch = QPainterPath()
        branch.moveTo(cx + 76 * s, base)
        branch.cubicTo(cx + 34 * s, base - 66 * s, cx - 20 * s, base - 96 * s, cx - 104 * s, base - 150 * s)
        pen = QPen(QColor("#6E4A35"), 8 * s)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(branch)
        twigs = (
            (cx + 18 * s, base - 54 * s, cx - 18 * s, base - 96 * s),
            (cx - 12 * s, base - 88 * s, cx - 6 * s, base - 132 * s),
            (cx - 46 * s, base - 116 * s, cx - 74 * s, base - 128 * s),
            (cx - 76 * s, base - 136 * s, cx - 112 * s, base - 126 * s),
        )
        thin = QPen(QColor("#6E4A35"), 4.2 * s)
        thin.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(thin)
        for x1, y1, x2, y2 in twigs:
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        blooms = (
            (cx + 10 * s, base - 54 * s, 1.0), (cx - 20 * s, base - 98 * s, 1.1),
            (cx - 4 * s, base - 132 * s, 0.9), (cx - 46 * s, base - 116 * s, 1.0),
            (cx - 78 * s, base - 130 * s, 1.0), (cx - 108 * s, base - 148 * s, 1.15),
            (cx - 66 * s, base - 142 * s, 0.8), (cx - 112 * s, base - 124 * s, 0.85),
        )
        p.setPen(Qt.PenStyle.NoPen)
        for bx, by, bs in blooms:
            r = 9.5 * s * bs
            p.setBrush(QColor("#F7A8C4"))
            for k in range(5):
                ang = math.radians(k * 72 + 18)
                p.drawEllipse(QPointF(bx + math.cos(ang) * r * 0.55, by + math.sin(ang) * r * 0.55),
                              r * 0.62, r * 0.62)
            p.setBrush(QColor("#FFF0F5"))
            p.drawEllipse(QPointF(bx, by), r * 0.42, r * 0.42)
            p.setBrush(QColor("#F2C14E"))
            p.drawEllipse(QPointF(bx, by), r * 0.16, r * 0.16)

    def _snowman(self, p: QPainter, cx: float, base: float, s: float) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 28))
        p.drawEllipse(QPointF(cx, base + 5), 46 * s, 9 * s)
        for cy, r in ((base - 34 * s, 34 * s), (base - 78 * s, 26 * s), (base - 113 * s, 19 * s)):
            grad = QRadialGradient(QPointF(cx - r * 0.35, cy - r * 0.4), r * 1.4)
            grad.setColorAt(0, QColor("#FFFFFF"))
            grad.setColorAt(0.7, QColor("#EDF6FF"))
            grad.setColorAt(1, QColor("#CFE2F3"))
            p.setBrush(grad)
            p.drawEllipse(QPointF(cx, cy), r, r)
        # scarf
        p.setBrush(QColor("#E45757"))
        p.drawRoundedRect(QRectF(cx - 21 * s, base - 98 * s, 42 * s, 8 * s), 4 * s, 4 * s)
        p.drawRoundedRect(QRectF(cx + 8 * s, base - 96 * s, 8 * s, 20 * s), 3 * s, 3 * s)
        # hat
        p.setBrush(QColor("#263238"))
        p.drawRoundedRect(QRectF(cx - 21 * s, base - 136 * s, 42 * s, 6 * s), 3 * s, 3 * s)
        p.drawRoundedRect(QRectF(cx - 13 * s, base - 154 * s, 26 * s, 20 * s), 3 * s, 3 * s)
        # face
        p.setBrush(QColor("#263238"))
        p.drawEllipse(QPointF(cx - 6 * s, base - 118 * s), 2.0 * s, 2.0 * s)
        p.drawEllipse(QPointF(cx + 6 * s, base - 118 * s), 2.0 * s, 2.0 * s)
        p.setBrush(QColor("#F39C12"))
        carrot = QPainterPath()
        carrot.moveTo(cx, base - 113 * s)
        carrot.lineTo(cx + 13 * s, base - 110 * s)
        carrot.lineTo(cx, base - 107 * s)
        carrot.closeSubpath()
        p.drawPath(carrot)
        # buttons and arms
        p.setBrush(QColor("#263238"))
        for by in (base - 84 * s, base - 72 * s, base - 60 * s):
            p.drawEllipse(QPointF(cx, by), 2.1 * s, 2.1 * s)
        arm = QPen(QColor("#6B4A2F"), 3 * s)
        arm.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(arm)
        p.drawLine(QPointF(cx - 22 * s, base - 84 * s), QPointF(cx - 44 * s, base - 96 * s))
        p.drawLine(QPointF(cx + 22 * s, base - 84 * s), QPointF(cx + 44 * s, base - 96 * s))

    def _butterfly(self, p: QPainter, x: float, y: float, size: float, phase: float, color: str) -> None:
        flap = 0.35 + 0.65 * abs(math.sin(phase))
        p.save()
        p.translate(x, y)
        p.rotate(math.sin(phase * 0.7) * 18)
        p.setPen(Qt.PenStyle.NoPen)
        for side in (-1, 1):
            p.setBrush(QColor(color))
            p.drawEllipse(QPointF(side * size * 0.55 * flap, -size * 0.18), size * 0.55 * flap, size * 0.72)
            p.setBrush(QColor(255, 255, 255, 110))
            p.drawEllipse(QPointF(side * size * 0.48 * flap, -size * 0.28), size * 0.25 * flap, size * 0.3)
        p.setBrush(QColor("#5B3A29"))
        p.drawEllipse(QPointF(0, 0), size * 0.12, size * 0.5)
        p.restore()

    def _gust(self, p: QPainter, w: float, h: float) -> None:
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k in range(3):
            y = h * (0.30 + k * 0.14)
            shift = ((self._phase * 95 + k * 120) % (w + 240)) - 120
            pen = QPen(QColor(124, 74, 36, 70), 1.4)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            path = QPainterPath()
            path.moveTo(shift, y)
            path.cubicTo(shift + 45, y - 10, shift + 85, y + 9, shift + 135, y - 2)
            p.drawPath(path)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        w, h = float(self.width()), float(self.height())
        cx = w * 0.5
        base = h - 26.0
        s = max(0.9, min(w / 300.0, h / 190.0))
        phase = self._phase
        p.setPen(Qt.PenStyle.NoPen)

        if self.season == 0:
            # spring: gentle branch sway, drifting petals, two butterflies
            p.save()
            p.translate(cx, base)
            p.rotate(math.sin(phase * 0.75) * 0.9)
            p.translate(-cx, -base)
            self._blossom_branch(p, cx, base, s)
            p.restore()
            p.setPen(Qt.PenStyle.NoPen)
            for i in range(12):
                t = (phase * 0.032 + i * 0.083) % 1.0
                x = w * (0.10 + 0.80 * ((i * 0.618 + 0.12) % 1.0)) + math.sin(phase * 1.4 + i) * 22
                y = h * (0.12 + 0.72 * t)
                p.setBrush(QColor(247, 168, 196, 215))
                p.save()
                p.translate(x, y)
                p.rotate((phase * 65 + i * 43) % 360)
                p.drawEllipse(QPointF(0, 0), 4.8, 2.0)
                p.restore()
            for b in range(2):
                bx = w * (0.28 + 0.38 * ((phase * 0.045 + b * 0.55) % 1.0))
                by = h * (0.38 + 0.10 * math.sin(phase * 1.2 + b * 2.1))
                self._butterfly(p, bx, by, 7.5, phase * 3.2 + b * 1.7,
                                "#F2A93B" if b == 0 else "#F7A8C4")
        elif self.season == 3:
            self._snowman(p, cx, base, s)
            p.setPen(Qt.PenStyle.NoPen)
            for i in range(30):
                speed = 0.018 + (i % 5) * 0.007
                t = (phase * speed + i * 0.061) % 1.0
                x = w * (0.04 + 0.92 * ((i * 0.618 + 0.08) % 1.0)) + math.sin(phase * 0.9 + i) * 14
                y = h * (0.06 + 0.88 * t)
                r = 1.3 + (i % 4) * 0.55
                p.setBrush(QColor(210, 230, 250, 220 if i % 3 else 170))
                p.drawEllipse(QPointF(x, y), r, r)
        else:
            if self.season == 1:
                colors = ("#5FA84E", "#7FC35D", "#3F8C43")
                fruit = True
            else:
                colors = ("#E07A2F", "#C94F2E", "#F2A93B")
                fruit = False
            sway = math.sin(phase * 0.8) * (1.4 if self.season == 2 else 0.9)
            p.save()
            p.translate(cx, base)
            p.rotate(sway)
            p.translate(-cx, -base)
            self._tree(p, cx, base, s, colors, fruit=fruit)
            p.restore()
            p.setPen(Qt.PenStyle.NoPen)

            if self.season == 2:
                self._gust(p, w, h)
                p.setPen(Qt.PenStyle.NoPen)
                for i in range(14):
                    t = (phase * 0.045 + i * 0.071) % 1.0
                    wind = math.sin(phase * 0.9 + i * 1.3) * 34 + math.sin(phase * 0.35) * 26
                    x = (w * (0.06 + 0.88 * ((i * 0.618 + 0.17) % 1.0)) + wind + phase * 18) % (w + 60) - 30
                    y = h * (0.16 + 0.70 * t)
                    p.setBrush(QColor(224, 122, 47, 225) if i % 2 else QColor(201, 79, 46, 220))
                    p.save()
                    p.translate(x, y)
                    p.rotate((phase * 110 + i * 47) % 360)
                    p.drawEllipse(QPointF(0, 0), 5.0, 2.1)
                    p.restore()
            else:
                # summer: warm fireflies and slow shimmer
                p.setPen(Qt.PenStyle.NoPen)
                for i in range(10):
                    x = w * (0.10 + 0.80 * ((i * 0.618 + 0.20) % 1.0)) + math.sin(phase * 0.7 + i) * 18
                    y = h * (0.22 + 0.52 * ((i * 0.137 + 0.1) % 1.0)) + math.cos(phase * 0.6 + i) * 9
                    pulse = 0.45 + 0.55 * abs(math.sin(phase * 1.6 + i))
                    glow = QRadialGradient(QPointF(x, y), 8)
                    glow.setColorAt(0.0, QColor(255, 224, 130, int(150 * pulse)))
                    glow.setColorAt(1.0, QColor(255, 224, 130, 0))
                    p.setBrush(glow)
                    p.drawEllipse(QPointF(x, y), 8, 8)
                    p.setBrush(QColor(255, 240, 170, int(220 * pulse)))
                    p.drawEllipse(QPointF(x, y), 1.7, 1.7)
        p.end()


class SvgIcon(QWidget):
    """Renders inline SVG markup, tinted with the palette accent."""

    def __init__(self, name: str, color: str = "#1FA97A", size: int = 30, parent=None):
        super().__init__(parent)
        self.name = name
        self.color = color
        self.setFixedSize(size, size)
        self._renderer = None
        self._build()

    def _build(self) -> None:
        from PySide6.QtSvg import QSvgRenderer

        markup = SVG_ICONS.get(self.name, SVG_ICONS["star"]).replace("{c}", self.color)
        self._renderer = QSvgRenderer(QByteArray(markup.encode("utf-8")))

    def set_color(self, color: str) -> None:
        self.color = color
        self._build()
        self.update()

    def set_kind(self, name: str) -> None:
        if name != self.name:
            self.name = name
            self._build()
            self.update()

    def paintEvent(self, event):  # noqa: N802
        if self._renderer is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self._renderer.render(p, QRectF(0, 0, self.width(), self.height()))
        p.end()


def tool_icon(label: str) -> str:
    if label.startswith("ویجت"):
        return "plus"
    if "تکثیر" in label:
        return "copy"
    if "پاک" in label or "حذف" in label:
        return "trash"
    if "واگرد" in label:
        return "undo"
    if "بازگرد" in label:
        return "redo"
    if "همه" in label:
        return "all"
    if "اضافه" in label:
        return "link"
    if "جدا" in label:
        return "unlink"
    if "JSON" in label:
        return "code"
    return "star"


class IconButton(QPushButton):
    """Compact toolbar button with a real vector icon + Persian label."""

    def __init__(self, text: str, icon: str, color: str = "#1FA97A", parent=None):
        super().__init__(text, parent)
        self.icon_name = icon
        from PySide6.QtSvg import QSvgRenderer
        markup = SVG_ICONS.get(icon, SVG_ICONS["star"]).replace("{c}", color)
        self._renderer = QSvgRenderer(QByteArray(markup.encode("utf-8")))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(28)
        font = QFont(self.font())
        font.setPixelSize(11)
        font.setWeight(QFont.Weight.DemiBold)
        self.setFont(font)
        rgb = QColor(color)
        hover = f"rgba({rgb.red()},{rgb.green()},{rgb.blue()},34)"
        self.setStyleSheet(
            "QPushButton{border:1px solid rgba(120,120,120,70);border-radius:7px;"
            "padding:3px 8px;background:rgba(128,128,128,16);}"
            f"QPushButton:hover{{border-color:{color};background:{hover};}}"
        )

    def paintEvent(self, event):  # noqa: N802
        super().paintEvent(event)
        if self._renderer is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        # RTL: icon sits on the right side of the label
        self._renderer.render(p, QRectF(self.width() - 21, 6, 15, 15))


class _Null:
    """Placeholder for controls that were removed from the rebuilt design tab."""

    def __getattr__(self, name):
        return self

    def __call__(self, *args, **kwargs):
        return self

    def __bool__(self):
        return False

    def items(self):
        return []

    def findData(self, *args):
        return -1


def corner_icon(key: str, color: str) -> "QIcon":
    """Crisp HiDPI screen-anchor glyph for the 3x3 position matrix."""
    from PySide6.QtGui import QIcon, QPainter, QPen, QPixmap

    pm = QPixmap(48, 48)
    pm.fill(Qt.GlobalColor.transparent)
    pm.setDevicePixelRatio(3.0)  # logical 16x16px, ultra-sharp on Windows HiDPI
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    col = QColor(color)
    frame_col = QColor(col.red(), col.green(), col.blue(), 125)
    p.setPen(QPen(frame_col, 1.15))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(1.2, 1.8, 13.6, 12.4), 2.5, 2.5)

    # Subtle alignment ticks when centered ("mc")
    if key == "mc":
        guide = QColor(col.red(), col.green(), col.blue(), 95)
        p.setPen(QPen(guide, 0.85, Qt.PenStyle.DotLine))
        p.drawLine(QPointF(8.0, 2.2), QPointF(8.0, 13.8))
        p.drawLine(QPointF(1.6, 8.0), QPointF(14.4, 8.0))

    # Crisp snapped miniature widget tile inside screen frame
    xs = {"l": 2.4, "c": 5.3, "r": 8.2}
    ys = {"t": 3.0, "m": 6.0, "b": 9.0}
    row_k, col_k = key[0], key[1]
    tile = QRectF(xs.get(col_k, 5.3), ys.get(row_k, 6.0), 5.4, 4.0)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(col)
    p.drawRoundedRect(tile, 1.4, 1.4)
    p.end()
    return QIcon(pm)


class PosGridButton(QPushButton):
    """Self-painted crisp screen-zone button for the 3x3 monitor matrix."""

    def __init__(self, key: str, label: str, pal: theme.Palette, parent=None):
        super().__init__("", parent)
        self.key = key
        self.pal = pal
        self._hover = False
        self.setFixedSize(29, 20)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(label)
        self.setFlat(True)
        self.setStyleSheet("QPushButton{background:transparent;border:none;padding:0;margin:0;}")

    def set_palette_theme(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def enterEvent(self, event):  # noqa: N802
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):  # noqa: N802
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(0.6, 0.6, self.width() - 1.2, self.height() - 1.2)
        acc = theme.qc(self.pal.accent)
        dark = self.pal.bg_top.startswith(("#1", "#0"))

        # Subtle cell fill
        if self._hover:
            p.setBrush(QColor(acc.red(), acc.green(), acc.blue(), 46))
            p.setPen(QPen(QColor(acc.red(), acc.green(), acc.blue(), 190), 1.1))
        else:
            bg = QColor(255, 255, 255, 14) if dark else QColor(15, 23, 42, 10)
            bd = QColor(255, 255, 255, 26) if dark else QColor(15, 23, 42, 24)
            p.setBrush(bg)
            p.setPen(QPen(bd, 0.8))
        p.drawRoundedRect(r, 4.0, 4.0)

        row_k, col_k = self.key[0], self.key[1]
        pad_x, pad_y = 4.0, 3.2
        ix0, iy0 = pad_x, pad_y
        ix1, iy1 = self.width() - pad_x, self.height() - pad_y
        cx, cy = self.width() / 2.0, self.height() / 2.0

        glyph_col = QColor(acc) if self._hover else QColor(acc.red(), acc.green(), acc.blue(), 225)
        guide_col = QColor(acc.red(), acc.green(), acc.blue(), 110 if self._hover else 75)

        if self.key == "mc":
            # Crosshair + crisp centered anchor block
            p.setPen(QPen(guide_col, 1.0))
            p.drawLine(QPointF(ix0, cy), QPointF(ix1, cy))
            p.drawLine(QPointF(cx, iy0), QPointF(cx, iy1))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glyph_col)
            p.drawRoundedRect(QRectF(cx - 4.8, cy - 3.3, 9.6, 6.6), 2.0, 2.0)
            p.setBrush(QColor("#FFFFFF" if dark or self.pal.today_text == "#FFFFFF" else "#0F172A"))
            p.drawEllipse(QPointF(cx, cy), 1.3, 1.3)
        elif row_k in ("t", "b") and col_k in ("l", "r"):
            # Crisp corner L-bracket + tucked pill inside the corner
            sx = ix0 if col_k == "l" else ix1
            sy = iy0 if row_k == "t" else iy1
            dx = 6.2 if col_k == "l" else -6.2
            dy = 5.2 if row_k == "t" else -5.2
            pen = QPen(glyph_col, 1.7)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawLine(QPointF(sx, sy + dy), QPointF(sx, sy))
            p.drawLine(QPointF(sx, sy), QPointF(sx + dx, sy))
            # Small snapped block inside corner
            bx = sx + (2.1 if col_k == "l" else -6.3)
            by = sy + (2.0 if row_k == "t" else -5.2)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(acc.red(), acc.green(), acc.blue(), 175 if self._hover else 145))
            p.drawRoundedRect(QRectF(bx, by, 4.2, 3.2), 1.0, 1.0)
        elif row_k in ("t", "b") and col_k == "c":
            # Edge bar flush top/bottom
            y_bar = iy0 if row_k == "t" else iy1 - 3.6
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glyph_col)
            p.drawRoundedRect(QRectF(cx - 6.0, y_bar, 12.0, 3.6), 1.5, 1.5)
            p.setPen(QPen(guide_col, 1.0))
            p.drawLine(QPointF(cx, iy0 + 1.5 if row_k == "t" else iy0), QPointF(cx, iy1 if row_k == "t" else iy1 - 1.5))
        else:
            # Left or right vertical edge bar (ml, mr)
            x_bar = ix0 if col_k == "l" else ix1 - 4.0
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glyph_col)
            p.drawRoundedRect(QRectF(x_bar, cy - 4.8, 4.0, 9.6), 1.5, 1.5)
            p.setPen(QPen(guide_col, 1.0))
            p.drawLine(QPointF(ix0 + 1.5 if col_k == "l" else ix0, cy), QPointF(ix1 if col_k == "l" else ix1 - 1.5, cy))
        p.end()


KIND_ICONS = {
    "day": "day_badge", "weekday": "week_strip", "month": "cal_grid", "year": "year_page",
    "numeric": "hash", "numeric_short": "hash_small", "greg_date": "cal_latin",
    "hijri_date": "hijri", "time": "clock", "time_sec": "clock_tick",
    "world_clock": "world_clock", "world_clock_card": "world_clock", "world_dial": "world_clock",
    "world_clock_list": "globe", "world_city_clock": "clock", "icon": "sparkles",
    "sunrise": "sunrise", "sunset": "sunset", "nextprayer": "mosque",
    "prayer_item": "mosque", "event": "event_star", "intl": "globe",
    "year_progress": "progress_ring", "season": "season_leaf", "reminder_card": "reminder_card",
    "weather_card": "weather_card", "weather_icon": "sun_noon", "weather_temp": "thermo", "weather_cond": "cloud",
    "weather_metric": "droplet",
    "market_board": "chart", "market_iran": "coin", "market_crypto": "bitcoin",
    "market_global": "globe_usd", "market_ticker": "copper", "market_value": "gold_bar",
}


PART_PREVIEW_INFO: dict[str, tuple[str, str]] = {
    "day": ("تقویم", "عدد بزرگ روز ماه شمسی روی ویجت"),
    "weekday": ("تقویم", "نام روز هفته (مثلاً سه‌شنبه یا آدینه)"),
    "month": ("تقویم", "نام ماه شمسی جاری"),
    "year": ("تقویم", "سال هجری شمسی"),
    "numeric": ("تقویم", "تاریخ کامل عددی مثل ۱۴۰۵/۰۹/۱۳"),
    "numeric_short": ("تقویم", "تاریخ فشرده دو‌رقمی مثل ۰۵/۰۹/۱۳"),
    "greg_date": ("تقویم", "تاریخ میلادی متناظر با امروز"),
    "hijri_date": ("تقویم", "تاریخ هجری قمری مطابق تقویم رسمی"),
    "time": ("زمان", "ساعت دیجیتال دقیق با به‌روزرسانی لحظه‌ای"),
    "time_sec": ("زمان", "ساعت دیجیتال به همراه نمایش ثانیه"),
    "world_clock": ("ساعت جهانی", "ساعت زندهٔ شهرهای جهانی انتخابی در یک خط"),
    "world_clock_card": ("ساعت جهانی", "کارت آنالوگ و دیجیتال شهر (در ویجت یا کلیک‌راست ← تفکیک، اجزای قابل حذف/جابجایی می‌سازد)"),
    "world_dial": ("ساعت جهانی", "صفحهٔ ساعت آنالوگ مستقل تک‌شهر (قابل کشیدن بین ویجت‌ها و تنظیم شهر)"),
    "world_clock_list": ("ساعت جهانی", "نوار ساعت‌های جهانی؛ با تفکیک می‌توانی هر شهر یا آیتم را جابجا یا حذف کنی"),
    "world_city_clock": ("ساعت جهانی", "ساعت دیجیتال تک‌شهر دلخواه برای چیدمان آزاد"),
    "icon": ("طراحی", "آیکن برداری با محفظهٔ کیپ و هم‌اندازهٔ آیکن (تغییر سایز با کشیدن گوشه یا اسلایدر)"),
    "sunrise": ("اوقات", "ساعت طلوع آفتاب به افق شهر"),
    "sunset": ("اوقات", "ساعت غروب آفتاب به افق شهر"),
    "nextprayer": ("اوقات", "زمان اذان یا وقت شرعی پیشِ‌رو"),
    "prayer_item": ("اوقات", "انتخاب دقیق یک وقت شرعی (مثل فقط اذان ظهر، مغرب، صبح و...)"),
    "event": ("مناسبت", "مناسبت رسمی تقویم (تکی یا نمایش همهٔ مناسبت‌های روز)"),
    "intl": ("مناسبت", "مناسبت‌های غیررسمی و روزهای جهانی تقویم"),
    "year_progress": ("تقویم", "درصد سپری‌شده از سال شمسی"),
    "season": ("تقویم", "فصل جاری و شمارش روز/هفتهٔ سال"),
    "reminder_card": ("یادآور", "یادآور زنده؛ در ویجت خالی یا با «تفکیک» به آیکن، عنوان، زمان و نوار خط‌کش تبدیل می‌شود"),
    "weather_card": ("آب‌وهوا", "کارت آب‌وهوا؛ قابل تفکیک به آیکن متحرک، دما، شهر، وضعیت، کمینه/بیشینه و رطوبت"),
    "weather_icon": ("آب‌وهوا", "آیکن زنده و متحرک وضعیت آب‌وهوا با محفظهٔ کیپ"),
    "weather_temp": ("آب‌وهوا", "دمای فعلی شهر به سانتی‌گراد"),
    "weather_cond": ("آب‌وهوا", "توضیح کوتاه وضعیت آسمان شهر"),
    "weather_metric": ("آب‌وهوا", "شاخص تکی هوا: رطوبت، سرعت باد، حس دما، کمینه/بیشینه یا فردا"),
    "market_board": ("بازار", "تابلو یکپارچهٔ ارز، سکه، طلا، رمزارز و کالاهای جهانی"),
    "market_iran": ("بازار", "نرخ زندهٔ دلار آزاد، سکه امامی و طلای ۱۸ عیار"),
    "market_crypto": ("بازار", "قیمت لحظه‌ای بیت‌کوین، اتریوم و تتر (تومان و دلار)"),
    "market_global": ("بازار", "انس جهانی طلا، نقره، مس و نفت برنت"),
    "market_ticker": ("بازار", "کارتک تک‌نماد (فقط مس، فقط بیت‌کوین، فقط طلا و... قابل انتخاب)"),
    "market_value": ("بازار", "متن سادهٔ قیمت تک‌نماد دلخواه (مناسب ترکیب با آیکن دلخواه)"),
}


class PartHoverPreview(QFrame):
    """Fast animated hover card describing a designer add-on before OS tooltip fires."""

    def __init__(self, app_ref, family: str, pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.app = app_ref
        self.family = family
        self.pal = pal
        self._kind = ""
        self._target_chip: QWidget | None = None
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFixedWidth(258)
        self.hide()

        self._eff = QGraphicsOpacityEffect(self)
        self._eff.setOpacity(0.0)
        self.setGraphicsEffect(self._eff)

        self._fade = QPropertyAnimation(self._eff, b"opacity", self)
        self._fade.setDuration(130)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._pos_anim = QPropertyAnimation(self, b"pos", self)
        self._pos_anim.setDuration(140)
        self._pos_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._show_timer = QTimer(self)
        self._show_timer.setSingleShot(True)
        self._show_timer.setInterval(85)
        self._show_timer.timeout.connect(self._reveal)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(8)
        self._icon = SvgIcon("star", pal.accent, 22)
        head.addWidget(self._icon)

        self._title = QLabel("")
        tf = QFont(family)
        tf.setPixelSize(12)
        tf.setWeight(QFont.Weight.Bold)
        self._title.setFont(tf)
        head.addWidget(self._title, 1)

        self._badge = QLabel("")
        bf = QFont(family)
        bf.setPixelSize(10)
        bf.setWeight(QFont.Weight.DemiBold)
        self._badge.setFont(bf)
        self._badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        head.addWidget(self._badge)
        lay.addLayout(head)

        self._desc = QLabel("")
        self._desc.setWordWrap(True)
        df = QFont(family)
        df.setPixelSize(11)
        self._desc.setFont(df)
        lay.addWidget(self._desc)

        self._sample_box = QFrame()
        self._sample_box.setObjectName("SampleBox")
        sbl = QHBoxLayout(self._sample_box)
        sbl.setContentsMargins(8, 5, 8, 5)
        sbl.setSpacing(6)
        lbl_live = QLabel("نمونه:")
        lf = QFont(family)
        lf.setPixelSize(10)
        lbl_live.setFont(lf)
        self._lbl_live = lbl_live
        sbl.addWidget(lbl_live)
        self._sample = QLabel("—")
        sf = QFont(family)
        sf.setPixelSize(11)
        sf.setWeight(QFont.Weight.Bold)
        self._sample.setFont(sf)
        self._sample.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        sbl.addWidget(self._sample, 1)
        lay.addWidget(self._sample_box)

        self._hint = QLabel("بکشید روی بوم یا دابل‌کلیک کنید")
        hf = QFont(family)
        hf.setPixelSize(10)
        self._hint.setFont(hf)
        lay.addWidget(self._hint)

        self.apply_palette(pal)

    def apply_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        bg = theme._mix(pal.bg_top, pal.accent, 0.08)
        bd = theme._mix(pal.bg_top, pal.accent, 0.55)
        box_bg = theme._mix(pal.bg_top, pal.text, 0.07)
        badge_bg = theme._mix(pal.bg_top, pal.accent, 0.22)
        self.setStyleSheet(
            f"PartHoverPreview {{ background: {bg}; border: 1.5px solid {bd}; border-radius: 12px; }}"
        )
        self._title.setStyleSheet(f"color: {pal.text}; background: transparent; border: none;")
        self._desc.setStyleSheet(f"color: {pal.muted}; background: transparent; border: none;")
        self._lbl_live.setStyleSheet(f"color: {pal.muted}; background: transparent; border: none;")
        self._sample.setStyleSheet(f"color: {pal.accent}; background: transparent; border: none;")
        self._hint.setStyleSheet(f"color: {pal.muted}; background: transparent; border: none;")
        self._badge.setStyleSheet(
            f"background: {badge_bg}; color: {pal.accent}; border: none; border-radius: 6px; padding: 1px 7px;"
        )
        self._sample_box.setStyleSheet(
            f"QFrame#SampleBox {{ background: {box_bg}; border: 1px solid {theme._mix(pal.bg_top, pal.text, 0.14)}; border-radius: 7px; }}"
        )

    def _sample_value(self, kind: str) -> str:
        if kind == "reminder_card":
            rems = rem_mod.upcoming_reminders(getattr(self.app, "reminders", []), limit=1)
            if rems:
                return f"{rems[0][0].title} ({rem_mod.format_occ_persian(rems[0][1])})"
            return "کارت یادآور و طیف رنگ هوشمند"
        if kind == "weather_card":
            w = getattr(self.app, "weather", None)
            if w:
                return f"{jalali.fa_num(w.temp_c)}° — {w.cond_fa}"
            return "۱۲° — آفتابی"
        if kind == "weather_temp":
            w = getattr(self.app, "weather", None)
            return f"{jalali.fa_num(w.temp_c)}°" if w else "۱۲°"
        if kind == "weather_cond":
            w = getattr(self.app, "weather", None)
            return w.cond_fa if w else "آفتابی و صاف"
        if kind == "market_board":
            return "دلار · سکه · طلا · رمزارز"
        if kind == "market_iran":
            m = getattr(self.app, "market", None)
            usd = m.assets.get("usd_free") if m else None
            if usd and usd.toman:
                return f"دلار {market_weather.fmt_toman(usd.toman)} ت"
            return "دلار آزاد · سکه · طلا"
        if kind == "market_crypto":
            m = getattr(self.app, "market", None)
            btc = m.assets.get("btc") if m else None
            if btc and btc.usd:
                return f"BTC {market_weather.fmt_usd(btc.usd)}"
            return "بیت‌کوین · اتریوم · تتر"
        if kind == "market_global":
            m = getattr(self.app, "market", None)
            au = m.assets.get("global_gold") if m else None
            if au and au.usd:
                return f"انس طلا {market_weather.fmt_usd(au.usd)}"
            return "انس طلا · مس · نفت برنت"
        if kind in ("market_ticker", "market_value"):
            m = getattr(self.app, "market", None)
            cu = m.assets.get("global_copper") if m else None
            if cu and cu.usd:
                return f"مس جهانی {market_weather.fmt_usd(cu.usd)}"
            return "مس جهانی · بیت‌کوین · طلا"
        if kind == "prayer_item":
            return "اذان ظهر ۱۲:۰۴"
        if kind == "world_clock_card":
            return "ساعت آنالوگ شهر"
        if kind == "world_dial":
            return "صفحه آنالوگ تک‌شهر"
        if kind == "weather_icon":
            return "آیکن متحرک آسمان"
        if kind == "world_clock_list":
            return "لندن · نیویورک · توکیو"
        if kind == "world_city_clock":
            return "لندن ۱۴:۳۰"
        if kind == "icon":
            return "۲۶ آیکن برداری"
        if kind == "weather_metric":
            w = getattr(self.app, "weather", None)
            return f"رطوبت {jalali.fa_num(w.humidity)}٪" if w else "رطوبت · باد · فردا"
        if kind == "reminder_card":
            return "یادآور زنده"
        fallbacks = {
            "sunrise": "۰۶:۵۸",
            "sunset": "۱۶:۵۱",
            "nextprayer": "ظهر ۱۱:۵۴",
            "event": "مناسبت رسمی روز",
            "intl": "روز جهانی",
            "world_clock": "تهران / لندن",
            "time": "۱۴:۳۰",
            "time_sec": "۱۴:۳۰:۱۵",
            "year_progress": "۷۲٪ از سال",
            "season": "پاییز · هفتهٔ ۳۸",
        }
        try:
            texts = layout_mod.texts_for(self.app.snap)
            val = texts.get(kind, "")
            return val if val else fallbacks.get(kind, "۱۴۰۵/۰۹/۱۳")
        except Exception:
            return fallbacks.get(kind, "۱۴۰۵/۰۹/۱۳")

    def schedule_show(self, chip: PartChip) -> None:
        self._target_chip = chip
        self._kind = chip.kind
        cat, desc = PART_PREVIEW_INFO.get(chip.kind, ("افزودنی", chip.label))
        self._icon.set_kind(chip.icon_name)
        self._icon.set_color(self.pal.accent)
        self._title.setText(chip.label)
        self._badge.setText(cat)
        self._desc.setText(desc)
        self._sample.setText(self._sample_value(chip.kind))
        self.adjustSize()
        if self.isVisible():
            self._show_timer.stop()
            self._reveal()
        else:
            self._show_timer.start()

    def _reveal(self) -> None:
        chip = self._target_chip
        host = self.parentWidget()
        if chip is None or host is None or not chip.isVisible():
            return
        top_left = chip.mapTo(host, QPoint(0, 0))
        cw, ch = chip.width(), chip.height()
        pw, ph = self.width(), self.height()
        x = top_left.x() + (cw - pw) // 2
        x = max(18, min(host.width() - pw - 18, x))
        y = top_left.y() + ch + 8
        if y + ph > host.height() - 18:
            y = max(18, top_left.y() - ph - 8)
        self.move(x, y)
        self.show()
        self.raise_()
        self._fade.stop()
        self._fade.setStartValue(0.0 if self._eff.opacity() < 0.1 else self._eff.opacity())
        self._fade.setEndValue(1.0)
        self._fade.start()
        self._pos_anim.stop()
        self._pos_anim.setStartValue(QPoint(x, y + 6))
        self._pos_anim.setEndValue(QPoint(x, y))
        self._pos_anim.start()

    def cancel_or_hide(self) -> None:
        self._show_timer.stop()
        self._target_chip = None
        self._fade.stop()
        self._pos_anim.stop()
        self._eff.setOpacity(0.0)
        self.hide()


PART_SHORT_LABELS: dict[str, str] = {
    "day": "روز", "weekday": "هفته", "month": "ماه", "year": "سال",
    "numeric": "تاریخ", "numeric_short": "کوتاه", "greg_date": "میلادی", "hijri_date": "قمری",
    "time": "ساعت", "time_sec": "ثانیه", "sunrise": "طلوع", "sunset": "غروب",
    "nextprayer": "اذان بعد", "prayer_item": "اذان تکی", "event": "رسمی", "intl": "غیررسمی",
    "year_progress": "پیشرفت", "season": "فصل", "reminder_card": "یادآور",
    "world_clock_card": "تک‌شهر آنالوگ", "world_dial": "ساعت آنالوگ", "world_clock_list": "نوار جهانی",
    "world_city_clock": "تک‌شهر متن", "world_clock": "ساعت جهانی",
    "icon": "آیکن دلخواه",
    "weather_card": "کارت هوا", "weather_icon": "آیکن هوا", "weather_temp": "دما", "weather_cond": "وضعیت", "weather_metric": "جزئیات",
    "market_board": "تابلو بازار", "market_iran": "دلار و طلا", "market_crypto": "رمزارز",
    "market_global": "جهانی", "market_ticker": "تک‌نماد (کارت)", "market_value": "قیمت تکی",
}


class PartChip(QPushButton):
    """Draggable, clickable pill representing a calendar or studio element."""

    double_clicked = Signal(str)
    hovered_in = Signal(object)
    hovered_out = Signal(object)

    def __init__(self, kind: str, label: str, pal: theme.Palette, parent=None):
        short_lbl = PART_SHORT_LABELS.get(kind, label)
        super().__init__(short_lbl, parent)
        self.kind = kind
        self.label = label
        self.icon_name = KIND_ICONS.get(kind, "star")
        self.pal = pal
        self._press_pos: QPoint | None = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setFixedHeight(30)
        self.setIconSize(QSize(17, 17))
        self.apply_palette(pal)

    def apply_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        accent = theme.qc(pal.accent).name()
        fg = theme.qc(pal.text).name()
        bg = theme._mix(pal.bg_top, pal.text, 0.08)
        bg_hover = theme._mix(pal.bg_top, pal.accent, 0.18)
        border = theme._mix(pal.bg_top, pal.text, 0.18)
        self.setIcon(svg_qicon(self.icon_name, accent, 17))
        self.setStyleSheet(
            f"QPushButton{{background:{bg}; color:{fg}; border:1px solid {border};"
            f"border-radius:9px; padding:0 8px; font-size:10.5px; font-weight:600;}}"
            f"QPushButton:hover{{border-color:{accent}; background:{bg_hover};}}"
        )

    def enterEvent(self, event):  # noqa: N802
        self.hovered_in.emit(self)
        super().enterEvent(event)

    def leaveEvent(self, event):  # noqa: N802
        self.hovered_out.emit(self)
        super().leaveEvent(event)

    def mousePressEvent(self, event):  # noqa: N802
        QToolTip.hideText()
        self.hovered_out.emit(self)
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):  # noqa: N802
        if (
            self._press_pos is not None
            and (event.buttons() & Qt.MouseButton.LeftButton)
            and (event.position().toPoint() - self._press_pos).manhattanLength()
            >= QApplication.startDragDistance()
        ):
            self._press_pos = None
            QToolTip.hideText()
            self.hovered_out.emit(self)
            mime = QMimeData()
            mime.setText(self.kind)
            drag = QDrag(self)
            drag.setMimeData(mime)
            pm = self.grab()
            drag.setPixmap(pm)
            drag.setHotSpot(QPoint(pm.width() // 2, pm.height() // 2))
            drag.exec(Qt.DropAction.CopyAction)
            return
        super().mouseMoveEvent(event)

    def mouseDoubleClickEvent(self, event):  # noqa: N802
        QToolTip.hideText()
        self.hovered_out.emit(self)
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit(self.kind)
        super().mouseDoubleClickEvent(event)


class PartsList(QListWidget):
    """Horizontal parts catalogue; every entry can be dragged onto the Canvas."""

    def startDrag(self, supportedActions):  # noqa: N802
        item = self.currentItem()
        if item is None:
            return
        kind = str(item.data(Qt.ItemDataRole.UserRole) or "")
        if not kind:
            return
        mime = QMimeData()
        mime.setText(kind)
        drag = QDrag(self)
        drag.setMimeData(mime)
        pixmap = QPixmap(130, 30)
        pixmap.fill(QColor("#22323C"))
        painter = QPainter(pixmap)
        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(self.font())
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, item.text())
        painter.end()
        drag.setPixmap(pixmap)
        drag.setHotSpot(QPoint(12, 15))
        drag.exec(supportedActions)


class StatusStrip(QWidget):
    """Slim clickable bar with the full Persian date."""

    clicked = Signal()

    def __init__(self, pal: theme.Palette, text: str = "", parent=None):
        super().__init__(parent)
        self.pal = pal
        self.text = text
        self._hover = False
        self.setFixedHeight(36)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_text(self, text: str) -> None:
        self.text = text
        self.update()

    def set_palette_theme(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def enterEvent(self, event):  # noqa: N802
        self._hover = True
        self.update()

    def leaveEvent(self, event):  # noqa: N802
        self._hover = False
        self.update()

    def mouseReleaseEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        grad = QLinearGradient(0, 0, self.width(), 0)
        grad.setColorAt(0.0, QColor(self.pal.header_a))
        grad.setColorAt(0.5, QColor(self.pal.header_b))
        grad.setColorAt(1.0, QColor(self.pal.header_c))
        p.setBrush(grad)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(rect, 9, 9)

        if self._hover:
            p.setBrush(QColor(255, 255, 255, 26))
            p.drawRoundedRect(rect, 9, 9)

        font = QFont(self.font())
        font.setPixelSize(13)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.setPen(QColor(self.pal.today_text))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.text)

        p.end()


class Divider(QWidget):
    """Vertical gradient separator with a soft glow."""

    def __init__(self, pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.pal = pal
        self.setFixedWidth(3)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)

    def set_palette_theme(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0.0, QColor(31, 169, 122, 0))
        grad.setColorAt(0.5, QColor(31, 169, 122, 150))
        grad.setColorAt(1.0, QColor(31, 169, 122, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawRoundedRect(QRectF(1, 6, 1.6, self.height() - 12), 1, 1)
        glow = QColor(31, 169, 122, 40)
        p.setBrush(glow)
        p.drawRoundedRect(QRectF(0, 6, 3, self.height() - 12), 1.5, 1.5)
        p.end()


class PositionMap(QWidget):
    """Miniature of the screen holding one or more widget rectangles."""

    moved = Signal(int, int, int)
    picked = Signal(int)

    COLORS = ("#22C58B", "#5B9CFF", "#E0A85C", "#E5679B", "#9C86F0")

    def __init__(self, pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.pal = pal
        self.screen = QRect(0, 0, 1920, 1080)
        self.targets: list[tuple[int, QRect, bool]] = []
        self._drag: QPoint | None = None
        self._drag_index = -1
        self.setMinimumSize(200, 150)
        self.setCursor(Qt.CursorShape.ArrowCursor)

    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def sizeHint(self):  # noqa: N802
        return QSize(288, 196)

    def set_state(self, screen: QRect, targets) -> None:
        self.screen = screen
        if isinstance(targets, QRect):
            self.targets = [(0, targets, True)]
        else:
            self.targets = list(targets)
        self.update()

    def _frame(self):
        margin = 6.0
        scale = min((self.width() - margin * 2) / max(1, self.screen.width()),
                    (self.height() - margin * 2) / max(1, self.screen.height()))
        w = self.screen.width() * scale
        h = self.screen.height() * scale
        return (self.width() - w) / 2, (self.height() - h) / 2, w, h, scale

    def _rect_of(self, target: QRect, scale: float) -> QRectF:
        ox, oy, _w, _h, _s = self._frame()
        return QRectF(
            ox + (target.x() - self.screen.x()) * scale,
            oy + (target.y() - self.screen.y()) * scale,
            max(7.0, target.width() * scale),
            max(6.0, target.height() * scale),
        )

    def _index_at(self, pos) -> int:
        _x, _y, _w, _h, scale = self._frame()
        for index, target, _selected in reversed(self.targets):
            if self._rect_of(target, scale).adjusted(-5, -5, 5, 5).contains(pos):
                return index
        return -1

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        x, y, w, h, scale = self._frame()
        grad = QLinearGradient(x, y, x, y + h)
        grad.setColorAt(0, QColor(theme._mix(self.pal.bg_top, self.pal.text, 0.10)))
        grad.setColorAt(1, QColor(theme._mix(self.pal.bg_top, self.pal.text, 0.04)))
        p.setBrush(grad)
        p.setPen(QPen(theme.qc(self.pal.accent, 140), 1.2))
        p.drawRoundedRect(QRectF(x, y, w, h), 7, 7)

        for index, target, selected in self.targets:
            color = QColor(self.COLORS[index % len(self.COLORS)])
            rect = self._rect_of(target, scale)
            fill = QColor(color)
            fill.setAlpha(230 if selected else 150)
            p.setBrush(fill)
            p.setPen(QPen(QColor("#FFFFFF") if selected else color.darker(120), 1.6 if selected else 0.8))
            p.drawRoundedRect(rect, 3, 3)
            if rect.width() > 14 and rect.height() > 12:
                p.setPen(QColor("#0E2A22") if selected else QColor("#12211B"))
                f = QFont(self.font())
                f.setPixelSize(9)
                f.setWeight(QFont.Weight.Bold)
                p.setFont(f)
                p.drawText(rect, Qt.AlignmentFlag.AlignCenter, jalali.fa_num(index + 1))
        p.end()

    def mousePressEvent(self, event):  # noqa: N802
        index = self._index_at(event.position())
        if index < 0:
            return
        self._drag = event.position().toPoint()
        self._drag_index = index
        self.picked.emit(index)
        self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event):  # noqa: N802
        pos = event.position()
        if self._drag is None:
            self.setCursor(
                Qt.CursorShape.OpenHandCursor if self._index_at(pos) >= 0 else Qt.CursorShape.ArrowCursor
            )
            return
        _x, _y, _w, _h, scale = self._frame()
        delta = pos - QPointF(self._drag)
        self._drag = pos.toPoint()
        for i, (index, target, selected) in enumerate(self.targets):
            if index != self._drag_index:
                continue
            nx = target.x() + int(round(delta.x() / max(0.0001, scale)))
            ny = target.y() + int(round(delta.y() / max(0.0001, scale)))
            nx = max(self.screen.x() - target.width() + 40, min(nx, self.screen.right() - 40))
            ny = max(self.screen.y(), min(ny, self.screen.bottom() - 30))
            self.targets[i] = (index, QRect(nx, ny, target.width(), target.height()), selected)
            self.moved.emit(index, nx, ny)
            break
        self.update()

    def mouseReleaseEvent(self, event):  # noqa: N802
        self._drag = None
        self._drag_index = -1
        self.setCursor(Qt.CursorShape.OpenHandCursor)


class _InspectorDrawer(QWidget):
    """Clipping horizontal slide container that reveals/hides a side panel without squishing."""

    def __init__(self, inner: QWidget, width: int = 298, edge: str = "left", parent=None):
        super().__init__(parent)
        self._inner = inner
        self._panel_w = width
        self._edge = edge  # "left" slides off left border; "right" slides off right border
        self._expanded = True
        self._reveal = 1.0
        self._inner.setParent(self)
        self._inner.setFixedWidth(width)
        self._inner.show()
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.setFixedWidth(width)
        self._anim = QPropertyAnimation(self, b"reveal", self)
        self._anim.setDuration(240)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.finished.connect(self._on_anim_done)

    def _get_reveal(self) -> float:
        return self._reveal

    def _set_reveal(self, val: float) -> None:
        self._reveal = max(0.0, min(1.0, float(val)))
        cur_w = int(round(self._panel_w * self._reveal))
        self.setFixedWidth(cur_w)
        self._sync_inner_geo()

    reveal = Property(float, _get_reveal, _set_reveal)

    def _sync_inner_geo(self) -> None:
        h = max(1, self.height())
        # Anchor inner to slide off its assigned screen border smoothly while collapsing
        x = 0 if self._edge == "right" else (self.width() - self._panel_w)
        self._inner.setGeometry(x, 0, self._panel_w, h)

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self._sync_inner_geo()

    def sizeHint(self):  # noqa: N802
        return QSize(self.width(), self._inner.sizeHint().height())

    def set_expanded(self, expanded: bool, animate: bool = True) -> None:
        self._expanded = bool(expanded)
        self._anim.stop()
        target = 1.0 if self._expanded else 0.0
        if self._expanded:
            self.show()
            self._inner.show()
        if not animate:
            self._set_reveal(target)
            if not self._expanded:
                self.hide()
            return
        self._anim.setStartValue(self._reveal)
        self._anim.setEndValue(target)
        self._anim.start()

    def _on_anim_done(self) -> None:
        if not self._expanded and self._reveal <= 0.01:
            self.hide()


class InspectorSlideHandle(QPushButton):
    """Sleek middle handle pill to slide-hide / slide-show side drawers."""

    def __init__(self, pal: theme.Palette, edge: str = "left", parent=None):
        super().__init__(parent)
        self.pal = pal
        self._edge = edge
        self._expanded = True
        self._badge_dot = False
        self._hover = 0.0
        self.setFixedSize(22, 92)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.set_expanded(True)
        self._anim = QPropertyAnimation(self, b"hover_amt", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _get_hover(self) -> float:
        return self._hover

    def _set_hover(self, val: float) -> None:
        self._hover = float(val)
        self.update()

    hover_amt = Property(float, _get_hover, _set_hover)

    def set_palette_theme(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def _refresh_handle_tooltip(self) -> None:
        if self._expanded:
            self.setToolTip("بستن پنل")
        elif self._badge_dot:
            self.setToolTip("باز کردن پنل (دارای یادآور فعال)")
        else:
            self.setToolTip("باز کردن پنل")

    def set_badge_dot(self, on: bool) -> None:
        val = bool(on)
        if self._badge_dot != val:
            self._badge_dot = val
            self._refresh_handle_tooltip()
            self.update()

    def set_expanded(self, expanded: bool) -> None:
        self._expanded = bool(expanded)
        self._refresh_handle_tooltip()
        self.update()

    def enterEvent(self, event):  # noqa: N802
        self._anim.stop()
        self._anim.setStartValue(self._hover)
        self._anim.setEndValue(1.0)
        self._anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event):  # noqa: N802
        self._anim.stop()
        self._anim.setStartValue(self._hover)
        self._anim.setEndValue(0.0)
        self._anim.start()
        super().leaveEvent(event)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(2.0, 2.0, -2.0, -2.0)
        hv = self._hover
        ac = theme.qc(self.pal.accent)
        top_c = theme.qc(self.pal.bg_top)
        bot_c = theme.qc(self.pal.bg_bottom)
        txt = theme.qc(self.pal.text)
        muted = theme.qc(self.pal.muted)
        is_dark = top_c.lightness() < 128

        # Glow aura on hover or when collapsed to invite re-opening cleanly
        glow_boost = hv * 0.85 + (0.28 if not self._expanded else 0.0)
        if glow_boost > 0.02:
            glow_c = QColor(ac)
            glow_c.setAlpha(int(48 * min(1.0, glow_boost)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glow_c)
            p.drawRoundedRect(r.adjusted(-1.8, -2.0, 1.8, 2.0), 10.5, 10.5)

        # Frosted capsule fill
        grad = QLinearGradient(r.topLeft(), r.bottomRight())
        if is_dark:
            c1 = top_c.lighter(122)
            c2 = bot_c.lighter(108)
        else:
            c1 = QColor("#FFFFFF")
            c2 = bot_c.darker(104)
        mix_a = int(38 + 85 * hv + (28 if not self._expanded else 0))
        c1.setAlpha(232)
        c2.setAlpha(218)
        grad.setColorAt(0.0, c1)
        grad.setColorAt(1.0, c2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawRoundedRect(r, 9.0, 9.0)

        # Subtle accent tint sweep across capsule
        tint = QColor(ac)
        tint.setAlpha(mix_a // 2)
        p.setBrush(tint)
        p.drawRoundedRect(r, 9.0, 9.0)

        # Rim border
        rim = QColor(ac)
        rim.setAlpha(int(115 + 125 * hv + (30 if not self._expanded else 0)))
        p.setPen(QPen(rim, 1.25))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r, 9.0, 9.0)

        # Vertical glowing spine accent line on edge facing center workspace
        to_right = (self._edge == "right")
        spine_right = (not self._expanded) if to_right else self._expanded
        spine_x = (r.right() - 2.4) if spine_right else (r.left() + 2.4)
        sg = QLinearGradient(spine_x, r.top() + 8, spine_x, r.bottom() - 8)
        sc0 = QColor(ac)
        sc0.setAlpha(0)
        sc1 = QColor(ac)
        sc1.setAlpha(int(150 + 95 * hv))
        sg.setColorAt(0.0, sc0)
        sg.setColorAt(0.5, sc1)
        sg.setColorAt(1.0, sc0)
        p.setPen(QPen(sg, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(spine_x, r.top() + 10), QPointF(spine_x, r.bottom() - 10))

        # Tactile micro grip dots above and below chevron
        dot_c = QColor(muted if hv < 0.35 else ac)
        dot_c.setAlpha(int(130 + 95 * hv))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(dot_c)
        cx = r.center().x()
        cy = r.center().y()
        for dy in (-22.0, -17.0, 17.0, 22.0):
            p.drawEllipse(QPointF(cx, cy + dy), 1.35, 1.35)

        # Crisp chevron arrow pointing toward outer drawer to hide, toward center to restore
        dir_x = (1.0 if self._expanded else -1.0) if to_right else (-1.0 if self._expanded else 1.0)
        arrow_col = ac if (hv > 0.25 or not self._expanded) else txt
        pen = QPen(arrow_col, 2.15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        tip_x = cx + dir_x * 2.6
        back_x = cx - dir_x * 2.6
        p.drawLine(QPointF(back_x, cy - 6.2), QPointF(tip_x, cy))
        p.drawLine(QPointF(tip_x, cy), QPointF(back_x, cy + 6.2))
        if self._badge_dot and not self._expanded:
            dot_c = QPointF(cx, r.top() + 11.5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 59, 48, 95))
            p.drawEllipse(dot_c, 6.2, 6.2)
            p.setPen(QPen(QColor(255, 255, 255, 220), 1.0))
            p.setBrush(QColor("#FF3B30"))
            p.drawEllipse(dot_c, 3.4, 3.4)
        p.end()


class WinButton(QPushButton):
    """Title-bar button with an animated hover glow."""

    def __init__(self, kind: str, parent=None):
        super().__init__(parent)
        self.kind = kind
        self._hover = 0.0
        self.setFixedSize(30, 30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._anim = QPropertyAnimation(self, b"hover", self)
        self._anim.setDuration(150)

    def _get_hover(self) -> float:
        return self._hover

    def _set_hover(self, value: float) -> None:
        self._hover = value
        self.update()

    hover = Property(float, _get_hover, _set_hover)

    def enterEvent(self, event):  # noqa: N802
        self._anim.stop()
        self._anim.setEndValue(1.0)
        self._anim.start()

    def leaveEvent(self, event):  # noqa: N802
        self._anim.stop()
        self._anim.setEndValue(0.0)
        self._anim.start()

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        base = QColor("#E5484D") if self.kind == "close" else QColor("#FFFFFF")
        base.setAlpha(int(34 + 90 * self._hover))
        p.setBrush(base)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(2, 2, 26, 26))
        pen = QPen(QColor(255, 255, 255, 255), 2.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        c = QPointF(15, 15)
        if self.kind == "min":
            p.drawLine(QPointF(c.x() - 5, c.y() + 1), QPointF(c.x() + 5, c.y() + 1))
        elif self.kind == "max":
            p.drawRect(QRectF(c.x() - 5, c.y() - 5, 10, 10))
        elif self.kind == "restore":
            p.drawRect(QRectF(c.x() - 5, c.y() - 2, 8, 8))
            p.drawLine(QPointF(c.x() - 2, c.y() - 5), QPointF(c.x() + 5, c.y() - 5))
            p.drawLine(QPointF(c.x() + 5, c.y() - 5), QPointF(c.x() + 5, c.y() + 2))
        else:
            p.drawLine(QPointF(c.x() - 5, c.y() - 5), QPointF(c.x() + 5, c.y() + 5))
            p.drawLine(QPointF(c.x() + 5, c.y() - 5), QPointF(c.x() - 5, c.y() + 5))
        p.end()


class ThemeCard(QPushButton):
    """High-graphics visual swatch card for selecting an app UI theme."""

    def __init__(self, mode: str, label: str, family: str, app_pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.mode = mode
        self.label_text = label
        self.family = family
        self.app_pal = app_pal
        self._active = False
        self._hover = 0.0
        self.setMinimumWidth(140)
        self.setFixedHeight(88)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"انتخاب تم «{label}»")
        self._anim = QPropertyAnimation(self, b"hover_anim", self)
        self._anim.setDuration(140)

    def _get_hover(self) -> float:
        return self._hover

    def _set_hover(self, value: float) -> None:
        self._hover = value
        self.update()

    hover_anim = Property(float, _get_hover, _set_hover)

    def set_active(self, active: bool) -> None:
        if active != self._active:
            self._active = active
            self.update()

    def set_app_palette(self, pal: theme.Palette) -> None:
        self.app_pal = pal
        self.update()

    def enterEvent(self, event):  # noqa: N802
        self._anim.stop()
        self._anim.setEndValue(1.0)
        self._anim.start()

    def leaveEvent(self, event):  # noqa: N802
        self._anim.stop()
        self._anim.setEndValue(0.0)
        self._anim.start()

    def paintEvent(self, event):  # noqa: N802
        prev = theme.resolve(self.mode)
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)

        rect = QRectF(2.5, 2.5, self.width() - 5.0, self.height() - 5.0)
        clip = QPainterPath()
        clip.addRoundedRect(rect, 11, 11)

        # Card background surface
        bg_g = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        bg_g.setColorAt(0.0, theme.qc(prev.bg_top))
        bg_g.setColorAt(1.0, theme.qc(prev.bg_bottom))
        p.save()
        p.setClipPath(clip)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg_g)
        p.drawRect(rect)

        # Top mini header bar
        hdr_h = 22.0
        hdr_rect = QRectF(rect.left(), rect.top(), rect.width(), hdr_h)
        hg = QLinearGradient(hdr_rect.topLeft(), hdr_rect.topRight())
        hg.setColorAt(0.0, QColor(prev.header_a))
        hg.setColorAt(0.55, QColor(prev.header_b))
        hg.setColorAt(1.0, QColor(prev.header_c))
        p.setBrush(hg)
        p.drawRect(hdr_rect)

        # Glowing header orb highlight
        orb = theme.qc(prev.orb)
        rg = QRadialGradient(QPointF(rect.right() - 26, rect.top() + 8), 32)
        rg.setColorAt(0.0, QColor(orb.red(), orb.green(), orb.blue(), 110))
        rg.setColorAt(1.0, QColor(orb.red(), orb.green(), orb.blue(), 0))
        p.setBrush(rg)
        p.drawEllipse(QPointF(rect.right() - 26, rect.top() + 8), 32, 32)

        # Tiny window dots inside header
        p.setBrush(QColor(255, 255, 255, 160))
        p.drawEllipse(QPointF(rect.left() + 10, rect.top() + 11), 2.3, 2.3)
        p.setBrush(QColor(255, 255, 255, 95))
        p.drawEllipse(QPointF(rect.left() + 18, rect.top() + 11), 2.3, 2.3)

        # Miniature UI mockup blocks in card body
        is_dark = prev.bg_top.startswith(("#1", "#0"))
        pill_c = QColor(255, 255, 255, 22 if is_dark else 20)
        if not is_dark:
            pill_c = QColor(15, 23, 42, 18)
        p.setBrush(pill_c)
        p.drawRoundedRect(QRectF(rect.left() + 8, rect.top() + 28, rect.width() - 42, 10), 4, 4)
        p.drawRoundedRect(QRectF(rect.left() + 8, rect.top() + 42, rect.width() - 62, 7), 3.5, 3.5)

        # Accent & holiday dots on right side
        p.setBrush(theme.qc(prev.accent))
        p.drawRoundedRect(QRectF(rect.right() - 26, rect.top() + 28, 18, 18), 5.5, 5.5)
        p.setBrush(theme.qc(prev.holiday))
        p.drawEllipse(QPointF(rect.right() - 33, rect.top() + 44), 3.2, 3.2)

        # Bottom label strip
        p.setBrush(QColor(0, 0, 0, 48 if is_dark else 10))
        p.drawRect(QRectF(rect.left(), rect.bottom() - 23, rect.width(), 23))
        f = QFont(self.family)
        f.setPixelSize(11)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(theme.qc(prev.text))
        p.drawText(
            QRectF(rect.left() + 8, rect.bottom() - 23, rect.width() - 16, 22),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            self.label_text,
        )
        p.restore()

        # Selection / hover border ring
        ring_col = theme.qc(prev.accent if self._active else self.app_pal.border)
        if self._active:
            p.setPen(QPen(ring_col, 2.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect, 11, 11)
            # Active check badge
            badge = QPointF(rect.left() + 12, rect.bottom() - 11.5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ring_col)
            p.drawEllipse(badge, 7.5, 7.5)
            pen = QPen(QColor("#FFFFFF" if is_dark or prev.today_text == "#FFFFFF" else "#0B0F17"), 1.8)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawLine(QPointF(badge.x() - 3.2, badge.y() + 0.2), QPointF(badge.x() - 0.8, badge.y() + 2.6))
            p.drawLine(QPointF(badge.x() - 0.8, badge.y() + 2.6), QPointF(badge.x() + 3.4, badge.y() - 2.4))
        else:
            if self._hover > 0.01:
                hc = theme.qc(self.app_pal.accent)
                hc.setAlpha(int(150 * self._hover))
                p.setPen(QPen(hc, 1.6))
            else:
                p.setPen(QPen(ring_col, 1.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect, 11, 11)
        p.end()


class TitleBar(QWidget):
    """Distinct gradient strip used to drag the window."""

    def __init__(self, window: QWidget, family: str, parent=None):
        super().__init__(parent)
        self._window = window
        self._origin: QPoint | None = None
        self._active_win: bool = True
        self.setFixedHeight(48)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 0, 16, 0)
        lay.setSpacing(6)

        self._title_lbl = QLabel("تقویم فارسی")
        font = QFont(family)
        font.setPixelSize(15)
        font.setWeight(QFont.Weight.Bold)
        self._title_lbl.setFont(font)
        self._title_lbl.setStyleSheet("color: #FFFFFF; background: transparent;")

        self.btn_min = WinButton("min", self)
        self.btn_min.clicked.connect(window.showMinimized)
        self.btn_max = WinButton("max", self)
        self.btn_max.setToolTip("بزرگ‌کردن پنجره")
        self.btn_max.clicked.connect(window._toggle_maximized)
        self.btn_close = WinButton("close", self)
        self.btn_close.clicked.connect(window.hide)

        lay.addWidget(self.btn_close)
        lay.addWidget(self.btn_max)
        lay.addWidget(self.btn_min)
        lay.addStretch(1)
        lay.addWidget(self._title_lbl)
        lay.addStretch(1)
        lay.addSpacing(72)

    def set_active_state(self, active: bool) -> None:
        self._active_win = bool(active)
        self._title_lbl.setStyleSheet(
            "color: #FFFFFF; background: transparent;"
            if self._active_win
            else "color: rgba(255,255,255,155); background: transparent;"
        )
        self.update()

    def paintEvent(self, event):  # noqa: N802
        pal = getattr(self._window, "pal", theme.DARK)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        grad = QLinearGradient(0, 0, self.width(), 0)
        if self._active_win:
            grad.setColorAt(0.0, QColor(pal.header_a))
            grad.setColorAt(0.5, QColor(pal.header_b))
            grad.setColorAt(1.0, QColor(pal.header_c))
        else:
            grad.setColorAt(0.0, QColor(theme._mix(pal.header_a, pal.bg_bottom, 0.50)))
            grad.setColorAt(0.5, QColor(theme._mix(pal.header_b, pal.bg_bottom, 0.55)))
            grad.setColorAt(1.0, QColor(theme._mix(pal.header_c, pal.bg_bottom, 0.60)))
        radius = 0.0 if (self._window.isMaximized() or self._window.isFullScreen()) else 18.0
        path = QPainterPath()
        if radius > 0:
            path.addRoundedRect(QRectF(0, 0, self.width(), self.height() * 2), radius, radius)
        else:
            path.addRect(QRectF(0, 0, self.width(), self.height()))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawPath(path)

        p.save()
        p.setClipPath(path)
        if self._active_win:
            orb_c = theme.qc(pal.orb)
            rg = QRadialGradient(QPointF(self.width() * 0.82, 4), 130)
            rg.setColorAt(0.0, QColor(orb_c.red(), orb_c.green(), orb_c.blue(), 80))
            rg.setColorAt(1.0, QColor(orb_c.red(), orb_c.green(), orb_c.blue(), 0))
            p.setBrush(rg)
            p.drawEllipse(QPointF(self.width() * 0.82, 4), 130, 130)

        for cx, cy, r, alpha in (
            (self.width() - 90, -24, 62, 24 if self._active_win else 8),
            (self.width() - 210, 52, 44, 16 if self._active_win else 5),
            (130, -18, 36, 14 if self._active_win else 5),
        ):
            p.setBrush(QColor(255, 255, 255, alpha))
            p.drawEllipse(QPointF(cx, cy), r, r)

        line_g = QLinearGradient(0, 0, self.width(), 0)
        acc = theme.qc(pal.accent)
        a_edge = 145 if self._active_win else 38
        a_mid = 110 if self._active_win else 28
        line_g.setColorAt(0.0, QColor(acc.red(), acc.green(), acc.blue(), 0))
        line_g.setColorAt(0.35, QColor(acc.red(), acc.green(), acc.blue(), a_edge))
        line_g.setColorAt(0.7, QColor(255, 255, 255, a_mid))
        line_g.setColorAt(1.0, QColor(acc.red(), acc.green(), acc.blue(), 0))
        p.setBrush(line_g)
        p.drawRect(QRectF(0, self.height() - 1.5, self.width(), 1.5))
        p.restore()
        p.end()

    def sync_maximized(self) -> None:
        maximized = self._window.isMaximized()
        self.btn_max.kind = "restore" if maximized else "max"
        self.btn_max.setToolTip("بازگردانی اندازه" if maximized else "بزرگ‌کردن پنجره")
        self.btn_max.update()

    def mouseDoubleClickEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._window._toggle_maximized()

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            self._origin = event.globalPosition().toPoint() - self._window.frameGeometry().topLeft()
            self._press_global = event.globalPosition().toPoint()

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            gpos = event.globalPosition().toPoint()
            if self._window.isMaximized() or self._window.isFullScreen():
                press_p = getattr(self, "_press_global", gpos)
                if (gpos - press_p).manhattanLength() < 6:
                    return
                old_w = max(1, self._window.width())
                ratio_x = max(0.05, min(0.95, (press_p.x() - self._window.x()) / old_w))
                self._window.showNormal()
                new_w = max(1, self._window.width())
                self._origin = QPoint(int(round(new_w * ratio_x)), min(self.height() // 2, max(12, press_p.y() - self._window.y())))
            self._window.move(gpos - self._origin)

    def mouseReleaseEvent(self, event):  # noqa: N802
        self._origin = None
        self.unsetCursor()


class DragBar(QWidget):
    def __init__(self, window: QWidget, parent=None):
        super().__init__(parent)
        self._window = window
        self._origin: QPoint | None = None

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            self._origin = event.globalPosition().toPoint() - self._window.frameGeometry().topLeft()
            self._press_global = event.globalPosition().toPoint()

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            gpos = event.globalPosition().toPoint()
            if self._window.isMaximized() or self._window.isFullScreen():
                press_p = getattr(self, "_press_global", gpos)
                if (gpos - press_p).manhattanLength() < 6:
                    return
                old_w = max(1, self._window.width())
                ratio_x = max(0.05, min(0.95, (press_p.x() - self._window.x()) / old_w))
                self._window.showNormal()
                new_w = max(1, self._window.width())
                self._origin = QPoint(int(round(new_w * ratio_x)), min(self.height() // 2, max(12, press_p.y() - self._window.y())))
            self._window.move(gpos - self._origin)

    def mouseReleaseEvent(self, event):  # noqa: N802
        self._origin = None
        self.unsetCursor()


class WeatherPreviewBanner(QWidget):
    """High-graphics live weather preview + 3-day forecast strip inside Settings."""

    def __init__(self, family: str, pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.family = family
        self.pal = pal
        self.weather: market_weather.WeatherData | None = None
        self.animated: bool = True
        self.city_name: str = "تهران"
        self.setFixedHeight(138)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._timer = QTimer(self)
        self._timer.setInterval(65)
        self._timer.timeout.connect(self.update)
        self._timer.start()

    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def set_state(self, weather: market_weather.WeatherData | None, animated: bool, city: str) -> None:
        self.weather = weather
        self.animated = bool(animated)
        self.city_name = city or "تهران"
        if self.animated and not self._timer.isActive():
            self._timer.start()
        elif not self.animated and self._timer.isActive():
            self._timer.stop()
        self.update()

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        pal = self.pal
        is_dark = pal.bg_top.startswith(("#1", "#0"))

        r = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        bg = QLinearGradient(r.topRight(), r.bottomLeft())
        c0 = QColor(pal.header_b) if is_dark else QColor(theme._mix(pal.bg_top, pal.accent, 0.12))
        c1 = QColor(pal.bg_top) if is_dark else QColor(theme._mix(pal.bg_bottom, pal.accent, 0.05))
        c0.setAlpha(185 if is_dark else 235)
        c1.setAlpha(205 if is_dark else 235)
        bg.setColorAt(0.0, c0)
        bg.setColorAt(1.0, c1)
        p.setBrush(bg)
        p.setPen(QPen(theme.qc(pal.border), 1.0))
        p.drawRoundedRect(r, 14, 14)

        w = self.weather
        city = w.city if w else self.city_name
        icon_kind = w.icon_kind if w else "partly"
        is_day = w.is_day if w else True
        phase = time.monotonic()

        # Right side (RTL): Large animated/static vector weather icon + temp & details
        icon_r = QRectF(r.right() - 104, r.center().y() - 44, 88, 88)
        richwidgets.paint_weather_icon(p, icon_r, icon_kind, is_day, phase, self.animated)

        temp_txt = f"{jalali.fa_num(w.temp_c)}°" if w else "—°"
        cond_txt = w.cond_fa if w else "در حال دریافت وضعیت آب‌وهوا..."
        meta_txt = (
            f"\u200fحس دمایی {jalali.fa_num(w.feels_c)}°  ·  رطوبت {jalali.fa_num(w.humidity)}٪  ·  "
            f"باد {jalali.fa_num(w.wind_kmh)} کیلومتر/ساعت"
            if w
            else f"\u200fشهر انتخابی: {city}"
        )

        f_city = QFont(self.family)
        f_city.setPixelSize(14)
        f_city.setWeight(QFont.Weight.Bold)
        f_temp = QFont(self.family)
        f_temp.setPixelSize(34)
        f_temp.setWeight(QFont.Weight.Bold)
        f_cond = QFont(self.family)
        f_cond.setPixelSize(13)
        f_cond.setWeight(QFont.Weight.DemiBold)
        f_meta = QFont(self.family)
        f_meta.setPixelSize(11)

        info_right = icon_r.left() - 10
        info_w = max(140.0, info_right - (r.left() + 310.0))
        ix = r.left() + 310.0 if self.width() > 640 else r.left() + 14.0
        if self.width() > 640:
            info_w = max(140.0, info_right - ix)
        else:
            info_w = max(140.0, info_right - r.left() - 14.0)

        p.setFont(f_city)
        p.setPen(theme.qc(pal.accent))
        src_badge = f"  ·  \u200e{w.source}" if (w and w.source) else ""
        p.drawText(
            QRectF(ix, r.top() + 14, info_w, 22),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            f"\u200f{city}  ·  گزارش لحظه‌ای{src_badge}",
        )
        p.setFont(f_temp)
        p.setPen(theme.qc(pal.text))
        p.drawText(
            QRectF(ix, r.top() + 36, info_w, 42),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            temp_txt,
        )
        # Condition pill beside/below temp cleanly
        p.setFont(f_cond)
        p.setPen(theme.qc(pal.text))
        p.drawText(
            QRectF(ix, r.top() + 78, info_w, 22),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            cond_txt,
        )
        p.setFont(f_meta)
        p.setPen(QColor(theme._mix(pal.text, pal.muted, 0.35)))
        p.drawText(
            QRectF(ix, r.top() + 102, info_w, 20),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            meta_txt,
        )

        # Left side: 3-day mini forecast strip when wide enough
        if self.width() > 640 and w and w.forecast:
            fc_days = w.forecast[:3]
            slot_w = 94.0
            gap = 8.0
            # Keep the original card slots; fill them RTL so today lands on the right.
            sx0 = r.left() + 14.0
            for idx, fd in enumerate(reversed(fc_days)):
                is_today = fd.day_fa == "امروز" or (idx == len(fc_days) - 1)
                sr = QRectF(sx0 + idx * (slot_w + gap), r.top() + 12, slot_w, r.height() - 24)
                if is_dark:
                    card_bg = QColor(255, 255, 255, 28 if is_today else 18)
                    card_bd = QColor(theme.qc(pal.accent).red(), theme.qc(pal.accent).green(), theme.qc(pal.accent).blue(), 145) if is_today else QColor(255, 255, 255, 48)
                else:
                    card_bg = QColor(theme._mix(pal.bg_bottom, "#0F172A", 0.09 if is_today else 0.06))
                    card_bd = QColor(theme.qc(pal.accent).red(), theme.qc(pal.accent).green(), theme.qc(pal.accent).blue(), 170) if is_today else QColor(15, 23, 42, 55)
                p.setBrush(card_bg)
                p.setPen(QPen(card_bd, 1.3 if is_today else 1.0))
                p.drawRoundedRect(sr, 11, 11)

                f_d = QFont(self.family)
                f_d.setPixelSize(12)
                f_d.setWeight(QFont.Weight.Bold)
                p.setFont(f_d)
                p.setPen(theme.qc(pal.accent if is_today else pal.text))
                p.drawText(QRectF(sr.left(), sr.top() + 5, sr.width(), 20), Qt.AlignmentFlag.AlignCenter, fd.day_fa)

                # Contrast disc behind vector icon so sun/clouds stand out sharply in both Light and Dark themes
                plate = QRectF(sr.center().x() - 21, sr.top() + 27, 42, 42)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(15, 23, 42, 34 if not is_dark else 75))
                p.drawEllipse(plate)

                ir = QRectF(sr.center().x() - 19, sr.top() + 29, 38, 38)
                richwidgets.paint_weather_icon(p, ir, fd.icon_kind, True, phase + idx * 0.4, self.animated)

                f_hl = QFont(self.family)
                f_hl.setPixelSize(11)
                f_hl.setWeight(QFont.Weight.Bold)
                p.setFont(f_hl)
                p.setPen(theme.qc(pal.text))
                p.drawText(
                    QRectF(sr.left(), sr.bottom() - 25, sr.width(), 20),
                    Qt.AlignmentFlag.AlignCenter,
                    f"\u200f{jalali.fa_num(fd.high_c)}° / {jalali.fa_num(fd.low_c)}°",
                )
        p.end()


class _MailCrestArtwork(QWidget):
    """Custom vector artwork widget featuring an illuminated envelope + @ crest."""

    def __init__(self, pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.pal = pal
        self.setFixedSize(74, 74)

    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def paintEvent(self, _event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        ac = theme.qc(self.pal.accent)
        orb = QColor(getattr(self.pal, "orb", self.pal.accent) or self.pal.accent)
        dark = self.pal.bg_top.startswith(("#1", "#0"))
        c = QPointF(self.width() / 2.0, self.height() / 2.0)

        # Ambient radial glow
        glow = QRadialGradient(c, 35.0)
        glow.setColorAt(0.0, QColor(ac.red(), ac.green(), ac.blue(), 85 if dark else 60))
        glow.setColorAt(0.65, QColor(orb.red(), orb.green(), orb.blue(), 28))
        glow.setColorAt(1.0, QColor(ac.red(), ac.green(), ac.blue(), 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(c, 35.0, 35.0)

        # Tilted translucent glass badge behind envelope
        p.save()
        p.translate(c)
        p.rotate(-6.0)
        tile = QRectF(-25, -22, 50, 44)
        tg = QLinearGradient(tile.topLeft(), tile.bottomRight())
        tg.setColorAt(0.0, QColor(ac.red(), ac.green(), ac.blue(), 58 if dark else 40))
        tg.setColorAt(1.0, QColor(orb.red(), orb.green(), orb.blue(), 24 if dark else 18))
        p.setBrush(tg)
        p.setPen(QPen(QColor(ac.red(), ac.green(), ac.blue(), 145), 1.3))
        p.drawRoundedRect(tile, 12, 12)
        p.restore()

        # Vector envelope body
        env = QRectF(c.x() - 20, c.y() - 13, 40, 28)
        eg = QLinearGradient(env.topLeft(), env.bottomRight())
        eg.setColorAt(0.0, ac)
        eg.setColorAt(1.0, theme.qc(self.pal.header_b if dark else self.pal.accent))
        p.setBrush(eg)
        p.setPen(QPen(QColor(255, 255, 255, 195 if dark else 220), 1.3))
        p.drawRoundedRect(env, 6, 6)

        # Envelope flap V-line + inner side creases
        p.setPen(QPen(QColor(255, 255, 255, 235), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        flap = QPainterPath()
        flap.moveTo(env.left() + 2.8, env.top() + 3.0)
        flap.lineTo(env.center().x(), env.center().y() + 2.0)
        flap.lineTo(env.right() - 2.8, env.top() + 3.0)
        p.drawPath(flap)

        p.setPen(QPen(QColor(255, 255, 255, 115), 1.1))
        p.drawLine(QPointF(env.left() + 3.5, env.bottom() - 3.0), QPointF(env.center().x() - 5.0, env.center().y() + 1.0))
        p.drawLine(QPointF(env.right() - 3.5, env.bottom() - 3.0), QPointF(env.center().x() + 5.0, env.center().y() + 1.0))

        # Floating '@' seal badge on top-left corner of envelope
        seal = QRectF(env.left() - 6, env.top() - 7, 20, 20)
        p.setPen(QPen(QColor(255, 255, 255, 230), 1.3))
        p.setBrush(orb if orb.lightness() > 80 else QColor("#38BDF8"))
        p.drawEllipse(seal)
        sf = QFont(self.font().family())
        sf.setPixelSize(11)
        sf.setWeight(QFont.Weight.Bold)
        p.setFont(sf)
        p.setPen(QColor("#0F172A"))
        p.drawText(seal.adjusted(0, -1, 0, 0), Qt.AlignmentFlag.AlignCenter, "@")
        p.end()


class _RepoCrestArtwork(QWidget):
    """Custom vector artwork widget featuring an illuminated code-repo / GitHub crest."""

    def __init__(self, pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.pal = pal
        self.setFixedSize(74, 74)

    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def paintEvent(self, _event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        ac = theme.qc(self.pal.accent)
        orb = QColor(getattr(self.pal, "orb", self.pal.accent) or self.pal.accent)
        dark = self.pal.bg_top.startswith(("#1", "#0"))
        c = QPointF(self.width() / 2.0, self.height() / 2.0)

        glow = QRadialGradient(c, 36.0)
        glow.setColorAt(0.0, QColor(orb.red(), orb.green(), orb.blue(), 82 if dark else 55))
        glow.setColorAt(1.0, QColor(orb.red(), orb.green(), orb.blue(), 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(c, 36.0, 36.0)

        # Tilted rounded tile behind repo badge
        p.save()
        p.translate(c)
        p.rotate(5.0)
        tile = QRectF(-25, -23, 50, 46)
        tg = QLinearGradient(tile.topLeft(), tile.bottomRight())
        tg.setColorAt(0.0, QColor(orb.red(), orb.green(), orb.blue(), 54 if dark else 36))
        tg.setColorAt(1.0, QColor(ac.red(), ac.green(), ac.blue(), 22 if dark else 16))
        p.setBrush(tg)
        p.setPen(QPen(QColor(orb.red(), orb.green(), orb.blue(), 145), 1.3))
        p.drawRoundedRect(tile, 13, 13)
        p.restore()

        # Central circular badge with stylized git-branch + code chevrons
        badge = QRectF(c.x() - 20, c.y() - 20, 40, 40)
        bg = QLinearGradient(badge.topLeft(), badge.bottomRight())
        bg.setColorAt(0.0, orb if orb.lightness() < 220 else ac)
        bg.setColorAt(1.0, theme.qc(self.pal.header_b if dark else self.pal.accent))
        p.setBrush(bg)
        p.setPen(QPen(QColor(255, 255, 255, 210), 1.4))
        p.drawEllipse(badge)

        # Git branch + nodes in crisp white
        p.setPen(QPen(QColor("#FFFFFF"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(c.x() - 6, c.y() + 8), QPointF(c.x() - 6, c.y() - 8))
        path = QPainterPath()
        path.moveTo(c.x() - 6, c.y() + 3)
        path.cubicTo(c.x() - 6, c.y() - 2, c.x() + 6, c.y() + 2, c.x() + 6, c.y() - 4)
        p.drawPath(path)
        p.setBrush(QColor("#FFFFFF"))
        for nx, ny in ((c.x() - 6, c.y() - 8), (c.x() - 6, c.y() + 8), (c.x() + 6, c.y() - 5)):
            p.drawEllipse(QPointF(nx, ny), 2.7, 2.7)
        p.end()


class _ProjectsCrestArtwork(QWidget):
    """Custom vector artwork widget representing the author's other GitHub projects."""

    def __init__(self, pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.pal = pal
        self.setFixedSize(74, 74)

    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def paintEvent(self, _event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        ac = theme.qc(self.pal.accent)
        teal = QColor("#14B8A6")
        dark = self.pal.bg_top.startswith(("#1", "#0"))
        c = QPointF(self.width() / 2.0, self.height() / 2.0)

        glow = QRadialGradient(c, 36.0)
        glow.setColorAt(0.0, QColor(teal.red(), teal.green(), teal.blue(), 80 if dark else 54))
        glow.setColorAt(1.0, QColor(teal.red(), teal.green(), teal.blue(), 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(c, 36.0, 36.0)

        p.save()
        p.translate(c)
        p.rotate(4.0)
        tile = QRectF(-25, -23, 50, 46)
        tg = QLinearGradient(tile.topLeft(), tile.bottomRight())
        tg.setColorAt(0.0, QColor(teal.red(), teal.green(), teal.blue(), 54 if dark else 34))
        tg.setColorAt(1.0, QColor(ac.red(), ac.green(), ac.blue(), 22 if dark else 16))
        p.setBrush(tg)
        p.setPen(QPen(QColor(teal.red(), teal.green(), teal.blue(), 145), 1.3))
        p.drawRoundedRect(tile, 13, 13)
        p.restore()

        badge = QRectF(c.x() - 20, c.y() - 20, 40, 40)
        bg = QLinearGradient(badge.topLeft(), badge.bottomRight())
        bg.setColorAt(0.0, teal)
        bg.setColorAt(1.0, ac)
        p.setBrush(bg)
        p.setPen(QPen(QColor(255, 255, 255, 210), 1.4))
        p.drawEllipse(badge)

        # Crisp 2x2 rounded app/project grid
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        for gx in (-8.0, 1.5):
            for gy in (-8.0, 1.5):
                p.drawRoundedRect(QRectF(c.x() + gx, c.y() + gy, 6.5, 6.5), 1.8, 1.8)
        p.end()


_DONATE_WALLETS = (
    ("btc", "Bitcoin (BTC Network)", "bc1q9qagwaapp5thj6l7trexyf6w75fk06d3lsmgvy", "bc1q9qagwaapp5thj6l7trexyf6w75fk06d3lsmgvy"),
    ("bep20", "USDT / BNB / ETH (BEP20 / ERC20)", "0xc32cfc79a52e4b6ad5156d130b212c8794b8d54f", "0xc32cfc79a52e4b6ad5156d130b212c8794b8d54f"),
    ("trc20", "USDT (TRC20 Network)", "TNduKBNuC3DwJgL8oqpCmjBSU1bs9CL4gA", "TNduKBNuC3DwJgL8oqpCmjBSU1bs9CL4gA"),
    ("ton", "TON / USDT (TON Network)", "UQA6_qEeGDek6L-kgityERBYi8vCuWVimukoxcyRcyXeaSRM", "UQA6_qEeGDek6L-kgityERBYi8vCuWVimukoxcyRcyXeaSRM"),
    ("card", "کارت بانک تجارت (Tejarat Card IR)", "5859831146855795", "5859 8311 4685 5795"),
    ("iban", "شماره شبا تجارت (بدون IR)", "360180000000240095317645", "360180000000240095317645"),
)


class _DonateCrestArtwork(QWidget):
    """Custom vector artwork widget featuring a warm glowing heart / support emblem."""

    def __init__(self, pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.pal = pal
        self.setFixedSize(74, 74)

    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def paintEvent(self, _event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        ac = theme.qc(self.pal.accent)
        rose = QColor("#F43F5E")
        amber = QColor("#F59E0B")
        dark = self.pal.bg_top.startswith(("#1", "#0"))
        c = QPointF(self.width() / 2.0, self.height() / 2.0)

        glow = QRadialGradient(c, 36.0)
        glow.setColorAt(0.0, QColor(rose.red(), rose.green(), rose.blue(), 88 if dark else 58))
        glow.setColorAt(0.65, QColor(amber.red(), amber.green(), amber.blue(), 34))
        glow.setColorAt(1.0, QColor(rose.red(), rose.green(), rose.blue(), 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(c, 36.0, 36.0)

        p.save()
        p.translate(c)
        p.rotate(-5.0)
        tile = QRectF(-25, -23, 50, 46)
        tg = QLinearGradient(tile.topLeft(), tile.bottomRight())
        tg.setColorAt(0.0, QColor(rose.red(), rose.green(), rose.blue(), 54 if dark else 34))
        tg.setColorAt(1.0, QColor(amber.red(), amber.green(), amber.blue(), 26 if dark else 18))
        p.setBrush(tg)
        p.setPen(QPen(QColor(rose.red(), rose.green(), rose.blue(), 145), 1.3))
        p.drawRoundedRect(tile, 13, 13)
        p.restore()

        badge = QRectF(c.x() - 20, c.y() - 20, 40, 40)
        bg = QLinearGradient(badge.topLeft(), badge.bottomRight())
        bg.setColorAt(0.0, amber)
        bg.setColorAt(0.55, rose)
        bg.setColorAt(1.0, ac)
        p.setBrush(bg)
        p.setPen(QPen(QColor(255, 255, 255, 220), 1.4))
        p.drawEllipse(badge)

        # Crisp filled white heart centered inside badge
        hp = QPainterPath()
        hx, hy = c.x(), c.y() + 1.5
        hp.moveTo(hx, hy + 8.5)
        hp.cubicTo(hx - 11.5, hy + 1.0, hx - 11.5, hy - 8.5, hx - 4.8, hy - 8.5)
        hp.cubicTo(hx - 1.5, hy - 8.5, hx, hy - 5.2, hx, hy - 4.2)
        hp.cubicTo(hx, hy - 5.2, hx + 1.5, hy - 8.5, hx + 4.8, hy - 8.5)
        hp.cubicTo(hx + 11.5, hy - 8.5, hx + 11.5, hy + 1.0, hx, hy + 8.5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        p.drawPath(hp)
        p.end()


class _DonateButton(QPushButton):
    """Vibrant amber-to-rose gradient Donate button with crisp vector heart."""

    def __init__(self, text: str = "حمایت مالی (Donate)", parent=None):
        super().__init__(text, parent)
        self.pal = theme.DARK
        self._hover = 0.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(30)
        self._anim = QPropertyAnimation(self, b"hover", self)
        self._anim.setDuration(150)
        f = QFont(self.font())
        f.setPixelSize(12)
        f.setWeight(QFont.Weight.Bold)
        self.setFont(f)

    def _get_hover(self) -> float:
        return self._hover

    def _set_hover(self, value: float) -> None:
        self._hover = value
        self.update()

    hover = Property(float, _get_hover, _set_hover)

    def enterEvent(self, event):  # noqa: N802
        self._anim.stop()
        self._anim.setEndValue(1.0)
        self._anim.start()

    def leaveEvent(self, event):  # noqa: N802
        self._anim.stop()
        self._anim.setEndValue(0.0)
        self._anim.start()

    def set_palette_theme(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def paintEvent(self, _event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        rect = QRectF(0.8, 0.8, self.width() - 1.6, self.height() - 1.6)
        radius = min(rect.height() / 2.0, 11.0)

        g = QLinearGradient(rect.topRight(), rect.bottomLeft())
        c0 = QColor("#F59E0B").lighter(108 if self._hover > 0.3 else 100)
        c1 = QColor("#F43F5E").lighter(106 if self._hover > 0.3 else 100)
        c2 = theme.qc(self.pal.accent).lighter(108 if self._hover > 0.3 else 100)
        g.setColorAt(0.0, c0)
        g.setColorAt(0.55, c1)
        g.setColorAt(1.0, c2)
        p.setBrush(g)
        p.setPen(QPen(QColor(255, 255, 255, 115 if self._hover > 0.3 else 75), 1.1))
        p.drawRoundedRect(rect, radius, radius)

        p.setFont(self.font())
        text = self.text()
        fm = p.fontMetrics()
        tw = fm.horizontalAdvance(text)
        heart_w = 14.0
        gap = 7.0
        start = rect.center().x() - (heart_w + gap + tw) / 2.0

        # Filled white heart
        hx = start + heart_w / 2.0
        hy = rect.center().y() + 0.5
        hp = QPainterPath()
        hp.moveTo(hx, hy + 5.2)
        hp.cubicTo(hx - 7.0, hy + 0.6, hx - 7.0, hy - 5.2, hx - 2.9, hy - 5.2)
        hp.cubicTo(hx - 0.9, hy - 5.2, hx, hy - 3.1, hx, hy - 2.4)
        hp.cubicTo(hx, hy - 3.1, hx + 0.9, hy - 5.2, hx + 2.9, hy - 5.2)
        hp.cubicTo(hx + 7.0, hy - 5.2, hx + 7.0, hy + 0.6, hx, hy + 5.2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        p.drawPath(hp)

        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(start + heart_w + gap, rect.y(), tw + 2, rect.height()), Qt.AlignmentFlag.AlignCenter, text)
        p.end()


class _ModalXButton(QPushButton):
    """Crisp self-painted circular close button immune to inherited QSS padding."""

    def __init__(self, pal: theme.Palette, parent=None):
        super().__init__("", parent)
        self.pal = pal
        self._hover = False
        self.setFixedSize(28, 28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("بستن")

    def enterEvent(self, event):  # noqa: N802
        self._hover = True
        self.update()

    def leaveEvent(self, event):  # noqa: N802
        self._hover = False
        self.update()

    def paintEvent(self, _event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        dark = self.pal.bg_top.startswith(("#1", "#0"))
        if self._hover:
            p.setBrush(QColor("#EF4444"))
            p.setPen(QPen(QColor("#EF4444"), 1.0))
            fg = QColor("#FFFFFF")
        else:
            p.setBrush(QColor(255, 255, 255, 24 if dark else 16))
            p.setPen(QPen(QColor(theme._mix(self.pal.bg_top, self.pal.text, 0.22)), 1.0))
            fg = theme.qc(self.pal.text)
        p.drawEllipse(QRectF(1, 1, self.width() - 2, self.height() - 2))
        p.setPen(QPen(fg, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cx, cy = self.width() / 2.0, self.height() / 2.0
        d = 4.6
        p.drawLine(QPointF(cx - d, cy - d), QPointF(cx + d, cy + d))
        p.drawLine(QPointF(cx + d, cy - d), QPointF(cx - d, cy + d))
        p.end()


class _AboutDetailsDialog(QDialog):
    """Compact closeable modal displaying Data Sources & Studio Shortcuts on version click."""

    def __init__(self, pal: theme.Palette, family: str, parent=None):
        super().__init__(parent)
        self.pal = pal
        self.family = family
        self._drag_off = None
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setModal(True)
        self.setFixedWidth(736)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        root = QFrame()
        root.setObjectName("AboutDetailsCard")
        outer.addWidget(root)

        is_dark = theme.qc(pal.bg_top).lightness() < 128
        bg_a = theme._mix(pal.bg_top, pal.accent, 0.08)
        bg_b = pal.bg_bottom
        bd_col = theme._mix(pal.bg_top, pal.accent, 0.48)
        card_bg = pal.card if hasattr(pal, "card") else theme._mix(pal.bg_top, pal.text, 0.06)
        card_bd = theme._mix(pal.bg_top, pal.text, 0.16)
        root.setStyleSheet(
            f"QFrame#AboutDetailsCard {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 {bg_a}, stop:1 {bg_b}); "
            f"border: 1.5px solid {bd_col}; border-radius: 16px; }}"
            f"QFrame#InnerCard {{ background: {card_bg}; border: 1px solid {card_bd}; border-radius: 12px; }}"
            f"QLabel {{ color: {pal.text}; background: transparent; border: 0; }}"
        )

        v = QVBoxLayout(root)
        v.setContentsMargins(16, 12, 16, 14)
        v.setSpacing(10)

        hdr = QHBoxLayout()
        hdr.setSpacing(8)
        ver_pill = QLabel("نسخهٔ ۱.۰")
        ver_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ver_pill.setFixedHeight(22)
        ver_pill.setStyleSheet(
            f"background: {pal.accent}; color: {pal.today_text}; border-radius: 11px; "
            "padding: 1px 10px; font-size: 11px; font-weight: 700;"
        )
        hdr.addWidget(ver_pill)

        lbl_head = QLabel("منابع داده، استانداردها و میانبرهای استودیو")
        hf = QFont(family)
        hf.setPixelSize(14)
        hf.setWeight(QFont.Weight.Bold)
        lbl_head.setFont(hf)
        hdr.addWidget(lbl_head)
        hdr.addStretch(1)

        self.btn_x = _ModalXButton(pal, root)
        self.btn_x.clicked.connect(self.reject)
        hdr.addWidget(self.btn_x)
        v.addLayout(hdr)

        cols = QHBoxLayout()
        cols.setSpacing(10)

        src_card = QFrame()
        src_card.setObjectName("InnerCard")
        scl = QVBoxLayout(src_card)
        scl.setContentsMargins(14, 10, 14, 10)
        scl.setSpacing(6)
        s_hdr = QLabel("منابع داده و استانداردها")
        sf = QFont(family)
        sf.setPixelSize(13)
        sf.setWeight(QFont.Weight.Bold)
        s_hdr.setFont(sf)
        s_hdr.setStyleSheet(f"color: {pal.accent};")
        scl.addWidget(s_hdr)
        for title_s, detail_s in (
            ("مناسبت‌ها و تعطیلات ایران", "همگام‌سازی از time.ir و holidayapi.ir همراه با کش محلی"),
            ("اوقات شرعی شهرها", "محاسبهٔ دقیق برای شهر انتخابی از سرویس aladhan.com"),
            ("آب‌وهوا و پیش‌بینی", "دریافت از Open-Meteo (منبع اصلی) و wttr.in (پشتیبان)"),
            ("ارز، طلا، رمزارز و کالاهای جهانی", "TGJU، نوبیتکس، والکس، بیت‌پین، CoinGecko و Yahoo Finance"),
            ("مناسبت‌های بین‌المللی", "فهرست فارسی‌شدهٔ روزهای جهانی (نام انگلیسی با نگه‌داشتن ماوس)"),
            ("ساعت جهانی و مناطق زمانی", "پایگاه دادهٔ استاندارد ICU / Qt بدون نیاز به اینترنت"),
        ):
            row_w = QLabel(f"•  <b>{title_s}:</b> <span style='opacity:0.82'>{detail_s}</span>")
            row_w.setTextFormat(Qt.TextFormat.RichText)
            row_w.setWordWrap(True)
            scl.addWidget(row_w)
        scl.addStretch(1)
        cols.addWidget(src_card, 1)

        tips_card = QFrame()
        tips_card.setObjectName("InnerCard")
        tcl = QVBoxLayout(tips_card)
        tcl.setContentsMargins(14, 10, 14, 10)
        tcl.setSpacing(8)
        t_hdr = QLabel("میانبرها و امکانات استودیو")
        t_hdr.setFont(sf)
        t_hdr.setStyleSheet(f"color: {pal.accent};")
        tcl.addWidget(t_hdr)
        cap_bd = theme._mix(pal.bg_top, pal.text, 0.24)
        cap_bg = theme._mix(pal.bg_top, pal.text, 0.08)
        for sc_key, sc_desc in (
            ("V / H / Space", "جابجایی ابزار انتخاب و دست"),
            ("Ctrl+D / Delete", "تکثیر یا حذف انتخاب‌شده"),
            ("Ctrl+Z / Shift+Z", "واگرد و بازگرد تغییرات"),
            ("Ctrl+0 / 1 / 2", "کل صفحه، ۱۰۰٪ و تمرکز"),
            ("Shift + چرخش", "چرخش دقیق با گام ۱۵°"),
        ):
            sc_row = QHBoxLayout()
            sc_row.setSpacing(6)
            desc_w = QLabel(f"•  {sc_desc}")
            desc_w.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
            sc_row.addWidget(desc_w, 1)
            key_w = QLabel(sc_key)
            key_w.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            key_w.setAlignment(Qt.AlignmentFlag.AlignCenter)
            key_w.setStyleSheet(
                f"background: {cap_bg}; color: {pal.text}; border: 1px solid {cap_bd}; "
                "border-radius: 5px; padding: 2px 8px; font-size: 11px; font-weight: 600;"
            )
            sc_row.addWidget(key_w)
            tcl.addLayout(sc_row)
        tcl.addStretch(1)
        cols.addWidget(tips_card, 1)
        v.addLayout(cols)

        ftr = QHBoxLayout()
        esc_hint = QLabel("کلید Esc نیز این پنجره را می‌بندد")
        esc_hint.setStyleSheet(f"color: {pal.muted}; font-size: 11px;")
        ftr.addWidget(esc_hint)
        ftr.addStretch(1)
        self.btn_close = GButton("بستن", "", accent=True)
        self.btn_close.set_palette_theme(pal)
        self.btn_close.setFixedSize(96, 30)
        self.btn_close.clicked.connect(self.accept)
        ftr.addWidget(self.btn_close)
        v.addLayout(ftr)

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_off = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._drag_off is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_off)

    def mouseReleaseEvent(self, event):  # noqa: N802
        self._drag_off = None


# --------------------------------------------------------------------------- #
#  settings window
# --------------------------------------------------------------------------- #
class SettingsWindow(QWidget):
    def __init__(self, app_ref):
        super().__init__(None)
        self.app = app_ref
        self.pal = app_ref.pal
        QToolTip.setFont(QFont(self.app.family, 10))
        self._swatches: dict[str, Swatch] = {}
        self._loading_depth = 0
        self._board_busy = False
        self._board_deselected = False
        self._selected_item = None

        self.setWindowFlags(
            Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint
            | Qt.WindowType.WindowSystemMenuHint
        )
        self.setWindowTitle("تقویم فارسی")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setWindowTitle("تقویم فارسی")
        self.setMouseTracking(True)
        self.setMinimumSize(860, 660)
        self.resize(1080, 820)

        self._build()

        for _name in ("cb_shadow", "cb_lock", "cb_city", "cb_layer", "cb_autostart",
                      "cb_preset", "sl_opacity", "lb_opacity", "ui_buttons", "canvas",
                      "sl_item", "lb_item", "btn_undo", "btn_redo", "btn_add",
                      "cb_align", "sw_item", "sp_size", "lb_size", "sp_x", "sp_y"):
            if not hasattr(self, _name):
                setattr(self, _name, _Null())

        self._manual_edges = Qt.Edge(0)
        self._manual_origin = QPoint()
        self._manual_geom = QRect()
        self._cursor_timer = QTimer(self)
        self._cursor_timer.timeout.connect(self._watch_cursor)
        self._cursor_timer.start(80)
        self.apply_palette()
        self.refresh()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._sync_position)
        self._timer.start(600)

    @property
    def _loading(self) -> bool:
        return self._loading_depth > 0

    @_loading.setter
    def _loading(self, value: bool) -> None:
        if value:
            self._loading_depth += 1
        else:
            self._loading_depth = max(0, self._loading_depth - 1)

    # ------------------------------------------------------------------ #
    def _label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("SectionTitle")
        return label

    def _scroll(self, inner: QWidget) -> QScrollArea:
        inner.setObjectName("Page")
        inner.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        inner.setAttribute(Qt.WA_StyledBackground, True)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.viewport().setAutoFillBackground(False)
        area.setWidget(inner)
        return area

    def _tab_icon(self, kind: str) -> QWidget:
        """Crisp 3D colorful icon inside the tab pill."""
        wrap = QWidget()
        wrap.setFixedSize(30, 24)
        wrap.setStyleSheet("background: transparent;")
        lay = QHBoxLayout(wrap)
        lay.setContentsMargins(3, 1, 5, 1)
        lay.setSpacing(0)
        label = QLabel()
        label.setPixmap(svg_qicon(kind, "#FFFFFF", 22).pixmap(22, 22))
        label.setFixedSize(22, 22)
        label.setStyleSheet("background: transparent; border: 0;")
        lay.addWidget(label)
        return wrap

    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        self._outer_layout = outer
        root = QWidget(self)
        root.setObjectName("SettingsRoot")
        self._root = root
        outer.addWidget(root)

        lay = QVBoxLayout(root)
        lay.setContentsMargins(16, 12, 16, 14)
        lay.setSpacing(8)

        lay.setContentsMargins(0, 0, 0, 14)
        lay.setSpacing(0)
        self.title_bar = TitleBar(self, self.app.family)
        lay.addWidget(self.title_bar)
        lay.addSpacing(10)
        body = QVBoxLayout()
        body.setContentsMargins(16, 0, 16, 0)
        body.setSpacing(8)
        lay.addLayout(body, 1)

        # Create floating chip hover preview BEFORE _tab_design creates PartChips!
        self.part_hover_preview = PartHoverPreview(self.app, self.app.family, self.pal, self)

        self.tabs = QTabWidget()
        self.tabs.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.tabs.tabBar().setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.tabs.tabBar().setExpanding(False)
        self.tabs.setIconSize(QSize(20, 20))
        self.tabs.addTab(self._tab_calendar(), "تقویم")
        self.tabs.addTab(self._tab_details(), "اوقات شرعی")
        self.tabs.addTab(self._tab_design(), "طراحی ویجت")
        self.tabs.addTab(self._tab_worldclock(), "ساعت جهانی")
        self.tabs.addTab(self._tab_weather_market(), "آب‌وهوا و بازار")
        self.tabs.addTab(self._tab_app(), "تنظیمات")
        self.tabs.addTab(self._tab_about(), "درباره")
        for index, kind in enumerate((
            "tab_calendar", "tab_details", "tab_design", "tab_worldclock",
            "tab_weather", "tab_program", "tab_about",
        )):
            self.tabs.setTabIcon(index, svg_qicon(kind, "#FFFFFF", 20))
        body.addWidget(self.tabs, 1)

        self.tabs.currentChanged.connect(lambda _idx: self.part_hover_preview.cancel_or_hide())

        # Delete/Backspace must work even when a toolbar button has focus.
        for sequence in (QKeySequence.Delete, QKeySequence("Backspace")):
            shortcut = QShortcut(sequence, self)
            shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
            shortcut.activated.connect(self._delete_shortcut_handler)

    # -- calendar ------------------------------------------------------
    def _tab_calendar(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(8, 18, 8, 12)
        v.setSpacing(10)

        self.calendar = CalendarView(
            self.app.snap, self.app.family, self.pal, with_occasions=False
        )
        self.calendar.set_event_provider(self.app.request_month)
        self.calendar.set_reminders(getattr(self.app, "reminders", []))
        self.calendar.day_context_requested.connect(self._on_calendar_day_context)
        self.calendar.setMinimumWidth(250)

        # Right-side drawer: Reminders (RTL first item sits on the right of Calendar)
        self.upcoming_panel = UpcomingRemindersPanel(self.pal, self.app.family)
        self.upcoming_panel.set_reminders(getattr(self.app, "reminders", []))
        self.upcoming_panel.add_requested.connect(self._on_add_reminder_for_selected_day)
        self.upcoming_panel.pin_widget_requested.connect(self._pin_reminder_widget)
        self.upcoming_panel.edit_requested.connect(self._on_edit_reminder_by_id)
        self.upcoming_panel.complete_requested.connect(self.app.complete_reminder)
        self.upcoming_panel.delete_requested.connect(self.app.delete_reminder)
        self.upcoming_panel.restore_requested.connect(self.app.restore_reminder)
        self.upcoming_panel.purge_requested.connect(lambda rid: self.app.delete_reminder(rid, permanent=True))
        self.upcoming_panel.purge_all_requested.connect(self.app.purge_archived_reminders)

        self._cal_rem_open = bool(self.app.cfg.get("drawer_cal_rem_open", True))
        self.cal_rem_drawer = _InspectorDrawer(self.upcoming_panel, width=244, edge="right")

        rem_toggle_col = QWidget()
        rem_toggle_col.setFixedWidth(22)
        rem_toggle_col.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        rtlay = QVBoxLayout(rem_toggle_col)
        rtlay.setContentsMargins(0, 0, 0, 0)
        rtlay.setSpacing(0)
        rtlay.addStretch(1)
        self.btn_cal_rem_toggle = InspectorSlideHandle(self.pal, edge="right")
        self.btn_cal_rem_toggle.clicked.connect(lambda _chk=False: self._toggle_cal_rem_panel())
        rtlay.addWidget(self.btn_cal_rem_toggle, 0, Qt.AlignmentFlag.AlignCenter)
        rtlay.addStretch(1)
        if not self._cal_rem_open:
            self.cal_rem_drawer.set_expanded(False, animate=False)
            self.btn_cal_rem_toggle.set_expanded(False)
        self._sync_cal_rem_badge()

        # Left-side drawer: Occasions (RTL last item sits on the left of Calendar)
        occ_card = QFrame()
        occ_card.setObjectName("Card")
        occ_lay = QVBoxLayout(occ_card)
        occ_lay.setContentsMargins(10, 8, 10, 8)
        occ_lay.setSpacing(6)
        self._occ_head = QLabel("مناسبت‌های روز")
        ohf = QFont(self.app.family)
        ohf.setPixelSize(12)
        ohf.setWeight(QFont.Weight.Bold)
        self._occ_head.setFont(ohf)
        self._occ_head.setStyleSheet(f"color: {self.pal.accent}; background: transparent; border: 0;")
        occ_lay.addWidget(self._occ_head)
        occ_lay.addWidget(self.calendar.lb_events, 1)

        self._cal_occ_open = bool(self.app.cfg.get("drawer_cal_occ_open", True))
        self.cal_occ_drawer = _InspectorDrawer(occ_card, width=232, edge="left")

        occ_toggle_col = QWidget()
        occ_toggle_col.setFixedWidth(22)
        occ_toggle_col.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        otlay = QVBoxLayout(occ_toggle_col)
        otlay.setContentsMargins(0, 0, 0, 0)
        otlay.setSpacing(0)
        otlay.addStretch(1)
        self.btn_cal_occ_toggle = InspectorSlideHandle(self.pal, edge="left")
        self.btn_cal_occ_toggle.clicked.connect(lambda _chk=False: self._toggle_cal_occ_panel())
        otlay.addWidget(self.btn_cal_occ_toggle, 0, Qt.AlignmentFlag.AlignCenter)
        otlay.addStretch(1)
        if not self._cal_occ_open:
            self.cal_occ_drawer.set_expanded(False, animate=False)
            self.btn_cal_occ_toggle.set_expanded(False)

        body = QHBoxLayout()
        body.setSpacing(0)
        body.addWidget(self.cal_rem_drawer, 0)
        body.addSpacing(4)
        body.addWidget(rem_toggle_col, 0)
        body.addSpacing(8)
        body.addWidget(self.calendar, 1)
        body.addSpacing(8)
        body.addWidget(occ_toggle_col, 0)
        body.addSpacing(4)
        body.addWidget(self.cal_occ_drawer, 0)
        v.addLayout(body, 1)

        self.status_strip = StatusStrip(self.pal, "امروز")
        self.status_strip.clicked.connect(lambda: self.tabs.setCurrentIndex(1))
        v.addWidget(self.status_strip)


        self.lb_status = QLabel("")
        self.lb_status.hide()
        return self._scroll(page)

    # -- board ---------------------------------------------------------
    def _board_panel(self) -> QWidget:
        """Canvas-first, drag-and-drop oriented designer studio."""
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)

        accent = theme.qc(self.pal.accent).name()

        # -- 1. Clean Studio Action Bar --------------------------------
        toolbar_frame = QFrame()
        toolbar_frame.setObjectName("Card")
        tb = QHBoxLayout(toolbar_frame)
        tb.setContentsMargins(10, 6, 10, 6)
        tb.setSpacing(6)

        self.btn_add_empty = GButton("ویجت خالی", "plus", accent=True)
        self.btn_add_empty.setFixedHeight(30)
        self.btn_add_empty.setToolTip("افزودن یک ویجت خالی جدید به بوم")
        self.btn_add_empty.clicked.connect(self._board_add_widget)
        tb.addWidget(self.btn_add_empty)

        def sbtn(icon: str, tip: str, slot, text: str = "", danger: bool = False, checkable: bool = False):
            b = StudioIconButton(icon, text, danger=danger, checkable=checkable)
            b.setFixedHeight(30)
            if not text:
                b.setFixedWidth(32)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            tb.addWidget(b)
            return b

        self.btn_dup_widget = sbtn("copy", "تکثیر انتخاب‌شده (Ctrl+D)", self._board_duplicate_smart)
        self.btn_top_fit = sbtn("fit_content", "تناسب خودکار کادر ویجت با محتوا", self._board_fit_content)
        self.btn_undo_board = sbtn("undo", "واگرد (Ctrl+Z)", self._undo_board)
        self.btn_redo_board = sbtn("redo", "بازگرد (Ctrl+Shift+Z)", self._redo_board)
        self.btn_del_smart = sbtn("trash", "حذف آیتم یا ویجت انتخاب‌شده (Delete)", self._board_delete_smart, danger=True)
        self.btn_clear_board = sbtn("clear_all", "پاکسازی کامل بوم", self._board_clear, danger=True)
        self.btn_glitch = sbtn("sparkles", "پخش انیمیشن Glitch روی ویجت", self._replay_glitch)

        self.board_hint = QLabel("")
        self.board_hint.setObjectName("Hint")
        self.board_hint.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.board_hint.setMinimumWidth(0)
        self.board_hint.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        tb.addWidget(self.board_hint, 1)
        v.addWidget(toolbar_frame)

        # -- 2. Wrapping Parts Palette (all 11 items always visible!) ---
        dock = QFrame()
        dock.setObjectName("Card")
        dl = QVBoxLayout(dock)
        dl.setContentsMargins(10, 7, 10, 7)
        dl.setSpacing(6)

        parts_head = QHBoxLayout()
        parts_head.setSpacing(6)
        tag = QLabel("افزودنی‌ها")
        tag.setStyleSheet(f"color: {accent}; font-weight: 700; font-size: 11px;")
        parts_head.addWidget(tag)

        self._part_cat = "calendar"
        self._part_cat_btns: dict[str, ChipButton] = {}
        for cat_id, cat_label in (
            ("calendar", "تقویم و اوقات"),
            ("world_icons", "ساعت و آیکن"),
            ("weather", "آب‌وهوا"),
            ("market", "بازار و قیمت"),
            ("all", "همه"),
        ):
            cb = ChipButton(cat_label)
            cb.setFixedHeight(22)
            pf = QFont(self.app.family)
            pf.setPixelSize(11)
            pf.setWeight(QFont.Weight.DemiBold)
            cb.setFont(pf)
            cb.set_palette_theme(self.pal)
            cb.set_active(cat_id == self._part_cat)
            cb.clicked.connect(lambda _=False, cid=cat_id: self._set_part_category(cid))
            parts_head.addWidget(cb)
            self._part_cat_btns[cat_id] = cb

        sub = QLabel("بکشید / دابل‌کلیک")
        sub.setObjectName("Hint")
        parts_head.addStretch(1)
        parts_head.addWidget(sub)
        dl.addLayout(parts_head)

        self._chips_host = QWidget()
        self._chips_host.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._chips_flow = FlowLayout(self._chips_host, margin=0, h_spacing=6, v_spacing=6)
        self.part_chips: list[PartChip] = []
        for kind, label in layout_mod.KINDS:
            if kind in layout_mod.PALETTE_HIDDEN_KINDS:
                continue
            chip = PartChip(kind, label, self.pal, self._chips_host)
            chip.double_clicked.connect(self._board_add_item)
            if hasattr(self, "part_hover_preview"):
                chip.hovered_in.connect(self.part_hover_preview.schedule_show)
                chip.hovered_out.connect(lambda _c: self.part_hover_preview.cancel_or_hide())
            self._chips_flow.addWidget(chip)
            self.part_chips.append(chip)
        dl.addWidget(self._chips_host)
        self._set_part_category(self._part_cat)
        v.addWidget(dock)

        # -- 3. Main Desktop Canvas + Photoshop Tool Rail --------------
        self.board = Board(self.app.family, self.pal)
        self.board.changed.connect(self._board_changed)
        self.board.selected_item.connect(self._board_item_selected)
        self.board.selected_widget.connect(self._board_widget_selected)
        self.board.hint.connect(self._on_board_hint)
        self.board.preview.connect(self._board_preview)
        self.board.changed.connect(self._record_board_change)
        self.board.shortcut.connect(self._board_shortcut)
        self.board.tool_changed.connect(self._on_board_tool_changed)
        self._undo_stack = []
        self._redo_stack = []
        self._last_board_snapshot = None
        self._restoring_board = False

        canvas_row = QHBoxLayout()
        canvas_row.setContentsMargins(0, 0, 0, 0)
        canvas_row.setSpacing(6)

        tool_rail = QFrame()
        tool_rail.setObjectName("Card")
        tool_rail.setFixedWidth(40)
        tr_lay = QVBoxLayout(tool_rail)
        tr_lay.setContentsMargins(4, 6, 4, 6)
        tr_lay.setSpacing(5)

        def rbtn(icon: str, tip: str, slot, checkable: bool = False):
            b = StudioIconButton(icon, "", checkable=checkable)
            b.setFixedSize(30, 30)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            tr_lay.addWidget(b)
            return b

        self.btn_tool_select = rbtn(
            "cursor", "ابزار انتخاب و جابجایی (V)", lambda: self.board.set_tool("select"), checkable=True
        )
        self.btn_tool_select.setChecked(True)
        self.btn_tool_hand = rbtn(
            "hand", "ابزار دست / حرکت روی بوم (H یا Space)", lambda: self.board.set_tool("hand"), checkable=True
        )
        tr_lay.addWidget(Divider(self.pal))
        self.btn_focus_widget = rbtn("focus", "تمرکز بزرگنمایی روی ویجت فعال (Ctrl+2)", self._board_focus_widget)
        self.btn_zoom_100 = rbtn("zoom_in", "بزرگنمایی ۱۰۰٪ واقعی (Ctrl+1)", self._board_zoom_100)
        self.btn_snap_grid = rbtn("grid", "چسبیدن به شبکه", self._on_snap_toggled, checkable=True)
        self.btn_backdrop_mode = rbtn(
            "checker", "پس‌زمینه شطرنجی شفاف / والپیپر", self._on_backdrop_toggled, checkable=True
        )
        tr_lay.addStretch(1)

        canvas_row.addWidget(tool_rail)
        canvas_row.addWidget(self.board, 1)
        v.addLayout(canvas_row, 1)

        # -- controls placed in the left inspector sidebar --------------
        self.sl_board_size = QSlider(Qt.Orientation.Horizontal)
        self.sl_board_size.setInvertedAppearance(True)
        self.sl_board_size.setRange(8, 160)
        self.sl_board_size.setValue(38)
        self.sl_board_size.valueChanged.connect(self._board_item_size)

        self.sp_item_size = QSpinBox()
        self.sp_item_size.setRange(8, 160)
        self.sp_item_size.setValue(38)
        self.sp_item_size.setSuffix(" px")
        self.sp_item_size.setFixedHeight(26)
        self.sp_item_size.valueChanged.connect(self._board_item_size)

        self.sp_item_angle = QSpinBox()
        self.sp_item_angle.setRange(0, 359)
        self.sp_item_angle.setSingleStep(15)
        self.sp_item_angle.setSuffix("°")
        self.sp_item_angle.valueChanged.connect(self._board_item_angle)

        self.sp_widget_w = QSpinBox()
        self.sp_widget_w.setRange(60, 8000)
        self.sp_widget_w.setFixedHeight(24)
        self.sp_widget_w.valueChanged.connect(self._board_widget_size)
        self.sp_widget_h = QSpinBox()
        self.sp_widget_h.setRange(34, 8000)
        self.sp_widget_h.setFixedHeight(24)
        self.sp_widget_h.valueChanged.connect(self._board_widget_size)

        self.btn_fit_content = StudioIconButton("fit_content", "")
        self.btn_fit_content.setFixedSize(26, 24)
        self.btn_fit_content.setToolTip("تناسب خودکار کادر ویجت با محتوا")
        self.btn_fit_content.clicked.connect(self._board_fit_content)

        self.weight_btns: dict[int, QPushButton] = {}
        for weight_val, w_label in ((400, "عادی"), (500, "متوسط"), (700, "ضخیم")):
            wb = QPushButton(w_label)
            wb.setObjectName("Ghost")
            wb.setCheckable(True)
            wb.setFixedHeight(28)
            wb.setCursor(Qt.CursorShape.PointingHandCursor)
            wb.clicked.connect(lambda _=False, wv=weight_val: self._board_item_weight(wv))
            self.weight_btns[weight_val] = wb

        self.btn_item_dup = StudioIconButton("copy", "")
        self.btn_item_dup.setFixedSize(28, 26)
        self.btn_item_dup.setToolTip("تکثیر آیتم (Ctrl+D)")
        self.btn_item_dup.clicked.connect(self._board_duplicate_smart)

        self.btn_item_detach = StudioIconButton("unlink", "")
        self.btn_item_detach.setFixedSize(28, 26)
        self.btn_item_detach.setToolTip("جدا کردن از ویجت / اتصال به ویجت")
        self.btn_item_detach.clicked.connect(self._toggle_item_attach)

        self.btn_item_del = StudioIconButton("trash", "", danger=True)
        self.btn_item_del.setFixedSize(28, 26)
        self.btn_item_del.setToolTip("حذف آیتم")
        self.btn_item_del.clicked.connect(self._board_delete_smart)

        self.cb_widget_bg = QComboBox()
        for bg_id, bg_name in styles.BG_STYLES:
            self.cb_widget_bg.addItem(bg_name, bg_id)
        self.cb_widget_bg.setFixedHeight(24)
        self.cb_widget_bg.setToolTip("نوع پس‌زمینه و ترکیب با دسکتاپ")
        self.cb_widget_bg.currentIndexChanged.connect(self._board_widget_bg_changed)
        self.cb_widget_accent = QCheckBox("خط تأکید")
        self.cb_widget_accent.setToolTip("خط تأکید کناری ویجت")
        self.cb_widget_accent.toggled.connect(self._board_widget_accent)
        self.cb_widget_shadow = QCheckBox("سایه نوشته")
        self.cb_widget_shadow.setToolTip("سایه نوشته‌ها در ویجت")
        self.cb_widget_shadow.toggled.connect(self._board_widget_shadow)

        self.cb_widget_theme = QComboBox()
        for t_obj in styles.THEMES:
            self.cb_widget_theme.addItem(t_obj.name, t_obj.id)
        self.cb_widget_theme.addItem("رنگ دلخواه", "custom")
        self.cb_widget_theme.setFixedHeight(24)
        self.cb_widget_theme.currentIndexChanged.connect(self._board_widget_theme_changed)

        self.sl_widget_opacity = QSlider(Qt.Orientation.Horizontal)
        self.sl_widget_opacity.setInvertedAppearance(True)
        self.sl_widget_opacity.setRange(25, 100)
        self.sl_widget_opacity.setValue(100)
        self.sl_widget_opacity.valueChanged.connect(self._board_widget_opacity)
        self.lb_widget_opacity = QLabel("۱۰۰٪")
        self.lb_widget_opacity.setObjectName("Hint")
        self.lb_widget_opacity.setFixedWidth(36)
        self.lb_widget_opacity.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        def bg_slider(lo: int, hi: int, val: int, slot):
            s = QSlider(Qt.Orientation.Horizontal)
            s.setInvertedAppearance(True)
            s.setRange(lo, hi)
            s.setValue(val)
            s.valueChanged.connect(slot)
            lb = QLabel(f"{jalali.fa_num(val)}٪")
            lb.setObjectName("Hint")
            lb.setFixedWidth(36)
            lb.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            return s, lb

        self.sl_bg_scale, self.lb_bg_scale = bg_slider(40, 160, 100, self._board_bg_params)
        self.sl_bg_spread, self.lb_bg_spread = bg_slider(10, 100, 55, self._board_bg_params)
        self.sl_bg_alpha, self.lb_bg_alpha = bg_slider(15, 100, 60, self._board_bg_params)

        self.cb_preset_pick = QComboBox()
        self.cb_preset_pick.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.cb_preset_pick.setMinimumContentsLength(10)
        for style in styles.STYLES:
            self.cb_preset_pick.addItem(style.name, style.id)
        self.cb_preset_pick.setFixedHeight(28)

        self.sw_widget_colors = []
        for color in ("#22C58B", "#7DE3FF", "#FFD166", "#F4978E", "#C792EA"):
            swatch = QPushButton("")
            swatch.setFixedSize(18, 18)
            swatch.setCursor(Qt.CursorShape.PointingHandCursor)
            swatch.setToolTip("اعمال سریع رنگ دلخواه روی ویجت")
            swatch.setStyleSheet(
                f"background:{color}; border:1.5px solid rgba(255,255,255,70); border-radius:9px;"
            )
            swatch.clicked.connect(lambda _=False, c=color: self._board_widget_color(c))
            self.sw_widget_colors.append(swatch)

        self.btn_widget_custom_col = StudioIconButton("palette", "")
        self.btn_widget_custom_col.setFixedSize(26, 24)
        self.btn_widget_custom_col.setToolTip("انتخاب رنگ دلخواه ویجت (تم را روی «رنگ دلخواه» تنظیم می‌کند)")
        self.btn_widget_custom_col.clicked.connect(self._pick_widget_color)

        self.sw_board_colors = []
        for color in ("", "#FFFFFF", "#22C58B", "#7DE3FF", "#FFD166", "#F4978E"):
            swatch = QPushButton("")
            swatch.setFixedSize(18, 18)
            swatch.setCursor(Qt.CursorShape.PointingHandCursor)
            swatch.setToolTip("پیروی از تم ویجت (حذف رنگ اختصاصی)" if not color else f"رنگ اختصاصی آیتم: {color}")
            bg = color or "#2D3744"
            swatch.setStyleSheet(
                f"background:{bg}; border:1.5px solid rgba(255,255,255,70); border-radius:9px;"
            )
            if not color:
                swatch.setText("↺")
                swatch.setStyleSheet(
                    "background:#2D3744; color:#FFFFFF; font-size:11px; font-weight:bold; "
                    "border:1.5px dashed rgba(255,255,255,140); border-radius:9px; padding:0px;"
                )
            swatch.clicked.connect(lambda _=False, c=color: self._board_item_color(c))
            self.sw_board_colors.append(swatch)

        self.btn_item_custom_col = StudioIconButton("palette", "")
        self.btn_item_custom_col.setFixedSize(26, 24)
        self.btn_item_custom_col.setToolTip("انتخاب رنگ دلخواه برای آیتم")
        self.btn_item_custom_col.clicked.connect(self._pick_item_color)
        return page

    # ---- layer / parts list -----------------------------------------
    def _board_sync_layers(self) -> None:
        if not hasattr(self, "layer_tree"):
            return
        self._tree_busy = True
        try:
            current = self.layer_tree.currentItem()
            selected = current.data(0, Qt.ItemDataRole.UserRole) if current else None
            self.layer_tree.clear()

            fg_col = theme.qc(self.pal.text).name()
            muted_col = theme.qc(self.pal.muted).name()

            def item_icon(it):
                if getattr(it, "locked", False):
                    return svg_qicon("lock", muted_col, 14)
                vis = getattr(it, "visible", True)
                return svg_qicon("eye" if vis else "eye_off", fg_col if vis else muted_col, 14)

            root = QTreeWidgetItem([f"ویجت‌ها ({jalali.fa_num(len(self.board.widgets))})"])
            root.setData(0, Qt.ItemDataRole.UserRole, ("root", -1))
            self.layer_tree.addTopLevelItem(root)
            for index, obj in enumerate(self.board.widgets):
                w_theme = str(obj.get("theme", "silver"))
                node = QTreeWidgetItem([f"ویجت {jalali.fa_num(index + 1)}  ({len(obj['layout'].items)} آیتم)"])
                node.setIcon(0, svg_qicon("layers", self.pal.accent, 14))
                node.setData(0, Qt.ItemDataRole.UserRole, ("widget", index))
                root.addChild(node)
                for item in obj["layout"].items:
                    label = layout_mod.KIND_LABEL.get(item.kind, item.kind)
                    suffix = ""
                    if not getattr(item, "visible", True):
                        suffix += " · پنهان"
                    if getattr(item, "locked", False):
                        suffix += " · قفل"
                    child = QTreeWidgetItem([f"{label}  ({jalali.fa_num(int(round(item.size)))}px){suffix}"])
                    child.setIcon(0, item_icon(item))
                    child.setData(0, Qt.ItemDataRole.UserRole, ("item", item))
                    node.addChild(child)
                node.setExpanded(True)
            root.setExpanded(True)

            loose = QTreeWidgetItem([f"آیتم‌های آواره ({jalali.fa_num(len(self.board.loose))})"])
            loose.setData(0, Qt.ItemDataRole.UserRole, ("root", -2))
            self.layer_tree.addTopLevelItem(loose)
            for item in self.board.loose:
                label = layout_mod.KIND_LABEL.get(item.kind, item.kind)
                suffix = " · قفل" if getattr(item, "locked", False) else ""
                child = QTreeWidgetItem([f"{label}  ({jalali.fa_num(int(round(item.size)))}px){suffix}"])
                child.setIcon(0, item_icon(item))
                child.setData(0, Qt.ItemDataRole.UserRole, ("item", item))
                loose.addChild(child)
            loose.setExpanded(True)

            def find(node, wanted):
                for i in range(node.childCount()):
                    child = node.child(i)
                    data = child.data(0, Qt.ItemDataRole.UserRole)
                    if wanted is not None and isinstance(data, tuple) and data[0] == wanted[0]:
                        if data[1] is wanted[1]:
                            self.layer_tree.setCurrentItem(child)
                            return True
                    if find(child, wanted):
                        return True
                return False

            if self.board.selected is not None:
                wanted = ("item", self.board.selected)
            elif 0 <= self.board.active < len(self.board.widgets):
                wanted = ("widget", self.board.active)
            else:
                wanted = selected

            if wanted is not None:
                for i in range(self.layer_tree.topLevelItemCount()):
                    if find(self.layer_tree.topLevelItem(i), wanted):
                        return
        finally:
            self._tree_busy = False
            self._sync_layer_buttons()

    def _sync_layer_buttons(self) -> None:
        if not hasattr(self, "btn_layer_vis"):
            return
        item = self.board.selected
        has_item = item is not None
        has_widget = 0 <= self.board.active < len(self.board.widgets)
        self.btn_layer_up.setEnabled(has_item)
        self.btn_layer_down.setEnabled(has_item)
        self.btn_layer_vis.setEnabled(has_item or has_widget)
        self.btn_layer_lock.setEnabled(has_item)
        self.btn_layer_dup.setEnabled(has_item or has_widget)
        self.btn_layer_del.setEnabled(has_item or has_widget)
        if has_item:
            vis = getattr(item, "visible", True)
            locked = getattr(item, "locked", False)
            self.btn_layer_vis.icon_kind = "eye" if vis else "eye_off"
            self.btn_layer_vis.setChecked(not vis)
            self.btn_layer_lock.icon_kind = "lock" if locked else "unlock"
            self.btn_layer_lock.setChecked(locked)
            self.btn_layer_vis.update()
            self.btn_layer_lock.update()
        else:
            self.btn_layer_vis.icon_kind = "eye"
            self.btn_layer_vis.setChecked(False)
            self.btn_layer_lock.icon_kind = "unlock"
            self.btn_layer_lock.setChecked(False)
            self.btn_layer_vis.update()
            self.btn_layer_lock.update()

    def _on_layer_clicked(self, node, _column=0) -> None:
        if getattr(self, "_tree_busy", False):
            return
        data = node.data(0, Qt.ItemDataRole.UserRole)
        if not isinstance(data, tuple):
            return
        if data[0] == "widget":
            self.board.select_widget(int(data[1]))
        elif data[0] == "item":
            self.board.select_item(data[1])
        self._sync_layer_buttons()

    def _toggle_layer_visible(self) -> None:
        item = self.board.selected
        if item is not None:
            item.visible = not getattr(item, "visible", True)
            self.board.changed.emit()
            self.board.update()
            self._on_board_hint("نمایش آیتم فعال شد" if item.visible else "آیتم پنهان شد")
            return
        if 0 <= self.board.active < len(self.board.widgets):
            lay = self.board.widgets[self.board.active]["layout"]
            if lay.items:
                target = not all(getattr(it, "visible", True) for it in lay.items)
                for it in lay.items:
                    it.visible = target
                self.board.changed.emit()
                self.board.update()
                self._on_board_hint("نمایش لایه‌های ویجت تغییر کرد")

    def _toggle_layer_lock(self) -> None:
        item = self.board.selected
        if item is None:
            self._on_board_hint("برای قفل لایه، یک آیتم انتخاب کنید")
            return
        item.locked = not getattr(item, "locked", False)
        self.board.changed.emit()
        self.board.update()
        self._on_board_hint("لایه قفل شد" if item.locked else "قفل لایه باز شد")

    def _on_addition_double_clicked(self, _node=None, _column=0) -> None:
        self._on_addition_add()

    def _on_addition_add(self) -> None:
        current = self.add_list.currentItem() if hasattr(self, "add_list") else None
        if current is None:
            self.add_list.setCurrentRow(0)
            current = self.add_list.currentItem()
        if current is None:
            return
        self._board_add_item(str(current.data(Qt.ItemDataRole.UserRole)))

    def _current_style_id(self) -> str:
        if hasattr(self, "cb_preset_pick"):
            return str(self.cb_preset_pick.currentData() or "line")
        return "line"

    def _on_preset_double_clicked(self, _node=None, _column=0) -> None:
        """Double-click builds a new widget from the chosen preset."""
        self.board.add_widget(self._current_style_id())

    def _on_preset_apply(self) -> None:
        """Apply the chosen preset to the selected widget."""
        style_id = self._current_style_id()
        if not (0 <= self.board.active < len(self.board.widgets)):
            self.board.add_widget(style_id)
            return
        lay = layout_mod.build_from_style(
            style_id, int(self.app.cfg.get("font_size", 56)), self.app.snap, self.app.family
        )
        obj = self.board.widgets[self.board.active]
        rect = QRectF(obj["rect"])
        obj["layout"] = lay
        obj["bg_style"] = "card" if lay.card else obj.get("bg_style", "aura")
        if obj["bg_style"] == "card" and not lay.card:
            obj["bg_style"] = "aura"
        obj["size"] = (lay.w, lay.h)
        obj["rect"] = QRectF(rect.x(), rect.y(), lay.w, lay.h)
        self.board._clamp(obj)
        self.board.selected = None
        self.board.multi = []
        self.board.selected_item.emit(None)
        self.board.changed.emit()
        self.board.update()
        self._sync_widget_size_fields()

    def _on_delete_layer(self) -> None:
        node = self.layer_tree.currentItem() if hasattr(self, "layer_tree") else None
        data = node.data(0, Qt.ItemDataRole.UserRole) if node else None
        if not isinstance(data, tuple):
            return
        if data[0] == "widget":
            self.board.delete_widget(int(data[1]))
        elif data[0] == "item":
            self.board.select_item(data[1])
            self.board.delete_selected()

    def _board_highlight_layer(self) -> None:
        if not hasattr(self, "layer_tree") or getattr(self, "_tree_busy", False):
            return
        self._tree_busy = True
        try:
            wanted = ("item", self.board.selected) if self.board.selected is not None \
                else ("widget", self.board.active)

            def walk(node):
                for i in range(node.childCount()):
                    child = node.child(i)
                    data = child.data(0, Qt.ItemDataRole.UserRole)
                    if isinstance(data, tuple) and data[0] == wanted[0]:
                        if data[1] is wanted[1]:
                            self.layer_tree.setCurrentItem(child)
                            return True
                    if walk(child):
                        return True
                return False

            for i in range(self.layer_tree.topLevelItemCount()):
                if walk(self.layer_tree.topLevelItem(i)):
                    break
        finally:
            self._tree_busy = False

    def _board_sync(self) -> None:
        """Rebuild the Canvas from the *live* desktop widgets.

        The per-widget spec is only a saved copy: it can be stale (for example
        an empty ``layout.items`` while the desktop widget already has a
        generated layout).  The real widget geometry is the single source of
        truth, so the Canvas, the mini-map and the desktop always agree.
        """
        if not hasattr(self, "board") or getattr(self, "_board_busy", False):
            return
        # A data refresh must never rebuild the board in the middle of a drag,
        # otherwise the selected Item object is replaced and Qt drops the drag.
        if getattr(self.board, "_mode", None) is not None:
            return
        active_w = self.app.widget
        screen = (
            self.app.app.screenAt(active_w.frameGeometry().center())
            if active_w is not None and active_w.isVisible()
            else None
        ) or self.screen() or self.app.app.primaryScreen()
        if screen is not None:
            self.board.set_screen(screen.availableGeometry(), full_rect=screen.geometry())
        self.board.set_snapshot(self.app.snap)
        self.board.set_market_weather(
            getattr(self.app, "weather", None),
            getattr(self.app, "market", None),
            bool(self.app.cfg.get("weather_anim", True)),
            str(self.app.cfg.get("market_currency", "both") or "both"),
            str(self.app.cfg.get("city", "تهران")),
        )
        self.board.set_reminders(getattr(self.app, "reminders", []))
        self.board.set_world_clocks(list(self.app.cfg.get("world_clocks") or []))
        widgets = []
        for widget in self.app.widgets:
            lay = Layout.from_json(widget.layout.to_json())
            widgets.append({
                "rect": QRectF(widget.geometry()),
                "size": (lay.w, lay.h),
                "rotation": int(float(widget.cfg.get("rotation", 0) or 0)),
                "color": widget.cfg.get("custom_color") or widget.cfg.get("widget_color") or "#7DE3FF",
                "theme": str(widget.cfg.get("theme", self.app.cfg.get("theme", "silver"))),
                "bg_style": styles.resolve_bg_style(
                    widget.cfg.get("bg_style"), bool(lay.card), bool(widget.cfg.get("glow", True))
                ),
                "bg_scale": float(widget.cfg.get("bg_scale", 1.0)),
                "bg_spread": float(widget.cfg.get("bg_spread", 0.55)),
                "bg_alpha": float(widget.cfg.get("bg_alpha", 0.60)),
                "opacity": float(widget.cfg.get("opacity", self.app.cfg.get("opacity", 1.0))),
                "shadow": bool(widget.cfg.get("shadow", self.app.cfg.get("shadow", True))),
                "layout": lay,
            })
        loose = [item_from_json(data) for data in (self.app.cfg.get("board_loose") or [])]
        self.board.set_widgets(widgets, loose)
        if self._board_deselected:
            self.board.set_active(-1)
        else:
            self.board.set_active(min(self.app.active, len(widgets) - 1) if widgets else -1)
        self.board.update()
        self._sync_widget_size_fields()
        self._board_sync_layers()
        self._update_inspector_visibility()
        if hasattr(self, "_undo_stack") and not getattr(self, "_restoring_board", False):
            self._last_board_snapshot = self.board.snapshot()

    def _board_changed(self) -> None:
        """Push every Canvas edit back to the real desktop widgets."""
        if getattr(self, "_board_busy", False):
            return
        self._board_busy = True
        try:
            prev_len = len(self.app.widgets)
            while len(self.app.widgets) > len(self.board.widgets):
                self.app.remove_widget(len(self.app.widgets) - 1)
            while len(self.app.widgets) < len(self.board.widgets):
                self.app.add_widget(empty=True)
            for index, obj in enumerate(self.board.widgets):
                widget = self.app.widgets[index]
                rect = QRectF(obj["rect"])
                angle = int(obj.get("rotation", 0) or 0)
                size = obj.get("size") or (rect.width(), rect.height())
                lay = Layout.from_json(obj["layout"].to_json())
                lay.w, lay.h = float(size[0]), float(size[1])
                w_color = obj.get("color") or "#7DE3FF"
                w_theme = str(obj.get("theme") or "silver")
                w_bg = str(obj.get("bg_style") or ("card" if lay.card else "aura"))
                w_bg_scale = float(obj.get("bg_scale", 1.0))
                w_bg_spread = float(obj.get("bg_spread", 0.55))
                w_bg_alpha = float(obj.get("bg_alpha", 0.60))
                w_opacity = max(0.25, min(1.0, float(obj.get("opacity", 1.0))))
                w_shadow = bool(obj.get("shadow", True))
                widget.cfg["rotation"] = angle
                widget.cfg["widget_color"] = w_color
                widget.cfg["custom_color"] = w_color
                widget.cfg["theme"] = w_theme
                widget.cfg["bg_style"] = w_bg
                widget.cfg["bg_scale"] = w_bg_scale
                widget.cfg["bg_spread"] = w_bg_spread
                widget.cfg["bg_alpha"] = w_bg_alpha
                widget.cfg["opacity"] = w_opacity
                widget.cfg["shadow"] = w_shadow
                widget.set_opacity(w_opacity)
                widget.set_layout(lay)
                widget.move(int(round(rect.x())), int(round(rect.y())))
                if not widget.isVisible():
                    widget.show()
                if index >= prev_len:
                    widget._apply_z_mode(str(widget.cfg.get("z_mode", self.app.cfg.get("z_mode", "desktop"))))
                self.app.specs[index]["layout"] = lay.to_json()
                self.app.specs[index]["rotation"] = angle
                self.app.specs[index]["color"] = w_color
                self.app.specs[index]["custom_color"] = w_color
                self.app.specs[index]["theme"] = w_theme
                self.app.specs[index]["bg_style"] = w_bg
                self.app.specs[index]["bg_scale"] = w_bg_scale
                self.app.specs[index]["bg_spread"] = w_bg_spread
                self.app.specs[index]["bg_alpha"] = w_bg_alpha
                self.app.specs[index]["opacity"] = w_opacity
                self.app.specs[index]["shadow"] = w_shadow
                self.app.specs[index]["shadow"] = w_shadow
            self.app.cfg["board_loose"] = [item_json(item) for item in self.board.loose]
            self.app._save_position()
            self.app._for_each("update")
        finally:
            self._board_busy = False
        self._sync_position(refresh_board=False)
        self._sync_widget_size_fields()
        self._board_sync_layers()
        if hasattr(self, "cb_widget"):
            self._refresh_widget_list()

    def _detach_selected_item(self) -> None:
        if not hasattr(self, "board"):
            return
        if not self.board.detach_selected():
            self._on_board_hint("یک افزودنی داخل ویجت انتخاب کنید")

    def _attach_selected_loose(self) -> None:
        if not hasattr(self, "board"):
            return
        if self.board.active < 0:
            self._on_board_hint("اول یک ویجت را انتخاب کنید")
            return
        if not self.board.attach_loose(self.board.active):
            self._on_board_hint("یک افزودنی آواره انتخاب کنید")

    def _on_snap_toggled(self, enabled: bool) -> None:
        if hasattr(self, "board"):
            self.board.snap_to_grid = bool(enabled)
            self.board.update()

    def _on_board_tool_changed(self, tool: str) -> None:
        if hasattr(self, "btn_tool_select"):
            self.btn_tool_select.setChecked(tool == "select")
        if hasattr(self, "btn_tool_hand"):
            self.btn_tool_hand.setChecked(tool == "hand")

    def _board_focus_widget(self) -> None:
        if hasattr(self, "board"):
            self.board.focus_active_widget()

    def _board_zoom_100(self) -> None:
        if hasattr(self, "board"):
            self.board.zoom_actual_pixels()

    def _on_backdrop_toggled(self, checked: bool) -> None:
        if hasattr(self, "board"):
            self.board.set_backdrop("checker" if checked else "wallpaper")

    def _board_fit_content(self) -> None:
        if hasattr(self, "board"):
            self.board.fit_active_widget()

    def _board_duplicate_smart(self) -> None:
        if hasattr(self, "board"):
            self.board.duplicate_selected()

    def _export_design_json(self) -> None:
        """Standard JSON with top-right anchored widget positions."""
        if not hasattr(self, "board"):
            return
        screen = self.board.screen
        payload = {
            "anchor": "top-right",
            "desktop": {"width": screen.width(), "height": screen.height()},
            "widgets": [],
            "orphan_addons": [item_json(i) for i in self.board.loose],
        }
        for index, obj in enumerate(self.board.widgets):
            rect = obj["rect"]
            payload["widgets"].append({
                "id": (self.app.specs[index].get("id") if index < len(self.app.specs)
                       else f"w{index + 1}"),
                "offset_right": round(screen.right() - rect.right(), 1),
                "offset_top": round(rect.top() - screen.top(), 1),
                "width": round(rect.width(), 1),
                "height": round(rect.height(), 1),
                "rotation": int(obj.get("rotation", 0) or 0),
                "layout": obj["layout"].to_json(),
            })
        try:
            from pathlib import Path
            import json as _json
            target = Path(datasource.APP_DIR) / "designer-export.json"
            target.write_text(_json.dumps(payload, ensure_ascii=False, indent=2),
                              encoding="utf-8")
            self._on_board_hint(f"خروجی JSON ذخیره شد: {target}")
        except Exception:
            self._on_board_hint("ذخیرهی JSON ناموفق بود")

    def _record_board_change(self) -> None:
        if getattr(self, "_restoring_board", False):
            return
        snap = self.board.snapshot()
        if (self._last_board_snapshot is not None
                and snap != self._last_board_snapshot):
            self._undo_stack.append(self._last_board_snapshot)
            if len(self._undo_stack) > 50:
                self._undo_stack.pop(0)
            self._redo_stack.clear()
        self._last_board_snapshot = snap

    def _restore_board(self, data: dict) -> None:
        self._restoring_board = True
        try:
            self.board.restore(data)
            self._board_changed()
            self._last_board_snapshot = self.board.snapshot()
            self._sync_widget_size_fields()
        finally:
            self._restoring_board = False

    def _replay_glitch(self) -> None:
        self.app.replay_glitch()
        self._on_board_hint("انیمیشن Glitch دوباره پخش شد")

    def _undo_board(self) -> None:
        if not self._undo_stack:
            self._on_board_hint("دیگر تغییری برای واگرد وجود ندارد")
            return
        current = self.board.snapshot()
        target = self._undo_stack.pop()
        self._redo_stack.append(current)
        self._restore_board(target)
        self._on_board_hint("واگرد")

    def _redo_board(self) -> None:
        if not self._redo_stack:
            self._on_board_hint("چیزی برای بازگرد ندارم")
            return
        current = self.board.snapshot()
        target = self._redo_stack.pop()
        self._undo_stack.append(current)
        self._restore_board(target)
        self._on_board_hint("بازگرد")

    def _board_shortcut(self, action: str) -> None:
        if action == "undo":
            self._undo_board()
        elif action == "redo":
            self._redo_board()
        elif action == "select_all":
            all_items = [i for w in self.board.widgets for i in w["layout"].items]
            all_items += list(self.board.loose)
            self.board.multi = all_items
            self.board.selected = all_items[0] if all_items else None
            self.board.update()
            self._on_board_hint(f"{len(all_items)} آیتم انتخاب شدند")

    def _select_all_items(self) -> None:
        self._board_shortcut("select_all")

    def _on_zoom(self, value: int) -> None:
        if hasattr(self, "board"):
            self.board.zoom = value / 100.0
            self.board.update()

    def _align_items(self, key: str) -> None:
        targets = self.board.targets()
        if not targets:
            self._on_board_hint("ابتدا یک یا چند آیتم انتخاب کنید")
            return
        if len(targets) == 1:
            item = targets[0]
            owner = self.board.owner_of(item)
            if owner < 0:
                self._on_board_hint("برای تراز تکی، آیتم باید داخل ویجت باشد")
                return
            wrect = self.board.widgets[owner]["rect"]
            bounds = layout_mod.item_bounds(item, self.app.snap, self.app.family)
            dx_off = bounds.x() - item.x
            dy_off = bounds.y() - item.y
            pad = 6.0
            if key == "left":
                item.x = round(pad - dx_off, 1)
            elif key == "right":
                item.x = round(wrect.width() - pad - bounds.width() - dx_off, 1)
            elif key == "hcenter":
                item.x = round((wrect.width() - bounds.width()) / 2.0 - dx_off, 1)
            elif key == "top":
                item.y = round(pad - dy_off, 1)
            elif key == "bottom":
                item.y = round(wrect.height() - pad - bounds.height() - dy_off, 1)
            elif key == "vcenter":
                item.y = round((wrect.height() - bounds.height()) / 2.0 - dy_off, 1)
            layout_mod.clamp_item_in_bounds(
                item, wrect.width(), wrect.height(), self.app.snap, self.app.family, 4.0
            )
            self.board.changed.emit()
            self.board.update()
            return

        rects = []
        for item in targets:
            box = self.board._loose_box(item) if item in self.board.loose else self.board._item_box(item)
            if box is not None and not box.isNull():
                rects.append((item, box))
        if not rects:
            return
        left = min(b.x() for _, b in rects)
        right = max(b.right() for _, b in rects)
        top = min(b.y() for _, b in rects)
        bottom = max(b.bottom() for _, b in rects)
        s = self.board._scale() or 1.0
        for item, box in rects:
            if key == "left":
                dx, dy = left - box.x(), 0
            elif key == "right":
                dx, dy = right - box.right(), 0
            elif key == "hcenter":
                dx, dy = (left + right) / 2 - box.center().x(), 0
            elif key == "top":
                dx, dy = 0, top - box.y()
            elif key == "bottom":
                dx, dy = 0, bottom - box.bottom()
            else:
                dx, dy = 0, (top + bottom) / 2 - box.center().y()
            item.x = round(item.x + dx / s, 1)
            item.y = round(item.y + dy / s, 1)
            owner = self.board.owner_of(item)
            if owner >= 0:
                wr = self.board.widgets[owner]["rect"]
                layout_mod.clamp_item_in_bounds(
                    item, wr.width(), wr.height(), self.app.snap, self.app.family, 4.0
                )
        self.board.changed.emit()
        self.board.update()

    def _on_align(self, _index: int = 0) -> None:
        key = self.cb_align.currentData() if hasattr(self, "cb_align") else ""
        if key:
            self._align_items(str(key))
            self.cb_align.setCurrentIndex(0)

    def _board_preview(self) -> None:
        """Drag/resize is reflected on the desktop live; config is saved on release."""
        if getattr(self, "_board_busy", False):
            return
        self.app.preview_board(self.board.widgets)

    def _on_board_hint(self, text: str) -> None:
        if not hasattr(self, "board_hint"):
            return
        avail = max(40, self.board_hint.width() - 4)
        shown = self.board_hint.fontMetrics().elidedText(text, Qt.TextElideMode.ElideLeft, avail)
        self.board_hint.setText(shown)
        if text:
            QTimer.singleShot(2600, lambda: self.board_hint.setText("")
                              if self.board_hint.text() == shown else None)

    def _wrap_loose_item(self) -> None:
        if not hasattr(self, "board") or not self.board.loose:
            return
        target = self.board.selected if self.board.selected in self.board.loose else self.board.loose[0]
        self.board.convert_loose_to_widget(target)
        self._update_inspector_visibility()

    def _update_inspector_visibility(self) -> None:
        if not hasattr(self, "board"):
            return
        has_item = self.board.selected is not None
        has_widget = 0 <= self.board.active < len(self.board.widgets)
        if hasattr(self, "card_item_props"):
            self.card_item_props.setVisible(has_item)
        if hasattr(self, "card_widget_props"):
            self.card_widget_props.setVisible(has_widget and not has_item)
        if hasattr(self, "card_loose"):
            loose_count = len(self.board.loose)
            self.card_loose.setVisible(loose_count > 0)
            if loose_count:
                self.lb_loose_count.setText(
                    f"{jalali.fa_num(loose_count)} آیتم جدا از ویجت روی بوم است. "
                    "برای هرکدام میتوانید یک ویجت هماندازه بسازید."
                )
        if hasattr(self, "card_empty_sel"):
            self.card_empty_sel.setVisible((not has_item) and (not has_widget))
        if hasattr(self, "btn_remove"):
            self.btn_remove.setEnabled(has_widget)
        if hasattr(self, "btn_dup_widget"):
            self.btn_dup_widget.setEnabled(has_widget or has_item)
        if hasattr(self, "btn_top_fit"):
            self.btn_top_fit.setEnabled(has_widget)
        if hasattr(self, "btn_apply_preset"):
            self.btn_apply_preset.setEnabled(has_widget or not self.board.widgets)
        self._sync_layer_buttons()

    def _board_item_selected(self, item) -> None:
        self._loading = True
        try:
            has = item is not None
            if hasattr(self, "lb_item_badge"):
                self.lb_item_badge.setText(
                    layout_mod.KIND_LABEL.get(item.kind, item.kind) if has else "انتخاب نشده"
                )
            if has:
                sz = int(round(item.size))
                self.sl_board_size.setValue(sz)
                if hasattr(self, "sp_item_size"):
                    self.sp_item_size.setValue(sz)
                if hasattr(self, "weight_btns"):
                    w_val = int(round(item.weight))
                    nearest = 700 if w_val >= 600 else (500 if w_val >= 450 else 400)
                    for k, wb in self.weight_btns.items():
                        wb.setChecked(k == nearest)
                if hasattr(self, "sp_item_angle"):
                    self.sp_item_angle.setValue(int(round(item.angle)) % 360)
                if hasattr(self, "btn_item_detach"):
                    in_w = self.board.owner_of(item) >= 0
                    self.btn_item_detach.icon_kind = "unlink" if in_w else "link"
                    self.btn_item_detach.setToolTip("جدا کردن از ویجت" if in_w else "قرار دادن داخل ویجت فعال")
                    self.btn_item_detach.update()
                self._sync_item_target_picker(item)
                if hasattr(self, "btn_item_explode"):
                    self.btn_item_explode.setVisible(item.kind in layout_mod.COMPOSITE_KINDS)
            elif hasattr(self, "row_item_target"):
                self.row_item_target.hide()
                if hasattr(self, "btn_item_explode"):
                    self.btn_item_explode.hide()
        finally:
            self._loading = False
        self._board_highlight_layer()
        self._update_inspector_visibility()

    def _sync_item_target_picker(self, item) -> None:
        if not hasattr(self, "row_item_target") or item is None:
            return
        kind = getattr(item, "kind", "")
        lbl_txt, opts, is_icon_mode = layout_mod.target_options_for_kind(
            kind, getattr(self.app, "reminders", None)
        )
        if not opts:
            self.row_item_target.hide()
            return
        self.lbl_item_target.setText(lbl_txt)
        self.cb_item_target.blockSignals(True)
        try:
            self.cb_item_target.clear()
            for val, text in opts:
                if is_icon_mode:
                    self.cb_item_target.addItem(svg_qicon(val, self.pal.accent, 16), text, val)
                else:
                    self.cb_item_target.addItem(text, val)
            cur = getattr(item, "target_id", "") or layout_mod.default_target_id(kind, self.app.snap)
            idx = self.cb_item_target.findData(cur)
            if idx < 0:
                idx = 0
            self.cb_item_target.setCurrentIndex(idx)
        finally:
            self.cb_item_target.blockSignals(False)
        if hasattr(self, "lbl_item_target"):
            self.lbl_item_target.setVisible(not is_icon_mode)
        self.cb_item_target.setVisible(not is_icon_mode)
        if hasattr(self, "icon_picker_host"):
            self.icon_picker_host.setVisible(is_icon_mode)
            if is_icon_mode:
                self._sync_icon_grid_active(cur)
        self.row_item_target.show()

    def _sync_icon_grid_active(self, active_id: str) -> None:
        accent = theme.qc(self.pal.accent).name()
        fg = theme.qc(self.pal.text).name()
        bg_norm = theme._mix(self.pal.bg_top, self.pal.text, 0.08)
        bg_act = theme._mix(self.pal.bg_top, self.pal.accent, 0.28)
        bd_norm = theme._mix(self.pal.bg_top, self.pal.text, 0.16)
        for ic_id, btn in getattr(self, "_icon_grid_btns", {}).items():
            sel = ic_id == active_id
            btn.setIcon(svg_qicon(ic_id, accent if sel else fg, 16))
            btn.setStyleSheet(
                f"QPushButton{{background:{bg_act if sel else bg_norm};"
                f"border:{'1.6px' if sel else '1px'} solid {accent if sel else bd_norm};"
                f"border-radius:7px; padding:0px;}}"
                f"QPushButton:hover{{border-color:{accent}; background:{bg_act};}}"
            )

    def _on_pick_icon_grid(self, icon_id: str) -> None:
        item = getattr(self.board, "selected", None)
        if item is None or item.kind != "icon":
            return
        item.target_id = icon_id
        self._sync_icon_grid_active(icon_id)
        if hasattr(self, "cb_item_target"):
            idx = self.cb_item_target.findData(icon_id)
            if idx >= 0:
                self.cb_item_target.blockSignals(True)
                self.cb_item_target.setCurrentIndex(idx)
                self.cb_item_target.blockSignals(False)
        self.board.changed.emit()
        self.board.update()

    def _board_item_target_changed(self, _index: int) -> None:
        if getattr(self, "_loading", False):
            return
        item = getattr(self.board, "selected", None)
        if item is None:
            return
        val = str(self.cb_item_target.currentData() or "")
        item.target_id = val
        if item.kind == "icon":
            self._sync_icon_grid_active(val)
        owner = self.board.owner_of(item)
        if owner >= 0:
            lay = self.board.widgets[owner]["layout"]
            layout_mod.clamp_item_in_bounds(
                item, float(lay.w), float(lay.h), self.app.snap, self.app.family, 12.0
            )
        self.board.changed.emit()
        self.board.update()

    def _board_widget_selected(self, index: int) -> None:
        self._board_deselected = index < 0
        if 0 <= index < len(self.app.widgets):
            self.app.select_widget(index)
        self._sync_widget_size_fields()
        if hasattr(self, "cb_widget"):
            self._loading = True
            try:
                if 0 <= index < self.cb_widget.count():
                    self.cb_widget.setCurrentIndex(index)
                else:
                    self.cb_widget.setCurrentIndex(-1)
            finally:
                self._loading = False
        self._board_highlight_layer()
        self._update_inspector_visibility()

    def _board_add_item(self, kind: str) -> None:
        self.board.add_item(kind)

    def _board_add_widget(self) -> None:
        self.board.add_widget()

    def _board_duplicate(self) -> None:
        if self.board.active < 0:
            self._on_board_hint("ابتدا یک ویجت را انتخاب کنید")
            return
        self.board.duplicate_widget(self.board.active)

    def _board_delete(self) -> None:
        self.board.delete_widget(self.board.active)

    def _board_delete_smart(self) -> None:
        """Delete whatever is selected: one item, a rubber-band group, or a widget."""
        if not hasattr(self, "board"):
            return
        widget_count = self.board.delete_selected_widgets()
        if widget_count:
            self._on_board_hint(f"{widget_count} ویجت حذف شد")
            return
        targets = self.board.targets()
        if targets:
            count = len(targets)
            self.board.delete_selected()
            self._on_board_hint(f"{count} آیتم حذف شد")
        elif 0 <= self.board.active < len(self.board.widgets):
            self.board.delete_widget(self.board.active)
            self._on_board_hint("ویجت حذف شد")
        else:
            self._on_board_hint("چیزی برای حذف انتخاب نشده")

    def _delete_shortcut_handler(self) -> None:
        if not hasattr(self, "board") or self.tabs.currentIndex() != 2:
            return
        focus = QApplication.focusWidget()
        if focus is not None:
            cls = focus.metaObject().className()
            if cls in ("QLineEdit", "QTextEdit", "QPlainTextEdit", "QSpinBox", "QDoubleSpinBox"):
                return
            if isinstance(focus, QComboBox) and focus.isEditable():
                return
        self._board_delete_smart()

    def _board_clear(self) -> None:
        answer = QMessageBox.question(
            self, "پاکسازی بوم",
            "تمام ویجت‌ها و افزودنی‌های آواره حذف شوند؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.board.clear_all()
        self.app.clear_widgets()
        self._refresh_widget_list()

    def _sync_widget_size_fields(self) -> None:
        if not hasattr(self, "sp_widget_w"):
            return
        obj = self.board.widgets[self.board.active] \
            if 0 <= self.board.active < len(self.board.widgets) else None
        self._loading = True
        try:
            if obj is not None:
                w, h = obj.get("size") or (obj["rect"].width(), obj["rect"].height())
                self.sp_widget_w.setValue(int(round(w)))
                self.sp_widget_h.setValue(int(round(h)))
                if hasattr(self, "cb_widget_bg"):
                    bg_val = styles.resolve_bg_style(obj.get("bg_style"), bool(obj["layout"].card), True)
                    bidx = self.cb_widget_bg.findData(bg_val)
                    if bidx >= 0:
                        self.cb_widget_bg.setCurrentIndex(bidx)
                    if hasattr(self, "bg_tune_box"):
                        self.bg_tune_box.setVisible(bg_val != "none")
                if hasattr(self, "sl_bg_scale"):
                    sc = int(round(max(0.4, min(1.6, float(obj.get("bg_scale", 1.0)))) * 100))
                    sp = int(round(max(0.1, min(1.0, float(obj.get("bg_spread", 0.55)))) * 100))
                    al = int(round(max(0.15, min(1.0, float(obj.get("bg_alpha", 0.60)))) * 100))
                    self.sl_bg_scale.setValue(sc)
                    self.lb_bg_scale.setText(f"{jalali.fa_num(sc)}٪")
                    self.sl_bg_spread.setValue(sp)
                    self.lb_bg_spread.setText(f"{jalali.fa_num(sp)}٪")
                    self.sl_bg_alpha.setValue(al)
                    self.lb_bg_alpha.setText(f"{jalali.fa_num(al)}٪")
                if hasattr(self, "cb_widget_accent"):
                    self.cb_widget_accent.setChecked(bool(obj["layout"].accent))
                if hasattr(self, "cb_widget_shadow"):
                    self.cb_widget_shadow.setChecked(bool(obj.get("shadow", True)))
                if hasattr(self, "sl_widget_opacity"):
                    pct = int(round(max(0.25, min(1.0, float(obj.get("opacity", 1.0)))) * 100))
                    self.sl_widget_opacity.setValue(pct)
                    self.lb_widget_opacity.setText(f"{jalali.fa_num(pct)}٪")
                if hasattr(self, "cb_widget_theme"):
                    idx = self.cb_widget_theme.findData(str(obj.get("theme", "silver")))
                    if idx >= 0:
                        self.cb_widget_theme.setCurrentIndex(idx)
                if hasattr(self, "sp_rotate"):
                    self.sp_rotate.setValue(int(obj.get("rotation", 0) or 0) % 360)
        finally:
            self._loading = False

    def _board_widget_color(self, color: str) -> None:
        if not (0 <= self.board.active < len(self.board.widgets)):
            self._on_board_hint("اول یک ویجت انتخاب کنید")
            return
        obj = self.board.widgets[self.board.active]
        obj["color"] = color
        obj["theme"] = "custom"
        if hasattr(self, "cb_widget_theme"):
            idx = self.cb_widget_theme.findData("custom")
            if idx >= 0:
                self._loading = True
                try:
                    self.cb_widget_theme.setCurrentIndex(idx)
                finally:
                    self._loading = False
        overridden = sum(1 for it in obj["layout"].items if getattr(it, "color", ""))
        self.board.changed.emit()
        self.board.update()
        if overridden:
            self._on_board_hint(
                f"رنگ دلخواه اعمال شد ({jalali.fa_num(overridden)} آیتم رنگ اختصاصی دارند)"
            )
        else:
            self._on_board_hint("رنگ دلخواه روی کل ویجت اعمال شد")

    def _pick_widget_color(self) -> None:
        if not (0 <= self.board.active < len(self.board.widgets)):
            self._on_board_hint("اول یک ویجت انتخاب کنید")
            return
        cur = QColor(self.board.widgets[self.board.active].get("color") or "#7DE3FF")
        col = QColorDialog.getColor(cur, self, "انتخاب رنگ ویجت")
        if col.isValid():
            self._board_widget_color(col.name())

    def _pick_item_color(self) -> None:
        targets = self.board.targets()
        if not targets:
            self._on_board_hint("اول یک آیتم انتخاب کنید")
            return
        cur = QColor(targets[0].color or self.pal.text)
        col = QColorDialog.getColor(cur, self, "انتخاب رنگ آیتم")
        if col.isValid():
            self._board_item_color(col.name())

    def _board_widget_bg_changed(self, _index: int = 0) -> None:
        if hasattr(self, "bg_tune_box"):
            cur_id = str(self.cb_widget_bg.currentData() or "aura")
            self.bg_tune_box.setVisible(cur_id != "none")
        if self._loading or not (0 <= self.board.active < len(self.board.widgets)):
            return
        bg_id = str(self.cb_widget_bg.currentData() or "aura")
        obj = self.board.widgets[self.board.active]
        obj["bg_style"] = bg_id
        obj["layout"].card = (bg_id == "card")
        self.board.changed.emit()
        self.board.update()
        self._on_board_hint(f"پس‌زمینه: {self.cb_widget_bg.currentText()}")

    def _board_bg_params(self, _value: int = 0) -> None:
        if not hasattr(self, "sl_bg_scale"):
            return
        sc = self.sl_bg_scale.value()
        sp = self.sl_bg_spread.value()
        al = self.sl_bg_alpha.value()
        self.lb_bg_scale.setText(f"{jalali.fa_num(sc)}٪")
        self.lb_bg_spread.setText(f"{jalali.fa_num(sp)}٪")
        self.lb_bg_alpha.setText(f"{jalali.fa_num(al)}٪")
        if self._loading or not (0 <= self.board.active < len(self.board.widgets)):
            return
        obj = self.board.widgets[self.board.active]
        obj["bg_scale"] = sc / 100.0
        obj["bg_spread"] = sp / 100.0
        obj["bg_alpha"] = al / 100.0
        self.board.changed.emit()
        self.board.update()

    def _board_widget_accent(self, checked: bool) -> None:
        if self._loading or not (0 <= self.board.active < len(self.board.widgets)):
            return
        self.board.widgets[self.board.active]["layout"].accent = bool(checked)
        self.board.changed.emit()
        self.board.update()

    def _board_widget_shadow(self, checked: bool) -> None:
        if self._loading or not (0 <= self.board.active < len(self.board.widgets)):
            return
        self.board.widgets[self.board.active]["shadow"] = bool(checked)
        self.board.changed.emit()
        self.board.update()

    def _board_widget_opacity(self, pct: int) -> None:
        if hasattr(self, "lb_widget_opacity"):
            self.lb_widget_opacity.setText(f"{jalali.fa_num(int(pct))}٪")
        if self._loading or not (0 <= self.board.active < len(self.board.widgets)):
            return
        self.board.widgets[self.board.active]["opacity"] = max(0.25, min(1.0, float(pct) / 100.0))
        self.board.changed.emit()
        self.board.update()

    def _board_widget_theme_changed(self, _index: int = 0) -> None:
        if self._loading or not (0 <= self.board.active < len(self.board.widgets)):
            return
        theme_id = str(self.cb_widget_theme.currentData() or "silver")
        obj = self.board.widgets[self.board.active]
        obj["theme"] = theme_id
        overridden = sum(1 for it in obj["layout"].items if getattr(it, "color", ""))
        self.board.changed.emit()
        self.board.update()
        if overridden:
            self._on_board_hint(
                f"تم ویجت: {self.cb_widget_theme.currentText()} ({jalali.fa_num(overridden)} آیتم رنگ اختصاصی دارند)"
            )
        else:
            self._on_board_hint(f"تم ویجت: {self.cb_widget_theme.currentText()}")

    def _toggle_item_attach(self) -> None:
        item = self.board.selected
        if item is None:
            return
        if item in self.board.loose:
            self._attach_selected_loose()
        else:
            self._detach_selected_item()

    def _board_widget_size(self, _value: int = 0) -> None:
        """Numeric resize for the selected widget, preventing item overflow."""
        if self._loading or not (0 <= self.board.active < len(self.board.widgets)):
            return
        obj = self.board.widgets[self.board.active]
        lay: Layout = obj["layout"]
        min_w, min_h = 60.0, 34.0
        for it in lay.items:
            b = layout_mod.item_bounds(it, self.app.snap, self.app.family)
            min_w = max(min_w, b.right() + 4.0)
            min_h = max(min_h, b.bottom() + 4.0)
        w = float(max(min_w, self.sp_widget_w.value()))
        h = float(max(min_h, self.sp_widget_h.value()))
        angle = int(obj.get("rotation", 0) or 0)
        bw, bh = rotated_bounds(w, h, angle)
        rect = QRectF(obj["rect"])
        obj["size"] = (w, h)
        obj["rect"] = QRectF(rect.x(), rect.y(), bw, bh)
        self.board._clamp(obj)
        self.board.changed.emit()
        self.board.update()

    def _board_item_size(self, value: int) -> None:
        if self._loading:
            return
        self._loading = True
        try:
            if hasattr(self, "sl_board_size") and self.sl_board_size.value() != int(value):
                self.sl_board_size.setValue(int(value))
            if hasattr(self, "sp_item_size") and self.sp_item_size.value() != int(value):
                self.sp_item_size.setValue(int(value))
        finally:
            self._loading = False
        if not self.board.targets():
            return
        for item in self.board.targets():
            item.size = float(value)
            owner = self.board.owner_of(item)
            if owner >= 0:
                wr = self.board.widgets[owner]["rect"]
                if layout_mod.clamp_item_in_bounds(
                    item, wr.width(), wr.height(), self.app.snap, self.app.family, 4.0
                ):
                    self._on_board_hint("حداکثر اندازه متناسب با کادر ویجت اعمال شد")
        if self.board.selected is not None:
            final_sz = int(round(self.board.selected.size))
            if final_sz != value:
                self._loading = True
                try:
                    self.sl_board_size.setValue(final_sz)
                    if hasattr(self, "sp_item_size"):
                        self.sp_item_size.setValue(final_sz)
                finally:
                    self._loading = False
        self.board.changed.emit()
        self.board.update()

    def _board_item_angle(self, value: int) -> None:
        if self._loading or not self.board.targets():
            return
        for item in self.board.targets():
            item.angle = float(value % 360)
            owner = self.board.owner_of(item)
            if owner >= 0:
                wr = self.board.widgets[owner]["rect"]
                layout_mod.clamp_item_in_bounds(
                    item, wr.width(), wr.height(), self.app.snap, self.app.family, 4.0
                )
        self.board.changed.emit()
        self.board.update()

    def _board_item_color(self, color: str) -> None:
        if not self.board.targets():
            self._on_board_hint("ابتدا یک آیتم انتخاب کنید")
            return
        for item in self.board.targets():
            item.color = color
        self.board.changed.emit()
        self.board.update()
        if color:
            self._on_board_hint("رنگ اختصاصی روی آیتم اعمال شد (اولویت بالاتر از تم ویجت)")
        else:
            self._on_board_hint("رنگ آیتم به حالت پیروی از تم ویجت بازنشانی شد")

    def _board_item_weight(self, weight_val: int) -> None:
        if hasattr(self, "weight_btns"):
            for k, wb in self.weight_btns.items():
                wb.setChecked(k == weight_val)
        if not self.board.targets():
            return
        for item in self.board.targets():
            item.weight = int(weight_val)
            owner = self.board.owner_of(item)
            if owner >= 0:
                wr = self.board.widgets[owner]["rect"]
                layout_mod.clamp_item_in_bounds(
                    item, wr.width(), wr.height(), self.app.snap, self.app.family, 4.0
                )
        self.board.changed.emit()
        self.board.update()

    # -- details -------------------------------------------------------
    def _fact(self, caption: str, accent: str = ""):
        box = QVBoxLayout()
        box.setSpacing(1)
        cap = QLabel(caption)
        cap.setObjectName("Hint")
        cap.setStyleSheet("font-size: 11px;")
        value = QLabel("—")
        font = QFont(self.app.family)
        font.setPixelSize(16)
        font.setWeight(QFont.Weight.Bold)
        value.setFont(font)
        if accent:
            value.setStyleSheet(f"color: {accent};")
        box.addWidget(cap)
        box.addWidget(value)
        return box, value

    def _vline(self) -> QFrame:
        line = QFrame()
        line.setFixedWidth(1)
        line.setStyleSheet("background: rgba(255,255,255,28); border: none;")
        return line

    def _tab_details(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(10, 14, 10, 12)
        v.setSpacing(12)

        self.d_hero = HeroCard(self.app.family, self.pal)
        v.addWidget(self.d_hero)

        p_hdr = QHBoxLayout()
        p_hdr.setSpacing(8)
        self.lbl_prayers = self._label("اوقات شرعی")
        p_hdr.addWidget(self.lbl_prayers)
        p_hdr.addStretch(1)
        p_hdr.addWidget(QLabel("هشدار یادآور:"))
        self.cb_prayer_alert = QComboBox()
        for mins, lbl in rem_mod.PRAYER_ALERT_OPTIONS:
            self.cb_prayer_alert.addItem(lbl, int(mins))
        self.cb_prayer_alert.setFixedHeight(26)
        self.cb_prayer_alert.currentIndexChanged.connect(self._on_prayer_alert_minutes)
        p_hdr.addWidget(self.cb_prayer_alert)
        v.addLayout(p_hdr)

        strip = QFrame()
        strip.setObjectName("Card")
        strip_lay = QHBoxLayout(strip)
        strip_lay.setContentsMargins(14, 10, 14, 10)
        strip_lay.setSpacing(8)
        self.d_prayers: dict[str, tuple] = {}
        self._prayer_rem_btns: dict[str, QPushButton] = {}
        self._prayer_pin_btns: dict[str, QPushButton] = {}
        order = (
            ("fajr", "صبح", "mosque"), ("sunrise", "طلوع", "sunrise"),
            ("dhuhr", "ظهر", "sun"), ("sunset", "غروب", "sunset"),
            ("maghrib", "مغرب", "mosque"), ("midnight", "نیمه‌شب", "moon"),
        )
        for index, (key, label, icon) in enumerate(order):
            if index:
                strip_lay.addWidget(self._vline())
            cell = QVBoxLayout()
            cell.setSpacing(4)
            cell.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            icon_widget = SvgIcon(icon, self.pal.accent, 22)
            caption = QLabel(label)
            caption.setObjectName("Hint")
            caption.setStyleSheet("font-size: 11px;")
            caption.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            value = QLabel("—")
            value_font = QFont(self.app.family)
            value_font.setPixelSize(15)
            value_font.setWeight(QFont.Weight.Bold)
            value.setFont(value_font)
            value.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            cell.addWidget(icon_widget, 0, Qt.AlignmentFlag.AlignHCenter)
            cell.addWidget(caption)
            cell.addWidget(value)

            act_row = QHBoxLayout()
            act_row.setSpacing(4)
            act_row.addStretch(1)
            btn_rem = QPushButton("")
            btn_rem.setCheckable(True)
            btn_rem.setFixedSize(26, 22)
            btn_rem.setIconSize(QSize(13, 13))
            btn_rem.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_rem.setToolTip(f"یادآور روزانهٔ {rem_mod.PRAYER_LABELS.get(key, label)}")
            btn_rem.toggled.connect(lambda chk, pk=key: self._on_prayer_rem_toggled(pk, chk))

            btn_pin = QPushButton("+ ویجت")
            btn_pin.setFixedHeight(22)
            btn_pin.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_pin.setToolTip(f"نمایش {rem_mod.PRAYER_LABELS.get(key, label)} به‌صورت ویجت روی دسکتاپ")
            btn_pin.clicked.connect(lambda _c=False, pk=key: self._pin_prayer_widget(pk))

            act_row.addWidget(btn_rem)
            act_row.addWidget(btn_pin)
            act_row.addStretch(1)
            cell.addLayout(act_row)

            strip_lay.addLayout(cell, 1)
            self.d_prayers[key] = (value, icon_widget)
            self._prayer_rem_btns[key] = btn_rem
            self._prayer_pin_btns[key] = btn_pin
        v.addWidget(strip)

        self.d_arc = SeasonArtCard(self.app.family, self.pal)
        v.addWidget(self.d_arc, 1)

        self._sync_details()
        return self._scroll(page)

    def _on_prayer_rem_toggled(self, prayer_key: str, checked: bool) -> None:
        if not self._loading:
            self.app.set_prayer_reminder(prayer_key, checked)
        self._sync_prayer_controls()

    def _on_prayer_alert_minutes(self) -> None:
        if self._loading or not hasattr(self, "cb_prayer_alert"):
            return
        mins = int(self.cb_prayer_alert.currentData() or 0)
        self.app.set_prayer_alert_minutes(mins)

    def _pin_prayer_widget(self, prayer_key: str) -> None:
        lbl = rem_mod.PRAYER_LABELS.get(prayer_key, "وقت شرعی")
        self._add_pinned_widget(
            "prayer_single",
            "prayer_item",
            prayer_key,
            f"ویجت «{lbl}» از قبل در بوم وجود دارد و انتخاب شد.",
            f"ویجت «{lbl}» به بوم و دسکتاپ اضافه شد.",
        )

    def _sync_prayer_controls(self) -> None:
        rem_map = self.app.cfg.get("prayer_reminders") or {}
        if hasattr(self, "cb_prayer_alert"):
            self._loading = True
            try:
                cur_m = int(self.app.cfg.get("prayer_alert_minutes", 0) or 0)
                idx = self.cb_prayer_alert.findData(cur_m)
                if idx >= 0:
                    self.cb_prayer_alert.setCurrentIndex(idx)
            finally:
                self._loading = False
        is_dark = theme.qc(self.pal.bg_top).lightness() < 128
        pin_bg = theme._mix(self.pal.bg_top, self.pal.accent, 0.16)
        pin_bd = theme._mix(self.pal.bg_top, self.pal.accent, 0.42)
        for pk, btn_rem in getattr(self, "_prayer_rem_btns", {}).items():
            active = bool(rem_map.get(pk, False))
            self._loading = True
            try:
                btn_rem.setChecked(active)
            finally:
                self._loading = False
            btn_rem.setIcon(svg_qicon("bell", self.pal.today_text if active else self.pal.muted, 13))
            if active:
                btn_rem.setStyleSheet(
                    f"QPushButton {{ background: {self.pal.accent}; border: 1px solid {self.pal.accent}; border-radius: 6px; padding: 0; }}"
                )
            else:
                idle_bg = "rgba(255,255,255,14)" if is_dark else "rgba(15,23,42,10)"
                btn_rem.setStyleSheet(
                    f"QPushButton {{ background: {idle_bg}; border: 1px solid {self.pal.border}; border-radius: 6px; padding: 0; }}"
                    f"QPushButton:hover {{ border-color: {self.pal.accent}; }}"
                )
        for btn_pin in getattr(self, "_prayer_pin_btns", {}).values():
            btn_pin.setStyleSheet(
                f"QPushButton {{ background: {pin_bg}; color: {self.pal.accent}; border: 1px solid {pin_bd}; "
                "border-radius: 6px; padding: 0 7px; font-size: 10px; font-weight: 700; }}"
                f"QPushButton:hover {{ background: {self.pal.accent}; color: {self.pal.today_text}; }}"
            )

    def _sync_details(self) -> None:
        if not hasattr(self, "d_prayers"):
            return
        snap = self.app.snap
        gy, gm, gd = jalali.jalali_to_gregorian(snap.jy, snap.jm, snap.jd)
        lunar = hijri.from_gregorian(gy, gm, gd)

        lunar_text = "—"
        if lunar:
            hy, hm, hd = lunar
            lunar_text = f"{jalali.fa_num(hd)} {hijri.HIJRI_MONTHS[hm - 1]} {jalali.fa_num(hy)}"

        city = self.app.cfg.get("city", "تهران")
        if hasattr(self, "lbl_prayers"):
            self.lbl_prayers.setText(f"اوقات شرعی به افق {city}")
        for key, (value, _icon) in self.d_prayers.items():
            text = (snap.prayers or {}).get(key, "")
            value.setText(jalali.fa_digits(text) if text else "—")
        self._sync_prayer_controls()

        self.d_hero.set_values(
            snap.weekday_name,
            jalali.fa_num(snap.jd),
            f"{snap.month_name} {jalali.fa_num(snap.jy)}",
            lunar_text,
            f"{jalali.fa_num(gd)} {GREG_MONTHS[gm - 1]} {jalali.fa_num(gy)}",
        )

        doy = sum(jalali.month_length(snap.jy, m) for m in range(1, snap.jm)) + snap.jd
        year_len = 366 if jalali.is_leap_jalali(snap.jy) else 365
        stats = {
            "doy": f"{jalali.fa_num(doy)} / {jalali.fa_num(year_len)}",
            "week": jalali.fa_num((doy - 1) // 7 + 1),
            "left": f"{jalali.fa_num(jalali.month_length(snap.jy, snap.jm) - snap.jd)} روز",
            "season": ("بهار", "تابستان", "پاییز", "زمستان")[(snap.jm - 1) // 3],
        }
        self.d_arc.set_data(snap, stats)

        if hasattr(self, "status_strip"):
            self.status_strip.set_text(
                f"امروز {snap.weekday_name} {jalali.fa_num(snap.jd)} "
                f"{snap.month_name} {jalali.fa_num(snap.jy)} هجری شمسی"
            )

    # -- designer ------------------------------------------------------
    def _tab_design(self) -> QWidget:
        """Canvas-first studio with a clean, uncluttered contextual inspector."""
        page = QWidget()
        outer = QHBoxLayout(page)
        outer.setContentsMargins(10, 8, 10, 10)
        outer.setSpacing(6)

        board_page = self._board_panel()
        outer.addWidget(board_page, 1)

        accent = theme.qc(self.pal.accent).name()

        def card(title: str):
            frame = QFrame()
            frame.setObjectName("Card")
            lay = QVBoxLayout(frame)
            lay.setContentsMargins(9, 7, 9, 8)
            lay.setSpacing(7)
            head = QLabel(title)
            head.setStyleSheet(
                f"color: {accent}; font-size: 11px; font-weight: 800; border: 0;"
            )
            lay.addWidget(head)
            return frame, lay

        side_inner = QWidget()
        side_inner.setObjectName("Page")
        sv = QVBoxLayout(side_inner)
        sv.setContentsMargins(3, 2, 3, 2)
        sv.setSpacing(9)

        def flbl(text: str, w: int = 44) -> QLabel:
            lb = QLabel(text)
            lb.setFixedWidth(w)
            lb.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            return lb

        # 1. Widget selector + quick preset (matched right & left edges)
        frame, lay = card("ویجت و قالب")
        row = QHBoxLayout()
        row.setSpacing(4)
        self.cb_widget = QComboBox()
        self.cb_widget.setPlaceholderText("هیچ ویجتی انتخاب نشده")
        self.cb_widget.setFixedHeight(24)
        self.cb_widget.currentIndexChanged.connect(self._on_pick_widget)
        row.addWidget(flbl("ویجت", 36))
        row.addWidget(self.cb_widget, 1)
        self.btn_side_add = StudioIconButton("plus", "", accent=True)
        self.btn_side_add.setFixedSize(26, 24)
        self.btn_side_add.setToolTip("افزودن ویجت خالی جدید")
        self.btn_side_add.clicked.connect(self._on_add_widget)
        row.addWidget(self.btn_side_add)
        self.btn_remove = StudioIconButton("trash", "", danger=True)
        self.btn_remove.setFixedSize(26, 24)
        self.btn_remove.setToolTip("حذف ویجت انتخاب‌شده")
        self.btn_remove.clicked.connect(self._on_remove_widget)
        row.addWidget(self.btn_remove)
        lay.addLayout(row)

        prow = QHBoxLayout()
        prow.setSpacing(4)
        self.cb_preset_pick.setFixedHeight(24)
        prow.addWidget(flbl("قالب", 36))
        prow.addWidget(self.cb_preset_pick, 1)
        self.btn_apply_preset = QPushButton("اعمال")
        self.btn_apply_preset.setObjectName("Ghost")
        self.btn_apply_preset.setFixedSize(56, 24)
        self.btn_apply_preset.setStyleSheet("QPushButton#Ghost{padding:0px 6px;font-size:11px;}")
        self.btn_apply_preset.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_apply_preset.setToolTip("اعمال طرح آماده روی ویجت انتخاب‌شده")
        self.btn_apply_preset.clicked.connect(self._on_preset_apply)
        prow.addWidget(self.btn_apply_preset)
        lay.addLayout(prow)
        sv.addWidget(frame)

        # 1b. Empty selection prompt (only when neither widget nor item is selected)
        self.card_empty_sel, empty_lay = card("وضعیت انتخاب")
        empty_lbl = QLabel("هیچ ویجت یا آیتمی انتخاب نشده است.\nروی یک ویجت کلیک کنید یا با «ویجت خالی» بسازید.")
        empty_lbl.setObjectName("Hint")
        empty_lbl.setWordWrap(True)
        empty_lay.addWidget(empty_lbl)
        self.card_empty_sel.hide()
        sv.addWidget(self.card_empty_sel)

        # 2. Item Inspector (contextual — shown only when an item is selected)
        self.card_item_props, lay = card("تنظیمات آیتم")
        head_row = QHBoxLayout()
        head_row.setSpacing(4)
        self.lb_item_badge = QLabel("—")
        self.lb_item_badge.setObjectName("Hint")
        head_row.addWidget(self.lb_item_badge, 1)
        self.btn_item_explode = QPushButton("تفکیک اجزا")
        self.btn_item_explode.setFixedHeight(22)
        self.btn_item_explode.setToolTip("تبدیل این کارت به اجزای مستقل (برای حذف یا جابجایی بین ویجت‌ها)")
        self.btn_item_explode.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_item_explode.clicked.connect(lambda: self.board.explode_item())
        self.btn_item_explode.hide()
        head_row.addWidget(self.btn_item_explode)
        lay.addLayout(head_row)

        self.row_item_target = QWidget()
        tgt_wrap = QVBoxLayout(self.row_item_target)
        tgt_wrap.setContentsMargins(0, 0, 0, 0)
        tgt_wrap.setSpacing(6)
        tgt_row = QHBoxLayout()
        tgt_row.setSpacing(6)
        self.lbl_item_target = flbl("محتوا", 48)
        tgt_row.addWidget(self.lbl_item_target)
        self.cb_item_target = QComboBox()
        self.cb_item_target.setFixedHeight(26)
        self.cb_item_target.setMaxVisibleItems(14)
        self.cb_item_target.setMinimumContentsLength(8)
        self.cb_item_target.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.cb_item_target.currentIndexChanged.connect(self._board_item_target_changed)
        tgt_row.addWidget(self.cb_item_target, 1)
        tgt_wrap.addLayout(tgt_row)

        import uikit
        self.icon_picker_host = QWidget()
        ic_flow = FlowLayout(self.icon_picker_host, margin=0, h_spacing=4, v_spacing=4)
        self._icon_grid_btns: dict[str, QPushButton] = {}
        for ic_id, ic_lbl in uikit.DECOR_ICON_CATALOG:
            ib = QPushButton()
            ib.setFixedSize(28, 26)
            ib.setIconSize(QSize(16, 16))
            ib.setToolTip(ic_lbl)
            ib.setCursor(Qt.CursorShape.PointingHandCursor)
            ib.clicked.connect(lambda _c=False, k=ic_id: self._on_pick_icon_grid(k))
            ic_flow.addWidget(ib)
            self._icon_grid_btns[ic_id] = ib
        self.icon_picker_host.hide()
        tgt_wrap.addWidget(self.icon_picker_host)

        self.row_item_target.hide()
        lay.addWidget(self.row_item_target)

        sz_row = QHBoxLayout()
        sz_row.setSpacing(6)
        sz_row.addWidget(flbl("اندازه", 42))
        sz_row.addWidget(self.sl_board_size, 1)
        self.sp_item_size.setFixedHeight(24)
        sz_row.addWidget(self.sp_item_size)
        lay.addLayout(sz_row)

        wt_row = QHBoxLayout()
        wt_row.setSpacing(4)
        wt_row.addWidget(flbl("ضخامت", 42))
        for weight_val in (400, 500, 700):
            self.weight_btns[weight_val].setFixedHeight(24)
            wt_row.addWidget(self.weight_btns[weight_val], 1)
        lay.addLayout(wt_row)

        st_row = QHBoxLayout()
        st_row.setSpacing(4)
        st_row.addWidget(flbl("زاویه", 42))
        self.sp_item_angle.setFixedHeight(24)
        st_row.addWidget(self.sp_item_angle, 1)
        st_row.addWidget(self.btn_item_dup)
        st_row.addWidget(self.btn_item_detach)
        st_row.addWidget(self.btn_item_del)
        lay.addLayout(st_row)

        col_row = QHBoxLayout()
        col_row.setSpacing(4)
        col_row.addWidget(flbl("رنگ", 42))
        for swatch in self.sw_board_colors:
            col_row.addWidget(swatch)
        col_row.addStretch(1)
        col_row.addWidget(self.btn_item_custom_col)
        lay.addLayout(col_row)

        al_row = QHBoxLayout()
        al_row.setSpacing(4)
        for key, icon, tip in (
            ("right", "align_right", "تراز راست"),
            ("hcenter", "align_hcenter", "تراز وسط افقی"),
            ("left", "align_left", "تراز چپ"),
            ("top", "align_top", "تراز بالا"),
            ("vcenter", "align_vcenter", "تراز وسط عمودی"),
            ("bottom", "align_bottom", "تراز پایین"),
        ):
            ab = StudioIconButton(icon, "")
            ab.setFixedSize(34, 24)
            ab.setToolTip(tip)
            ab.clicked.connect(lambda _=False, k=key: self._align_items(k))
            al_row.addWidget(ab)
        lay.addLayout(al_row)
        self.card_item_props.hide()
        sv.addWidget(self.card_item_props)

        # Detached items get their own container in the inspector.
        self.card_loose, loose_lay = card("آیتمهای آواره")
        self.lb_loose_count = QLabel("")
        self.lb_loose_count.setObjectName("Hint")
        self.lb_loose_count.setWordWrap(True)
        loose_lay.addWidget(self.lb_loose_count)
        self.btn_loose_wrap = QPushButton("تبدیل به ویجت هماندازه")
        self.btn_loose_wrap.setObjectName("Ghost")
        self.btn_loose_wrap.setFixedHeight(26)
        self.btn_loose_wrap.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_loose_wrap.clicked.connect(self._wrap_loose_item)
        loose_lay.addWidget(self.btn_loose_wrap)
        self.card_loose.hide()
        sv.addWidget(self.card_loose)

        # 3. Widget Geometry, Style & Screen Position (aligned two-column rhythm)
        self.card_widget_props, lay = card("ابعاد، پس‌زمینه و موقعیت")
        self.sp_widget_w.setMinimumWidth(52)
        self.sp_widget_h.setMinimumWidth(52)
        dim = QHBoxLayout()
        dim.setSpacing(4)
        dim.addWidget(flbl("اندازه", 42))
        dim.addWidget(self.sp_widget_w, 1)
        mul_lbl = QLabel("×")
        mul_lbl.setObjectName("Hint")
        mul_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mul_lbl.setFixedWidth(10)
        dim.addWidget(mul_lbl)
        dim.addWidget(self.sp_widget_h, 1)
        dim.addWidget(self.btn_fit_content)
        lay.addLayout(dim)

        bg_row = QHBoxLayout()
        bg_row.setSpacing(4)
        bg_row.addWidget(flbl("پس‌زمینه", 42))
        bg_row.addWidget(self.cb_widget_bg, 1)
        lay.addLayout(bg_row)

        self.bg_tune_box = QFrame()
        self.bg_tune_box.setObjectName("InspectorSubBox")
        btl = QVBoxLayout(self.bg_tune_box)
        btl.setContentsMargins(5, 3, 5, 3)
        btl.setSpacing(2)
        for cap, sl, lb in (
            ("بزرگی", self.sl_bg_scale, self.lb_bg_scale),
            ("پخش", self.sl_bg_spread, self.lb_bg_spread),
            ("غلظت", self.sl_bg_alpha, self.lb_bg_alpha),
        ):
            r_bg = QHBoxLayout()
            r_bg.setSpacing(4)
            r_bg.addWidget(flbl(cap, 36))
            r_bg.addWidget(sl, 1)
            lb.setFixedWidth(34)
            r_bg.addWidget(lb)
            btl.addLayout(r_bg)
        lay.addWidget(self.bg_tune_box)

        theme_row = QHBoxLayout()
        theme_row.setSpacing(3)
        theme_row.addWidget(flbl("تم", 42))
        self.cb_widget_theme.setMinimumWidth(86)
        theme_row.addWidget(self.cb_widget_theme, 1)
        for swatch in self.sw_widget_colors[:3]:
            swatch.setFixedSize(16, 16)
            swatch.setStyleSheet(
                swatch.styleSheet().replace("border-radius:9px;", "border-radius:8px;")
            )
            theme_row.addWidget(swatch)
        theme_row.addWidget(self.btn_widget_custom_col)
        lay.addLayout(theme_row)

        op_row = QHBoxLayout()
        op_row.setSpacing(4)
        op_row.addWidget(flbl("شفافیت", 42))
        op_row.addWidget(self.sl_widget_opacity, 1)
        self.lb_widget_opacity.setFixedWidth(34)
        op_row.addWidget(self.lb_widget_opacity)
        lay.addLayout(op_row)

        lay.addWidget(Divider(self.pal))

        # 3x3 position grid keeps its shape, on its own row and larger.
        pos_host = QFrame()
        pos_host.setObjectName("PosMonitorFrame")
        grid = QGridLayout(pos_host)
        grid.setContentsMargins(5, 5, 5, 5)
        grid.setSpacing(4)
        self.pos_btns: list[tuple[str, PosGridButton]] = []
        for index, (key, label) in enumerate((
            ("tr", "بالا راست"), ("tc", "وسط بالا"), ("tl", "بالا چپ"),
            ("mr", "وسط راست"), ("mc", "وسط صفحه"), ("ml", "وسط چپ"),
            ("br", "پایین راست"), ("bc", "وسط پایین"), ("bl", "پایین چپ"),
        )):
            btn = PosGridButton(key, label, self.pal, pos_host)
            btn.setFixedSize(38, 28)
            btn.clicked.connect(lambda _=False, k=key: self._preset(k))
            grid.addWidget(btn, index // 3, index % 3)
            self.pos_btns.append((key, btn))
        lay.addWidget(pos_host)

        # Rotation and reset on the following line.
        rot_row = QHBoxLayout()
        rot_row.setSpacing(5)
        rot_row.addWidget(flbl("چرخش", 34))
        self.sp_rotate = QSpinBox()
        self.sp_rotate.setRange(0, 359)
        self.sp_rotate.setSingleStep(15)
        self.sp_rotate.setSuffix("°")
        self.sp_rotate.setFixedHeight(26)
        self.sp_rotate.valueChanged.connect(self._on_rotate)
        rot_row.addWidget(self.sp_rotate, 1)
        reset_btn = QPushButton("بازنشانی زاویه")
        reset_btn.setObjectName("Ghost")
        reset_btn.setFixedHeight(26)
        reset_btn.setStyleSheet("QPushButton#Ghost{padding:0px 8px;font-size:11px;}")
        reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_btn.setToolTip("بازنشانی زاویه چرخش به ۰ درجه")
        reset_btn.clicked.connect(self._on_reset_widget)
        rot_row.addWidget(reset_btn)
        lay.addLayout(rot_row)

        style_row = QHBoxLayout()
        style_row.setSpacing(8)
        style_row.addWidget(self.cb_widget_accent)
        style_row.addWidget(self.cb_widget_shadow)
        style_row.addStretch(1)
        lay.addLayout(style_row)
        sv.addWidget(self.card_widget_props)

        # 4. Desktop integration
        frame, lay = card("نمایش روی دسکتاپ")
        lrow = QHBoxLayout()
        lrow.setSpacing(5)
        self.cb_layer = QComboBox()
        self.cb_layer.setFixedHeight(24)
        for mode, label in (
            ("desktop", "لایه دسکتاپ"),
            ("top", "همیشه رو"),
            ("normal", "عادی"),
            ("bottom", "پایین‌ترین"),
        ):
            self.cb_layer.addItem(label, mode)
        self.cb_layer.currentIndexChanged.connect(self._on_layer)
        lrow.addWidget(flbl("لایه", 30))
        lrow.addWidget(self.cb_layer, 1)
        lay.addLayout(lrow)

        self.btn_save_pos = GButton("ذخیره", "check", accent=True)
        self.btn_save_pos.setFixedHeight(26)
        self.btn_save_pos.clicked.connect(self._on_save_position)
        lay.addWidget(self.btn_save_pos)
        sv.addWidget(frame)
        sv.addStretch(1)

        side_scroll = QScrollArea()
        side_scroll.setWidgetResizable(True)
        side_scroll.setFrameShape(QFrame.Shape.NoFrame)
        side_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        side_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        side_scroll.viewport().setAutoFillBackground(False)
        side_scroll.setWidget(side_inner)

        # Tab 2: Layers Panel (hierarchy, Z-order, visibility eye, lock)
        layers_page = QWidget()
        layers_page.setObjectName("Page")
        ll = QVBoxLayout(layers_page)
        ll.setContentsMargins(2, 4, 2, 2)
        ll.setSpacing(6)

        layers_head = QLabel("ترتیب لایه‌ها، قفل و نمایش هر آیتم")
        layers_head.setObjectName("Hint")
        ll.addWidget(layers_head)

        self.layer_tree = QTreeWidget()
        self.layer_tree.setHeaderHidden(True)
        self.layer_tree.setIndentation(14)
        self.layer_tree.setIconSize(QSize(14, 14))
        self.layer_tree.itemClicked.connect(self._on_layer_clicked)
        ll.addWidget(self.layer_tree, 1)

        layer_bar_frame = QFrame()
        layer_bar_frame.setObjectName("Card")
        lb = QHBoxLayout(layer_bar_frame)
        lb.setContentsMargins(6, 5, 6, 5)
        lb.setSpacing(4)

        def lbtn(icon: str, tip: str, slot, danger: bool = False, checkable: bool = False):
            b = StudioIconButton(icon, "", danger=danger, checkable=checkable)
            b.setFixedSize(32, 28)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            lb.addWidget(b)
            return b

        self.btn_layer_up = lbtn("layer_up", "آوردن لایه به جلو", lambda: self.board.bring_forward())
        self.btn_layer_down = lbtn("layer_down", "بردن لایه به عقب", lambda: self.board.send_backward())
        self.btn_layer_vis = lbtn("eye", "نمایش / مخفی کردن آیتم", self._toggle_layer_visible, checkable=True)
        self.btn_layer_lock = lbtn("unlock", "قفل / باز کردن آیتم", self._toggle_layer_lock, checkable=True)
        self.btn_layer_dup = lbtn("copy", "تکثیر (Ctrl+D)", self._board_duplicate_smart)
        self.btn_layer_del = lbtn("trash", "حذف انتخاب‌شده", self._board_delete_smart, danger=True)
        lb.addStretch(1)
        ll.addWidget(layer_bar_frame)

        self.inspector_tabs = QTabWidget()
        self.inspector_tabs.setObjectName("InspectorPanel")
        self.inspector_tabs.setFixedWidth(298)
        self.inspector_tabs.addTab(side_scroll, "ویژگی‌ها")
        self.inspector_tabs.addTab(layers_page, "لایه‌ها")

        self._inspector_open = bool(self.app.cfg.get("drawer_inspector_open", True))
        self.inspector_drawer = _InspectorDrawer(self.inspector_tabs, width=298)

        toggle_col = QWidget()
        toggle_col.setFixedWidth(22)
        toggle_col.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        tlay = QVBoxLayout(toggle_col)
        tlay.setContentsMargins(0, 0, 0, 0)
        tlay.setSpacing(0)
        tlay.addStretch(1)
        self.btn_inspector_toggle = InspectorSlideHandle(self.pal)
        self.btn_inspector_toggle.clicked.connect(lambda _chk=False: self._toggle_inspector_panel())
        tlay.addWidget(self.btn_inspector_toggle, 0, Qt.AlignmentFlag.AlignCenter)
        tlay.addStretch(1)
        if not self._inspector_open:
            self.inspector_drawer.set_expanded(False, animate=False)
            self.btn_inspector_toggle.set_expanded(False)

        outer.addWidget(toggle_col, 0)
        outer.addWidget(self.inspector_drawer, 0)
        return page

    def _toggle_drawer(
        self,
        state_attr: str,
        cfg_key: str,
        drawer_attr: str,
        handle_attr: str,
        force: bool | None = None,
        animate: bool = True,
    ) -> None:
        cur = bool(getattr(self, state_attr, True))
        target = (not cur) if force is None else bool(force)
        setattr(self, state_attr, target)
        self.app.cfg[cfg_key] = target
        try:
            from main import save_config
            save_config(self.app.cfg)
        except Exception:
            pass
        drawer = getattr(self, drawer_attr, None)
        if drawer is not None:
            drawer.set_expanded(target, animate=animate)
        handle = getattr(self, handle_attr, None)
        if handle is not None:
            handle.set_expanded(target)

    def _sync_cal_rem_badge(self) -> None:
        if not hasattr(self, "btn_cal_rem_toggle"):
            return
        has_upcoming = bool(rem_mod.upcoming_reminders(getattr(self.app, "reminders", []), limit=1))
        self.btn_cal_rem_toggle.set_badge_dot(has_upcoming and not getattr(self, "_cal_rem_open", True))

    def _toggle_inspector_panel(self, force: bool | None = None, animate: bool = True) -> None:
        self._toggle_drawer("_inspector_open", "drawer_inspector_open", "inspector_drawer", "btn_inspector_toggle", force, animate)

    # -- world clock ---------------------------------------------------
    def _tab_worldclock(self) -> QWidget:
        clocks = self.app.cfg.get("world_clocks") or list(DEFAULT_CLOCK_IDS)
        self.world_clock = WorldClockTab(self.app.family, self.pal, clocks)
        self.world_clock.clocks_changed.connect(self._on_world_clocks_changed)
        self.world_clock.pin_city_widget.connect(self._pin_world_clock_widget)
        self.world_clock.pin_strip_widget.connect(lambda: self._add_preset_widget_from_tab("world_clock_widget"))
        return self.world_clock

    def _on_world_clocks_changed(self, city_ids: list[str]) -> None:
        self.app.cfg["world_clocks"] = list(city_ids)
        self.app.cfg["world_clocks_v3"] = True
        if hasattr(self.app, "snap") and self.app.snap is not None:
            self.app.snap._world_clocks = list(city_ids)
        self.app._for_each("set_world_clocks", list(city_ids))
        if hasattr(self, "board"):
            self.board.set_world_clocks(list(city_ids))
        try:
            from main import save_config
            save_config(self.app.cfg)
        except Exception:
            pass

    def _set_part_category(self, cat_id: str) -> None:
        self._part_cat = cat_id
        for cid, btn in getattr(self, "_part_cat_btns", {}).items():
            btn.set_active(cid == cat_id)
        for chip in getattr(self, "part_chips", []):
            show = (cat_id == "all") or (layout_mod.KIND_CATEGORY.get(chip.kind, "calendar") == cat_id)
            chip.setVisible(show)
        if hasattr(self, "part_hover_preview"):
            self.part_hover_preview.cancel_or_hide()
        if hasattr(self, "_chips_flow"):
            self._chips_flow.invalidate()
            self._chips_flow.activate()
        if hasattr(self, "_chips_host"):
            self._chips_host.updateGeometry()
            if self._chips_host.parentWidget():
                self._chips_host.parentWidget().updateGeometry()

    # -- weather & market dashboard ------------------------------------
    def _tab_weather_market(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(6, 10, 6, 10)
        v.setSpacing(10)

        # 1. Weather Card + Controls
        w_wrap = QFrame()
        w_wrap.setObjectName("Card")
        wl = QVBoxLayout(w_wrap)
        wl.setContentsMargins(14, 12, 14, 12)
        wl.setSpacing(10)

        w_head = QHBoxLayout()
        w_head.setSpacing(10)
        w_head.addWidget(self._label("وضعیت آب‌وهوا"))
        w_head.addStretch(1)
        w_head.addWidget(QLabel("بروزرسانی:"))
        self.cb_weather_refresh = QComboBox()
        for minutes, label in ((10, "\u200f۱۰ دقیقه"), (30, "\u200f۳۰ دقیقه"),
                               (60, "\u200f۱ ساعت"), (360, "\u200f۶ ساعت")):
            self.cb_weather_refresh.addItem(label, float(minutes))
        index = self.cb_weather_refresh.findData(self.app.refresh_interval("weather"))
        self.cb_weather_refresh.setCurrentIndex(max(0, index))
        self.cb_weather_refresh.setFixedHeight(26)
        self.cb_weather_refresh.currentIndexChanged.connect(
            lambda: self.app.set_refresh_interval(
                "weather", float(self.cb_weather_refresh.currentData() or 30)
            )
        )
        w_head.addWidget(self.cb_weather_refresh)
        self.cb_weather_anim = QCheckBox("انیمیشن گرافیکی")
        self.cb_weather_anim.setChecked(bool(self.app.cfg.get("weather_anim", True)))
        self.cb_weather_anim.toggled.connect(self._on_weather_anim_toggled)
        w_head.addWidget(self.cb_weather_anim)
        w_head.addStretch(1)

        btn_add_w = GButton("افزودن ویجت آب‌وهوا", "plus", accent=True)
        btn_add_w.setFixedHeight(30)
        btn_add_w.clicked.connect(lambda: self._add_preset_widget_from_tab("weather_widget"))
        w_head.addWidget(btn_add_w)
        wl.addLayout(w_head)

        self.weather_hero = WeatherPreviewBanner(self.app.family, self.pal)
        wl.addWidget(self.weather_hero)
        v.addWidget(w_wrap)

        # 2. Markets Section Controls + 3 Structured Cards
        m_wrap = QFrame()
        m_wrap.setObjectName("Card")
        ml = QVBoxLayout(m_wrap)
        ml.setContentsMargins(14, 12, 14, 12)
        ml.setSpacing(10)

        m_head = QHBoxLayout()
        m_head.setSpacing(8)
        m_head.addWidget(self._label("بازار ارز، سکه، رمزارز و کالاهای جهانی"))

        self._curr_chips: dict[str, ChipButton] = {}
        for mode, m_lbl in (("both", "دلار و تومان"), ("toman", "فقط تومان"), ("usd", "فقط دلار")):
            ch = ChipButton(m_lbl)
            ch.setFixedHeight(26)
            ch.set_palette_theme(self.pal)
            ch.set_active(self.app.cfg.get("market_currency", "both") == mode)
            ch.clicked.connect(lambda _=False, m=mode: self._on_market_currency(m))
            m_head.addWidget(ch)
            self._curr_chips[mode] = ch

        m_head.addStretch(1)
        self.mw_spinner = Spinner(self, 16)
        self.mw_spinner.hide()
        m_head.addWidget(self.mw_spinner)
        self.btn_mw_ref = GButton("به‌روزرسانی قیمت‌ها", "refresh")
        self.btn_mw_ref.setFixedHeight(30)
        self.btn_mw_ref.clicked.connect(self._on_mw_manual_refresh)
        m_head.addWidget(self.btn_mw_ref)

        btn_add_m = GButton("افزودن تابلو بازار", "plus", accent=True)
        btn_add_m.setFixedHeight(30)
        btn_add_m.clicked.connect(lambda: self._add_preset_widget_from_tab("market_full"))
        m_head.addWidget(btn_add_m)
        ml.addLayout(m_head)

        refresh_row = QHBoxLayout()
        refresh_row.setSpacing(10)
        refresh_row.addStretch(1)
        refresh_row.addWidget(QLabel("بازه رفرش:"))
        for group, label, options in (
            ("crypto", "رمزارزها:", ((0.5, "\u200f۳۰ ثانیه"), (1, "\u200f۱ دقیقه"), (5, "\u200f۵ دقیقه"),
                                     (10, "\u200f۱۰ دقیقه"), (30, "\u200f۳۰ دقیقه"))),
            ("global", "کالاهای جهانی:", ((1, "\u200f۱ دقیقه"), (5, "\u200f۵ دقیقه"), (10, "\u200f۱۰ دقیقه"),
                                           (30, "\u200f۳۰ دقیقه"), (60, "\u200f۱ ساعت"))),
        ):
            combo = QComboBox()
            combo.setObjectName(f"cb_{group}_refresh")
            for minutes, text in options:
                combo.addItem(text, float(minutes))
            found = combo.findData(self.app.refresh_interval(group))
            combo.setCurrentIndex(max(0, found))
            combo.setFixedHeight(26)
            combo.currentIndexChanged.connect(
                lambda _=False, g=group, c=combo: self.app.set_refresh_interval(
                    g, float(c.currentData() or 5)
                )
            )
            refresh_row.addWidget(QLabel(label))
            refresh_row.addWidget(combo)
            refresh_row.addSpacing(8)
        refresh_row.addStretch(1)
        ml.addLayout(refresh_row)

        cols = QHBoxLayout()
        cols.setSpacing(10)
        self._market_rows: dict[str, tuple[QLabel, QLabel, QLabel]] = {}
        self._market_tiles: list[QFrame] = []

        groups_spec = (
            ("بازار ایران", "market_iran_card", (
                ("usd_free", "دلار آزاد", "بازار اسکناس"),
                ("coin_emami", "سکه امامی", "تمام بهار"),
                ("gold_18k", "طلای ۱۸ عیار", "هر گرم"),
            )),
            ("رمزارزها", "market_crypto_card", (
                ("btc", "بیت‌کوین", "BTC"),
                ("eth", "اتریوم", "ETH"),
                ("usdt", "تتر", "USDT"),
            )),
            ("کالاهای جهانی", "market_global_card", (
                ("global_gold", "انس طلا", "XAU / اونس"),
                ("global_silver", "نقره جهانی", "XAG / اونس"),
                ("global_copper", "مس جهانی", "تن / MCU"),
                ("global_oil", "نفت برنت", "هر بشکه"),
            )),
        )
        for grp_title, preset_id, items_list in groups_spec:
            gcard = QFrame()
            gcard.setObjectName("Card")
            gl = QVBoxLayout(gcard)
            gl.setContentsMargins(12, 10, 12, 10)
            gl.setSpacing(8)

            gh = QHBoxLayout()
            gh.setSpacing(6)
            gh.addWidget(self._label(grp_title))
            gh.addStretch(1)
            add_one = QPushButton("+ ویجت")
            add_one.setObjectName("Ghost")
            add_one.setFixedHeight(22)
            add_one.setStyleSheet("QPushButton#Ghost{padding:0px 8px;font-size:11px;}")
            add_one.setCursor(Qt.CursorShape.PointingHandCursor)
            add_one.clicked.connect(lambda _=False, pid=preset_id: self._add_preset_widget_from_tab(pid))
            gh.addWidget(add_one)
            gl.addLayout(gh)
            gl.addWidget(Divider(self.pal))

            for aid, disp_name, sub_tag in items_list:
                tile = QFrame()
                tile.setObjectName("MarketAssetTile")
                tile.setMinimumHeight(48)
                self._market_tiles.append(tile)
                tr = QHBoxLayout(tile)
                tr.setContentsMargins(10, 7, 10, 7)
                tr.setSpacing(8)

                left_info = QVBoxLayout()
                left_info.setSpacing(2)
                lbl_n = QLabel(disp_name)
                nf = QFont(self.app.family)
                nf.setPixelSize(12)
                nf.setWeight(QFont.Weight.Bold)
                lbl_n.setFont(nf)
                lbl_n.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                lbl_sub = QLabel(sub_tag)
                lbl_sub.setObjectName("Hint")
                sf = QFont(self.app.family)
                sf.setPixelSize(10)
                lbl_sub.setFont(sf)
                lbl_sub.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                left_info.addWidget(lbl_n)
                left_info.addWidget(lbl_sub)

                right_vals = QVBoxLayout()
                right_vals.setSpacing(2)
                price_top = QHBoxLayout()
                price_top.setSpacing(6)
                lbl_chg = QLabel("")
                cf = QFont(self.app.family)
                cf.setPixelSize(10)
                cf.setWeight(QFont.Weight.Bold)
                lbl_chg.setFont(cf)
                lbl_tmn = QLabel("—")
                tf = QFont(self.app.family)
                tf.setPixelSize(14)
                tf.setWeight(QFont.Weight.ExtraBold)
                lbl_tmn.setFont(tf)
                lbl_tmn.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                price_top.addStretch(1)
                price_top.addWidget(lbl_chg)
                price_top.addWidget(lbl_tmn)

                lbl_usd = QLabel("")
                lbl_usd.setObjectName("Hint")
                uf = QFont(self.app.family)
                uf.setPixelSize(10.5)
                uf.setWeight(QFont.Weight.DemiBold)
                lbl_usd.setFont(uf)
                lbl_usd.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

                right_vals.addLayout(price_top)
                right_vals.addWidget(lbl_usd)

                tr.addLayout(left_info)
                tr.addStretch(1)
                tr.addLayout(right_vals)
                gl.addWidget(tile, 1)
                self._market_rows[aid] = (lbl_tmn, lbl_usd, lbl_chg)
            cols.addWidget(gcard, 1)

        ml.addLayout(cols)
        self.lb_mw_sources = QLabel("منابع: —")
        self.lb_mw_sources.setObjectName("Hint")
        ml.addWidget(self.lb_mw_sources)
        v.addWidget(m_wrap)
        v.addStretch(1)
        self.on_mw_updated()
        return self._scroll(page)

    def _on_weather_anim_toggled(self, checked: bool) -> None:
        if not self._loading:
            self.app.set_weather_anim(checked)

    def _on_mw_manual_refresh(self) -> None:
        if hasattr(self, "mw_spinner"):
            self.mw_spinner.show()
            self.mw_spinner.start()
        if hasattr(self, "btn_mw_ref"):
            self.btn_mw_ref.setEnabled(False)
        if hasattr(self, "lb_mw_sources"):
            self.lb_mw_sources.setText("در حال دریافت آخرین نرخ‌ها از منابع...")
        self.app.refresh_mw_async()

    def _on_market_currency(self, mode: str) -> None:
        for m, ch in getattr(self, "_curr_chips", {}).items():
            ch.set_active(m == mode)
        self.app.set_market_currency(mode)

    def _add_preset_widget_from_tab(self, style_id: str) -> None:
        if not hasattr(self, "board"):
            return
        self.board.add_widget()
        idx = self.board.active
        if not (0 <= idx < len(self.board.widgets)):
            return
        lay = layout_mod.build_from_style(style_id, 38.0, self.app.snap, self.app.family)
        w_entry = self.board.widgets[idx]
        w_entry["layout"] = lay
        w_entry["size"] = (lay.w, lay.h)
        w_entry["bg_style"] = "card" if lay.card else "aura"
        rect = w_entry["rect"]
        w_entry["rect"] = QRectF(rect.x(), rect.y(), lay.w, lay.h)
        self.board._clamp(w_entry)
        self.board.changed.emit()
        self.board.select_widget(idx)
        self.tabs.setCurrentIndex(2)

    def _add_pinned_widget(
        self,
        style_id: str,
        target_kind: str,
        target_id: str,
        existing_msg: str,
        created_msg: str,
    ) -> None:
        if not hasattr(self, "board"):
            return
        _aliases = {
            "reminder_card": ("reminder_card", "rem_icon", "rem_title", "rem_stage", "rem_time", "rem_gauge"),
            "world_clock_card": ("world_clock_card", "world_dial", "world_city_name", "world_city_time"),
        }
        _match_kinds = _aliases.get(target_kind, (target_kind,))
        if target_id:
            for existing_idx, w_entry in enumerate(self.board.widgets):
                lay_ex = w_entry.get("layout")
                if lay_ex and any(
                    getattr(it, "kind", "") in _match_kinds and getattr(it, "target_id", "") == target_id
                    for it in lay_ex.items
                ):
                    self.board.select_widget(existing_idx)
                    self.tabs.setCurrentIndex(2)
                    self.board.hint.emit(existing_msg)
                    return
        self.board.add_widget()
        idx = self.board.active
        if not (0 <= idx < len(self.board.widgets)):
            return
        lay = layout_mod.build_from_style(style_id, 38.0, self.app.snap, self.app.family, target_id=target_id)
        if target_id:
            for it in lay.items:
                if it.kind in _match_kinds and not getattr(it, "target_id", ""):
                    it.target_id = target_id
        w_entry = self.board.widgets[idx]
        w_entry["layout"] = lay
        w_entry["size"] = (lay.w, lay.h)
        w_entry["bg_style"] = "card" if lay.card else "aura"
        rect = w_entry["rect"]
        w_entry["rect"] = QRectF(rect.x(), rect.y(), lay.w, lay.h)
        self.board._clamp(w_entry)
        self.board.set_reminders(getattr(self.app, "reminders", []))
        self.board.set_world_clocks(list(self.app.cfg.get("world_clocks") or []))
        self.board.changed.emit()
        self.board.select_widget(idx)
        self.app._for_each("set_reminders", getattr(self.app, "reminders", []))
        self.app._for_each("set_world_clocks", list(self.app.cfg.get("world_clocks") or []))
        self.tabs.setCurrentIndex(2)
        self.board.hint.emit(created_msg)

    def _pin_reminder_widget(self, rem_id: str = "") -> None:
        self._add_pinned_widget(
            "reminder_widget",
            "reminder_card",
            rem_id,
            "ویجت اختصاصی این یادآور انتخاب شد",
            "ویجت اختصاصی یادآور به بوم و دسکتاپ اضافه شد" if rem_id else "ویجت یادآور زنده به بوم و دسکتاپ اضافه شد",
        )

    def _pin_world_clock_widget(self, city_id: str) -> None:
        import worldclock as wc
        fa_city = wc.CITIES_BY_ID.get(city_id, (city_id, city_id))[1]
        self._add_pinned_widget(
            "world_clock_single",
            "world_clock_card",
            city_id,
            f"ویجت ساعت {fa_city} انتخاب شد",
            f"ویجت ساعت زنده «{fa_city}» به بوم و دسکتاپ اضافه شد",
        )

    def on_mw_updated(self) -> None:
        w = getattr(self.app, "weather", None)
        m = getattr(self.app, "market", None)
        anim = bool(self.app.cfg.get("weather_anim", True))
        curr = str(self.app.cfg.get("market_currency", "both") or "both")
        city = str(self.app.cfg.get("city", "تهران"))
        if hasattr(self, "board"):
            self.board.set_market_weather(w, m, anim, curr, city)
        if hasattr(self, "weather_hero"):
            self.weather_hero.set_state(w, anim, city)
        if hasattr(self, "cb_weather_anim"):
            depth = getattr(self, "_loading_depth", 0)
            self._loading_depth = depth + 1
            try:
                self.cb_weather_anim.setChecked(anim)
            finally:
                self._loading_depth = depth
        for mode, ch in getattr(self, "_curr_chips", {}).items():
            ch.set_active(mode == curr)
        for aid, (lbl_tmn, lbl_usd, lbl_chg) in getattr(self, "_market_rows", {}).items():
            asset = m.assets.get(aid) if m is not None else None
            if asset is None:
                lbl_tmn.setText("—")
                lbl_usd.setVisible(False)
                lbl_chg.setText("")
                lbl_chg.setVisible(False)
                continue
            tmn_str = f"{market_weather.fmt_toman(asset.toman)} ت" if asset.toman else ""
            usd_str = market_weather.fmt_usd(asset.usd) if asset.usd else ""
            if curr == "toman":
                lbl_tmn.setText(tmn_str or usd_str or "—")
                lbl_usd.setText("")
                lbl_usd.setVisible(False)
            elif curr == "usd":
                lbl_tmn.setText(usd_str or tmn_str or "—")
                lbl_usd.setText("")
                lbl_usd.setVisible(False)
            else:
                # For global commodities & cryptocurrencies, USD is primary and Toman secondary;
                # for Iranian market, Toman is primary.
                prefer_usd = aid.startswith("global_") or aid in ("btc", "eth", "usdt")
                if prefer_usd:
                    primary = usd_str or tmn_str or "—"
                    secondary = tmn_str if (usd_str and tmn_str) else ""
                else:
                    primary = tmn_str or usd_str or "—"
                    secondary = usd_str if (tmn_str and usd_str) else ""
                lbl_tmn.setText(primary)
                lbl_usd.setText(secondary)
                lbl_usd.setVisible(bool(secondary))
            chg_s = market_weather.fmt_change(asset.change_pct)
            lbl_chg.setText(chg_s)
            lbl_chg.setVisible(bool(chg_s))
            if asset.change_pct is not None and asset.change_pct > 0.05:
                lbl_chg.setStyleSheet(
                    "background: rgba(34, 197, 94, 34); color: #16A34A; border-radius: 5px; padding: 1px 5px;"
                    if not self.pal.bg_top.startswith(("#1", "#0"))
                    else "background: rgba(34, 197, 94, 38); color: #4ADE80; border-radius: 5px; padding: 1px 5px;"
                )
            elif asset.change_pct is not None and asset.change_pct < -0.05:
                lbl_chg.setStyleSheet(
                    "background: rgba(239, 68, 68, 28); color: #DC2626; border-radius: 5px; padding: 1px 5px;"
                    if not self.pal.bg_top.startswith(("#1", "#0"))
                    else "background: rgba(239, 68, 68, 36); color: #F87171; border-radius: 5px; padding: 1px 5px;"
                )
            else:
                lbl_chg.setStyleSheet("")
        for tile in getattr(self, "_market_tiles", []):
            t_bg = theme._mix(self.pal.bg_top, self.pal.text, 0.045)
            t_bd = theme._mix(self.pal.bg_top, self.pal.text, 0.13)
            tile.setStyleSheet(
                f"QFrame#MarketAssetTile{{background:{t_bg}; border:1px solid {t_bd}; border-radius:9px;}}"
            )
        if m is not None and hasattr(self, "lb_mw_sources"):
            srcs = " + ".join(m.sources) if m.sources else "کش آفلاین"
            ts_str = ""
            if m.fetched_at:
                import datetime as _dt_mod
                t_local = _dt_mod.datetime.fromtimestamp(m.fetched_at)
                ts_str = f" · به‌روزرسانی {jalali.fa_digits(t_local.strftime('%H:%M'))}"
            self.lb_mw_sources.setText(
                f"منابع قیمت: {srcs}{ts_str} — نرخ کالاهای جهانی ممکن است با تاخیر ثبت شوند."
            )
        if hasattr(self, "mw_spinner"):
            self.mw_spinner.stop()
            self.mw_spinner.hide()
        if hasattr(self, "btn_mw_ref"):
            self.btn_mw_ref.setEnabled(True)
        if getattr(self, "_city_wait", None):
            self._city_wait["weather"] = False
            self._maybe_finish_city()

    # -- app -----------------------------------------------------------
    def _tab_app(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(6, 10, 6, 10)
        v.setSpacing(10)

        def make_card(title: str, subtitle: str = ""):
            card = QFrame()
            card.setObjectName("Card")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(14, 12, 14, 12)
            cl.setSpacing(8)
            head_row = QHBoxLayout()
            head_row.setSpacing(8)
            head_row.addWidget(self._label(title))
            if subtitle:
                sub_lbl = QLabel(subtitle)
                sub_lbl.setObjectName("Hint")
                head_row.addWidget(sub_lbl)
            head_row.addStretch(1)
            cl.addLayout(head_row)
            return card, cl

        # 1. Top two balanced cards: Data/Prayers & System/Windows
        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        data_card, dl = make_card("داده‌ها و اوقات شرعی")
        city_row = QHBoxLayout()
        city_row.setSpacing(8)
        lbl_city = QLabel("شهر اوقات شرعی")
        lbl_city.setFixedWidth(96)
        city_row.addWidget(lbl_city)
        self.cb_city = QComboBox()
        self.cb_city.setFixedHeight(32)
        for city in datasource.CITIES:
            self.cb_city.addItem(city, city)
        self.cb_city.currentIndexChanged.connect(self._on_city)
        city_row.addWidget(self.cb_city, 1)
        dl.addLayout(city_row)

        city_prog = QHBoxLayout()
        city_prog.setSpacing(6)
        city_prog.setContentsMargins(96, 0, 0, 0)
        self.city_spinner = Spinner(self, 16)
        self.city_spinner.hide()
        self.city_status = QLabel("")
        self.city_status.setObjectName("Hint")
        self.city_status.setStyleSheet("font-size: 11px;")
        self.city_status.hide()
        city_prog.addWidget(self.city_spinner)
        city_prog.addWidget(self.city_status)
        city_prog.addStretch(1)
        dl.addLayout(city_prog)
        self._city_wait: dict[str, bool] = {}
        self._city_gen = 0

        data_hint = QLabel("اطلاعات تقویم، مناسبت‌ها و اوقات شرعی به صورت خودکار و دوره‌ای همگام‌سازی می‌شوند.")
        data_hint.setObjectName("Hint")
        data_hint.setWordWrap(True)
        dl.addWidget(data_hint)

        refresh_row = QHBoxLayout()
        refresh_row.setSpacing(8)
        self.btn_refresh = GButton("به‌روزرسانی تقویم", "refresh", accent=True)
        self.btn_refresh.setFixedSize(166, 34)
        self.btn_refresh.clicked.connect(self._on_refresh)
        refresh_row.addWidget(self.btn_refresh)
        self.spinner = Spinner(self, 20)
        refresh_row.addWidget(self.spinner)
        refresh_row.addStretch(1)
        dl.addLayout(refresh_row)
        dl.addStretch(1)
        top_row.addWidget(data_card, 1)

        sys_card, sl = make_card("سیستم و پنجره")
        self.cb_autostart = QCheckBox("اجرا با شروع ویندوز")
        self.cb_autostart.toggled.connect(self._on_autostart)
        sl.addWidget(self.cb_autostart)
        sl.addStretch(1)

        top_row.addWidget(sys_card, 1)
        v.addLayout(top_row)

        # 2. Full-width Theme Gallery Card
        theme_card, tl = make_card("تم گرافیکی برنامه", "پیش‌نمایش زنده و اعمال فوری روی کل پنجره")
        self.ui_buttons: dict[str, QPushButton] = {}
        theme_grid_wrap = QWidget()
        tg = FlowLayout(theme_grid_wrap, margin=0, h_spacing=10, v_spacing=10)
        for mode, label in theme.UI_THEMES:
            card = ThemeCard(mode, label, self.app.family, self.pal, theme_grid_wrap)
            card.setFixedWidth(168)
            card.clicked.connect(lambda _=False, m=mode: self._on_ui_theme(m))
            self.ui_buttons[mode] = card
            tg.addWidget(card)
        tl.addWidget(theme_grid_wrap)
        v.addWidget(theme_card)
        v.addStretch(1)
        return self._scroll(page)

    # -- about ---------------------------------------------------------
    def _tab_about(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(6, 10, 6, 10)
        v.setSpacing(10)

        # Hero Card
        hero = QFrame()
        hero.setObjectName("Card")
        hl = QVBoxLayout(hero)
        hl.setContentsMargins(16, 14, 16, 14)
        hl.setSpacing(6)

        h_top = QHBoxLayout()
        h_top.setSpacing(10)
        name_lbl = QLabel("تقویم و ویجت دسکتاپ فارسی")
        nf = QFont(self.app.family)
        nf.setPixelSize(17)
        nf.setWeight(QFont.Weight.Bold)
        name_lbl.setFont(nf)
        h_top.addWidget(name_lbl)

        self._about_ver_badge = QPushButton("نسخهٔ ۱.۰")
        self._about_ver_badge.setFixedHeight(26)
        self._about_ver_badge.setCursor(Qt.CursorShape.PointingHandCursor)
        self._about_ver_badge.setToolTip("کلیک کنید: نمایش منابع داده، استانداردها و میانبرهای استودیو")
        self._about_ver_badge.clicked.connect(self._open_about_details_dialog)
        h_top.addWidget(self._about_ver_badge)

        ver_hint = QLabel("کلیک کنید: منابع داده و میانبرها")
        ver_hint.setObjectName("Hint")
        vhf = QFont(self.app.family)
        vhf.setPixelSize(11)
        ver_hint.setFont(vhf)
        h_top.addWidget(ver_hint)
        h_top.addStretch(1)
        hl.addLayout(h_top)

        v.addWidget(hero)

        # Graphic Developer Contact Card (below Version, above GitHub)
        self._contact_card = QFrame()
        self._contact_card.setObjectName("ContactHero")
        c_lay = QHBoxLayout(self._contact_card)
        c_lay.setContentsMargins(14, 10, 14, 10)
        c_lay.setSpacing(12)

        c_mid = QVBoxLayout()
        c_mid.setSpacing(5)
        c_title = QLabel("ارتباط مستقیم با سازنده و پشتیبانی")
        ctf = QFont(self.app.family)
        ctf.setPixelSize(13)
        ctf.setWeight(QFont.Weight.Bold)
        c_title.setFont(ctf)
        c_title.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
        c_sub = QLabel("پیشنهاد، گزارش خطا یا ایدهٔ ویجت جدید دارید؟ مستقیم پیام بفرستید:")
        c_sub.setObjectName("Hint")
        c_sub.setWordWrap(True)
        c_sub.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
        c_mid.addWidget(c_title)
        c_mid.addWidget(c_sub)

        mail_bar = QHBoxLayout()
        mail_bar.setSpacing(8)
        self._contact_email = "grandmeysam69@gmail.com"
        self._lbl_email_pill = QLabel(self._contact_email)
        self._lbl_email_pill.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._lbl_email_pill.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        emf = QFont("Consolas")
        emf.setPixelSize(12)
        emf.setWeight(QFont.Weight.Bold)
        self._lbl_email_pill.setFont(emf)
        self._lbl_email_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_email_pill.setFixedHeight(30)

        self.btn_copy_email = GButton("کپی ایمیل", "copy", accent=True)
        self.btn_copy_email.setFixedSize(112, 30)
        self.btn_copy_email.clicked.connect(self._copy_developer_email)

        # RTL card order (visual Right -> Left): [stretch] [Copy button] [Email pill] [Mail graphic on Left]
        mail_bar.addStretch(1)
        mail_bar.addWidget(self.btn_copy_email)
        mail_bar.addWidget(self._lbl_email_pill)
        c_mid.addLayout(mail_bar)

        self._mail_crest = _MailCrestArtwork(self.pal, self._contact_card)
        c_lay.addLayout(c_mid, 1)
        c_lay.addWidget(self._mail_crest, 0, Qt.AlignmentFlag.AlignVCenter)
        v.addWidget(self._contact_card)

        # Official GitHub Repository Card (below Email, above Donate)
        self._repo_card = QFrame()
        self._repo_card.setObjectName("RepoHero")
        r_lay = QHBoxLayout(self._repo_card)
        r_lay.setContentsMargins(14, 10, 14, 10)
        r_lay.setSpacing(12)

        r_mid = QVBoxLayout()
        r_mid.setSpacing(5)
        r_title = QLabel("صفحهٔ رسمی پروژه و دریافت نسخه‌های جدید (GitHub)")
        rtf = QFont(self.app.family)
        rtf.setPixelSize(13)
        rtf.setWeight(QFont.Weight.Bold)
        r_title.setFont(rtf)
        r_title.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
        r_sub = QLabel("سورس کد، گزارش خطا و آخرین نسخهٔ نصاب ویندوز در مخزن گیت‌هاب:")
        r_sub.setObjectName("Hint")
        r_sub.setWordWrap(True)
        r_sub.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
        r_mid.addWidget(r_title)
        r_mid.addWidget(r_sub)

        repo_bar = QHBoxLayout()
        repo_bar.setSpacing(6)
        self._repo_url = "https://github.com/grandmeysam69/persian-calendar-widget"
        self._lbl_repo_pill = QLabel(self._repo_url)
        self._lbl_repo_pill.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._lbl_repo_pill.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        rmf = QFont("Consolas")
        rmf.setPixelSize(10.5)
        rmf.setWeight(QFont.Weight.Bold)
        self._lbl_repo_pill.setFont(rmf)
        self._lbl_repo_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_repo_pill.setFixedHeight(30)

        self.btn_open_repo = GButton("باز کردن در گیت‌هاب", "link", accent=True)
        self.btn_open_repo.setFixedSize(130, 30)
        self.btn_open_repo.clicked.connect(self._open_repo_url)

        self.btn_copy_repo = GButton("کپی لینک", "copy", accent=False)
        self.btn_copy_repo.setFixedSize(92, 30)
        self.btn_copy_repo.clicked.connect(self._copy_repo_url)

        # RTL card order (visual Right -> Left): [stretch] [Open button] [Copy button] [Repo URL pill] [Repo badge on Left]
        repo_bar.addStretch(1)
        repo_bar.addWidget(self.btn_open_repo)
        repo_bar.addWidget(self.btn_copy_repo)
        repo_bar.addWidget(self._lbl_repo_pill)
        r_mid.addLayout(repo_bar)

        self._repo_crest = _RepoCrestArtwork(self.pal, self._repo_card)
        r_lay.addLayout(r_mid, 1)
        r_lay.addWidget(self._repo_crest, 0, Qt.AlignmentFlag.AlignVCenter)
        v.addWidget(self._repo_card)

        # Donate Support Card (data synced from GEMGEM)
        self._donate_card = QFrame()
        self._donate_card.setObjectName("DonateHero")
        self._donate_card.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        dc_outer = QVBoxLayout(self._donate_card)
        dc_outer.setContentsMargins(16, 10, 16, 10)
        dc_outer.setSpacing(10)

        d_top = QHBoxLayout()
        d_top.setSpacing(12)

        d_title = QLabel("حمایت توسعه")
        dtf = QFont(self.app.family)
        dtf.setPixelSize(17)
        dtf.setWeight(QFont.Weight.Bold)
        d_title.setFont(dtf)
        d_title.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)

        self.btn_donate = _DonateButton("حمایت مالی · Donate")
        self.btn_donate.setFixedSize(176, 34)
        self.btn_donate.clicked.connect(self._toggle_donate_wallets)

        self._donate_crest = _DonateCrestArtwork(self.pal, self._donate_card)

        # RTL card order (visual Right -> Left): [Large "حمایت توسعه"] [stretch] [Donate button] [Heart crest]
        d_top.addWidget(d_title, 0, Qt.AlignmentFlag.AlignVCenter)
        d_top.addStretch(1)
        d_top.addWidget(self.btn_donate, 0, Qt.AlignmentFlag.AlignVCenter)
        d_top.addWidget(self._donate_crest, 0, Qt.AlignmentFlag.AlignVCenter)
        dc_outer.addLayout(d_top)

        self._donate_wallets_wrap = QWidget()
        self._donate_wallets_wrap.setVisible(False)
        wgrid = QGridLayout(self._donate_wallets_wrap)
        wgrid.setContentsMargins(0, 2, 0, 0)
        wgrid.setSpacing(8)
        self._donate_wallet_boxes: list[tuple[QFrame, QLabel, QLabel, GButton, str]] = []
        waddr_font = QFont("Consolas")
        waddr_font.setPixelSize(10)
        for idx, (wid, wnet, waddr, wdisp) in enumerate(_DONATE_WALLETS):
            box = QFrame()
            box.setObjectName("WalletBox")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(10, 7, 10, 7)
            bl.setSpacing(4)

            bh = QHBoxLayout()
            bh.setSpacing(6)
            lbl_net = QLabel(wnet)
            nf_w = QFont(self.app.family)
            nf_w.setPixelSize(11)
            nf_w.setWeight(QFont.Weight.Bold)
            lbl_net.setFont(nf_w)
            lbl_net.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            bh.addWidget(lbl_net, 1)

            btn_cp = GButton("کپی", "copy", accent=False)
            btn_cp.setFixedSize(76, 24)
            btn_cp.setMinimumHeight(24)
            btn_cp.clicked.connect(lambda _c=False, addr=waddr, b=btn_cp: self._copy_wallet_address(addr, b))
            bh.addWidget(btn_cp)
            bl.addLayout(bh)

            lbl_addr = QLabel(wdisp)
            lbl_addr.setFont(waddr_font)
            lbl_addr.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            lbl_addr.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            lbl_addr.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            lbl_addr.setCursor(Qt.CursorShape.IBeamCursor)
            bl.addWidget(lbl_addr)

            wgrid.addWidget(box, idx // 2, idx % 2)
            self._donate_wallet_boxes.append((box, lbl_net, lbl_addr, btn_cp, waddr))

        dc_outer.addWidget(self._donate_wallets_wrap)
        v.addWidget(self._donate_card)

        # Other Projects Card (below Donate)
        self._other_repo_card = QFrame()
        self._other_repo_card.setObjectName("OtherRepoHero")
        or_lay = QHBoxLayout(self._other_repo_card)
        or_lay.setContentsMargins(14, 10, 14, 10)
        or_lay.setSpacing(12)

        or_mid = QVBoxLayout()
        or_mid.setSpacing(5)
        or_title = QLabel("سایر پروژه‌ها")
        ortf = QFont(self.app.family)
        ortf.setPixelSize(13)
        ortf.setWeight(QFont.Weight.Bold)
        or_title.setFont(ortf)
        or_title.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
        or_sub = QLabel("مشاهدهٔ سایر پروژه‌ها و سورس‌کدهای منتشرشده در گیت‌هاب:")
        or_sub.setObjectName("Hint")
        or_sub.setWordWrap(True)
        or_sub.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
        or_mid.addWidget(or_title)
        or_mid.addWidget(or_sub)

        other_repo_bar = QHBoxLayout()
        other_repo_bar.setSpacing(6)
        self._other_repo_url = "https://github.com/grandmeysam69/"
        self._lbl_other_repo_pill = QLabel(self._other_repo_url)
        self._lbl_other_repo_pill.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._lbl_other_repo_pill.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        ormf = QFont("Consolas")
        ormf.setPixelSize(11)
        ormf.setWeight(QFont.Weight.Bold)
        self._lbl_other_repo_pill.setFont(ormf)
        self._lbl_other_repo_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_other_repo_pill.setFixedHeight(30)

        self.btn_open_other_repo = GButton("مشاهدهٔ پروژه‌ها", "link", accent=True)
        self.btn_open_other_repo.setFixedSize(130, 30)
        self.btn_open_other_repo.clicked.connect(self._open_other_repo_url)

        self.btn_copy_other_repo = GButton("کپی لینک", "copy", accent=False)
        self.btn_copy_other_repo.setFixedSize(92, 30)
        self.btn_copy_other_repo.clicked.connect(self._copy_other_repo_url)

        # RTL card order (visual Right -> Left): [stretch] [Open button] [Copy button] [Profile URL pill] [Crest on Left]
        other_repo_bar.addStretch(1)
        other_repo_bar.addWidget(self.btn_open_other_repo)
        other_repo_bar.addWidget(self.btn_copy_other_repo)
        other_repo_bar.addWidget(self._lbl_other_repo_pill)
        or_mid.addLayout(other_repo_bar)

        self._other_repo_crest = _ProjectsCrestArtwork(self.pal, self._other_repo_card)
        or_lay.addLayout(or_mid, 1)
        or_lay.addWidget(self._other_repo_crest, 0, Qt.AlignmentFlag.AlignVCenter)
        v.addWidget(self._other_repo_card)

        v.addStretch(1)
        self._about_page = page
        self._sync_about_styles()
        ab_scroll = self._scroll(page)
        ab_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        return ab_scroll

    def _open_about_details_dialog(self) -> None:
        dlg = _AboutDetailsDialog(self.pal, self.app.family, parent=self)
        self._last_about_details_dlg = dlg
        dlg.exec()

    def _toggle_donate_wallets(self) -> None:
        if hasattr(self, "_donate_wallets_wrap"):
            vis = not self._donate_wallets_wrap.isVisible()
            self._donate_wallets_wrap.setVisible(vis)
            self._donate_wallets_wrap.updateGeometry()
            if hasattr(self, "_donate_card"):
                self._donate_card.setMinimumHeight(0)
                if self._donate_card.layout() is not None:
                    self._donate_card.layout().activate()
                self._donate_card.adjustSize()
                self._donate_card.updateGeometry()
            if hasattr(self, "_about_page") and self._about_page.layout() is not None:
                self._about_page.layout().activate()
                self._about_page.adjustSize()
                self._about_page.updateGeometry()

    def _copy_wallet_address(self, address: str, btn: GButton | None = None) -> None:
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(address)
        if btn is not None:
            btn.setText("کپی شد")
            QTimer.singleShot(1800, lambda b=btn: b.setText("کپی"))

    def _copy_developer_email(self) -> None:
        email = getattr(self, "_contact_email", "grandmeysam69@gmail.com")
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(email)
        if hasattr(self, "btn_copy_email"):
            self.btn_copy_email.setText("✓ کپی شد")
            QTimer.singleShot(1800, lambda: hasattr(self, "btn_copy_email") and self.btn_copy_email.setText("کپی ایمیل"))

    def _copy_repo_url(self) -> None:
        url = getattr(self, "_repo_url", "https://github.com/grandmeysam69/persian-calendar-widget")
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(url)
        if hasattr(self, "btn_copy_repo"):
            self.btn_copy_repo.setText("✓ کپی شد")
            QTimer.singleShot(1800, lambda: hasattr(self, "btn_copy_repo") and self.btn_copy_repo.setText("کپی لینک"))

    def _open_repo_url(self) -> None:
        url = getattr(self, "_repo_url", "https://github.com/grandmeysam69/persian-calendar-widget")
        QDesktopServices.openUrl(QUrl(url))

    def _copy_other_repo_url(self) -> None:
        url = getattr(self, "_other_repo_url", "https://github.com/grandmeysam69/")
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(url)
        if hasattr(self, "btn_copy_other_repo"):
            self.btn_copy_other_repo.setText("✓ کپی شد")
            QTimer.singleShot(1800, lambda: hasattr(self, "btn_copy_other_repo") and self.btn_copy_other_repo.setText("کپی لینک"))

    def _open_other_repo_url(self) -> None:
        url = getattr(self, "_other_repo_url", "https://github.com/grandmeysam69/")
        QDesktopServices.openUrl(QUrl(url))

    def _sync_about_styles(self) -> None:
        if hasattr(self, "_about_ver_badge"):
            ver_hover = theme._mix(self.pal.accent, "#FFFFFF", 0.16)
            self._about_ver_badge.setStyleSheet(
                f"QPushButton {{ background: {self.pal.accent}; color: {self.pal.today_text}; "
                "border: 0; border-radius: 13px; padding: 2px 14px; font-size: 11px; font-weight: 700; }}"
                f"QPushButton:hover {{ background: {ver_hover}; }}"
            )
        if hasattr(self, "_contact_card"):
            ac = theme.qc(self.pal.accent)
            c_bg0 = theme._mix(self.pal.bg_top, self.pal.accent, 0.12)
            c_bg1 = theme._mix(self.pal.bg_bottom, self.pal.text, 0.04)
            c_bd = f"rgba({ac.red()},{ac.green()},{ac.blue()},115)"
            self._contact_card.setStyleSheet(
                f"QFrame#ContactHero{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {c_bg0},stop:1 {c_bg1});"
                f"border:1.5px solid {c_bd}; border-radius:14px;}}"
            )
        if hasattr(self, "_mail_crest"):
            self._mail_crest.set_palette(self.pal)
        if hasattr(self, "_lbl_email_pill"):
            p_bg = theme._mix(self.pal.bg_top, self.pal.text, 0.07)
            p_bd = theme._mix(self.pal.bg_top, self.pal.accent, 0.45)
            self._lbl_email_pill.setStyleSheet(
                f"background: {p_bg}; color: {self.pal.text}; border: 1px solid {p_bd}; "
                "border-radius: 9px; padding: 4px 14px;"
            )
        if hasattr(self, "_repo_card"):
            orb_hex = getattr(self.pal, "orb", self.pal.accent) or self.pal.accent
            oc = theme.qc(orb_hex)
            r_bg0 = theme._mix(self.pal.bg_top, orb_hex, 0.10)
            r_bg1 = theme._mix(self.pal.bg_bottom, self.pal.text, 0.04)
            r_bd = f"rgba({oc.red()},{oc.green()},{oc.blue()},105)"
            self._repo_card.setStyleSheet(
                f"QFrame#RepoHero{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {r_bg0},stop:1 {r_bg1});"
                f"border:1.4px solid {r_bd}; border-radius:14px;}}"
            )
        if hasattr(self, "_repo_crest"):
            self._repo_crest.set_palette(self.pal)
        if hasattr(self, "_lbl_repo_pill"):
            orb_hex = getattr(self.pal, "orb", self.pal.accent) or self.pal.accent
            rp_bg = theme._mix(self.pal.bg_top, self.pal.text, 0.07)
            rp_bd = theme._mix(self.pal.bg_top, orb_hex, 0.45)
            self._lbl_repo_pill.setStyleSheet(
                f"background: {rp_bg}; color: {self.pal.text}; border: 1px solid {rp_bd}; "
                "border-radius: 9px; padding: 3px 10px;"
            )
        if hasattr(self, "_donate_card"):
            d_bg0 = theme._mix(self.pal.bg_top, "#F43F5E", 0.11)
            d_bg1 = theme._mix(self.pal.bg_bottom, "#F59E0B", 0.06)
            self._donate_card.setStyleSheet(
                f"QFrame#DonateHero{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {d_bg0},stop:1 {d_bg1});"
                "border:1.4px solid rgba(244,63,94,110); border-radius:14px;}}"
            )
        if hasattr(self, "_donate_crest"):
            self._donate_crest.set_palette(self.pal)
        if hasattr(self, "btn_donate"):
            self.btn_donate.set_palette_theme(self.pal)
        w_bg = theme._mix(self.pal.bg_top, self.pal.text, 0.06)
        w_bd = theme._mix(self.pal.bg_top, self.pal.text, 0.16)
        a_bg = theme._mix(self.pal.bg_bottom, self.pal.text, 0.05)
        for box, lbl_net, lbl_addr, _btn_cp, _addr in getattr(self, "_donate_wallet_boxes", []):
            box.setStyleSheet(
                f"QFrame#WalletBox {{ background: {w_bg}; border: 1px solid {w_bd}; border-radius: 10px; }}"
            )
            lbl_net.setStyleSheet(f"color: {self.pal.accent}; background: transparent; border: 0;")
            lbl_addr.setStyleSheet(
                f"background: {a_bg}; color: {self.pal.muted}; border-radius: 6px; padding: 3px 6px; border: 0;"
            )
        if hasattr(self, "_other_repo_card"):
            or_bg0 = theme._mix(self.pal.bg_top, "#14B8A6", 0.10)
            or_bg1 = theme._mix(self.pal.bg_bottom, self.pal.text, 0.04)
            self._other_repo_card.setStyleSheet(
                f"QFrame#OtherRepoHero{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {or_bg0},stop:1 {or_bg1});"
                "border:1.4px solid rgba(20,184,166,110); border-radius:14px;}}"
            )
        if hasattr(self, "_other_repo_crest"):
            self._other_repo_crest.set_palette(self.pal)
        if hasattr(self, "_lbl_other_repo_pill"):
            orp_bg = theme._mix(self.pal.bg_top, self.pal.text, 0.07)
            orp_bd = theme._mix(self.pal.bg_top, "#14B8A6", 0.45)
            self._lbl_other_repo_pill.setStyleSheet(
                f"background: {orp_bg}; color: {self.pal.text}; border: 1px solid {orp_bd}; "
                "border-radius: 9px; padding: 3px 12px;"
            )

    # ------------------------------------------------------------------ #
    def apply_palette(self) -> None:
        self.pal = self.app.pal
        self.setStyleSheet(theme.window_qss(self.pal))
        if hasattr(self, "title_bar"):
            self.title_bar.update()
        if hasattr(self, "spinner"):
            self.spinner.set_palette_theme(self.pal)
        if hasattr(self, "city_spinner"):
            self.city_spinner.set_palette_theme(self.pal)
        if hasattr(self, "status_strip"):
            self.status_strip.set_palette_theme(self.pal)
        if hasattr(self, "d_hero"):
            self.d_hero.set_palette(self.pal)
        if hasattr(self, "d_arc"):
            self.d_arc.set_palette(self.pal)
        if hasattr(self, "mw_spinner"):
            self.mw_spinner.set_palette_theme(self.pal)
        if hasattr(self, "part_hover_preview"):
            self.part_hover_preview.apply_palette(self.pal)
        if hasattr(self, "weather_hero"):
            self.weather_hero.set_palette(self.pal)
        if hasattr(self, "_market_tiles"):
            self.on_mw_updated()
        for _value, icon in getattr(self, "d_prayers", {}).values():
            if hasattr(icon, "set_color"):
                icon.set_color(self.pal.accent)
        self._sync_prayer_controls()
        self._sync_about_styles()
        cur_ui = self.app.cfg.get("ui_theme", "auto")
        for mode, card in getattr(self, "ui_buttons", {}).items():
            if hasattr(card, "set_active"):
                card.set_active(cur_ui == mode)
            if hasattr(card, "set_app_palette"):
                card.set_app_palette(self.pal)
        for button in self.findChildren(GButton):
            button.set_palette_theme(self.pal)
        for button in self.findChildren(StudioIconButton):
            button.set_palette_theme(self.pal)
        for chip in getattr(self, "part_chips", []):
            chip.apply_palette(self.pal)
        if hasattr(self, "_icon_grid_btns") and hasattr(self, "board"):
            cur_ic = getattr(getattr(self.board, "selected", None), "target_id", "") or "sparkles"
            self._sync_icon_grid_active(cur_ic)
        for cb in getattr(self, "_part_cat_btns", {}).values():
            cb.set_palette_theme(self.pal)
        for ch in getattr(self, "_curr_chips", {}).values():
            ch.set_palette_theme(self.pal)
        if hasattr(self, "weather_hero"):
            self.weather_hero.set_palette(self.pal)
        for key, btn in getattr(self, "pos_btns", []):
            if hasattr(btn, "set_palette_theme"):
                btn.set_palette_theme(self.pal)
            else:
                btn.setIcon(corner_icon(key, self.pal.accent))
        for div in self.findChildren(Divider):
            div.set_palette_theme(self.pal)
        if hasattr(self, "btn_inspector_toggle"):
            self.btn_inspector_toggle.set_palette_theme(self.pal)
        self.calendar.set_palette(self.pal)
        if hasattr(self, "upcoming_panel"):
            self.upcoming_panel.set_palette(self.pal)
        if hasattr(self, "btn_cal_rem_toggle"):
            self.btn_cal_rem_toggle.set_palette_theme(self.pal)
        if hasattr(self, "btn_cal_occ_toggle"):
            self.btn_cal_occ_toggle.set_palette_theme(self.pal)
        if hasattr(self, "_occ_head"):
            self._occ_head.setStyleSheet(f"color: {self.pal.accent}; background: transparent; border: 0;")
        if hasattr(self, "canvas"):
            self.canvas.set_palette(self.pal)
        if hasattr(self, "board"):
            self.board.pal = self.pal
            self.board.update()
            self._board_sync_layers()
        if hasattr(self, "world_clock"):
            self.world_clock.set_palette(self.pal)
        if hasattr(self, "map"):
            self.map.set_palette(self.pal)

    # ------------------------------------------------------------------ #
    def refresh(self) -> None:
        cfg = self.app.cfg
        self._loading = True
        self._sync_details()
        self._board_sync()
        if hasattr(self, "cb_widget"):
            self._refresh_widget_list()
        try:
            for tid, sw in self._swatches.items():
                sw.set_selected(tid == cfg["theme"])
            if "custom" in self._swatches:
                self._swatches["custom"].set_color(cfg.get("custom_color", "#7DE3FF"))
            pct = int(round(float(cfg["opacity"]) * 100))
            if hasattr(self, "sl_opacity"):
                self.sl_opacity.setValue(pct)
                self.lb_opacity.setText(f"{jalali.fa_num(pct)}٪")
            self.cb_shadow.setChecked(bool(cfg.get("shadow", True)))
            self.cb_lock.setChecked(bool(cfg["locked"]))
            self.cb_city.setCurrentIndex(max(0, self.cb_city.findData(cfg.get("city"))))
            layer_index = self.cb_layer.findData(cfg.get("z_mode", "desktop"))
            if layer_index >= 0:
                self.cb_layer.setCurrentIndex(layer_index)
            for mode, card in self.ui_buttons.items():
                if hasattr(card, "set_active"):
                    card.set_active(cfg.get("ui_theme", "auto") == mode)
                else:
                    card.setChecked(cfg.get("ui_theme", "auto") == mode)
            self.cb_autostart.setChecked(self.app.autostart_enabled())
            if hasattr(self, "cb_preset"):
                index = self.cb_preset.findData(cfg.get("style"))
                if index >= 0:
                    self.cb_preset.setCurrentIndex(index)
        finally:
            self._loading = False

        self.calendar.set_snapshot(self.app.snap)
        self.canvas.set_snapshot(self.app.snap)
        self.canvas.snap_to_grid = False
        if self.app.widget is not None:
            self.canvas.set_layout(self.app.widget.layout)
        self._on_selection(None)
        self._sync_position()
        self._sync_data()

    def _sync_position(self, refresh_board: bool = True) -> None:
        if self._loading:
            return
        if refresh_board and hasattr(self, "board") and getattr(self.board, "_mode", None) is None:
            if len(self.board.widgets) != len(self.app.widgets) or any(
                w.geometry() != bw["rect"].toRect()
                for w, bw in zip(self.app.widgets, self.board.widgets)
            ):
                self._board_sync()
        w = self.app.widget
        if w is None or not w.isVisible():
            screen = self.app.app.primaryScreen()
            if screen is not None and hasattr(self, "map"):
                self.map.set_state(screen.availableGeometry(), [])
            return
        self._loading = True
        try:
            if not self.sp_x.hasFocus():
                self.sp_x.setValue(w.x())
            if not self.sp_y.hasFocus():
                self.sp_y.setValue(w.y())
            if hasattr(self, "sp_rotate") and not self.sp_rotate.hasFocus():
                self.sp_rotate.setValue(int(w.cfg.get("rotation", 0) or 0))
            if hasattr(self, "map"):
                screen = self.app.app.primaryScreen()
                if screen is not None:
                    targets = [
                        (index, widget.geometry(), index == self.app.active)
                        for index, widget in enumerate(self.app.widgets)
                        if widget.isVisible()
                    ]
                    self.map.set_state(screen.availableGeometry(), targets)
        finally:
            self._loading = False

    def _sync_data(self) -> None:
        snap = self.app.snap
        sources = " + ".join(snap.sources) if snap.sources else "بدون اتصال"
        stamp = getattr(snap, "fetched_at", 0) or 0
        clock = ""
        if stamp:
            import datetime as _dt

            clock = jalali.fa_digits(_dt.datetime.fromtimestamp(stamp).strftime("%H:%M"))
        text = f"آخرین به‌روزرسانی {clock} • {sources}" if clock else "بدون داده"
        self.lb_status.setText(text)
        self.btn_refresh.setToolTip(text)
        self.calendar.set_snapshot(snap)

    def on_data_updated(self) -> None:
        self._sync_data()
        self.canvas.set_snapshot(self.app.snap)
        self.canvas.snap_to_grid = False
        self._board_sync()
        self._finish_refresh()
        if getattr(self, "_city_wait", None):
            self._city_wait["prayers"] = False
            self._maybe_finish_city()

    def on_prayers_updated(self) -> None:
        self._sync_details()
        if getattr(self, "_city_wait", None):
            self._city_wait["prayers"] = False
            self._maybe_finish_city()

    def _toggle_cal_rem_panel(self, force: bool | None = None, animate: bool = True) -> None:
        self._toggle_drawer("_cal_rem_open", "drawer_cal_rem_open", "cal_rem_drawer", "btn_cal_rem_toggle", force, animate)
        self._sync_cal_rem_badge()

    def _toggle_cal_occ_panel(self, force: bool | None = None, animate: bool = True) -> None:
        self._toggle_drawer("_cal_occ_open", "drawer_cal_occ_open", "cal_occ_drawer", "btn_cal_occ_toggle", force, animate)

    def _on_calendar_day_context(self, jy: int, jm: int, jd: int, global_pos) -> None:
        menu = QMenu(self)
        menu.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        menu.setFont(QFont(self.app.family, 10))
        is_dark = theme.qc(self.pal.bg_top).lightness() < 128
        act_new = menu.addAction(
            svg_qicon("plus", self.pal.accent, 18),
            f"افزودن یادآور برای {jalali.fa_num(jd)} {jalali.MONTHS[jm - 1]} {jalali.fa_num(jy)}",
        )
        act_new.triggered.connect(lambda: self._open_reminder_dialog(jy, jm, jd, None))

        rems = rem_mod.reminders_for_jalali_day(
            getattr(self.app, "reminders", []), jy, jm, jd, include_completed=False
        )
        if rems:
            menu.addSeparator()
            ic_pin = svg_qicon("sparkles", self.pal.accent, 18)
            ic_done = svg_qicon("done_circle", "#34D399" if is_dark else "#059669", 18)
            ic_del = svg_qicon("trash", "#F87171" if is_dark else "#DC2626", 18)
            for r in rems:
                cat_lbl = rem_mod.category_info(r.category)[0]
                t_str = f"{jalali.fa_num(r.hour, 2)}:{jalali.fa_num(r.minute, 2)}"
                act_edit = menu.addAction(
                    svg_qicon("sliders", self.pal.accent, 18),
                    f"ویرایش: {r.title} ({cat_lbl} · {t_str})",
                )
                act_edit.triggered.connect(lambda _c=False, item=r: self._open_reminder_dialog(jy, jm, jd, item))
                act_pin = menu.addAction(ic_pin, f"ویجت دسکتاپ: {r.title}")
                act_pin.triggered.connect(lambda _c=False, rid=r.id: self._pin_reminder_widget(rid))
                act_done = menu.addAction(ic_done, f"انجام شد: {r.title}")
                act_done.triggered.connect(lambda _c=False, rid=r.id: self.app.complete_reminder(rid))
                act_del = menu.addAction(ic_del, f"حذف: {r.title}")
                act_del.triggered.connect(lambda _c=False, rid=r.id: self.app.delete_reminder(rid))
        menu.exec(global_pos)

    def _on_add_reminder_for_selected_day(self) -> None:
        jy = self.calendar.year or self.app.snap.jy
        jm = self.calendar.month or self.app.snap.jm
        jd = self.calendar.grid.selected or self.app.snap.jd
        self._open_reminder_dialog(jy, jm, jd, None)

    def _on_edit_reminder_by_id(self, rem_id: str) -> None:
        rem = next((r for r in getattr(self.app, "reminders", []) if r.id == rem_id), None)
        if rem is not None:
            self._open_reminder_dialog(rem.jy, rem.jm, rem.jd, rem)

    def _open_reminder_dialog(self, jy: int, jm: int, jd: int, reminder=None) -> None:
        dlg = ReminderDialog(self.pal, self.app.family, jy, jm, jd, reminder=reminder, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            if dlg.deleted and reminder is not None:
                self.app.delete_reminder(reminder.id)
            elif dlg.result_reminder is not None:
                self.app.upsert_reminder(dlg.result_reminder)
                self._toggle_cal_rem_panel(True)

    def on_reminders_updated(self) -> None:
        items = getattr(self.app, "reminders", [])
        self.calendar.set_reminders(items)
        if hasattr(self, "upcoming_panel"):
            self.upcoming_panel.set_reminders(items)
        self._sync_cal_rem_badge()
        if hasattr(self, "board"):
            self.board.set_reminders(items)

    # ------------------------------------------------------------------ #
    #  designer handlers
    # ------------------------------------------------------------------ #
    def _on_layout_edited(self) -> None:
        self.app.set_layout(self.canvas.layout.to_json())

    def _on_selection(self, item) -> None:
        self._selected_item = item
        enabled = item is not None
        self.sl_item.setEnabled(enabled)
        if item is None:
            self.lb_item.setText("—")
            return
        self._loading = True
        self.sl_item.setValue(int(round(item.size)))
        self._loading = False
        self.lb_item.setText(jalali.fa_num(int(round(item.size))))

    def _on_add(self, index: int) -> None:
        kind = self.cb_add.itemData(index)
        self.cb_add.setCurrentIndex(0)
        if not kind:
            return
        self.canvas._push()
        lay = self.canvas.layout
        item = layout_mod.Item(kind, 8.0, 8.0, 32.0, 400, "")
        lay.items.append(item)
        lay_mod = layout_mod.fit_canvas(lay, self.app.snap, self.app.family, pad=10)
        self.canvas.set_layout(lay_mod, keep_history=True)
        self.canvas.set_selected(item)
        self.app.set_layout(lay_mod.to_json())

    def _on_delete(self) -> None:
        if self._selected_item is None:
            return
        lay = self.canvas.layout
        lay.items = [i for i in lay.items if i is not self._selected_item]
        self.canvas.set_selected(None)
        self.canvas.set_layout(lay)
        self.app.set_layout(lay.to_json())

    def _on_undo(self) -> None:
        self.canvas.undo()

    def _on_redo(self) -> None:
        self.canvas.redo()

    def _on_reset(self) -> None:
        self.canvas.reset()

    def _on_bold(self, checked: bool) -> None:
        if self._loading or self._selected_item is None:
            return
        self._selected_item.weight = 700 if checked else 400
        self.canvas.update()
        self.app.set_layout(self.canvas.layout.to_json())

    def _on_item_size(self, value: int) -> None:
        self.lb_item.setText(jalali.fa_num(value))
        if self._loading or self._selected_item is None:
            return
        self._selected_item.size = float(value)
        self.canvas.update()
        self.app.set_layout(self.canvas.layout.to_json())

    def _on_item_color(self) -> None:
        if self._selected_item is None:
            return
        current = QColor(self._selected_item.color or self.app.pal.text)
        color = QColorDialog.getColor(current, self, "رنگ این بخش")
        if not color.isValid():
            return
        self._selected_item.color = color.name()
        self.canvas.update()
        self.app.set_layout(self.canvas.layout.to_json())

    def _on_preset(self, index: int) -> None:
        if self._loading:
            return
        style_id = self.cb_preset.itemData(index)
        if style_id:
            self.app.apply_preset(style_id)
            self.canvas.set_layout(self.app.widget.layout)
            self._on_selection(None)

    # ------------------------------------------------------------------ #
    #  other handlers
    # ------------------------------------------------------------------ #
    def _on_theme(self, theme_id: str) -> None:
        self.app.set_theme(theme_id)
        for tid, sw in self._swatches.items():
            sw.set_selected(tid == theme_id)

    def _on_custom_color(self) -> None:
        current = QColor(self.app.cfg.get("custom_color", "#7DE3FF"))
        color = QColorDialog.getColor(current, self, "رنگ متن ویجت")
        if not color.isValid():
            return
        self.app.set_custom_color(color.name())
        self._swatches["custom"].set_color(color.name())
        for tid, sw in self._swatches.items():
            sw.set_selected(tid == "custom")

    def _on_opacity(self, value: int) -> None:
        self.lb_opacity.setText(f"{jalali.fa_num(value)}٪")
        if not self._loading:
            self.app.set_opacity(value)

    def _on_shadow(self, checked: bool) -> None:
        if not self._loading:
            self.app.set_shadow(checked)

    def _on_lock(self, checked: bool) -> None:
        if self._loading:
            return
        if checked:
            self.app.set_move_mode(False)
        self.app.set_locked(checked)

    def _on_z(self, mode: str) -> None:
        if not self._loading:
            self.app.set_z_mode(mode)

    def _on_layer(self, index: int) -> None:
        if self._loading:
            return
        mode = self.cb_layer.itemData(index)
        if mode:
            self.app.set_z_mode(mode)

    def _on_city(self, index: int) -> None:
        if self._loading:
            return
        city = self.cb_city.itemData(index)
        if not city or city == self.app.cfg.get("city"):
            return
        self._start_city_progress()
        self.app.set_city(city)

    def _start_city_progress(self) -> None:
        self._city_gen += 1
        gen = self._city_gen
        self._city_wait = {"prayers": True, "weather": True}
        if hasattr(self, "city_spinner"):
            self.city_spinner.show()
            self.city_spinner.start()
        if hasattr(self, "city_status"):
            self.city_status.setText("در حال به‌روزرسانی اوقات شرعی و آب‌وهوا…")
            self.city_status.show()
        QTimer.singleShot(15000, lambda: self._city_timeout(gen))

    def _maybe_finish_city(self) -> None:
        if not getattr(self, "_city_wait", None):
            return
        if any(self._city_wait.values()):
            return
        self._city_wait = {}
        if hasattr(self, "city_spinner"):
            self.city_spinner.stop()
            self.city_spinner.hide()
        if hasattr(self, "city_status"):
            self.city_status.hide()

    def _city_timeout(self, gen: int) -> None:
        if gen != getattr(self, "_city_gen", -1) or not getattr(self, "_city_wait", None):
            return
        self._city_wait = {}
        if hasattr(self, "city_spinner"):
            self.city_spinner.stop()
            self.city_spinner.hide()
        if hasattr(self, "city_status"):
            self.city_status.setText("به‌روزرسانی کامل نشد؛ با «به‌روزرسانی تقویم» دوباره تلاش کنید.")
            self.city_status.show()
            QTimer.singleShot(5000, self.city_status.hide)

    def _on_ui_theme(self, mode: str) -> None:
        if self._loading:
            return
        self.app.set_ui_theme(mode)

    def _on_autostart(self, checked: bool) -> None:
        if not self._loading:
            self.app.toggle_autostart(checked)

    def _on_refresh(self) -> None:
        self.spinner.start()
        self.btn_refresh.setEnabled(False)
        self.app.refresh_manual()
        QTimer.singleShot(150000, self._finish_refresh)

    def _finish_refresh(self) -> None:
        self.spinner.stop()
        self.btn_refresh.setEnabled(True)
        self._sync_data()

    # -- position ------------------------------------------------------
    def _on_position_spin(self) -> None:
        if self._loading:
            return
        self.app.move_widget(self.sp_x.value(), self.sp_y.value())
        self._sync_position()

    def _refresh_widget_list(self) -> None:
        self._loading = True
        try:
            self.cb_widget.clear()
            for index in range(len(self.app.widgets)):
                self.cb_widget.addItem(f"ویجت {jalali.fa_num(index + 1)}", index)
            if self._board_deselected:
                self.cb_widget.setCurrentIndex(-1)
            elif 0 <= self.app.active < len(self.app.widgets):
                self.cb_widget.setCurrentIndex(self.app.active)
            else:
                self.cb_widget.setCurrentIndex(-1)
        finally:
            self._loading = False
        self._update_inspector_visibility()

    def _on_clear_widgets(self) -> None:
        self.app.clear_widgets()
        self._refresh_widget_list()
        self.canvas.set_selected(None)
        self._sync_position()

    def _on_canvas_action(self, action: str) -> None:
        if action == "duplicate":
            self._on_add_widget()
        elif action == "delete":
            self._on_remove_widget()
        elif action == "reset":
            self._on_reset_widget()

    def _on_canvas_rotated(self, angle: int) -> None:
        self.app.set_rotation(angle)
        self._loading = True
        try:
            self.sp_rotate.setValue(angle % 360)
        finally:
            self._loading = False

    def _on_canvas_widget_moved(self, dx: int, dy: int) -> None:
        widget = self.app.widget
        if widget is None:
            return
        self.app.move_widget(widget.x() + dx, widget.y() + dy)
        self._sync_position()

    def _on_rotate(self, value: int) -> None:
        if self._loading:
            return
        if hasattr(self, "board") and 0 <= self.board.active < len(self.board.widgets):
            obj = self.board.widgets[self.board.active]
            angle = int(value) % 360
            size = obj.get("size") or (obj["rect"].width(), obj["rect"].height())
            bw, bh = rotated_bounds(size[0], size[1], angle)
            cs = QRectF(obj["rect"]).center()
            obj["rotation"] = angle
            obj["rect"] = QRectF(cs.x() - bw / 2.0, cs.y() - bh / 2.0, bw, bh)
            self.board._clamp(obj)
            self.board.changed.emit()
            self.board.update()
            return
        self.app.set_rotation(value)
        if hasattr(self, "canvas"):
            self.canvas.set_rotation(value)
        self._sync_position()

    def _on_reset_widget(self) -> None:
        if hasattr(self, "board") and 0 <= self.board.active < len(self.board.widgets):
            self.board.reset_widget(self.board.active)
            self._loading = True
            try:
                self.sp_rotate.setValue(0)
            finally:
                self._loading = False
            return
        self.app.reset_widget()
        self._loading = True
        try:
            self.sp_rotate.setValue(0)
        finally:
            self._loading = False
        self._sync_position()

    def _on_pick_widget(self, index: int) -> None:
        if self._loading or index < 0:
            return
        self._board_deselected = False
        self.app.select_widget(index)
        if hasattr(self, "board") and 0 <= index < len(self.board.widgets):
            self.board.select_widget(index)
        self._sync_position(refresh_board=False)

    def _on_pick_index(self, index: int) -> None:
        if index == self.app.active:
            return
        self.app.select_widget(index)
        self._refresh_widget_list()
        self._load_active_layout()
        self._sync_position()

    def _on_add_widget(self) -> None:
        self.board.add_widget()

    def _on_remove_widget(self) -> None:
        if 0 <= self.board.active < len(self.board.widgets):
            self.board.delete_widget(self.board.active)

    def _load_active_layout(self) -> None:
        widget = self.app.widget
        if widget is None or not hasattr(self, "canvas"):
            self._board_sync()
            return
        self._loading = True
        try:
            self.canvas.set_layout(Layout.from_json(widget.layout.to_json()))
            self.canvas.set_snapshot(self.app.snap)
            screen = self.app.app.primaryScreen()
            if screen is not None:
                others = [
                    other.geometry()
                    for index, other in enumerate(self.app.widgets)
                    if index != self.app.active and other.isVisible()
                ]
                self.canvas.set_scene(None, None, [])
        finally:
            self._loading = False

    def _on_map_moved(self, index: int, x: int, y: int) -> None:
        self.app.select_widget(index)
        self.app.move_widget(x, y)
        self._loading = True
        try:
            self.sp_x.setValue(x)
            self.sp_y.setValue(y)
        finally:
            self._loading = False
        self._sync_position()

    def _preset(self, key: str) -> None:
        self.app.place_preset(key)
        self._sync_position()

    def _on_save_position(self) -> None:
        self.app.save_position()
        self.btn_save_pos.setText("ذخیره شد ✓")
        QTimer.singleShot(1800, lambda: self.btn_save_pos.setText("ذخیره"))

    def _start_move_mode(self) -> None:
        self._loading = True
        self.cb_lock.setChecked(False)
        self._loading = False
        self.app.set_move_mode(True)
        self.hide()
        self.app.tray.showMessage(
            "جابه‌جایی ویجت",
            "ویجت را با ماوس بکشید. برای پایان، از تنظیمات «قفل» را بزنید.",
            QSystemTrayIcon.MessageIcon.Information,
            4000,
        )

    # -- frameless window resizing -------------------------------------
    def _edges_at(self, pos) -> Qt.Edge:
        if self.isMaximized() or self.isFullScreen():
            return Qt.Edge(0)
        corner = 14
        edge = 14
        w, h = self.width(), self.height()
        x, y = pos.x(), pos.y()

        near_left = x <= corner
        near_right = x >= w - corner
        near_top = y <= corner
        near_bottom = y >= h - corner

        # corners always resize in both directions
        if (near_left or near_right) and (near_top or near_bottom):
            edges = Qt.Edge(0)
            edges |= Qt.Edge.LeftEdge if near_left else Qt.Edge.RightEdge
            edges |= Qt.Edge.TopEdge if near_top else Qt.Edge.BottomEdge
            return edges

        edges = Qt.Edge(0)
        if x <= edge:
            edges |= Qt.Edge.LeftEdge
        elif x >= w - edge:
            edges |= Qt.Edge.RightEdge
        if y <= edge:
            edges |= Qt.Edge.TopEdge
        elif y >= h - edge:
            edges |= Qt.Edge.BottomEdge
        return edges

    def _cursor_for(self, edges: Qt.Edge):
        left = bool(edges & Qt.Edge.LeftEdge)
        right = bool(edges & Qt.Edge.RightEdge)
        top = bool(edges & Qt.Edge.TopEdge)
        bottom = bool(edges & Qt.Edge.BottomEdge)
        if (left and top) or (right and bottom):
            return Qt.CursorShape.SizeFDiagCursor
        if (right and top) or (left and bottom):
            return Qt.CursorShape.SizeBDiagCursor
        if left or right:
            return Qt.CursorShape.SizeHorCursor
        if top or bottom:
            return Qt.CursorShape.SizeVerCursor
        return None

    def _watch_cursor(self) -> None:
        if not self.isVisible() or self._manual_edges:
            return
        pos = self.mapFromGlobal(QCursor.pos())
        inside = self.rect().contains(pos)
        edges = self._edges_at(pos) if inside else Qt.Edge(0)
        cursor = self._cursor_for(edges) if edges else None
        if cursor is not None:
            self.setCursor(cursor)
        else:
            self.unsetCursor()

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._manual_edges and event.buttons() & Qt.MouseButton.LeftButton:
            self._resize_manually(event.globalPosition().toPoint())
            return
        edges = self._edges_at(event.position().toPoint())
        cursor = self._cursor_for(edges)
        if cursor is not None:
            self.setCursor(cursor)
        else:
            self.unsetCursor()
        super().mouseMoveEvent(event)

    def _resize_manually(self, global_pos) -> None:
        delta = global_pos - self._manual_origin
        geom = QRect(self._manual_geom)
        min_w, min_h = self.minimumWidth(), self.minimumHeight()
        if self._manual_edges & Qt.Edge.LeftEdge:
            left = geom.left() + delta.x()
            if geom.right() - left >= min_w:
                geom.setLeft(left)
        if self._manual_edges & Qt.Edge.RightEdge:
            geom.setRight(max(geom.left() + min_w - 1, geom.right() + delta.x()))
        if self._manual_edges & Qt.Edge.TopEdge:
            top = geom.top() + delta.y()
            if geom.bottom() - top >= min_h:
                geom.setTop(top)
        if self._manual_edges & Qt.Edge.BottomEdge:
            geom.setBottom(max(geom.top() + min_h - 1, geom.bottom() + delta.y()))
        self.setGeometry(geom)

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            edges = self._edges_at(event.position().toPoint())
            if edges:
                self.setCursor(self._cursor_for(edges) or Qt.CursorShape.ArrowCursor)
                started = False
                handle = self.windowHandle()
                if handle is not None:
                    try:
                        started = bool(handle.startSystemResize(edges))
                    except Exception:
                        started = False
                if not started:
                    self._manual_edges = edges
                    self._manual_origin = event.globalPosition().toPoint()
                    self._manual_geom = self.geometry()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):  # noqa: N802
        self._manual_edges = Qt.Edge(0)
        cursor = self._cursor_for(self._edges_at(event.position().toPoint()))
        if cursor is not None:
            self.setCursor(cursor)
        else:
            self.unsetCursor()
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event):  # noqa: N802
        self.unsetCursor()
        super().leaveEvent(event)

    def hideEvent(self, event):  # noqa: N802
        self.unsetCursor()
        try:
            from main import save_config

            if not (self.isMaximized() or self.isFullScreen()):
                self.app.cfg["win_w"] = self.width()
                self.app.cfg["win_h"] = self.height()
            save_config(self.app.cfg)
        except Exception:
            pass
        super().hideEvent(event)

    def paintEvent(self, event):  # noqa: N802
        """Soft ambient window shadow + refined architectural corner & edge resize grips."""
        if self.isMaximized() or self.isFullScreen():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()

        # Subtle multi-layer outer shadow
        p.setBrush(Qt.BrushStyle.NoBrush)
        for pad, alpha in ((12, 8), (10, 14), (8, 22), (6, 30)):
            p.setPen(QPen(QColor(0, 0, 0, alpha), 1.4))
            r = 16.0 + (14 - pad) * 0.5
            p.drawRoundedRect(QRectF(pad, pad, w - pad * 2, h - pad * 2), r, r)

        # Visible, refined resize handles (dim cleanly when window is inactive!)
        win_active = getattr(self, "_win_active", True)
        accent = theme.qc(self.pal.accent) if win_active else QColor(theme._mix(self.pal.bg_top, self.pal.muted, 0.55))
        rim = QColor(255, 255, 255, 195 if win_active else 85)
        handle_pen = QPen(accent, 2.2)
        handle_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        handle_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

        if win_active:
            root_bd = QColor(accent.red(), accent.green(), accent.blue(), 125)
            p.setPen(QPen(root_bd, 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(14.0, 14.0, w - 28.0, h - 28.0), 16.0, 16.0)

        # 4 subtle L-shaped corner resize brackets + center tactile dots
        for cx, cy, sx, sy in (
            (8.0, 8.0, 1, 1),
            (w - 8.0, 8.0, -1, 1),
            (8.0, h - 8.0, 1, -1),
            (w - 8.0, h - 8.0, -1, -1),
        ):
            p.setPen(QPen(QColor(0, 0, 0, 90), 3.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPolyline([QPointF(cx + sx * 9, cy), QPointF(cx, cy), QPointF(cx, cy + sy * 9)])
            p.setPen(handle_pen)
            p.drawPolyline([QPointF(cx + sx * 9, cy), QPointF(cx, cy), QPointF(cx, cy + sy * 9)])
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(rim)
            p.drawEllipse(QPointF(cx, cy), 1.8, 1.8)

        # Left & Right center capsule resize grips + Bottom edge grip
        for gx, gy, gw, gh in (
            (5.5, h / 2.0 - 15.0, 4.0, 30.0),
            (w - 9.5, h / 2.0 - 15.0, 4.0, 30.0),
            (w / 2.0 - 18.0, h - 9.5, 36.0, 4.0),
        ):
            p.setPen(QPen(QColor(0, 0, 0, 80), 1.0))
            p.setBrush(accent)
            p.drawRoundedRect(QRectF(gx, gy, gw, gh), 2.0, 2.0)
        p.end()

    def _apply_root_chrome(self) -> None:
        maximized = self.isMaximized() or self.isFullScreen()
        if hasattr(self, "_outer_layout"):
            m = 0 if maximized else 14
            self._outer_layout.setContentsMargins(m, m, m, m)
        if hasattr(self, "_root"):
            if maximized:
                self._root.setStyleSheet("QWidget#SettingsRoot { border-radius: 0px; border: 0px; }")
            elif getattr(self, "_win_active", True):
                self._root.setStyleSheet("")
            else:
                self._root.setStyleSheet("QWidget#SettingsRoot { border: 1px solid rgba(128,128,128,36); }")
        if hasattr(self, "title_bar"):
            self.title_bar.sync_maximized()
            self.title_bar.update()
        self.update()

    def _toggle_maximized(self) -> None:
        if self.isMaximized() or self.isFullScreen():
            self.showNormal()
        else:
            self.showMaximized()
        self._apply_root_chrome()

    def changeEvent(self, event):  # noqa: N802
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self._apply_root_chrome()
        elif event.type() == QEvent.Type.ActivationChange:
            self._sync_win_active()

    def _sync_win_active(self, forced: bool | None = None) -> None:
        active = bool(self.isActiveWindow()) if forced is None else bool(forced)
        self._win_active = active
        if hasattr(self, "title_bar"):
            self.title_bar.set_active_state(active)
        self._apply_root_chrome()

    def show_centered(self) -> None:
        self.refresh()
        if self.isMaximized() or self.isFullScreen():
            self.showNormal()
        width = int(self.app.cfg.get("win_w") or 1080)
        height = int(self.app.cfg.get("win_h") or 820)
        self.resize(max(860, width), max(660, height))
        screen = self.app.app.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            self.move(avail.center().x() - self.width() // 2,
                      avail.center().y() - self.height() // 2)
        self._apply_root_chrome()
        self.show()
        self.raise_()
        self.activateWindow()

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        try:
            if not (self.isMaximized() or self.isFullScreen()):
                self.app.cfg["win_w"] = self.width()
                self.app.cfg["win_h"] = self.height()
        except Exception:
            pass

    def keyPressEvent(self, event):  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(event)
