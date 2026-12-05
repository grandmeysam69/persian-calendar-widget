"""Compact frosted UI for creating/editing reminders, upcoming sidebar list & graphical toast alerts."""
from __future__ import annotations

import datetime as _dt
import time

from PySide6.QtCore import (
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRectF,
    Qt,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPen,
    QStandardItemModel,
)
from PySide6.QtWidgets import (
    QApplication,
    QColorDialog,
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

import jalali
import reminders as rem_mod
import theme
from uikit import GButton, svg_qicon


# --------------------------------------------------------------------------- #
#  Small Visual Category Chip & Swatch Buttons
# --------------------------------------------------------------------------- #
class _CatButton(QPushButton):
    def __init__(self, cat_id: str, label: str, col_hex: str, pal: theme.Palette, family: str, parent=None):
        super().__init__(parent)
        self.cat_id = cat_id
        self.label_text = label
        self.col_hex = col_hex
        self.pal = pal
        self.family = family
        self._active = False
        self.setCheckable(True)
        self.setFixedHeight(32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_selected(self, on: bool) -> None:
        self._active = bool(on)
        self.setChecked(self._active)
        self.update()

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        c = QColor(self.col_hex)
        is_dark = theme.qc(self.pal.bg_top).lightness() < 128

        if self._active:
            bg = QColor(c.red(), c.green(), c.blue(), 52 if is_dark else 42)
            bd = QPen(c, 1.5)
        elif self.underMouse():
            bg = theme.qc(self.pal.hover)
            bd = QPen(QColor(c.red(), c.green(), c.blue(), 130), 1.0)
        else:
            bg = QColor(255, 255, 255, 14) if is_dark else QColor(15, 23, 42, 12)
            bd = QPen(theme.qc(self.pal.border), 0.9)

        p.setPen(bd)
        p.setBrush(bg)
        p.drawRoundedRect(r, 9, 9)

        icon_r = QRectF(r.right() - 28, r.center().y() - 10, 20, 20)
        rem_mod.paint_category_icon(p, icon_r, self.cat_id, c, with_badge=False)

        f = QFont(self.family)
        f.setPixelSize(11)
        f.setWeight(QFont.Weight.Bold if self._active else QFont.Weight.Medium)
        p.setFont(f)
        p.setPen(theme.qc(self.pal.text) if self._active else theme.qc(self.pal.muted))
        text_r = QRectF(r.left() + 6, r.top(), max(20.0, r.width() - 36), r.height())
        p.drawText(
            text_r,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            self.label_text,
        )
        p.end()


class _ColorDot(QPushButton):
    def __init__(self, hex_col: str, pal: theme.Palette | None = None, parent=None):
        super().__init__(parent)
        self.hex_col = hex_col
        self.pal = pal
        self._active = False
        self.setFixedSize(25, 25)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_active(self, on: bool) -> None:
        self._active = bool(on)
        self.update()

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        c = QColor(self.hex_col)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        ring_col = theme.qc(self.pal.text) if self.pal is not None else QColor("#FFFFFF")

        if self._active:
            halo = QColor(c)
            halo.setAlpha(72)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QPointF(cx, cy), 11.4, 11.4)
            p.setPen(QPen(ring_col, 2.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), 10.0, 10.0)
        elif self.underMouse():
            p.setPen(QPen(QColor(ring_col.red(), ring_col.green(), ring_col.blue(), 110), 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), 9.4, 9.4)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        p.drawEllipse(QPointF(cx, cy), 7.4 if self._active else 7.0, 7.4 if self._active else 7.0)

        if self._active:
            lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
            chk_col = QColor("#0F172A") if lum > 165 else QColor("#FFFFFF")
            pen = QPen(chk_col, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawLine(QPointF(cx - 3.0, cy + 0.3), QPointF(cx - 0.8, cy + 2.7))
            p.drawLine(QPointF(cx - 0.8, cy + 2.7), QPointF(cx + 3.4, cy - 2.3))
        p.end()


class _ModalCloseBtn(QPushButton):
    def __init__(self, pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.pal = pal
        self.setFixedSize(28, 28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("بستن")

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        hv = self.underMouse()
        c = self.rect().center()
        bg = QColor("#E5484D") if hv else QColor(229, 72, 77, 46)
        bd = QColor("#F87171") if hv else QColor(248, 113, 113, 130)
        p.setPen(QPen(bd, 1.1))
        p.setBrush(bg)
        p.drawEllipse(QPointF(c.x() + 0.5, c.y() + 0.5), 11.5, 11.5)
        fg = QColor("#FFFFFF") if (hv or theme.qc(self.pal.bg_top).lightness() < 128) else QColor("#B91C1C")
        pen = QPen(fg, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        cx, cy = c.x() + 0.5, c.y() + 0.5
        p.drawLine(QPointF(cx - 4.2, cy - 4.2), QPointF(cx + 4.2, cy + 4.2))
        p.drawLine(QPointF(cx + 4.2, cy - 4.2), QPointF(cx - 4.2, cy + 4.2))
        p.end()


# --------------------------------------------------------------------------- #
#  Create / Edit Reminder Modal Dialog
# --------------------------------------------------------------------------- #
class ReminderDialog(QDialog):
    """Sleek frosted modal to create or edit a categorized reminder."""

    def __init__(
        self,
        pal: theme.Palette,
        family: str,
        default_jy: int,
        default_jm: int,
        default_jd: int,
        reminder: rem_mod.Reminder | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.pal = pal
        self.family = family
        self._editing = reminder
        self._drag_off = None
        self.deleted = False
        self.result_reminder: rem_mod.Reminder | None = None

        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setModal(True)
        self.setFixedWidth(504)

        now = _dt.datetime.now()
        today_j = jalali.today_jalali()

        if reminder is not None:
            jy, jm, jd = reminder.jy, reminder.jm, reminder.jd
            hr, mn = reminder.hour, reminder.minute
            cat = reminder.category
            col = reminder.color
            alert_min = reminder.alert_minutes
            rec = reminder.recurrence
            r_jy = reminder.range_end_jy or jy
            r_jm = reminder.range_end_jm or jm
            r_jd = reminder.range_end_jd or jd
            r_step = reminder.range_step_days or 1
            extras = list(reminder.extras or [])
            title_val = reminder.title
        else:
            # Ensure initial date isn't strictly before today
            cand_g = jalali.jalali_to_gregorian(default_jy, default_jm, default_jd)
            if _dt.date(*cand_g) < now.date():
                jy, jm, jd = today_j
            else:
                jy, jm, jd = default_jy, default_jm, default_jd
            if (jy, jm, jd) == today_j:
                nxt = (now + _dt.timedelta(minutes=30)).replace(second=0, microsecond=0)
                if nxt.date() > now.date():
                    hr, mn = 23, 45
                else:
                    hr, mn = nxt.hour, (nxt.minute // 5) * 5
            else:
                hr, mn = 9, 0
            cat = "other"
            col = rem_mod.category_info(cat)[1]
            alert_min = 0 if (jy, jm, jd) == today_j else 60
            rec = "none"
            end_d = _dt.date(*jalali.jalali_to_gregorian(jy, jm, jd)) + _dt.timedelta(days=7)
            r_jy, r_jm, r_jd = jalali.gregorian_to_jalali(end_d.year, end_d.month, end_d.day)
            r_step = 1
            extras = []
            title_val = ""

        self._cur_cat = cat
        self._cur_color = col
        self._manual_color = reminder is not None
        self._extra_rows: list[tuple[QWidget, QComboBox, QLineEdit]] = []

        self._build_ui(
            title_val, jy, jm, jd, hr, mn, alert_min, rec, r_jy, r_jm, r_jd, r_step, extras
        )

    def _build_ui(
        self, title_val: str, jy: int, jm: int, jd: int, hr: int, mn: int,
        alert_min: int, rec: str, r_jy: int, r_jm: int, r_jd: int, r_step: int,
        extras: list[dict],
    ) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        card = QFrame()
        card.setObjectName("ReminderModalCard")
        outer.addWidget(card)

        pal = self.pal
        is_dark = theme.qc(pal.bg_top).lightness() < 128
        bg_a = theme._mix(pal.bg_top, pal.accent, 0.08)
        bg_b = pal.bg_bottom
        inp_bg = theme._mix(pal.bg_top, pal.text, 0.07)
        bd_col = theme._mix(pal.bg_top, pal.accent, 0.45)
        dis_col = "rgba(255,255,255,68)" if is_dark else "rgba(15,23,42,72)"
        card.setStyleSheet(
            f"QFrame#ReminderModalCard {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 {bg_a}, stop:1 {bg_b}); "
            f"border: 1.5px solid {bd_col}; border-radius: 16px; }}"
            f"QLabel {{ color: {pal.text}; background: transparent; border: 0; }}"
            f"QLineEdit, QSpinBox, QComboBox {{ background: {inp_bg}; color: {pal.text}; "
            f"border: 1px solid {theme._mix(pal.bg_top, pal.text, 0.16)}; border-radius: 8px; padding: 4px 8px; }}"
            f"QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: {pal.accent}; }}"
            f"QComboBox QAbstractItemView {{ background: {pal.bg_bottom}; color: {pal.text}; selection-background-color: {pal.hover}; }}"
            f"QComboBox QAbstractItemView::item:disabled {{ color: {dis_col}; background: transparent; }}"
        )

        v = QVBoxLayout(card)
        v.setContentsMargins(16, 12, 16, 14)
        v.setSpacing(10)

        # Top header bar
        hdr = QHBoxLayout()
        hdr.setSpacing(8)
        lbl_head = QLabel("ویرایش یادآور" if self._editing else "یادآور جدید")
        hf = QFont(self.family)
        hf.setPixelSize(14)
        hf.setWeight(QFont.Weight.Bold)
        lbl_head.setFont(hf)
        hdr.addWidget(lbl_head)
        hdr.addStretch(1)
        self.lb_weekday = QLabel("")
        wf = QFont(self.family)
        wf.setPixelSize(11)
        self.lb_weekday.setFont(wf)
        self.lb_weekday.setStyleSheet(f"color: {pal.accent}; background: transparent;")
        hdr.addWidget(self.lb_weekday)
        btn_x = _ModalCloseBtn(pal)
        btn_x.clicked.connect(self.reject)
        hdr.addWidget(btn_x)
        v.addLayout(hdr)

        # Title
        self.ed_title = QLineEdit(title_val)
        self.ed_title.setPlaceholderText("عنوان یادآور (مثلاً: تولد دوست، پرداخت قسط، مصرف دارو...)")
        self.ed_title.setFixedHeight(34)
        tf = QFont(self.family)
        tf.setPixelSize(12)
        self.ed_title.setFont(tf)
        v.addWidget(self.ed_title)

        # Category grid (2 rows × 4 pills)
        lbl_cat = QLabel("دسته‌بندی")
        cf = QFont(self.family)
        cf.setPixelSize(11)
        cf.setWeight(QFont.Weight.DemiBold)
        lbl_cat.setFont(cf)
        lbl_cat.setStyleSheet(f"color: {pal.muted};")
        v.addWidget(lbl_cat)

        cat_grid = QGridLayout()
        cat_grid.setSpacing(6)
        self._cat_btns: dict[str, _CatButton] = {}
        for idx, (cid, clbl, ccol) in enumerate(rem_mod.CATEGORIES):
            btn = _CatButton(cid, clbl, ccol, pal, self.family)
            btn.clicked.connect(lambda _c=False, k=cid: self._select_category(k))
            self._cat_btns[cid] = btn
            cat_grid.addWidget(btn, idx // 4, idx % 4)
        v.addLayout(cat_grid)

        # Date + Time row
        dt_row = QHBoxLayout()
        dt_row.setSpacing(6)
        lbl_dt = QLabel("تاریخ")
        lbl_dt.setFixedWidth(36)
        dt_row.addWidget(lbl_dt)

        self.sp_day = QSpinBox()
        self.sp_day.setRange(1, 31)
        self.sp_day.setFixedSize(56, 30)
        self.cb_month = QComboBox()
        for m_idx, m_name in enumerate(jalali.MONTHS, 1):
            self.cb_month.addItem(m_name, m_idx)
        self.cb_month.setFixedHeight(30)
        self.sp_year = QSpinBox()
        self.sp_year.setRange(1400, 1450)
        self.sp_year.setFixedSize(68, 30)

        self.sp_year.setValue(jy)
        self.cb_month.setCurrentIndex(max(0, jm - 1))
        self.sp_day.setMaximum(jalali.month_length(jy, jm))
        self.sp_day.setValue(min(jd, jalali.month_length(jy, jm)))

        dt_row.addWidget(self.sp_day)
        dt_row.addWidget(self.cb_month, 1)
        dt_row.addWidget(self.sp_year)

        lbl_tm = QLabel("ساعت")
        lbl_tm.setFixedWidth(34)
        lbl_tm.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dt_row.addWidget(lbl_tm)

        self.sp_min = QSpinBox()
        self.sp_min.setRange(0, 59)
        self.sp_min.setSingleStep(5)
        self.sp_min.setWrapping(True)
        self.sp_min.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.sp_min.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sp_min.setFixedSize(56, 30)
        self.sp_min.setValue(mn)

        self.sp_hour = QSpinBox()
        self.sp_hour.setRange(0, 23)
        self.sp_hour.setWrapping(True)
        self.sp_hour.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.sp_hour.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sp_hour.setFixedSize(56, 30)
        self.sp_hour.setValue(hr)

        # In RTL layout, put minute/hour inside an LTR box so HH:MM always reads cleanly left-to-right!
        clk_box = QWidget()
        clk_box.setFixedWidth(134)
        clk_box.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        clk_lay = QHBoxLayout(clk_box)
        clk_lay.setContentsMargins(0, 0, 0, 0)
        clk_lay.setSpacing(4)
        clk_lay.addWidget(self.sp_hour)
        colon = QLabel(":")
        colon.setFixedWidth(12)
        colon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        clk_lay.addWidget(colon)
        clk_lay.addWidget(self.sp_min)
        dt_row.addWidget(clk_box)
        v.addLayout(dt_row)

        for sig in (
            self.sp_year.valueChanged,
            self.cb_month.currentIndexChanged,
            self.sp_day.valueChanged,
            self.sp_hour.valueChanged,
            self.sp_min.valueChanged,
        ):
            sig.connect(self._on_datetime_changed)

        # Alert Timing + Recurrence row
        ar_row = QHBoxLayout()
        ar_row.setSpacing(8)
        lbl_al = QLabel("هشدار")
        lbl_al.setFixedWidth(36)
        ar_row.addWidget(lbl_al)
        self.cb_alert = QComboBox()
        self.cb_alert.setFixedHeight(30)
        for mins, lbl in rem_mod.ALERT_OPTIONS:
            self.cb_alert.addItem(lbl, mins)
        a_idx = self.cb_alert.findData(alert_min)
        if a_idx >= 0:
            self.cb_alert.setCurrentIndex(a_idx)
        ar_row.addWidget(self.cb_alert, 1)

        lbl_rec = QLabel("تکرار")
        lbl_rec.setFixedWidth(34)
        ar_row.addWidget(lbl_rec)
        self.cb_rec = QComboBox()
        self.cb_rec.setFixedHeight(30)
        for rk, rl in rem_mod.RECURRENCE_OPTIONS:
            self.cb_rec.addItem(rl, rk)
        r_idx = self.cb_rec.findData(rec)
        if r_idx >= 0:
            self.cb_rec.setCurrentIndex(r_idx)
        self.cb_rec.currentIndexChanged.connect(self._on_rec_changed)
        ar_row.addWidget(self.cb_rec, 1)
        v.addLayout(ar_row)

        # Range end row (only shown when rec == 'range')
        self.range_box = QWidget()
        rlay = QHBoxLayout(self.range_box)
        rlay.setContentsMargins(0, 0, 0, 0)
        rlay.setSpacing(6)
        rlay.addWidget(QLabel("تا تاریخ"))
        self.sp_r_day = QSpinBox()
        self.sp_r_day.setRange(1, 31)
        self.sp_r_day.setFixedSize(52, 28)
        self.cb_r_month = QComboBox()
        for m_idx, m_name in enumerate(jalali.MONTHS, 1):
            self.cb_r_month.addItem(m_name, m_idx)
        self.cb_r_month.setFixedHeight(28)
        self.sp_r_year = QSpinBox()
        self.sp_r_year.setRange(1400, 1450)
        self.sp_r_year.setFixedSize(64, 28)
        self.sp_r_year.setValue(r_jy)
        self.cb_r_month.setCurrentIndex(max(0, r_jm - 1))
        self.sp_r_day.setMaximum(jalali.month_length(r_jy, r_jm))
        self.sp_r_day.setValue(min(r_jd, jalali.month_length(r_jy, r_jm)))
        self.sp_r_year.valueChanged.connect(self._clamp_range_day)
        self.cb_r_month.currentIndexChanged.connect(self._clamp_range_day)
        rlay.addWidget(self.sp_r_day)
        rlay.addWidget(self.cb_r_month, 1)
        rlay.addWidget(self.sp_r_year)
        rlay.addWidget(QLabel("هر"))
        self.sp_r_step = QSpinBox()
        self.sp_r_step.setRange(1, 90)
        self.sp_r_step.setValue(max(1, int(r_step)))
        self.sp_r_step.setFixedSize(50, 28)
        rlay.addWidget(self.sp_r_step)
        rlay.addWidget(QLabel("روز"))
        v.addWidget(self.range_box)

        # Color row
        col_row = QHBoxLayout()
        col_row.setSpacing(6)
        col_row.addWidget(QLabel("رنگ"))
        self._color_dots: dict[str, _ColorDot] = {}
        for hx in rem_mod.REMINDER_COLORS:
            dot = _ColorDot(hx, pal=pal)
            dot.clicked.connect(lambda _c=False, c_hex=hx: self._select_color(c_hex, manual=True))
            self._color_dots[hx] = dot
            col_row.addWidget(dot)
        self._inp_bg = inp_bg
        self._bd_col = bd_col
        self.btn_pick_col = QPushButton("دلخواه")
        self.btn_pick_col.setFixedHeight(24)
        self.btn_pick_col.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pick_col.clicked.connect(self._pick_custom_color)
        col_row.addWidget(self.btn_pick_col)
        col_row.addStretch(1)
        v.addLayout(col_row)

        # Custom Extra Items (+ / -)
        ex_hdr = QHBoxLayout()
        lbl_ex = QLabel("جزئیات اختیاری (مکان، لینک، توضیحات...)")
        lbl_ex.setStyleSheet(f"color: {pal.muted}; font-size: 11px;")
        ex_hdr.addWidget(lbl_ex)
        ex_hdr.addStretch(1)
        btn_add_ex = QPushButton("+ افزودن آیتم")
        btn_add_ex.setFixedHeight(24)
        btn_add_ex.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add_ex.setStyleSheet(
            f"QPushButton {{ background: {theme._mix(pal.bg_top, pal.accent, 0.22)}; color: {pal.accent}; "
            f"border: 1px solid {pal.accent}; border-radius: 7px; padding: 0 9px; font-size: 11px; font-weight: bold; }}"
        )
        btn_add_ex.clicked.connect(lambda: self._add_extra_row("note", ""))
        ex_hdr.addWidget(btn_add_ex)
        v.addLayout(ex_hdr)

        ex_scroll = QScrollArea()
        ex_scroll.setWidgetResizable(True)
        ex_scroll.setFrameShape(QFrame.Shape.NoFrame)
        ex_scroll.setMaximumHeight(118)
        ex_scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: 0; }")
        self._extras_host = QWidget()
        self._extras_lay = QVBoxLayout(self._extras_host)
        self._extras_lay.setContentsMargins(0, 0, 0, 0)
        self._extras_lay.setSpacing(5)
        self._extras_lay.addStretch(1)
        ex_scroll.setWidget(self._extras_host)
        v.addWidget(ex_scroll)

        for ex in extras:
            if isinstance(ex, dict):
                self._add_extra_row(str(ex.get("type", "note")), str(ex.get("value", "")))

        # Validation feedback label
        self.lb_err = QLabel("")
        self.lb_err.setStyleSheet(f"color: {'#FCA5A5' if is_dark else '#DC2626'}; font-size: 11px;")
        self.lb_err.hide()
        v.addWidget(self.lb_err)

        # Bottom action buttons
        act_row = QHBoxLayout()
        act_row.setSpacing(8)
        if self._editing is not None:
            btn_del = GButton("حذف", "", accent=False)
            btn_del.setFixedHeight(32)
            btn_del.set_palette_theme(pal)
            btn_del.clicked.connect(self._on_delete)
            act_row.addWidget(btn_del)
        act_row.addStretch(1)
        btn_cancel = GButton("انصراف", "", accent=False)
        btn_cancel.setFixedHeight(32)
        btn_cancel.set_palette_theme(pal)
        btn_cancel.clicked.connect(self.reject)
        act_row.addWidget(btn_cancel)
        btn_save = GButton("ذخیره یادآور", "check", accent=True)
        btn_save.setFixedHeight(32)
        btn_save.set_palette_theme(pal)
        btn_save.clicked.connect(self._on_save)
        act_row.addWidget(btn_save)
        v.addLayout(act_row)

        self._select_category(self._cur_cat, update_color=not self._manual_color)
        self._select_color(self._cur_color, manual=self._manual_color)
        self._on_rec_changed()
        self._on_datetime_changed()
        self.ed_title.setFocus()

    def _select_category(self, cat_id: str, update_color: bool = True) -> None:
        self._cur_cat = cat_id
        for cid, btn in self._cat_btns.items():
            btn.set_selected(cid == cat_id)
        if update_color and not self._manual_color:
            self._select_color(rem_mod.category_info(cat_id)[1], manual=False)

    def _select_color(self, hex_col: str, manual: bool = True) -> None:
        self._cur_color = hex_col
        if manual:
            self._manual_color = True
        matched = False
        for hx, dot in self._color_dots.items():
            on = hx.lower() == hex_col.lower()
            if on:
                matched = True
            dot.set_active(on)
        if hasattr(self, "btn_pick_col"):
            if not matched:
                qc = QColor(hex_col)
                lum = 0.299 * qc.red() + 0.587 * qc.green() + 0.114 * qc.blue()
                fg = "#0F172A" if lum > 160 else "#FFFFFF"
                self.btn_pick_col.setStyleSheet(
                    f"QPushButton {{ background: {hex_col}; color: {fg}; border: 2px solid {self.pal.text}; "
                    f"border-radius: 7px; padding: 0 8px; font-size: 11px; font-weight: bold; }}"
                )
            else:
                self.btn_pick_col.setStyleSheet(
                    f"QPushButton {{ background: {self._inp_bg}; color: {self.pal.text}; border: 1px solid {self._bd_col}; "
                    f"border-radius: 7px; padding: 0 8px; font-size: 11px; }}"
                )

    def _pick_custom_color(self) -> None:
        picked = QColorDialog.getColor(QColor(self._cur_color), self, "انتخاب رنگ یادآور")
        if picked.isValid():
            self._select_color(picked.name().upper(), manual=True)

    def _add_extra_row(self, kind: str = "note", val: str = "") -> None:
        row_w = QWidget()
        hl = QHBoxLayout(row_w)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(5)
        cb_k = QComboBox()
        cb_k.setFixedSize(96, 28)
        for ek, el in rem_mod.EXTRA_KINDS:
            cb_k.addItem(el, ek)
        idx = cb_k.findData(kind)
        if idx >= 0:
            cb_k.setCurrentIndex(idx)
        ed = QLineEdit(val)
        ed.setFixedHeight(28)
        ed.setPlaceholderText("متن، آدرس یا لینک...")
        btn_rem = QPushButton("−")
        btn_rem.setFixedSize(26, 26)
        btn_rem.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_rem.setStyleSheet(
            "QPushButton { background: rgba(239,68,68,52); color: #FCA5A5; border: 1px solid rgba(239,68,68,145); "
            "border-radius: 7px; padding: 0px; font-weight: bold; font-size: 15px; }"
        )
        hl.addWidget(cb_k)
        hl.addWidget(ed, 1)
        hl.addWidget(btn_rem)

        pair = (row_w, cb_k, ed)
        self._extra_rows.append(pair)
        btn_rem.clicked.connect(lambda: self._remove_extra_row(pair))
        # Insert right before trailing stretch
        self._extras_lay.insertWidget(max(0, self._extras_lay.count() - 1), row_w)

    def _remove_extra_row(self, pair) -> None:
        if pair in self._extra_rows:
            self._extra_rows.remove(pair)
        row_w = pair[0]
        self._extras_lay.removeWidget(row_w)
        row_w.deleteLater()

    def _clamp_range_day(self) -> None:
        ry = self.sp_r_year.value()
        rm = int(self.cb_r_month.currentData() or 1)
        ml = jalali.month_length(ry, rm)
        self.sp_r_day.setMaximum(ml)
        if self.sp_r_day.value() > ml:
            self.sp_r_day.setValue(ml)

    def _on_rec_changed(self) -> None:
        self.range_box.setVisible(self.cb_rec.currentData() == "range")
        self.adjustSize()

    def _on_datetime_changed(self) -> None:
        jy = self.sp_year.value()
        jm = int(self.cb_month.currentData() or 1)
        ml = jalali.month_length(jy, jm)
        if self.sp_day.maximum() != ml:
            self.sp_day.blockSignals(True)
            self.sp_day.setMaximum(ml)
            if self.sp_day.value() > ml:
                self.sp_day.setValue(ml)
            self.sp_day.blockSignals(False)
        jd = self.sp_day.value()
        wd = jalali.WEEKDAYS[jalali.weekday_index(jy, jm, jd)]
        self.lb_weekday.setText(f"{wd} {jalali.fa_num(jd)} {jalali.MONTHS[jm - 1]} {jalali.fa_num(jy)}")

        hr = self.sp_hour.value()
        mn = self.sp_min.value()
        now = _dt.datetime.now()
        validity = rem_mod.valid_alert_options(jy, jm, jd, hr, mn, now=now)

        model = self.cb_alert.model()
        if isinstance(model, QStandardItemModel):
            for idx, (mins, base_lbl, ok) in enumerate(validity):
                item = model.item(idx)
                if item is not None:
                    item.setText(base_lbl)
                    item.setEnabled(ok)
                    flags = item.flags()
                    item.setFlags((flags | Qt.ItemFlag.ItemIsEnabled) if ok else (flags & ~Qt.ItemFlag.ItemIsEnabled))

        cur_mins = int(self.cb_alert.currentData() or 0)
        best = rem_mod.best_valid_alert_offset(jy, jm, jd, hr, mn, cur_mins, now=now)
        if best != cur_mins:
            b_idx = self.cb_alert.findData(best)
            if b_idx >= 0:
                self.cb_alert.setCurrentIndex(b_idx)

        target_past = not rem_mod.is_alert_offset_valid(jy, jm, jd, hr, mn, 0, now=now)
        if target_past:
            self.lb_err.setText("تاریخ و ساعت یادآور باید در زمان آینده (یا همین امروز بعد از اکنون) باشد.")
            self.lb_err.show()
        else:
            self.lb_err.hide()

    def _on_delete(self) -> None:
        self.deleted = True
        self.accept()

    def _on_save(self) -> None:
        title = self.ed_title.text().strip()
        if not title:
            self.lb_err.setText("لطفاً یک عنوان برای یادآور وارد کنید.")
            self.lb_err.show()
            self.ed_title.setFocus()
            return

        jy = self.sp_year.value()
        jm = int(self.cb_month.currentData() or 1)
        jd = self.sp_day.value()
        hr = self.sp_hour.value()
        mn = self.sp_min.value()
        rec = str(self.cb_rec.currentData() or "none")
        if rec == "none" and not rem_mod.is_alert_offset_valid(jy, jm, jd, hr, mn, 0):
            self.lb_err.setText("برای یادآور جدید، تاریخ و ساعت باید در آینده باشد.")
            self.lb_err.show()
            return

        alert_min = rem_mod.best_valid_alert_offset(
            jy, jm, jd, hr, mn, int(self.cb_alert.currentData() or 0)
        )
        extras_clean: list[dict[str, str]] = []
        for _w, cb_k, ed in self._extra_rows:
            val = ed.text().strip()
            if val:
                ek = str(cb_k.currentData() or "note")
                extras_clean.append({"type": ek, "label": rem_mod.EXTRA_LABEL.get(ek, "مورد"), "value": val})

        base = self._editing
        self.result_reminder = rem_mod.Reminder(
            id=base.id if base else rem_mod.Reminder().id,
            title=title,
            category=self._cur_cat,
            jy=jy,
            jm=jm,
            jd=jd,
            hour=hr,
            minute=mn,
            alert_minutes=alert_min,
            recurrence=rec,
            range_end_jy=self.sp_r_year.value() if rec == "range" else 0,
            range_end_jm=int(self.cb_r_month.currentData() or 0) if rec == "range" else 0,
            range_end_jd=self.sp_r_day.value() if rec == "range" else 0,
            range_step_days=self.sp_r_step.value() if rec == "range" else 1,
            color=self._cur_color,
            extras=extras_clean,
            completed=False if base is None else False,
            fired_keys=[],
            snooze_until=0.0,
            created_at=base.created_at if base and base.created_at else time.time(),
        )
        self.accept()

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_off = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._drag_off is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_off)

    def mouseReleaseEvent(self, event):  # noqa: N802
        self._drag_off = None


# --------------------------------------------------------------------------- #
#  Graphical Alert Toast Notification
# --------------------------------------------------------------------------- #
class ReminderAlertPopup(QWidget):
    """Frosted graphical desktop notification popup when a reminder triggers."""

    completed_clicked = Signal(str)
    snoozed_clicked = Signal(str, int)
    dismissed = Signal(object)

    def __init__(
        self,
        rem: rem_mod.Reminder,
        occ: _dt.datetime,
        pal: theme.Palette,
        family: str,
        stack_index: int = 0,
        alert_kind: str = "due",
    ):
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.rem = rem
        self.occ = occ
        self.pal = pal
        self.family = family
        self.alert_kind = alert_kind
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setFixedWidth(346)

        _closeness, p_col, _g_col, stage, _pulse = rem_mod.proximity_metrics(rem, occ)
        if alert_kind == "pre" and int(rem.alert_minutes or 0) > 0:
            stage = f"هشدار · {rem_mod.ALERT_LABEL.get(int(rem.alert_minutes), stage)}"
        elif alert_kind == "due":
            stage = "زمان یادآور رسید"
        cat_lbl, cat_def_col = rem_mod.category_info(rem.category)
        accent_c = QColor(rem.color or cat_def_col)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        card = _AlertToastCard(rem.category, accent_c.name())
        card.setObjectName("AlertToastCard")
        outer.addWidget(card)

        bg_a = theme._mix(pal.bg_top, accent_c.name(), 0.16)
        bg_b = pal.bg_bottom
        card.setStyleSheet(
            f"QFrame#AlertToastCard {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 {bg_a}, stop:1 {bg_b}); "
            f"border: 1.6px solid {p_col.name()}; border-radius: 15px; }}"
            f"QLabel {{ background: transparent; border: 0; color: {pal.text}; }}"
        )

        v = QVBoxLayout(card)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(8)

        # Header row: icon + badge + title + close
        top = QHBoxLayout()
        top.setSpacing(10)
        icon_w = _CatBadgeWidget(rem.category, accent_c.name())
        top.addWidget(icon_w)

        txt_col = QVBoxLayout()
        txt_col.setSpacing(2)
        meta_row = QHBoxLayout()
        meta_row.setSpacing(6)
        badge = QLabel(cat_lbl)
        badge.setStyleSheet(
            f"background: rgba({accent_c.red()},{accent_c.green()},{accent_c.blue()},48); "
            f"color: {accent_c.name()}; border-radius: 6px; padding: 1px 7px; font-size: 10px; font-weight: bold;"
        )
        meta_row.addWidget(badge)
        lbl_stage = QLabel(stage)
        lbl_stage.setStyleSheet(f"color: {p_col.name()}; font-size: 10px; font-weight: bold;")
        meta_row.addWidget(lbl_stage)
        meta_row.addStretch(1)
        txt_col.addLayout(meta_row)

        lbl_t = QLabel(rem.title)
        tf = QFont(family)
        tf.setPixelSize(13)
        tf.setWeight(QFont.Weight.Bold)
        lbl_t.setFont(tf)
        lbl_t.setWordWrap(True)
        txt_col.addWidget(lbl_t)

        lbl_time = QLabel(rem_mod.format_occ_persian(occ))
        lbl_time.setStyleSheet(f"color: {pal.muted}; font-size: 11px;")
        txt_col.addWidget(lbl_time)
        top.addLayout(txt_col, 1)

        btn_x = QPushButton("✕")
        btn_x.setFixedSize(22, 22)
        btn_x.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_x.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {pal.muted}; border: 0; font-size: 12px; }}"
            f"QPushButton:hover {{ color: {pal.text}; }}"
        )
        btn_x.clicked.connect(self._close_popup)
        top.addWidget(btn_x, 0, Qt.AlignmentFlag.AlignTop)
        v.addLayout(top)

        # Extras summary (up to 3 items; links clickable!)
        for ex in (rem.extras or [])[:3]:
            etype = str(ex.get("type", "note"))
            elabel = str(ex.get("label", rem_mod.EXTRA_LABEL.get(etype, "مورد")))
            eval_s = str(ex.get("value", "")).strip()
            if not eval_s:
                continue
            if etype == "link" and (eval_s.startswith("http://") or eval_s.startswith("https://")):
                btn_lnk = QPushButton(f"{elabel}: {eval_s}")
                btn_lnk.setCursor(Qt.CursorShape.PointingHandCursor)
                btn_lnk.setStyleSheet(
                    f"QPushButton {{ background: transparent; border: 0; color: {pal.accent}; text-align: right; font-size: 11px; padding: 0; }}"
                    f"QPushButton:hover {{ text-decoration: underline; }}"
                )
                btn_lnk.clicked.connect(lambda _c=False, u=eval_s: QDesktopServices.openUrl(QUrl(u)))
                v.addWidget(btn_lnk)
            else:
                lbl_ex = QLabel(f"• {elabel}: {eval_s}")
                lbl_ex.setStyleSheet(f"color: {pal.muted}; font-size: 11px;")
                lbl_ex.setWordWrap(True)
                v.addWidget(lbl_ex)

        # Actions
        acts = QHBoxLayout()
        acts.setSpacing(6)
        btn_done = GButton("انجام شد", "check", accent=True)
        btn_done.setFixedHeight(28)
        btn_done.set_palette_theme(pal)
        btn_done.clicked.connect(self._on_done)

        btn_snooze = GButton("تعویق ۵ دقیقه", "", accent=False)
        btn_snooze.setFixedHeight(28)
        btn_snooze.set_palette_theme(pal)
        btn_snooze.clicked.connect(self._on_snooze)

        acts.addWidget(btn_done, 1)
        acts.addWidget(btn_snooze, 1)
        v.addLayout(acts)

        self.adjustSize()
        self._place_near_tray(stack_index)

        self.setWindowOpacity(0.0)
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(240)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade.start()

    def _place_near_tray(self, stack_index: int) -> None:
        scr = QApplication.primaryScreen()
        if scr is None:
            return
        avail = scr.availableGeometry()
        x = avail.right() - self.width() - 14
        y = avail.bottom() - self.height() - 14 - stack_index * (self.height() + 10)
        self.move(max(avail.left() + 8, x), max(avail.top() + 8, y))

    def _on_done(self) -> None:
        self.completed_clicked.emit(self.rem.id)
        self._close_popup()

    def _on_snooze(self) -> None:
        self.snoozed_clicked.emit(self.rem.id, 5)
        self._close_popup()

    def _close_popup(self) -> None:
        self.dismissed.emit(self)
        self.close()
        self.deleteLater()


class _AlertToastCard(QFrame):
    def __init__(self, cat_id: str, hex_col: str, parent=None):
        super().__init__(parent)
        self._cat_id = cat_id
        self._hex_col = hex_col

    def paintEvent(self, event):  # noqa: N802
        super().paintEvent(event)
        p = QPainter(self)
        rem_mod.paint_category_backdrop(
            p, QRectF(self.rect()).adjusted(2, 2, -2, -2),
            self._cat_id, self._hex_col, closeness=0.95, animated=False, corner_r=14.0,
        )
        p.end()


class _CatBadgeWidget(QWidget):
    def __init__(self, cat_id: str, hex_col: str, size: int = 40, parent=None):
        super().__init__(parent)
        self.cat_id = cat_id
        self.hex_col = hex_col
        self.setFixedSize(size, size)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        rem_mod.paint_category_icon(p, QRectF(self.rect()).adjusted(1, 1, -1, -1), self.cat_id, self.hex_col, True)
        p.end()


# --------------------------------------------------------------------------- #
#  Compact Calendar Sidebar List (Shows Upcoming + Color Proximity Bar)
# --------------------------------------------------------------------------- #
class _ReminderRowCard(QPushButton):
    complete_requested = Signal(str)
    delete_requested = Signal(str)
    pin_widget_requested = Signal(str)

    def __init__(self, rem: rem_mod.Reminder, occ: _dt.datetime, pal: theme.Palette, family: str, parent=None):
        super().__init__(parent)
        self.rem = rem
        self.occ = occ
        self.pal = pal
        self.family = family
        self.setFixedHeight(44)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def contextMenuEvent(self, event):  # noqa: N802
        menu = QMenu(self)
        menu.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        menu.setFont(QFont(self.family, 10))
        is_dark = theme.qc(self.pal.bg_top).lightness() < 128
        ic_pin = svg_qicon("sparkles", self.pal.accent, 18)
        ic_done = svg_qicon("done_circle", "#34D399" if is_dark else "#059669", 18)
        ic_del = svg_qicon("trash", "#F87171" if is_dark else "#DC2626", 18)
        act_pin = menu.addAction(ic_pin, "ویجت دسکتاپ")
        act_pin.triggered.connect(lambda: self.pin_widget_requested.emit(self.rem.id))
        menu.addSeparator()
        act_done = menu.addAction(ic_done, "انجام شد")
        act_done.triggered.connect(lambda: self.complete_requested.emit(self.rem.id))
        act_del = menu.addAction(ic_del, "حذف")
        act_del.triggered.connect(lambda: self.delete_requested.emit(self.rem.id))
        menu.exec(event.globalPos())

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        is_dark = theme.qc(self.pal.bg_top).lightness() < 128

        closeness, p_col, glow_col, stage, _pulse = rem_mod.proximity_metrics(self.rem, self.occ)
        cat_col = QColor(self.rem.color or rem_mod.category_info(self.rem.category)[1])

        bg = (
            QColor(p_col.red(), p_col.green(), p_col.blue(), 46 if self.underMouse() else 30)
            if is_dark
            else QColor(p_col.red(), p_col.green(), p_col.blue(), 36 if self.underMouse() else 22)
        )
        bd = QColor(p_col.red(), p_col.green(), p_col.blue(), 185 if self.underMouse() else 115)
        p.setPen(QPen(bd, 1.0))
        p.setBrush(bg)
        p.drawRoundedRect(r, 9, 9)
        rem_mod.paint_category_backdrop(p, r, self.rem.category, cat_col, closeness, animated=False, corner_r=9.0)

        # Category icon badge on right
        icon_r = QRectF(r.right() - 32, r.center().y() - 12, 24, 24)
        rem_mod.paint_category_icon(p, icon_r, self.rem.category, cat_col, with_badge=True)

        # Title + formatted time
        tf = QFont(self.family)
        tf.setPixelSize(11)
        tf.setWeight(QFont.Weight.DemiBold)
        p.setFont(tf)
        p.setPen(theme.qc(self.pal.text))
        avail_w = max(40.0, r.width() - 48)
        title_el = QFontMetricsF(tf).elidedText(self.rem.title, Qt.TextElideMode.ElideRight, avail_w - 58)
        p.drawText(
            QRectF(r.left() + 8, r.top() + 5, avail_w - 4, 16),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            title_el,
        )

        # Stage pill on far left
        sf = QFont(self.family)
        sf.setPixelSize(9)
        sf.setWeight(QFont.Weight.Bold)
        p.setFont(sf)
        p.setPen(glow_col if is_dark else p_col.darker(118))
        p.drawText(
            QRectF(r.left() + 8, r.top() + 5, 62, 16),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            stage,
        )

        # Subtitle: Persian occurrence + recurrence badge
        sub_txt = rem_mod.format_occ_persian(self.occ)
        if (self.rem.recurrence or "none") != "none":
            sub_txt += f"  •  {rem_mod.RECURRENCE_LABEL.get(self.rem.recurrence, '')}"
        sub_f = QFont(self.family)
        sub_f.setPixelSize(10)
        p.setFont(sub_f)
        p.setPen(theme.qc(self.pal.muted))
        p.drawText(
            QRectF(r.left() + 8, r.top() + 21, avail_w - 4, 14),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            sub_txt,
        )

        # Bottom chromatic proximity spectrum bar (fills right -> left cleanly in RTL)
        bar_r = QRectF(r.left() + 8, r.bottom() - 6.0, r.width() - 16, 3.4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 28) if is_dark else QColor(15, 23, 42, 22))
        p.drawRoundedRect(bar_r, 1.7, 1.7)

        fill_w = max(10.0, bar_r.width() * closeness)
        fill_r = QRectF(bar_r.right() - fill_w, bar_r.top(), fill_w, bar_r.height())
        cat_viv = rem_mod._boost_vibrance(cat_col, min_sat=225, l_min=122, l_max=176)
        p.setBrush(QColor(p_col.red(), p_col.green(), p_col.blue(), 68))
        p.drawRoundedRect(fill_r.adjusted(-1.0, -1.2, 1.0, 1.2), 2.2, 2.2)
        lg = QLinearGradient(fill_r.topRight(), fill_r.topLeft())
        lg.setColorAt(0.0, cat_viv)
        lg.setColorAt(0.55, p_col)
        lg.setColorAt(1.0, glow_col)
        p.setBrush(lg)
        p.drawRoundedRect(fill_r, 1.7, 1.7)
        p.end()


class _ArchiveRowCard(QPushButton):
    """Compact row representing a completed or archived (soft-deleted) reminder."""

    restore_requested = Signal(str)
    purge_requested = Signal(str)

    def __init__(self, rem: rem_mod.Reminder, pal: theme.Palette, family: str, parent=None):
        super().__init__(parent)
        self.rem = rem
        self.pal = pal
        self.family = family
        self.setFixedHeight(44)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("کلیک یا راست‌کلیک: بازگردانی یا حذف همیشگی")
        self.clicked.connect(lambda: self._exec_menu(self.mapToGlobal(self.rect().center())))

    def _exec_menu(self, global_pos) -> None:
        menu = QMenu(self)
        menu.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        menu.setFont(QFont(self.family, 10))
        is_dark = theme.qc(self.pal.bg_top).lightness() < 128
        ic_restore = svg_qicon("undo", "#34D399" if is_dark else "#059669", 18)
        ic_purge = svg_qicon("trash", "#F87171" if is_dark else "#DC2626", 18)
        act_res = menu.addAction(ic_restore, "بازگردانی به لیست")
        act_res.triggered.connect(lambda: self.restore_requested.emit(self.rem.id))
        act_del = menu.addAction(ic_purge, "حذف همیشگی")
        act_del.triggered.connect(lambda: self.purge_requested.emit(self.rem.id))
        menu.exec(global_pos)

    def contextMenuEvent(self, event):  # noqa: N802
        self._exec_menu(event.globalPos())

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        is_dark = theme.qc(self.pal.bg_top).lightness() < 128
        is_del = bool(getattr(self.rem, "deleted", False))

        st_col = QColor("#F87171" if is_dark else "#DC2626") if is_del else QColor("#34D399" if is_dark else "#059669")
        st_lbl = "حذف‌شده" if is_del else "انجام شد"
        cat_col = QColor(self.rem.color or rem_mod.category_info(self.rem.category)[1])

        bg = (
            QColor(st_col.red(), st_col.green(), st_col.blue(), 26 if self.underMouse() else 14)
            if is_dark
            else QColor(st_col.red(), st_col.green(), st_col.blue(), 22 if self.underMouse() else 12)
        )
        bd = QColor(st_col.red(), st_col.green(), st_col.blue(), 135 if self.underMouse() else 65)
        p.setPen(QPen(bd, 1.0))
        p.setBrush(bg)
        p.drawRoundedRect(r, 9, 9)

        icon_r = QRectF(r.right() - 32, r.center().y() - 12, 24, 24)
        p.save()
        p.setOpacity(0.75 if is_del else 0.92)
        rem_mod.paint_category_icon(p, icon_r, self.rem.category, cat_col, with_badge=True)
        p.restore()

        tf = QFont(self.family)
        tf.setPixelSize(11)
        tf.setWeight(QFont.Weight.DemiBold)
        tf.setStrikeOut(True)
        p.setFont(tf)
        tc = QColor(theme.qc(self.pal.text))
        tc.setAlpha(185 if is_del else 220)
        p.setPen(tc)
        avail_w = max(40.0, r.width() - 48)
        title_el = QFontMetricsF(tf).elidedText(self.rem.title, Qt.TextElideMode.ElideRight, avail_w - 58)
        p.drawText(
            QRectF(r.left() + 8, r.top() + 5, avail_w - 4, 16),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            title_el,
        )

        sf = QFont(self.family)
        sf.setPixelSize(9)
        sf.setWeight(QFont.Weight.Bold)
        p.setFont(sf)
        p.setPen(st_col)
        p.drawText(
            QRectF(r.left() + 8, r.top() + 5, 58, 16),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            st_lbl,
        )

        jm = max(1, min(12, int(self.rem.jm or 1)))
        clock = f"{jalali.fa_num(self.rem.hour, 2)}:{jalali.fa_num(self.rem.minute, 2)}"
        sub_txt = f"\u200f{jalali.fa_num(self.rem.jd)} {jalali.MONTHS[jm - 1]} · \u200e{clock}\u200f"
        sub_f = QFont(self.family)
        sub_f.setPixelSize(10)
        p.setFont(sub_f)
        p.setPen(theme.qc(self.pal.muted))
        p.drawText(
            QRectF(r.left() + 8, r.top() + 22, avail_w - 4, 14),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            sub_txt,
        )
        p.end()


class UpcomingRemindersPanel(QFrame):
    """Compact panel inside Calendar sidebar showing upcoming reminders, quick add & Archive."""

    add_requested = Signal()
    pin_widget_requested = Signal(str)
    edit_requested = Signal(str)
    complete_requested = Signal(str)
    delete_requested = Signal(str)
    restore_requested = Signal(str)
    purge_requested = Signal(str)
    purge_all_requested = Signal()

    def __init__(self, pal: theme.Palette, family: str, parent=None):
        super().__init__(parent)
        self.pal = pal
        self.family = family
        self._mode = "active"
        self._all_items: list[rem_mod.Reminder] = []
        self.setObjectName("Card")

        v = QVBoxLayout(self)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(6)

        hdr = QHBoxLayout()
        hdr.setSpacing(6)
        self.lbl_title = QLabel("یادآورهای پیش‌رو")
        tf = QFont(family)
        tf.setPixelSize(12)
        tf.setWeight(QFont.Weight.Bold)
        self.lbl_title.setFont(tf)
        hdr.addWidget(self.lbl_title)
        hdr.addStretch(1)
        self.btn_add = QPushButton("+ یادآور")
        self.btn_add.setFixedHeight(24)
        self.btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_add.clicked.connect(self.add_requested.emit)
        hdr.addWidget(self.btn_add)
        v.addLayout(hdr)

        # Compact segmented switcher: Upcoming vs History/Archive
        seg = QHBoxLayout()
        seg.setSpacing(4)
        self.btn_tab_active = QPushButton("پیش‌رو")
        self.btn_tab_archive = QPushButton("آرشیو")
        for b, mode in ((self.btn_tab_active, "active"), (self.btn_tab_archive, "archive")):
            b.setCheckable(True)
            b.setFixedHeight(24)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _c=False, m=mode: self.set_view_mode(m))
            seg.addWidget(b, 1)
        v.addLayout(seg)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: 0; }")
        rows_host = QWidget()
        self.rows_box = QVBoxLayout(rows_host)
        self.rows_box.setContentsMargins(0, 0, 0, 0)
        self.rows_box.setSpacing(6)
        self.rows_box.addStretch(1)
        scroll.setWidget(rows_host)
        v.addWidget(scroll, 1)

        self.lbl_empty = QLabel("راست‌کلیک روی هر روز تقویم برای ثبت یادآور")
        ef = QFont(family)
        ef.setPixelSize(10)
        self.lbl_empty.setFont(ef)
        self.lbl_empty.setWordWrap(True)
        self.lbl_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(self.lbl_empty)

        self.btn_purge_all = QPushButton("پاک‌کردن تاریخچه")
        self.btn_purge_all.setFixedHeight(24)
        self.btn_purge_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_purge_all.clicked.connect(self.purge_all_requested.emit)
        self.btn_purge_all.hide()
        v.addWidget(self.btn_purge_all)

        self.set_palette(pal)

    def set_view_mode(self, mode: str) -> None:
        self._mode = "archive" if mode == "archive" else "active"
        self.lbl_title.setText("تاریخچه و آرشیو" if self._mode == "archive" else "یادآورهای پیش‌رو")
        self._sync_tab_styles()
        self._rebuild_rows()

    def _sync_tab_styles(self) -> None:
        pal = self.pal
        is_dark = theme.qc(pal.bg_top).lightness() < 128
        idle_bg = "rgba(255,255,255,14)" if is_dark else "rgba(15,23,42,10)"
        act_bg = theme._mix(pal.bg_top, pal.accent, 0.24)
        for btn, mode in ((self.btn_tab_active, "active"), (self.btn_tab_archive, "archive")):
            on = (self._mode == mode)
            btn.setChecked(on)
            if on:
                btn.setStyleSheet(
                    f"QPushButton {{ background: {act_bg}; color: {pal.accent}; border: 1px solid {pal.accent}; "
                    "border-radius: 6px; padding: 0 6px; font-size: 10px; font-weight: bold; }}"
                )
            else:
                btn.setStyleSheet(
                    f"QPushButton {{ background: {idle_bg}; color: {pal.muted}; border: 1px solid {pal.border}; "
                    "border-radius: 6px; padding: 0 6px; font-size: 10px; }}"
                    f"QPushButton:hover {{ color: {pal.text}; border-color: {pal.accent}; }}"
                )

    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.lbl_title.setStyleSheet(f"color: {pal.accent}; background: transparent; border: 0;")
        self.lbl_empty.setStyleSheet(f"color: {pal.muted}; background: transparent; border: 0;")
        self.btn_add.setStyleSheet(
            f"QPushButton {{ background: {theme._mix(pal.bg_top, pal.accent, 0.20)}; color: {pal.accent}; "
            f"border: 1px solid {pal.accent}; border-radius: 6px; padding: 0 8px; font-size: 10px; font-weight: bold; }}"
            f"QPushButton:hover {{ background: {pal.accent}; color: {pal.today_text}; }}"
        )
        is_dark = theme.qc(pal.bg_top).lightness() < 128
        d_col = "#F87171" if is_dark else "#DC2626"
        self.btn_purge_all.setStyleSheet(
            f"QPushButton {{ background: rgba(248,113,113,22); color: {d_col}; border: 1px solid rgba(248,113,113,95); "
            "border-radius: 6px; padding: 0 8px; font-size: 10px; font-weight: 600; }}"
            f"QPushButton:hover {{ background: {d_col}; color: #FFFFFF; }}"
        )
        self._sync_tab_styles()
        for i in range(self.rows_box.count()):
            w = self.rows_box.itemAt(i).widget()
            if isinstance(w, (_ReminderRowCard, _ArchiveRowCard)):
                w.pal = pal
                w.update()

    def set_reminders(self, items: list[rem_mod.Reminder]) -> None:
        self._all_items = list(items or [])
        self._rebuild_rows()

    def _rebuild_rows(self) -> None:
        while self.rows_box.count() > 1:
            it = self.rows_box.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        upcoming = rem_mod.upcoming_reminders(self._all_items, limit=8)
        archived = rem_mod.archived_reminders(self._all_items, limit=50)
        self.btn_tab_active.setText(f"پیش‌رو ({jalali.fa_num(len(upcoming))})" if upcoming else "پیش‌رو")
        self.btn_tab_archive.setText(f"آرشیو ({jalali.fa_num(len(archived))})" if archived else "آرشیو")

        if self._mode == "archive":
            self.lbl_empty.setText("تاریخچه خالی است\nموارد انجام‌شده یا حذف‌شده اینجا نگهداری می‌شوند")
            self.lbl_empty.setVisible(not archived)
            self.btn_purge_all.setVisible(bool(archived))
            for rem in archived:
                card = _ArchiveRowCard(rem, self.pal, self.family)
                card.restore_requested.connect(self.restore_requested.emit)
                card.purge_requested.connect(self.purge_requested.emit)
                self.rows_box.insertWidget(max(0, self.rows_box.count() - 1), card)
        else:
            self.lbl_empty.setText("راست‌کلیک روی هر روز تقویم برای ثبت یادآور")
            self.lbl_empty.setVisible(not upcoming)
            self.btn_purge_all.hide()
            for rem, occ in upcoming:
                card = _ReminderRowCard(rem, occ, self.pal, self.family)
                card.clicked.connect(lambda _c=False, rid=rem.id: self.edit_requested.emit(rid))
                card.complete_requested.connect(self.complete_requested.emit)
                card.delete_requested.connect(self.delete_requested.emit)
                card.pin_widget_requested.connect(self.pin_widget_requested.emit)
                self.rows_box.insertWidget(max(0, self.rows_box.count() - 1), card)

    def _build_empty_context_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        menu.setFont(QFont(self.family, 10))
        act_add = menu.addAction(svg_qicon("reminder_card", self.pal.accent, 18), "+ یادآور")
        act_add.triggered.connect(self.add_requested.emit)
        return menu

    def contextMenuEvent(self, event):  # noqa: N802
        cur = self.childAt(event.pos())
        while cur is not None and cur is not self:
            if isinstance(cur, (_ReminderRowCard, _ArchiveRowCard)):
                event.ignore()
                return
            cur = cur.parentWidget()
        menu = self._build_empty_context_menu()
        menu.exec(event.globalPos())
        event.accept()
