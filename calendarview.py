"""Reusable Jalali month view: a grid that fills its container + occasions."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from uikit import ChipButton, GButton
from PySide6.QtWidgets import (
    QSizePolicy,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

import datetime as _dt
import html

import datasource
import hijri
import jalali
import reminders as rem_mod
import textfix
import theme
import worlddays

_GREG_MONTHS_EN = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)

GAP = 4.0
HEADER_H = 22.0

RELIGIOUS = (
    "محرم", "صفر", "ربیع", "جمادی", "رجب", "شعبان", "رمضان", "شوال",
    "ذی‌القعده", "ذی‌الحجه", "عاشورا", "تاسوعا", "اربعین", "غدیر", "مبعث",
    "معراج", "بعثت", "ولادت", "شهادت", "امام", "حضرت", "اهل بیت", "قربان",
    "فطر", "قدر", "زیارت", "مسجد", "قرآن",
)


INTL_HINTS = (
    "روز جهانی", "روز بین‌المللی", "هفتهٔ جهانی", "world ", "international ",
    "سازمان ملل", "یونسکو", "سازمان جهانی",
)

IRAN_HINTS = (
    "ایران", "ایرانی", "تهران", "بزرگداشت", "جشن", "سوگ", "انقلاب", "دفاع مقدس",
    "مجلس", "قاجار", "صفوی", "هخامنشی", "ساسانی", "شاعر", "ادبیات فارسی",
)

WORLD_EVENT_HINTS = (
    "زادروز", "درگذشت", "تأسیس", "تاسیس", "سقوط", "آغاز", "پایان", "امضا",
    "کشف", "اختراع", "افتتاح", "بنیان", "نخستین",
)


def classify(text: str, international: set[str]) -> str:
    stripped = text.strip()
    if stripped in international:
        return "intl"
    if any(word in stripped for word in RELIGIOUS):
        return "religious"
    lowered = stripped.lower()
    if any(hint in lowered for hint in INTL_HINTS):
        return "intl"
    if any(word in stripped for word in IRAN_HINTS):
        return "national"
    if any(word in stripped for word in WORLD_EVENT_HINTS):
        return "world"
    return "national"


class MonthGrid(QWidget):
    day_selected = Signal(int)
    day_context_requested = Signal(int, object)

    def __init__(self, family: str, pal: theme.Palette, parent=None, show_event_dots: bool = True):
        super().__init__(parent)
        self.family = family
        self.pal = pal
        self.show_event_dots = show_event_dots
        self.year = 0
        self.month = 0
        self.snap = None
        self.selected = 0
        self.hover = 0
        self.events: dict = {}
        self.holidays: set = set()
        self.reminders: dict = {}
        self.current_month = True
        self._cell = 34.0
        self.setMouseTracking(True)
        self.setMinimumHeight(160)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def set_month(self, snap, year: int, month: int, events=None, holidays=None, reminders=None) -> None:
        self.snap = snap
        self.year = year
        self.month = month
        self.events = events or {}
        self.holidays = set(holidays or [])
        self.reminders = reminders or {}
        self.current_month = bool(snap) and (year, month) == (snap.jy, snap.jm)
        self._relayout()

    def _rows(self) -> int:
        return len(jalali.month_grid(self.year, self.month)) if self.year else 6

    def _relayout(self) -> None:
        rows = max(1, self._rows())
        avail_w = max(140.0, self.width() - 6.0)
        avail_h = max(120.0, self.height() - HEADER_H - 6.0)
        cell_w = (avail_w - GAP * 6) / 7.0
        cell_h = (avail_h - GAP * (rows - 1)) / rows
        self._cell = max(18.0, min(cell_w, cell_h, 78.0))
        self.update()

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self._relayout()

    def _cell_rect(self, row: int, col: int) -> QRectF:
        block = 7 * (self._cell + GAP) - GAP
        left = (self.width() - block) / 2
        rows = max(1, self._rows())
        block_h = rows * (self._cell + GAP) - GAP
        top = HEADER_H + max(0.0, (self.height() - HEADER_H - block_h) / 2)
        x = left + (6 - col) * (self._cell + GAP)
        y = top + row * (self._cell + GAP)
        return QRectF(x, y, self._cell, self._cell)

    def _hit(self, pos) -> tuple[int, int]:
        for r in range(self._rows()):
            for c in range(7):
                if self._cell_rect(r, c).contains(pos):
                    return r, c
        return -1, -1

    def paintEvent(self, event):  # noqa: N802
        pal = self.pal
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        if not self.year:
            p.end()
            return

        is_dark = pal.bg_top.startswith(("#1", "#0"))
        f = QFont(self.family)
        use_full_names = self._cell >= 46.0
        f.setPixelSize(11 if use_full_names else 11)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        wd_labels = jalali.WEEKDAYS if use_full_names else jalali.WEEKDAYS_SHORT
        for i, name in enumerate(wd_labels):
            cell = self._cell_rect(0, i)
            rect = QRectF(cell.x() - 4.0, 0, cell.width() + 8.0, HEADER_H)
            p.setPen(theme.qc(pal.holiday) if i == 6 else theme.qc(pal.muted))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, name)

        # Subtle separator under weekday labels
        left_line = self._cell_rect(0, 6).left()
        right_line = self._cell_rect(0, 0).right()
        p.setPen(QPen(QColor(255, 255, 255, 22 if is_dark else 0) if is_dark else QColor(15, 23, 42, 22), 1.0))
        p.drawLine(QPointF(left_line, HEADER_H + 1.0), QPointF(right_line, HEADER_H + 1.0))

        grid = jalali.month_grid(self.year, self.month)
        today = (self.snap.jy, self.snap.jm, self.snap.jd) if self.snap else (0, 0, 0)
        same_month = self.current_month
        holidays = self.holidays
        event_days = {int(k) for k in (self.events or {})}
        sel_day = self.selected

        for r, week in enumerate(grid):
            for c, day in enumerate(week):
                if day is None:
                    continue
                rect = self._cell_rect(r, c)
                is_today = (self.year, self.month, day) == today
                is_selected = day == sel_day
                is_holiday = day in holidays or jalali.is_friday(self.year, self.month, day)

                rad = min(rect.width(), rect.height()) * 0.42
                center = rect.center()
                if is_selected:
                    fill_col = theme.qc(pal.holiday if is_holiday else pal.accent)
                    if is_today:
                        glow = QColor(fill_col)
                        glow.setAlpha(68)
                        p.setPen(Qt.PenStyle.NoPen)
                        p.setBrush(glow)
                        p.drawEllipse(center, rad + 3.0, rad + 3.0)
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(fill_col)
                    p.drawEllipse(center, rad, rad)
                elif is_today:
                    p.setPen(QPen(theme.qc(pal.accent), 1.8))
                    p.setBrush(theme.qc(pal.accent, 34))
                    p.drawEllipse(center, rad, rad)
                elif day == self.hover:
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(theme.qc(pal.hover))
                    p.drawEllipse(center, rad, rad)

                f = QFont(self.family)
                f.setPixelSize(max(10, int(self._cell * 0.40)))
                f.setWeight(QFont.Weight.Bold if (is_today or is_selected) else QFont.Weight.Medium)
                p.setFont(f)
                if is_selected:
                    fg_sel = QColor("#FFFFFF") if is_holiday else theme.qc(pal.today_text)
                    p.setPen(fg_sel)
                elif is_today:
                    p.setPen(theme.qc(pal.accent))
                elif is_holiday:
                    p.setPen(theme.qc(pal.holiday, 255 if same_month else 175))
                else:
                    p.setPen(theme.qc(pal.text, 255 if same_month else 175))
                p.drawText(rect, Qt.AlignmentFlag.AlignCenter, jalali.fa_num(day))

                if self.show_event_dots and day in event_days and not is_selected:
                    dot = QColor(theme.qc(pal.holiday if is_holiday else pal.accent))
                    dot.setAlpha(200)
                    p.setBrush(dot)
                    p.setPen(Qt.PenStyle.NoPen)
                    p.drawEllipse(QPointF(center.x(), center.y() + rad - 2.2), 1.7, 1.7)

                day_rems = (self.reminders or {}).get(day) or []
                if day_rems:
                    cnt = len(day_rems)
                    badge_r = max(7.4, min(10.0, self._cell * 0.22))
                    bx = max(badge_r + 1.0, center.x() - rad * 0.78)
                    by = max(badge_r + 1.0, center.y() - rad * 0.78)
                    b_center = QPointF(bx, by)
                    ac_col = theme.qc(pal.accent)
                    if is_selected:
                        # On selected circle (filled with accent/holiday), invert badge for crystal readability
                        b_fill = theme.qc(pal.bg_top)
                        b_rim = theme.qc(pal.holiday if is_holiday else pal.accent)
                        fg_cnt = theme.qc(pal.text)
                    else:
                        b_fill = ac_col
                        b_rim = theme.qc(pal.bg_bottom)
                        lum = 0.299 * b_fill.red() + 0.587 * b_fill.green() + 0.114 * b_fill.blue()
                        fg_cnt = QColor("#0B1117") if lum > 148 else QColor("#FFFFFF")
                    p.setPen(QPen(b_rim, 1.8))
                    p.setBrush(b_fill)
                    p.drawEllipse(b_center, badge_r, badge_r)

                    bf = QFont(self.family)
                    bf.setPixelSize(max(10, int(round(badge_r * 1.24))))
                    bf.setWeight(QFont.Weight.Bold)
                    p.setFont(bf)
                    p.setPen(fg_cnt)
                    cnt_txt = "۹+" if cnt > 9 else jalali.fa_num(cnt)
                    b_rect = QRectF(bx - badge_r, by - badge_r - 0.5, badge_r * 2.0, badge_r * 2.0)
                    p.drawText(b_rect, Qt.AlignmentFlag.AlignCenter, cnt_txt)
        p.end()

    def mouseMoveEvent(self, event):  # noqa: N802
        r, c = self._hit(event.position())
        day = 0
        if r >= 0:
            day = jalali.month_grid(self.year, self.month)[r][c] or 0
        if day != self.hover:
            self.hover = day
            self.setCursor(Qt.CursorShape.PointingHandCursor if day else Qt.CursorShape.ArrowCursor)
            self.update()

    def mousePressEvent(self, event):  # noqa: N802
        r, c = self._hit(event.position())
        if r >= 0:
            day = jalali.month_grid(self.year, self.month)[r][c]
            if day:
                self.selected = day
                self.update()
                self.day_selected.emit(day)
                if event.button() == Qt.MouseButton.RightButton:
                    self.day_context_requested.emit(day, event.globalPosition().toPoint())


class OccasionList(QWidget):
    """Column-flowed occasion list with no visible scrollbar."""

    def __init__(self, family: str, pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.family = family
        self.pal = pal
        self.blocks: list[tuple[str, str, list[str]]] = []
        self._overflow_map: dict[str, list[str]] = {}
        self.message = "مناسبت خاصی ثبت نشده"
        self._offset = 0
        self._content_h = 0
        self._hit_items: list[tuple[QRectF, str, bool]] = []
        self.setMouseTracking(True)
        self.setMinimumHeight(120)

    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def set_blocks(self, blocks, overflow_map: dict[str, list[str]] | None = None) -> None:
        self.blocks = blocks
        self._overflow_map = dict(overflow_map or {})
        self.message = "مناسبت خاصی ثبت نشده"
        self._offset = 0
        self.update()

    def set_message(self, text: str) -> None:
        self.blocks = []
        self._overflow_map = {}
        self.message = text
        self._offset = 0
        self.update()

    def _layout_columns(self):
        """Return (columns, content_height) as lists of draw ops."""
        title_font = QFont(self.family)
        title_font.setPixelSize(13)
        title_font.setWeight(QFont.Weight.DemiBold)
        body_font = QFont(self.family)
        body_font.setPixelSize(14)

        from PySide6.QtGui import QFontMetricsF

        title_h = QFontMetricsF(title_font).height() + 10
        body_h = QFontMetricsF(body_font).height() + 7

        gap = 16
        cols = max(1, int((self.width() + gap) // 250))
        col_w = (self.width() - gap * (cols - 1)) / cols

        ops: list[list[tuple]] = [[] for _ in range(cols)]
        heights = [0.0] * cols
        current = 0
        for title, color, items in self.blocks:
            need = title_h + body_h * len(items) + 12
            if heights[current] > 0 and heights[current] + need > self.height() and current < cols - 1:
                current += 1
            ops[current].append(("title", title, color, heights[current]))
            heights[current] += title_h
            for item in items:
                ops[current].append(("item", item, color, heights[current]))
                heights[current] += body_h
            heights[current] += 12
        return ops, col_w, max(heights) if heights else 0, title_font, body_font

    def paintEvent(self, event):  # noqa: N802
        pal = self.pal
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        if not self.blocks:
            self._hit_items = []
            p.setPen(theme.qc(pal.muted))
            f = QFont(self.family)
            f.setPixelSize(13)
            p.setFont(f)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.message)
            p.end()
            return

        ops, col_w, content_h, title_font, body_font = self._layout_columns()
        self._content_h = content_h
        overflow = self._content_h > self.height() + 2
        self._hit_items = []
        p.translate(0, -self._offset)

        from PySide6.QtGui import QFontMetricsF

        for index, column in enumerate(ops):
            x = self.width() - (index + 1) * col_w - index * 16
            for kind, text, color, y in column:
                if kind == "title":
                    p.setFont(title_font)
                    p.setPen(theme.qc(color))
                    p.drawText(QRectF(x, y, col_w - 8, 26),
                               Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute, text)
                else:
                    p.setFont(body_font)
                    p.setPen(theme.qc(pal.text))
                    metrics = QFontMetricsF(body_font)
                    prefix = "• "
                    avail_w = max(40.0, col_w - 14.0 - metrics.horizontalAdvance(prefix))
                    line = metrics.elidedText(text, Qt.TextElideMode.ElideRight, avail_w)
                    was_clipped = (line != text) or (metrics.horizontalAdvance(text) > avail_w - 2.0)
                    rect_item = QRectF(x, y, col_w - 8, 26)
                    p.drawText(rect_item,
                               Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
                               prefix + line)
                    self._hit_items.append((QRectF(x, y - self._offset, col_w - 8, 26), text, was_clipped))
        if overflow:
            fade = QRectF(0, self.height() - 16, self.width(), 16)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(theme.qc(pal.bg_bottom, 190))
            p.drawRect(fade)
            p.setPen(theme.qc(pal.muted))
            p.setFont(body_font)
            p.drawText(fade, Qt.AlignmentFlag.AlignCenter, "⌄")
        p.end()

    def wheelEvent(self, event):  # noqa: N802
        max_offset = max(0.0, self._content_h - self.height() + 8)
        if max_offset <= 0:
            return
        step = 30 if event.angleDelta().y() < 0 else -30
        self._offset = max(0, min(max_offset, self._offset + step))
        self.update()

    def event(self, ev):  # noqa: N802
        if ev.type() == QEvent.Type.ToolTip:
            pos = ev.pos()
            for rect, text, was_clipped in self._hit_items:
                if rect.contains(pos):
                    extra_list = self._overflow_map.get(text)
                    en = worlddays.english_title(text)
                    parts: list[str] = []
                    if extra_list:
                        parts = [f"• {html.escape(item)}" for item in extra_list]
                    elif was_clipped:
                        parts.append(html.escape(text))
                        if en:
                            parts.append(f"<span style='opacity:0.78'>{html.escape(en)}</span>")
                    elif en:
                        parts.append(html.escape(en))
                    if parts:
                        tip_html = (
                            "<div dir='rtl' style='max-width:340px; text-align:right;'>"
                            + "<br>".join(parts)
                            + "</div>"
                        )
                        QToolTip.showText(ev.globalPos(), tip_html, self, rect.toRect())
                    else:
                        QToolTip.hideText()
                    return True
            QToolTip.hideText()
        return super().event(ev)


class PickerPopup(QWidget):
    """Compact, modern list popup used for the month / year chips."""

    picked = Signal(int)

    def __init__(self, values, labels, current, pal: theme.Palette, width: int = 168,
                 footer: str = "", row_height: int = 32):
        super().__init__(None)
        self.pal = pal
        self.setWindowFlags(
            Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)

        self.list = QListWidget()
        self.list.setFrameShape(QFrame.Shape.NoFrame)
        self.list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setFixedWidth(width)
        self.list.setStyleSheet(
            f"""
            QListWidget {{
                background: {pal.bg_top};
                color: {pal.text};
                border: 1px solid {pal.border};
                border-radius: 10px;
                padding: 4px;
                font-size: 13px;
                outline: none;
            }}
            QListWidget::item {{
                padding: 7px 10px;
                border-radius: 7px;
                margin: 1px 2px;
            }}
            QListWidget::item:hover {{ background: {pal.hover}; }}
            QListWidget::item:selected {{
                background: {pal.accent};
                color: {pal.today_text};
                font-weight: 600;
            }}
            QScrollBar:vertical {{ width: 7px; background: transparent; }}
            QScrollBar::handle:vertical {{ background: {pal.border}; border-radius: 3px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
            """
        )
        for value, label in zip(values, labels):
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, value)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.list.addItem(item)
            if value == current:
                self.list.setCurrentItem(item)
        self.list.itemClicked.connect(self._pick)
        self.list.setFixedHeight(min(430, max(150, len(values) * row_height + 12)))
        lay.addWidget(self.list)

        self.footer_clicked = False
        if footer:
            button = GButton(footer, "today", accent=True)
            button.setFixedHeight(30)
            button.clicked.connect(self._footer)
            lay.addWidget(button)
            self.footer_clicked = True
        self.resize(width + 16, self.list.height() + (46 if footer else 16))

    def _footer(self) -> None:
        self.picked.emit(-1)
        self.close()

    def _pick(self, item) -> None:
        self.picked.emit(int(item.data(Qt.ItemDataRole.UserRole)))
        self.close()

    def popup_at(self, global_pos) -> None:
        self.move(global_pos)
        self.show()


class DayHeroBanner(QWidget):
    """Artistic triple-calendar header (Weekday + Hijri | Day Medallion | Month + Gregorian)."""

    def __init__(self, family: str, pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.family = family
        self.pal = pal
        self.jy = 0
        self.jm = 0
        self.jd = 0
        self.is_holiday = False
        self.setFixedHeight(80)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def set_date(self, jy: int, jm: int, jd: int, is_holiday: bool = False) -> None:
        self.jy, self.jm, self.jd = jy, jm, jd
        self.is_holiday = is_holiday
        self.update()

    def paintEvent(self, event):  # noqa: N802
        if not (self.jy and self.jm and self.jd):
            return
        pal = self.pal
        is_dark = pal.bg_top.startswith(("#1", "#0"))
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        p.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        # Subtle glass card backdrop matching active UI theme
        card_r = QRectF(1.0, 2.0, self.width() - 2.0, self.height() - 4.0)
        bg = QLinearGradient(card_r.topRight(), card_r.bottomLeft())
        c_top = QColor(pal.header_b) if is_dark else QColor(theme._mix(pal.bg_top, pal.accent, 0.08))
        c_bot = QColor(pal.bg_top) if is_dark else QColor(theme._mix(pal.bg_bottom, pal.accent, 0.04))
        c_top.setAlpha(155 if is_dark else 235)
        c_bot.setAlpha(185 if is_dark else 235)
        bg.setColorAt(0.0, c_top)
        bg.setColorAt(1.0, c_bot)
        p.setBrush(bg)
        p.setPen(QPen(theme.qc(pal.border), 1.0))
        p.drawRoundedRect(card_r, 14, 14)

        gy, gm, gd = jalali.jalali_to_gregorian(self.jy, self.jm, self.jd)
        ht = hijri.from_gregorian(gy, gm, gd)
        wd_name = "\u200f" + jalali.WEEKDAYS[jalali.weekday_index(self.jy, self.jm, self.jd)]
        hijri_str = (
            f"\u200f{jalali.fa_num(ht[2])} \u200f{hijri.HIJRI_MONTHS[ht[1] - 1]} \u200f{jalali.fa_num(ht[0])}"
            if ht
            else "—"
        )
        month_yr_str = f"\u200f{jalali.MONTHS[self.jm - 1]} \u200f{jalali.fa_num(self.jy)}"
        greg_str = f"\u200e{gd} {_GREG_MONTHS_EN[gm - 1]} {gy}"

        # Center circular medallion (matching reference aesthetic)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        radius = 31.5
        med_rect = QRectF(cx - radius, cy - radius, radius * 2.0, radius * 2.0)

        p.save()
        clip = QPainterPath()
        clip.addEllipse(med_rect)
        p.setClipPath(clip)

        # Pastel sky/sunset gradient inside circle
        sky = QLinearGradient(med_rect.topLeft(), med_rect.bottomRight())
        sky.setColorAt(0.0, QColor("#7EB8DA"))
        sky.setColorAt(0.52, QColor("#D5C3DE"))
        sky.setColorAt(1.0, QColor("#F3C5BA"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(sky)
        p.drawRect(med_rect)

        # Glowing warm sun disc + soft horizon hills
        p.setBrush(QColor("#FDE047"))
        p.drawEllipse(QPointF(cx + 16, cy - 16), 7.5, 7.5)
        p.setBrush(QColor(175, 196, 224, 150))
        p.drawEllipse(QPointF(cx - 10, cy + 28), 32, 18)
        p.setBrush(QColor(218, 224, 240, 175))
        p.drawEllipse(QPointF(cx + 14, cy + 31), 28, 17)

        # Delicate cherry-blossom twig ornament on bottom-left of circle
        twig = QPen(QColor(82, 54, 48, 190), 1.4)
        twig.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(twig)
        p.drawLine(QPointF(cx - 32, cy + 12), QPointF(cx - 6, cy + 22))
        p.setPen(Qt.PenStyle.NoPen)
        for bx, by, br, bcol in (
            (cx - 16, cy + 16, 4.2, "#F472B6"),
            (cx - 10, cy + 21, 3.6, "#EC4899"),
            (cx - 21, cy + 20, 3.2, "#F9A8D4"),
        ):
            p.setBrush(QColor(bcol))
            p.drawEllipse(QPointF(bx, by), br, br)

        # Bold Day Numeral in the medallion center
        df = QFont(self.family)
        df.setPixelSize(26)
        df.setWeight(QFont.Weight.Bold)
        p.setFont(df)
        p.setPen(QColor("#141923"))
        p.drawText(med_rect, Qt.AlignmentFlag.AlignCenter, jalali.fa_num(self.jd))
        p.restore()

        # Subtle luminous medallion border ring
        ring_col = theme.qc(pal.holiday if self.is_holiday else pal.accent)
        ring_col.setAlpha(180)
        p.setPen(QPen(ring_col, 1.8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(med_rect)

        # Right side text (Weekday + Hijri lunar date) & Left side text (Month/Year + Gregorian)
        side_w = max(80.0, cx - radius - 22.0)
        right_rect_top = QRectF(cx + radius + 8.0, 12.0, side_w, 28.0)
        right_rect_sub = QRectF(cx + radius + 8.0, 40.0, side_w, 24.0)
        left_rect_top = QRectF(14.0, 12.0, side_w, 28.0)
        left_rect_sub = QRectF(14.0, 40.0, side_w, 24.0)

        tf = QFont(self.family)
        tf.setPixelSize(16)
        tf.setWeight(QFont.Weight.Bold)
        sf = QFont(self.family)
        sf.setPixelSize(12)
        sf.setWeight(QFont.Weight.Medium)

        p.setFont(tf)
        p.setPen(theme.qc(pal.holiday if self.is_holiday else pal.text))
        p.drawText(
            right_rect_top,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            wd_name,
        )
        p.setPen(theme.qc(pal.text))
        p.drawText(
            left_rect_top,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            month_yr_str,
        )

        p.setFont(sf)
        p.setPen(theme.qc(pal.muted))
        p.drawText(
            right_rect_sub,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            hijri_str,
        )
        p.drawText(
            left_rect_sub,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            greg_str,
        )
        p.end()


class CalendarView(QWidget):
    day_context_requested = Signal(int, int, int, object)

    def __init__(self, snap, family: str, pal: theme.Palette, with_occasions: bool = True,
                 with_event_dots: bool = True, parent=None):
        super().__init__(parent)
        self.snap = snap
        self.family = family
        self.pal = pal
        self.year, self.month = snap.jy, snap.jm
        self._cache: dict = {}
        self._pending: set = set()
        self.provider = None
        self._reminders: list = []
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(6)
        self.btn_prev = GButton("قبل", "right")
        self.btn_next = GButton("بعد", "left")
        for btn in (self.btn_prev, self.btn_next):
            btn.setFixedSize(64, 30)
            btn.set_palette_theme(pal)
        self.btn_prev.clicked.connect(lambda: self.shift(-1))
        self.btn_next.clicked.connect(lambda: self.shift(1))

        self.btn_month = ChipButton("")
        self.btn_year = ChipButton("")
        for chip in (self.btn_month, self.btn_year):
            chip.setFixedHeight(30)
            chip.set_palette_theme(pal)
        self.btn_month.setMinimumWidth(78)
        self.btn_year.setMinimumWidth(70)
        self.btn_month.clicked.connect(self._pick_month)
        self.btn_year.clicked.connect(self._pick_year)

        self.btn_today = GButton("", "today")
        self.btn_today.setFixedSize(32, 30)
        self.btn_today.setToolTip("برگشت به ماه جاری")
        self.btn_today.set_palette_theme(pal)
        self.btn_today.clicked.connect(self.go_today)

        header.addWidget(self.btn_prev)
        header.addWidget(self.btn_today)
        header.addStretch(1)
        header.addWidget(self.btn_month)
        header.addWidget(self.btn_year)
        header.addStretch(1)
        self.tools = QHBoxLayout()
        self.tools.setSpacing(6)
        header.addLayout(self.tools)
        header.addWidget(self.btn_next)
        lay.addLayout(header)
        lay.addSpacing(4)

        self.hero = DayHeroBanner(family, pal)
        lay.addWidget(self.hero)
        lay.addSpacing(4)

        self.grid = MonthGrid(family, pal, show_event_dots=with_event_dots)
        self.grid.day_selected.connect(lambda _d: self._sync_texts())
        self.grid.day_context_requested.connect(
            lambda d, pos: self.day_context_requested.emit(self.year, self.month, d, pos)
        )
        lay.addWidget(self.grid, 3)

        self.lb_day = QLabel("")
        day_font = QFont(family)
        day_font.setPixelSize(12)
        day_font.setWeight(QFont.Weight.Medium)
        self.lb_day.setFont(day_font)

        self.lb_events = OccasionList(family, pal)

        self.lb_day.hide()
        if with_occasions:
            lay.addWidget(self.lb_events, 1)

        self.grid.selected = snap.jd
        self._apply_month()

    def set_compact(self, compact: bool) -> None:
        """Fit the header into the narrow tray month popup."""
        self.btn_today.setVisible(not compact)
        self.btn_year.setVisible(not compact)
        for btn, text in ((self.btn_prev, "قبل"), (self.btn_next, "بعد")):
            btn.setText("" if compact else text)
            btn.setFixedWidth(38 if compact else 72)
        if compact:
            self.btn_prev.setToolTip("ماه قبل")
            self.btn_next.setToolTip("ماه بعد")


    # ------------------------------------------------------------------ #
    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.hero.set_palette(pal)
        self.grid.set_palette(pal)
        self.lb_events.set_palette(pal)
        for btn in (self.btn_prev, self.btn_next, self.btn_today, self.btn_month, self.btn_year):
            if hasattr(btn, "set_palette_theme"):
                btn.set_palette_theme(pal)
        self._sync_texts()

    def set_reminders(self, items: list) -> None:
        self._reminders = list(items or [])
        self._apply_month()

    def set_event_provider(self, provider) -> None:
        """provider(year, month, callback) -> callback(events_dict, holidays_set)"""
        self.provider = provider

    def _month_data(self, year: int, month: int):
        key = (year, month)
        if key == (self.snap.jy, self.snap.jm):
            base = dict(self.snap.month_events or {})
            days = jalali.month_length(year, month)
            for d in range(1, days + 1):
                gy, gm, gd = jalali.jalali_to_gregorian(year, month, d)
                cur = [x for x in (base.get(str(d)) or []) if worlddays.is_appropriate(x)]
                seen = {worlddays.normalize_key(x) for x in cur}
                datasource._apply_iran_lunar_extras(cur, seen, gy, gm, gd)
                for wt in worlddays.for_date(_dt.date(gy, gm, gd)):
                    k = worlddays.normalize_key(wt)
                    if k and k not in seen:
                        seen.add(k)
                        cur.append(wt)
                if cur:
                    base[str(d)] = cur
            return base, set(self.snap.month_holidays)
        if key in self._cache:
            return self._cache[key]
        if self.provider is not None and key not in self._pending:
            self._pending.add(key)
            self.provider(year, month, lambda data, y=year, m=month: self._on_month_data(y, m, data))
        return None

    def _on_month_data(self, year: int, month: int, data) -> None:
        self._pending.discard((year, month))
        events, holidays = data if isinstance(data, tuple) else (data or {}, set())
        self._cache[(year, month)] = (events or {}, set(holidays or []))
        if (year, month) == (self.year, self.month):
            self._apply_month()

    def _apply_month(self) -> None:
        data = self._month_data(self.year, self.month)
        if data is None:
            # the provider may have answered synchronously
            data = self._month_data(self.year, self.month)
        events, holidays = data if data else ({}, set())
        rem_map = rem_mod.reminders_in_jalali_month(
            self._reminders, self.year, self.month, include_completed=False
        )
        self.grid.set_month(self.snap, self.year, self.month, events, holidays, reminders=rem_map)
        self._sync_texts()

    def set_snapshot(self, snap) -> None:
        same = (snap.jy, snap.jm) == (self.snap.jy, self.snap.jm)
        self._cache.clear()
        self.snap = snap
        if not same:
            self.year, self.month = snap.jy, snap.jm
            self.grid.selected = snap.jd
        self._apply_month()

    def shift(self, delta: int) -> None:
        m, y = self.month + delta, self.year
        if m < 1:
            m, y = 12, y - 1
        elif m > 12:
            m, y = 1, y + 1
        self.month, self.year = m, y
        self.grid.selected = self.snap.jd if (y, m) == (self.snap.jy, self.snap.jm) else 1
        self._apply_month()

    # ------------------------------------------------------------------ #
    def _pick_month(self) -> None:
        values = list(range(1, 13))
        labels = [jalali.MONTHS[m - 1] for m in values]
        popup = PickerPopup(values, labels, self.month, self.pal, width=150)
        self._picker = popup
        popup.picked.connect(self._goto_month)
        popup.popup_at(self.btn_month.mapToGlobal(self.btn_month.rect().bottomLeft()))

    def _pick_year(self) -> None:
        values = list(range(1300, 1601))
        labels = [jalali.fa_num(y) for y in values]
        popup = PickerPopup(values, labels, self.year, self.pal, width=132,
                            footer="سال جاری", row_height=34)
        self._picker = popup
        popup.picked.connect(self._goto_year)
        popup.popup_at(self.btn_year.mapToGlobal(self.btn_year.rect().bottomLeft()))

    def go_today(self) -> None:
        self.year, self.month = self.snap.jy, self.snap.jm
        self.grid.selected = self.snap.jd
        self._apply_month()

    def _goto_month(self, month: int) -> None:
        self.month = month
        self.grid.selected = self.snap.jd if (self.year, month) == (self.snap.jy, self.snap.jm) else 1
        self._apply_month()

    def _goto_year(self, year: int) -> None:
        if year < 0:
            self.go_today()
            return
        self.year = year
        self.grid.selected = self.snap.jd if (year, self.month) == (self.snap.jy, self.snap.jm) else 1
        self._apply_month()

    def _style_chips(self) -> None:
        self.btn_month.set_active(False)

    def _sync_texts(self) -> None:
        pal = self.pal
        self.btn_month.setText(jalali.MONTHS[self.month - 1])
        self.btn_year.setText(jalali.fa_num(self.year))
        is_current = (self.year, self.month) == (self.snap.jy, self.snap.jm)
        self.btn_today.setEnabled(not is_current)
        self.btn_month.set_active(False)
        self.btn_year.set_palette_theme(pal)
        self.btn_month.set_palette_theme(pal)
        same_month_now = (self.year, self.month) == (self.snap.jy, self.snap.jm)
        day = self.grid.selected or (self.snap.jd if same_month_now else 1)
        data_cur = self._month_data(self.year, self.month)
        hdays_cur = data_cur[1] if data_cur else set()
        is_hol = (day in hdays_cur) or jalali.is_friday(self.year, self.month, day)
        self.hero.set_date(self.year, self.month, day, is_holiday=is_hol)
        if not day:
            self.lb_day.setText("")
            self.lb_events.set_message("روزی را انتخاب کنید")
            return

        wd = jalali.WEEKDAYS[jalali.weekday_index(self.year, self.month, day)]
        self.lb_day.setText(f"{wd} {jalali.fa_num(day)} {jalali.MONTHS[self.month - 1]}")

        same_month = (self.year, self.month) == (self.snap.jy, self.snap.jm)
        data = self._month_data(self.year, self.month)
        if data is None:
            self.lb_events.set_message("در حال بارگذاری مناسبت‌های این ماه…")
            return
        events, _holidays = data

        items = list((events or {}).get(str(day), []))
        gy, gm, gd = jalali.jalali_to_gregorian(self.year, self.month, day)
        day_world = worlddays.for_date(_dt.date(gy, gm, gd))
        day_fun = worlddays.fun_for_date(_dt.date(gy, gm, gd))
        seen = {worlddays.normalize_key(x) for x in items}
        for extra in day_world + day_fun:
            k = worlddays.normalize_key(extra)
            if k and k not in seen:
                seen.add(k)
                items.append(extra)
        if same_month and day == self.snap.jd:
            for extra in self.snap.intl:
                k = worlddays.normalize_key(extra)
                if k and k not in seen:
                    seen.add(k)
                    items.append(extra)

        cleaned_items: list[str] = []
        seen_clean: set[str] = set()
        for item in items:
            fa = worlddays.to_persian_or_skip(item)
            if not fa:
                continue
            fa = textfix.fix(fa)
            k = worlddays.normalize_key(fa)
            if k and k not in seen_clean:
                seen_clean.add(k)
                cleaned_items.append(fa)
        items = cleaned_items
        if not items:
            self.lb_events.set_blocks([])
            return

        intl_keys = {worlddays.normalize_key(x) for x in list(self.snap.intl) + day_world}
        fun_keys = {worlddays.normalize_key(x) for x in day_fun}
        groups: dict[str, list[str]] = {"national": [], "religious": [], "intl": [], "fun_intl": [], "world": []}
        for item in items:
            nk = worlddays.normalize_key(item)
            if nk in fun_keys or worlddays.is_fun_day(item):
                kind = "fun_intl"
            elif nk in intl_keys:
                kind = "intl"
            else:
                kind = classify(item, set(self.snap.intl))
            groups[kind].append(item)

        blocks = []
        overflow_map: dict[str, list[str]] = {}
        is_dark = pal.bg_top.startswith(("#1", "#0"))
        for key, title, color in (
            ("national", "ملی و ایرانی", pal.accent),
            ("religious", "مذهبی", pal.holiday),
            ("intl", "بین‌المللی", "#3DDC97" if is_dark else "#0E9F6E"),
            ("fun_intl", "بین‌المللی غیررسمی", "#FBBF24" if is_dark else "#D97706"),
            ("world", "رویدادهای جهان", "#9AA6B8" if is_dark else "#64748B"),
        ):
            if not groups[key]:
                continue
            entries = groups[key]
            if len(entries) > 4:
                extra = len(entries) - 4
                more_lbl = f"و {jalali.fa_num(extra)} مورد دیگر…"
                overflow_map[more_lbl] = entries[4:]
                entries = entries[:4] + [more_lbl]
            blocks.append((title, color, entries))
        self.lb_events.set_blocks(blocks, overflow_map=overflow_map)
