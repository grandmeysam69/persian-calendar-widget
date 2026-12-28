"""Desktop board: Photoshop/Figma-grade interactive design canvas mirroring 1:1.

Features:
- Pixel rulers with cursor hairlines & selection span highlights
- Wallpaper / Checkerboard transparency backdrop toggle
- True WYSIWYG widget preview (glass card, accent bar, theme, shadow, opacity)
- Accurate zoom-to-cursor, 100% actual pixels (Ctrl+1), Fit (Ctrl+0), Focus Widget (Ctrl+2)
- Hand tool (H / Space+Drag / Middle-drag / Right-drag) + Select tool (V)
- Multi-select (Shift+Click / rubber-band), group move, Alt+Drag duplicate, Ctrl+D
- Alt-measure spacing guides to widget edges + Smart alignment snap guides
- Precision 4-corner item resize (rotation-aware) & 8-way content-safe widget resize
- Right-click context menus + floating Zoom HUD + item mini-toolbar + Trash drop zone
"""
from __future__ import annotations

import html
import math
import sys
import time

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QColorDialog, QMenu, QToolTip, QWidget

import jalali
import layout as layout_mod
import styles
import theme
import uikit
from layout import Item, Layout

HANDLE = 8.0
MIN_W, MIN_H = 24.0, 24.0
INNER_PAD = 4.0
DETACH_MARGIN = 18.0
RULER = 20.0


def rotated_bounds(w: float, h: float, angle: float) -> tuple[float, float]:
    rad = math.radians(float(angle) % 360)
    return (
        abs(w * math.cos(rad)) + abs(h * math.sin(rad)) + 2,
        abs(w * math.sin(rad)) + abs(h * math.cos(rad)) + 2,
    )


def base_size(bw: float, bh: float, angle: float) -> tuple[float, float]:
    rad = math.radians(float(angle) % 360)
    a, b = abs(math.cos(rad)), abs(math.sin(rad))
    det = a * a - b * b
    if abs(det) > 1e-3:
        w = (a * bw - b * bh) / det
        h = (a * bh - b * bw) / det
        if w > 10 and h > 10:
            return w, h
    k = max(1e-3, a + b)
    return max(10.0, bw / k), max(10.0, bh / k)


def item_json(item: Item) -> dict:
    return {
        "k": item.kind,
        "x": round(item.x, 1),
        "y": round(item.y, 1),
        "s": round(item.size, 1),
        "w": item.weight,
        "c": item.color,
        "a": round(item.angle, 1),
        **({} if item.visible else {"v": False}),
        **({"l": True} if item.locked else {}),
        **({"tid": item.target_id} if getattr(item, "target_id", "") else {}),
    }


def item_from_json(raw: dict) -> Item:
    return Item(
        str(raw.get("k", "day")),
        float(raw.get("x", 0)),
        float(raw.get("y", 0)),
        float(raw.get("s", 48)),
        int(raw.get("w", 400)),
        str(raw.get("c", "")),
        float(raw.get("a", 0)),
        bool(raw.get("v", True)),
        bool(raw.get("l", False)),
        str(raw.get("tid", "")),
    )


class Board(QWidget):
    """Photoshop/Figma-grade interactive desktop design canvas."""

    changed = Signal()
    selected_widget = Signal(int)
    selected_item = Signal(object)
    hint = Signal(str)
    preview = Signal()
    shortcut = Signal(str)
    zoom_changed = Signal(float)
    tool_changed = Signal(str)

    def __init__(self, family: str, pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.family = family
        self.pal = pal
        self.snap = None
        self.screen = QRectF(0, 0, 1920, 1080)
        self.avail_screen = QRectF(0, 0, 1920, 1032)
        self.widgets: list[dict] = []
        self.loose: list[Item] = []
        self.active = -1
        self.selected: Item | None = None
        self.zoom = 1.0
        self.pan = QPointF(0, 0)

        self.tool = "select"       # select | hand
        self.backdrop = "wallpaper"  # wallpaper | checker
        self.show_rulers = True
        self.grid_size = 64.0
        self.snap_to_grid = False

        self._mode: str | None = None
        self.multi: list[Item] = []
        self.multi_widgets: list[int] = []
        self._rubber: QRectF | None = None
        self._handle: str | None = None
        self._grab = QPointF()
        self._cursor_pos = QPointF(-1, -1)
        self._origin: QRectF | None = None
        self._pan_origin = QPointF()
        self._pan_moved = False
        self._right_pan = False
        self._angle0 = 0.0
        self._item_home: tuple[float, float] | None = None
        self._multi_homes: dict[int, tuple[float, float]] = {}
        self._items_origin: list[tuple[float, float]] = []
        self._drag_owner = -1
        self._drag_detached = False
        self._drag_screen_pos = QPointF()
        self._resize_anchor = QPointF()
        self._resize_size0 = 32.0
        self._resize_box0 = QRectF()
        self._drop_target = -1
        self._trash_hover = False
        self._guides: list[tuple[str, float, QRectF]] = []
        self._dirty = False
        self._feedback = None
        self._live_pill = ""
        self._hover_handle: tuple[str, str] | None = None
        self._hover_hud: str | None = None
        self._space_down = False
        self._alt_down = False

        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumHeight(280)

        self._last_clock_sec = int(time.time())
        self._origin_size: tuple[float, float] = (200.0, 90.0)
        self._anim = QTimer(self)
        self._anim.setInterval(50)
        self._anim.timeout.connect(self._tick_anim)
        self._anim.start()
        self.weather = None
        self.market = None
        self.reminders: list = []
        self.world_clocks: list[str] = []
        self.weather_anim: bool = True
        self.market_currency: str = "both"
        self.city_name: str = "تهران"

    def set_reminders(self, items: list | None) -> None:
        self.reminders = list(items or [])
        if self.snap is not None:
            self.snap._reminders = list(self.reminders)
        self.update()

    def set_world_clocks(self, city_ids: list[str] | None) -> None:
        self.world_clocks = list(city_ids or [])
        if self.snap is not None:
            self.snap._world_clocks = list(self.world_clocks)
        self.update()

    def set_market_weather(
        self,
        weather,
        market,
        weather_anim: bool = True,
        market_currency: str = "both",
        city: str = "تهران",
    ) -> None:
        self.weather = weather
        self.market = market
        self.weather_anim = bool(weather_anim)
        self.market_currency = market_currency or "both"
        self.city_name = city or "تهران"
        if self.snap is not None:
            self.snap._weather = weather
            self.snap._market = market
            self.snap._market_currency = self.market_currency
        self.update()

    def _tick_anim(self) -> None:
        if self._feedback is not None and time.monotonic() >= self._feedback[1]:
            self._feedback = None
        cur_sec = int(time.time())
        clock_tick = False
        if cur_sec != self._last_clock_sec:
            self._last_clock_sec = cur_sec
            clock_tick = any(
                getattr(it, "kind", "") in layout_mod.LIVE_CLOCK_KINDS
                for w in self.widgets for it in w["layout"].items
            ) or any(getattr(it, "kind", "") in layout_mod.LIVE_CLOCK_KINDS for it in self.loose)
        has_weather_anim = self.weather_anim and (
            any(getattr(it, "kind", "") in ("weather_card", "weather_icon", "rem_gauge") and getattr(it, "visible", True)
                for w in self.widgets for it in w["layout"].items)
            or any(getattr(it, "kind", "") in ("weather_card", "weather_icon", "rem_gauge") for it in self.loose)
        )
        if self._feedback is not None or self._drop_target >= 0 or clock_tick or has_weather_anim:
            self.update()

    # ------------------------------------------------------------------ #
    #  model
    # ------------------------------------------------------------------ #
    def set_screen(self, rect, full_rect=None) -> None:
        # Store BOTH physical monitor (self.screen -> 1:1 coordinate frame)
        # and free work-area excluding taskbar (self.avail_screen -> clamp & taskbar edge).
        avail = QRectF(rect)
        full = QRectF(full_rect) if full_rect is not None else QRectF(rect)
        self.screen = full
        self.avail_screen = avail
        self.update()

    def _desktop_shell_info(self) -> tuple[str, str, float, bool]:
        """Return (os_kind, taskbar_edge, thickness_px, win_centered)."""
        if sys.platform.startswith("win"):
            os_kind = "windows"
        elif sys.platform == "darwin":
            os_kind = "macos"
        else:
            os_kind = "linux"

        full = self.screen if not self.screen.isNull() else QRectF(0, 0, 1920, 1080)
        avail = self.avail_screen if not self.avail_screen.isNull() else full
        diffs = {
            "bottom": max(0.0, float(full.bottom() - avail.bottom())),
            "top": max(0.0, float(avail.top() - full.top())),
            "left": max(0.0, float(avail.left() - full.left())),
            "right": max(0.0, float(full.right() - avail.right())),
        }
        edge = max(diffs, key=lambda k: diffs[k])
        thickness = diffs[edge]
        if thickness < 4.0:
            edge = "bottom"
            thickness = 48.0

        win_centered = True
        if os_kind == "windows":
            try:
                import winreg
                with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
                ) as k:
                    val, _ = winreg.QueryValueEx(k, "TaskbarAl")
                    win_centered = (int(val) != 0)
            except Exception:
                win_centered = True
        return os_kind, edge, thickness, win_centered

    def _paint_desktop_shell(self, p: QPainter, ox: float, oy: float, w: float, h: float, s: float, dark: bool) -> None:
        """Render OS-accurate desktop shell: opposite-polarity Taskbar placed on exact OS bar rect + 30% icons."""
        os_kind, edge, raw_thick, win_centered = self._desktop_shell_info()
        bar_t = max(14.0, raw_thick * s)

        # Opposite polarity for strong contrast: Dark canvas -> Light frosted taskbar; Light canvas -> Dark taskbar
        bar_light = bool(dark)
        p.save()
        if bar_light:
            bar_g_top = QColor(238, 243, 251, 236)
            bar_g_bot = QColor(220, 228, 242, 242)
            rim_col = QColor(255, 255, 255, 210)
            outer_shadow = QColor(0, 0, 0, 65)
            fg_col = QColor(15, 23, 42, 230)
            sub_col = QColor(71, 85, 105, 215)
            pill_bg = QColor(255, 255, 255, 195)
            pill_bd = QColor(148, 163, 184, 140)
            tile_bg = QColor(255, 255, 255, 130)
        else:
            bar_g_top = QColor(22, 29, 44, 240)
            bar_g_bot = QColor(12, 17, 28, 248)
            rim_col = QColor(255, 255, 255, 48)
            outer_shadow = QColor(0, 0, 0, 95)
            fg_col = QColor(241, 245, 249, 235)
            sub_col = QColor(148, 163, 184, 210)
            pill_bg = QColor(255, 255, 255, 28)
            pill_bd = QColor(255, 255, 255, 52)
            tile_bg = QColor(255, 255, 255, 26)

        if edge == "bottom":
            tb = QRectF(ox, oy + h - bar_t, w, bar_t)
            bar_grad = QLinearGradient(tb.topLeft(), tb.bottomLeft())
            rim_line = (QPointF(tb.left(), tb.top() + 0.5), QPointF(tb.right(), tb.top() + 0.5))
            sh_rect = QRectF(tb.left(), tb.top() - 3.0, w, 3.0)
        elif edge == "top":
            tb = QRectF(ox, oy, w, bar_t)
            bar_grad = QLinearGradient(tb.topLeft(), tb.bottomLeft())
            rim_line = (QPointF(tb.left(), tb.bottom() - 0.5), QPointF(tb.right(), tb.bottom() - 0.5))
            sh_rect = QRectF(tb.left(), tb.bottom(), w, 3.0)
        elif edge == "left":
            tb = QRectF(ox, oy, bar_t, h)
            bar_grad = QLinearGradient(tb.topLeft(), tb.topRight())
            rim_line = (QPointF(tb.right() - 0.5, tb.top()), QPointF(tb.right() - 0.5, tb.bottom()))
            sh_rect = QRectF(tb.right(), tb.top(), 3.0, h)
        else:
            tb = QRectF(ox + w - bar_t, oy, bar_t, h)
            bar_grad = QLinearGradient(tb.topLeft(), tb.topRight())
            rim_line = (QPointF(tb.left() + 0.5, tb.top()), QPointF(tb.left() + 0.5, tb.bottom()))
            sh_rect = QRectF(tb.left() - 3.0, tb.top(), 3.0, h)

        bar_grad.setColorAt(0.0, bar_g_top)
        bar_grad.setColorAt(1.0, bar_g_bot)

        if os_kind == "macos" and edge != "top":
            mb = QRectF(ox, oy, w, max(12.0, bar_t * 0.55))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bar_grad)
            p.drawRect(mb)
            dock = tb.adjusted(w * 0.28, 3, -w * 0.28, -3) if edge == "bottom" else tb.adjusted(3, h * 0.24, -3, -h * 0.24)
            p.setPen(QPen(rim_col, 1.0))
            p.setBrush(bar_grad)
            p.drawRoundedRect(dock, 8, 8)
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(outer_shadow)
            p.drawRect(sh_rect)
            p.setBrush(bar_grad)
            p.drawRect(tb)
            p.setPen(QPen(rim_col, 1.0))
            p.drawLine(*rim_line)

            horiz = edge in ("bottom", "top")
            icon_sz = max(9.0, min(15.0, bar_t * 0.52))
            gap = max(5.0, icon_sz * 0.42)
            search_w = max(44.0, min(72.0, w * 0.085))
            tray_w = max(72.0, min(96.0, w * 0.13))
            if horiz:
                n_apps = 4
                group_w = icon_sz + gap + search_w + gap + n_apps * (icon_sz + 4.0) + (n_apps - 1) * gap
                if os_kind == "windows" and win_centered:
                    sx = max(tb.left() + 12.0, min(tb.right() - tray_w - group_w - 8.0, tb.center().x() - group_w * 0.5))
                else:
                    sx = tb.left() + 12.0
                cy = tb.center().y()

                # Start icon: realistic 4-pane Windows logo or Linux launcher
                p.setPen(Qt.PenStyle.NoPen)
                if os_kind == "windows":
                    pw = (icon_sz - 2.0) / 2.0
                    p.setBrush(QColor("#0284C7" if bar_light else "#38BDF8"))
                    p.drawRoundedRect(QRectF(sx, cy - icon_sz / 2, pw, pw), 1.0, 1.0)
                    p.drawRoundedRect(QRectF(sx + pw + 1.5, cy - icon_sz / 2, pw, pw), 1.0, 1.0)
                    p.setBrush(QColor("#0369A1" if bar_light else "#0EA5E9"))
                    p.drawRoundedRect(QRectF(sx, cy - icon_sz / 2 + pw + 1.5, pw, pw), 1.0, 1.0)
                    p.drawRoundedRect(QRectF(sx + pw + 1.5, cy - icon_sz / 2 + pw + 1.5, pw, pw), 1.0, 1.0)
                else:
                    p.setBrush(QColor("#38BDF8"))
                    p.drawEllipse(QPointF(sx + icon_sz / 2, cy), icon_sz * 0.44, icon_sz * 0.44)
                sx += icon_sz + gap

                # Realistic rounded Search bar with magnifier icon + "Search"
                sr = QRectF(sx, cy - icon_sz * 0.56, search_w, icon_sz * 1.12)
                p.setBrush(pill_bg)
                p.setPen(QPen(pill_bd, 0.9))
                p.drawRoundedRect(sr, sr.height() * 0.5, sr.height() * 0.5)
                mg_r = icon_sz * 0.24
                mg_c = QPointF(sr.left() + 7.5, sr.center().y() - 0.5)
                p.setPen(QPen(sub_col, 1.1))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(mg_c, mg_r, mg_r)
                p.drawLine(QPointF(mg_c.x() + mg_r * 0.7, mg_c.y() + mg_r * 0.7),
                           QPointF(mg_c.x() + mg_r * 1.45, mg_c.y() + mg_r * 1.45))
                sf = QFont(self.family)
                sf.setPixelSize(max(7, int(bar_t * 0.30)))
                p.setFont(sf)
                p.setPen(sub_col)
                p.drawText(QRectF(sr.left() + 14.0, sr.top(), sr.width() - 18.0, sr.height()),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "Search")
                sx += search_w + gap

                # Realistic pinned taskbar apps (Explorer folder, Edge sphere, Settings, Active Calendar widget)
                pad_r = icon_sz + 4.0
                r_app = QRectF(sx, cy - pad_r / 2, pad_r, pad_r)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(tile_bg)
                p.drawRoundedRect(r_app, 3.0, 3.0)
                p.setBrush(QColor("#F59E0B"))
                p.drawRoundedRect(r_app.adjusted(3, 4.5, -3, -3), 1.5, 1.5)
                p.setBrush(QColor("#0284C7"))
                p.drawRect(QRectF(r_app.left() + 5.5, r_app.bottom() - 5.5, pad_r - 11.0, 2.5))
                sx += pad_r + gap

                r_app = QRectF(sx, cy - pad_r / 2, pad_r, pad_r)
                p.setBrush(tile_bg)
                p.drawRoundedRect(r_app, 3.0, 3.0)
                p.setBrush(QColor("#0EA5E9"))
                p.drawEllipse(r_app.center(), icon_sz * 0.38, icon_sz * 0.38)
                p.setBrush(QColor("#10B981"))
                p.drawPie(r_app.adjusted(3.5, 3.5, -3.5, -3.5), 30 * 16, 150 * 16)
                sx += pad_r + gap

                r_app = QRectF(sx, cy - pad_r / 2, pad_r, pad_r)
                p.setBrush(QColor(255, 255, 255, 180 if bar_light else 45))
                p.drawRoundedRect(r_app, 3.5, 3.5)
                p.setBrush(QColor("#10B981"))
                p.drawRoundedRect(r_app.adjusted(3.2, 3.2, -3.2, -3.2), 2.5, 2.5)
                p.setBrush(QColor("#0284C7" if bar_light else "#38BDF8"))
                p.drawRoundedRect(QRectF(r_app.center().x() - 4.0, tb.bottom() - 2.5, 8.0, 2.0), 1.0, 1.0)
                sx += pad_r + gap

                r_app = QRectF(sx, cy - pad_r / 2, pad_r, pad_r)
                p.setBrush(tile_bg)
                p.drawRoundedRect(r_app, 3.0, 3.0)
                p.setBrush(QColor("#334155"))
                p.drawRoundedRect(r_app.adjusted(3, 3.5, -3, -3.5), 2.0, 2.0)

                t_str = jalali.fa_digits(time.strftime("%H:%M"))
                if self.snap is not None:
                    d_str = f"{jalali.fa_num(self.snap.jm):0>2}/{jalali.fa_num(self.snap.jd):0>2}"
                else:
                    d_str = jalali.fa_digits(time.strftime("%m/%d"))

                tf = QFont(self.family)
                tf.setWeight(QFont.Weight.DemiBold)
                df = QFont(self.family)
                if bar_t >= 26.0:
                    tf.setPixelSize(max(8, int(bar_t * 0.30)))
                    df.setPixelSize(max(7, int(bar_t * 0.24)))
                    w_t = QFontMetricsF(tf).horizontalAdvance(t_str)
                    w_d = QFontMetricsF(df).horizontalAdvance(d_str)
                    dt_w = max(w_t, w_d) + 8.0
                    dt_box = QRectF(tb.right() - dt_w - 6.0, tb.top() + 1.0, dt_w, tb.height() - 2.0)
                    p.setFont(tf)
                    p.setPen(fg_col)
                    p.drawText(QRectF(dt_box.left(), dt_box.top() + 1.0, dt_box.width(), dt_box.height() * 0.48),
                               Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, t_str)
                    p.setFont(df)
                    p.setPen(sub_col)
                    p.drawText(QRectF(dt_box.left(), dt_box.top() + dt_box.height() * 0.48, dt_box.width(), dt_box.height() * 0.48),
                               Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, d_str)
                else:
                    tf.setPixelSize(max(7, int(bar_t * 0.44)))
                    dt_w = QFontMetricsF(tf).horizontalAdvance(t_str) + 8.0
                    dt_box = QRectF(tb.right() - dt_w - 6.0, tb.top(), dt_w, tb.height())
                    p.setFont(tf)
                    p.setPen(fg_col)
                    p.drawText(dt_box, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, t_str)

                # Well-spaced System Tray icons cleanly to the left of dt_box (no overlap!)
                ic_x = dt_box.left() - 12.0
                # Battery
                p.setPen(QPen(fg_col, 0.9))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(QRectF(ic_x - 5.0, cy - 3.0, 9.0, 6.0), 1.2, 1.2)
                p.setBrush(fg_col)
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRect(QRectF(ic_x - 3.8, cy - 1.8, 5.5, 3.6))
                p.drawRect(QRectF(ic_x + 4.2, cy - 1.3, 1.2, 2.6))
                ic_x -= 16.0
                # Wi-Fi arc + dot
                p.setPen(QPen(fg_col, 1.0))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawArc(QRectF(ic_x - 4.0, cy - 3.5, 8.0, 8.0), 40 * 16, 100 * 16)
                p.setBrush(fg_col)
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(ic_x, cy + 2.2), 1.1, 1.1)
                ic_x -= 13.0
                # Tray chevron ^
                p.setPen(QPen(sub_col, 1.0))
                p.drawLine(QPointF(ic_x - 2.5, cy + 1.2), QPointF(ic_x, cy - 1.4))
                p.drawLine(QPointF(ic_x, cy - 1.4), QPointF(ic_x + 2.5, cy + 1.2))
            else:
                cx = tb.center().x()
                sy = tb.top() + 12.0
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#0284C7" if bar_light else "#38BDF8"))
                p.drawRoundedRect(QRectF(cx - icon_sz / 2, sy, icon_sz, icon_sz), 2.5, 2.5)
                sy += icon_sz + gap * 1.4
                for tc in ("#F59E0B", "#0EA5E9", "#10B981", "#64748B"):
                    p.setBrush(QColor(tc))
                    p.drawRoundedRect(QRectF(cx - icon_sz * 0.44, sy, icon_sz * 0.88, icon_sz * 0.88), 2.5, 2.5)
                    sy += icon_sz + gap

        # 2 non-clickable desktop icons at 30% opacity (This PC / My Computer & Recycle Bin)
        p.setOpacity(0.30)
        left_pad = (bar_t + 14.0) if edge == "left" else 16.0
        top_pad = (bar_t + 14.0) if (edge == "top" or os_kind == "macos") else 16.0
        ic_w = max(28.0, min(42.0, 56.0 * max(0.55, s)))
        ic_h = ic_w * 0.86
        lbl_f = QFont(self.family)
        lbl_f.setPixelSize(max(8, int(round(ic_w * 0.25))))
        lbl_f.setWeight(QFont.Weight.DemiBold)
        lbl_col = QColor("#FFFFFF") if dark else QColor("#0F172A")

        pc_label = "This PC" if os_kind == "windows" else "My Computer"
        r_pc = QRectF(ox + left_pad, oy + top_pad, ic_w, ic_h)
        scr = QRectF(r_pc.left() + ic_w * 0.12, r_pc.top() + 2, ic_w * 0.76, ic_h * 0.68)
        p.setPen(QPen(QColor("#94A3B8"), 1.3))
        p.setBrush(QColor("#1E3A5F"))
        p.drawRoundedRect(scr, 3.0, 3.0)
        mg = QLinearGradient(scr.topLeft(), scr.bottomRight())
        mg.setColorAt(0.0, QColor("#38BDF8"))
        mg.setColorAt(1.0, QColor("#2563EB"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(mg)
        p.drawRoundedRect(scr.adjusted(2.2, 2.2, -2.2, -2.2), 1.8, 1.8)
        p.setBrush(QColor("#CBD5E1"))
        p.drawRect(QRectF(scr.center().x() - ic_w * 0.08, scr.bottom(), ic_w * 0.16, ic_h * 0.14))
        p.drawRoundedRect(QRectF(scr.center().x() - ic_w * 0.22, scr.bottom() + ic_h * 0.12, ic_w * 0.44, 2.6), 1.2, 1.2)
        p.setFont(lbl_f)
        p.setPen(lbl_col)
        p.drawText(QRectF(r_pc.left() - 10, r_pc.bottom() + 2, ic_w + 20, 14), Qt.AlignmentFlag.AlignCenter, pc_label)

        r_rb = QRectF(ox + left_pad, r_pc.bottom() + 22, ic_w, ic_h)
        bx = r_rb.center().x() - ic_w * 0.28
        bw = ic_w * 0.56
        by = r_rb.top() + ic_h * 0.18
        bh = ic_h * 0.72
        bin_path = QPainterPath()
        bin_path.moveTo(bx, by)
        bin_path.lineTo(bx + bw, by)
        bin_path.lineTo(bx + bw * 0.88, by + bh)
        bin_path.lineTo(bx + bw * 0.12, by + bh)
        bin_path.closeSubpath()
        p.setPen(QPen(QColor("#CBD5E1" if dark else "#475569"), 1.3))
        p.setBrush(QColor("#64748B" if dark else "#94A3B8"))
        p.drawPath(bin_path)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#E2E8F0" if dark else "#475569"))
        p.drawRoundedRect(QRectF(bx - 2, by - 3.5, bw + 4, 3.0), 1.2, 1.2)
        p.drawRoundedRect(QRectF(bx + bw * 0.34, by - 5.5, bw * 0.32, 2.2), 1.0, 1.0)
        p.setPen(QPen(QColor("#1E293B" if dark else "#F8FAFC"), 1.0))
        for rx_f in (0.34, 0.50, 0.66):
            p.drawLine(QPointF(bx + bw * rx_f, by + 3.5), QPointF(bx + bw * rx_f, by + bh - 3.5))
        p.setPen(lbl_col)
        p.drawText(QRectF(r_rb.left() - 10, r_rb.bottom() + 2, ic_w + 20, 14), Qt.AlignmentFlag.AlignCenter, "Recycle Bin")
        p.restore()

    def set_tool(self, tool: str) -> None:
        if tool in ("select", "hand") and tool != self.tool:
            self.tool = tool
            self.tool_changed.emit(tool)
            self.setCursor(Qt.CursorShape.OpenHandCursor if tool == "hand" else Qt.CursorShape.ArrowCursor)
            self.update()

    def set_backdrop(self, mode: str) -> None:
        self.backdrop = "checker" if mode == "checker" else "wallpaper"
        self.update()

    def _counterpart(self, item, old_widgets, old_loose, widgets, loose):
        if item is None:
            return None
        if item in old_loose:
            index = old_loose.index(item)
            return loose[index] if index < len(loose) else None
        for wi, widget in enumerate(old_widgets):
            items = widget["layout"].items
            if item in items:
                index = items.index(item)
                if wi < len(widgets):
                    fresh = widgets[wi]["layout"].items
                    if index < len(fresh):
                        return fresh[index]
                return None
        return None

    def set_widgets(self, widgets: list[dict], loose: list[Item] | None = None) -> None:
        previous = self.active
        old_widgets, old_loose = self.widgets, self.loose
        selected = self.selected
        multi = list(self.multi)
        self.widgets = widgets
        if loose is not None:
            self.loose = loose
        fresh_selected = self._counterpart(
            selected, old_widgets, old_loose, self.widgets, self.loose
        )
        if selected is not None and fresh_selected is None:
            self._mode = None
        self.selected = fresh_selected
        self.multi = [
            m
            for m in (
                self._counterpart(i, old_widgets, old_loose, self.widgets, self.loose)
                for i in multi
            )
            if m is not None
        ]
        self.multi_widgets = [i for i in getattr(self, "multi_widgets", []) if i < len(self.widgets)]
        self.active = min(previous, len(self.widgets) - 1) if self.widgets else -1
        self.update()

    def snapshot(self) -> dict:
        widgets = []
        for widget in self.widgets:
            rect = widget["rect"]
            widgets.append({
                "rect": [rect.x(), rect.y(), rect.width(), rect.height()],
                "size": list(widget.get("size") or (rect.width(), rect.height())),
                "rotation": widget.get("rotation", 0),
                "color": widget.get("color", "#7DE3FF"),
                "theme": widget.get("theme", "silver"),
                "bg_style": str(widget.get("bg_style") or ("card" if widget["layout"].card else "aura")),
                "bg_scale": float(widget.get("bg_scale", 1.0)),
                "bg_spread": float(widget.get("bg_spread", 0.55)),
                "bg_alpha": float(widget.get("bg_alpha", 0.60)),
                "opacity": float(widget.get("opacity", 1.0)),
                "shadow": bool(widget.get("shadow", True)),
                "layout": widget["layout"].to_json(),
            })
        return {
            "widgets": widgets,
            "loose": [item_json(i) for i in self.loose],
            "active": self.active,
        }

    def restore(self, data: dict) -> None:
        widgets = []
        for entry in data.get("widgets", []):
            rect = QRectF(*entry["rect"])
            lay = Layout.from_json(entry.get("layout") or {})
            widgets.append({
                "rect": rect,
                "size": tuple(entry.get("size") or (rect.width(), rect.height())),
                "rotation": entry.get("rotation", 0),
                "color": entry.get("color", "#7DE3FF"),
                "theme": entry.get("theme", "silver"),
                "bg_style": str(entry.get("bg_style") or ("card" if lay.card else "aura")),
                "bg_scale": float(entry.get("bg_scale", 1.0)),
                "bg_spread": float(entry.get("bg_spread", 0.55)),
                "bg_alpha": float(entry.get("bg_alpha", 0.60)),
                "opacity": float(entry.get("opacity", 1.0)),
                "shadow": bool(entry.get("shadow", True)),
                "layout": lay,
            })
        self.widgets = widgets
        self.loose = [item_from_json(x) for x in data.get("loose", [])]
        self.active = min(int(data.get("active", 0)), len(widgets) - 1) if widgets else -1
        self.selected = None
        self.multi = []
        self.multi_widgets = []
        self._mode = None
        self.selected_item.emit(None)
        self.selected_widget.emit(self.active)
        self.update()

    def set_loose(self, loose: list[Item]) -> None:
        self.loose = loose
        self.update()

    def loose_json(self) -> list[dict]:
        return [item_json(item) for item in self.loose]

    def set_active(self, index: int) -> None:
        self.active = index
        self.update()

    def set_snapshot(self, snap) -> None:
        self.snap = snap
        self.update()

    def active_layout(self) -> Layout | None:
        if 0 <= self.active < len(self.widgets):
            return self.widgets[self.active]["layout"]
        return None

    def owner_of(self, item: Item | None) -> int:
        if item is None:
            return -1
        for idx, w in enumerate(self.widgets):
            if item in w["layout"].items:
                return idx
        return -1

    # ------------------------------------------------------------------ #
    #  transform: screen <-> board + zoom/pan
    # ------------------------------------------------------------------ #
    def _ruler_off(self) -> float:
        return RULER if self.show_rulers else 0.0

    def _fit_scale(self) -> float:
        if self.screen.width() <= 0 or self.screen.height() <= 0:
            return 1.0
        r = self._ruler_off()
        pad = 26.0
        avail_w = max(40.0, self.width() - r - pad * 2)
        avail_h = max(40.0, self.height() - r - pad * 2)
        return min(avail_w / self.screen.width(), avail_h / self.screen.height())

    def _scale(self) -> float:
        return self._fit_scale() * self.zoom

    def _clamp_pan(self) -> None:
        r = self._ruler_off()
        s = self._scale()
        w = self.screen.width() * s
        h = self.screen.height() * s
        vp_w = max(80.0, self.width() - r)
        vp_h = max(80.0, self.height() - r)
        max_x = max(32.0, (w - vp_w) * 0.5 + 90.0) if w > vp_w else max(24.0, (vp_w - w) * 0.4)
        max_y = max(32.0, (h - vp_h) * 0.5 + 90.0) if h > vp_h else max(24.0, (vp_h - h) * 0.4)
        self.pan.setX(max(-max_x, min(max_x, self.pan.x())))
        self.pan.setY(max(-max_y, min(max_y, self.pan.y())))

    def _offset(self):
        r = self._ruler_off()
        s = self._scale()
        w = self.screen.width() * s
        h = self.screen.height() * s
        ox = r + (self.width() - r - w) / 2.0 + self.pan.x()
        oy = r + (self.height() - r - h) / 2.0 + self.pan.y()
        return ox, oy, s, w, h

    def to_board(self, rect) -> QRectF:
        ox, oy, s, _w, _h = self._offset()
        return QRectF(
            ox + (rect.x() - self.screen.x()) * s,
            oy + (rect.y() - self.screen.y()) * s,
            rect.width() * s,
            rect.height() * s,
        )

    def to_board_point(self, pt: QPointF) -> QPointF:
        ox, oy, s, _w, _h = self._offset()
        return QPointF(
            ox + (pt.x() - self.screen.x()) * s,
            oy + (pt.y() - self.screen.y()) * s,
        )

    def to_screen(self, pos: QPointF) -> QPointF:
        ox, oy, s, _w, _h = self._offset()
        s = max(1e-4, s)
        return QPointF(
            (pos.x() - ox) / s + self.screen.x(),
            (pos.y() - oy) / s + self.screen.y(),
        )

    def set_zoom(self, new_zoom: float, anchor: QPointF | None = None) -> None:
        old_zoom = self.zoom
        new_zoom = max(0.4, min(6.0, float(new_zoom)))
        if abs(new_zoom - old_zoom) < 1e-4:
            return
        r = self._ruler_off()
        if new_zoom <= 1.0:
            self.zoom = new_zoom
            self.pan = QPointF(0.0, 0.0)
            self.zoom_changed.emit(self.zoom)
            self.update()
            return

        if anchor is None:
            if 0 <= self.active < len(self.widgets):
                anchor = self.to_board(self.widgets[self.active]["rect"]).center()
            else:
                anchor = QPointF(r + (self.width() - r) / 2.0, r + (self.height() - r) / 2.0)
        scr_pt = self.to_screen(anchor)
        self.zoom = new_zoom
        s2 = self._scale()
        base_ox = r + (self.width() - r - self.screen.width() * s2) / 2.0
        base_oy = r + (self.height() - r - self.screen.height() * s2) / 2.0
        new_pan = QPointF(
            anchor.x() - base_ox - (scr_pt.x() - self.screen.x()) * s2,
            anchor.y() - base_oy - (scr_pt.y() - self.screen.y()) * s2,
        )
        # Smoothly ease pan back toward center as zoom approaches 1.0 when zooming out
        if new_zoom < old_zoom and new_zoom < 1.25:
            t = max(0.0, min(1.0, (new_zoom - 1.0) / 0.25))
            new_pan = QPointF(new_pan.x() * t, new_pan.y() * t)
        self.pan = new_pan
        self._clamp_pan()
        self.zoom_changed.emit(self.zoom)
        self.update()

    def reset_view(self) -> None:
        self.zoom = 1.0
        self.pan = QPointF(0, 0)
        self.zoom_changed.emit(self.zoom)
        self.update()

    def zoom_actual_pixels(self) -> None:
        """1:1 pixel zoom (Ctrl+1)."""
        fit = max(0.05, self._fit_scale())
        self.set_zoom(max(0.4, min(6.0, 1.0 / fit)))
        self.hint.emit("بزرگنمایی ۱۰۰٪ پیکسلی (۱:۱)")

    def focus_active_widget(self) -> None:
        """Zoom and center onto the active widget or selected loose item (Ctrl+2)."""
        target_rect = None
        hint_msg = ""
        if self.selected is not None and self.selected in self.loose and self.owner_of(self.selected) < 0:
            r_it = self._item_rect(self.selected)
            if r_it is not None:
                target_rect = r_it
                label = layout_mod.KIND_LABEL.get(self.selected.kind, self.selected.kind)
                hint_msg = f"تمرکز روی «{label}» (آواره)"
        elif 0 <= self.active < len(self.widgets):
            target_rect = self.widgets[self.active]["rect"]
            hint_msg = f"تمرکز روی ویجت {jalali.fa_num(self.active + 1)}"
        elif self.loose:
            r_it = self._item_rect(self.loose[0])
            if r_it is not None:
                target_rect = r_it
                hint_msg = "تمرکز روی آیتم آواره"
        if target_rect is None:
            self.reset_view()
            return
        r = self._ruler_off()
        avail_w = max(80.0, self.width() - r - 80.0)
        avail_h = max(80.0, self.height() - r - 90.0)
        tw = max(48.0, float(target_rect.width()))
        th = max(36.0, float(target_rect.height()))
        target_s = min(avail_w / tw, avail_h / th) * 0.72
        fit = max(0.05, self._fit_scale())
        self.zoom = max(0.5, min(6.0, target_s / fit))
        s2 = self._scale()
        cx_scr, cy_scr = target_rect.center().x(), target_rect.center().y()
        vp_cx = r + (self.width() - r) / 2.0
        vp_cy = r + (self.height() - r) / 2.0
        base_ox = r + (self.width() - r - self.screen.width() * s2) / 2.0
        base_oy = r + (self.height() - r - self.screen.height() * s2) / 2.0
        self.pan = QPointF(
            vp_cx - base_ox - (cx_scr - self.screen.x()) * s2,
            vp_cy - base_oy - (cy_scr - self.screen.y()) * s2,
        )
        self._clamp_pan()
        self.zoom_changed.emit(self.zoom)
        self.update()
        self.hint.emit(hint_msg)

    # ------------------------------------------------------------------ #
    #  HUD geometry
    # ------------------------------------------------------------------ #
    def _zoom_hud_rects(self) -> dict[str, QRectF]:
        h = 30.0
        margin = 12.0
        r = self._ruler_off()
        y = self.height() - h - margin
        x = r + margin
        return {
            "bar": QRectF(x, y, 212.0, h),
            "zoom_out": QRectF(x + 4, y + 3, 24.0, 24.0),
            "zoom_pct": QRectF(x + 30, y + 3, 44.0, 24.0),
            "zoom_in": QRectF(x + 76, y + 3, 24.0, 24.0),
            "fit": QRectF(x + 104, y + 3, 48.0, 24.0),
            "focus": QRectF(x + 155, y + 3, 53.0, 24.0),
        }

    def _trash_rect(self) -> QRectF:
        w, h = 156.0, 34.0
        r = self._ruler_off()
        return QRectF(r + (self.width() - r - w) / 2.0, self.height() - h - 14.0, w, h)

    def _item_toolbar_rects(self, box: QRectF) -> dict[str, QRectF]:
        bw, bh = 28.0, 24.0
        gap = 4.0
        keys = ("bold", "color", "dup", "detach", "delete")
        total = len(keys) * bw + (len(keys) - 1) * gap
        x = box.center().x() - total / 2.0
        y = box.top() - bh - (34.0 if self.selected in self.loose else 26.0)
        owner = self.owner_of(self.selected)
        if owner >= 0:
            wtop = self.to_board(self.widgets[owner]["rect"]).top()
            if y < wtop + 2.0 and y + bh > wtop - 26.0:
                y = wtop - bh - 28.0
        r = self._ruler_off()
        if y < r + 6.0:
            y = box.bottom() + 10.0
        x = max(r + 8.0, min(x, self.width() - total - 8.0))
        y = max(r + 6.0, min(y, self.height() - bh - 48.0))
        out = {"bg": QRectF(x - 4, y - 3, total + 8, bh + 6)}
        for idx, k in enumerate(keys):
            out[k] = QRectF(x + idx * (bw + gap), y, bw, bh)
        return out

    # ------------------------------------------------------------------ #
    #  geometry helpers
    # ------------------------------------------------------------------ #
    def _widget_frame(self, target) -> tuple[QPointF, float, float, float]:
        """Return (center_board, half_w_board, half_h_board, angle_deg) for a widget dict or QRectF."""
        if isinstance(target, dict):
            rect_b = self.to_board(target["rect"])
            s = self._scale()
            angle = float(target.get("rotation", 0) or 0)
            size = target.get("size") or (target["rect"].width(), target["rect"].height())
            return rect_b.center(), (float(size[0]) * s) / 2.0, (float(size[1]) * s) / 2.0, angle
        rect_b = QRectF(target)
        return rect_b.center(), rect_b.width() / 2.0, rect_b.height() / 2.0, 0.0

    @staticmethod
    def _rot_offset(center: QPointF, dx: float, dy: float, angle: float) -> QPointF:
        if not (angle % 360):
            return QPointF(center.x() + dx, center.y() + dy)
        rad = math.radians(angle)
        ca, sa = math.cos(rad), math.sin(rad)
        return QPointF(center.x() + dx * ca - dy * sa, center.y() + dx * sa + dy * ca)

    def _widget_handles(self, target) -> dict[str, QPointF]:
        c, hw, hh, ang = self._widget_frame(target)
        return {
            "nw": self._rot_offset(c, -hw, -hh, ang),
            "n": self._rot_offset(c, 0.0, -hh, ang),
            "ne": self._rot_offset(c, hw, -hh, ang),
            "e": self._rot_offset(c, hw, 0.0, ang),
            "se": self._rot_offset(c, hw, hh, ang),
            "s": self._rot_offset(c, 0.0, hh, ang),
            "sw": self._rot_offset(c, -hw, hh, ang),
            "w": self._rot_offset(c, -hw, 0.0, ang),
        }

    def _widget_rotate_handle(self, target) -> QPointF:
        c, _hw, hh, ang = self._widget_frame(target)
        return self._rot_offset(c, 0.0, -hh - 22.0, ang)

    def _widget_move_handles(self, target) -> dict[str, QPointF]:
        c, hw, _hh, ang = self._widget_frame(target)
        return {
            "move_l": self._rot_offset(c, -hw - 26.0, 0.0, ang),
            "move_r": self._rot_offset(c, hw + 26.0, 0.0, ang),
        }

    def _effective_item_angle(self, item: Item) -> float:
        owner = self.owner_of(item)
        if owner >= 0:
            return float(item.angle) + float(self.widgets[owner].get("rotation", 0) or 0)
        return float(item.angle)

    def _item_rect(self, item: Item) -> QRectF | None:
        if self.snap is None:
            return None
        if item.kind in layout_mod.ICON_SIZED_KINDS or item.kind in layout_mod.RICH_KINDS:
            rect, _ = layout_mod.item_rect(item, self.snap, self.family)
            return rect
        text = layout_mod.item_text(item, self.snap) or f"[{layout_mod.KIND_LABEL.get(item.kind, item.kind)}]"
        rect, _ = layout_mod.text_rect(item, text, self.family)
        owner = self.owner_of(item)
        return layout_mod.fitted_text_rect(item, rect, self.widgets[owner]["layout"] if owner >= 0 else None)

    def _item_box(self, item: Item) -> QRectF | None:
        rect = self._item_rect(item)
        if rect is None:
            return None
        if item in self.loose:
            return self.to_board(rect)
        owner = self.owner_of(item)
        if owner < 0:
            return None
        entry = self.widgets[owner]
        s = self._scale()
        c, hw, hh, ang = self._widget_frame(entry)
        card_tl = QPointF(c.x() - hw, c.y() - hh)
        iw = max(10.0, rect.width() * s)
        ih = max(10.0, rect.height() * s)
        uc = QPointF(card_tl.x() + rect.center().x() * s, card_tl.y() + rect.center().y() * s)
        rc = self._rot_offset(c, uc.x() - c.x(), uc.y() - c.y(), ang) if (ang % 360) else uc
        return QRectF(rc.x() - iw / 2.0, rc.y() - ih / 2.0, iw, ih)

    def _loose_box(self, item: Item) -> QRectF:
        rect = self._item_rect(item)
        return self.to_board(rect) if rect is not None else QRectF()

    def _item_handles(self, box: QRectF, angle: float = 0.0) -> dict[str, QPointF]:
        rad = math.radians(angle)
        cx, cy = box.center().x(), box.center().y()
        hw, hh = box.width() / 2.0, box.height() / 2.0

        def rot(px: float, py: float) -> QPointF:
            return QPointF(
                cx + px * math.cos(rad) - py * math.sin(rad),
                cy + px * math.sin(rad) + py * math.cos(rad),
            )

        return {
            "nw": rot(-hw, -hh),
            "ne": rot(hw, -hh),
            "sw": rot(-hw, hh),
            "se": rot(hw, hh),
        }

    def _item_rotate_handle(self, box: QRectF, angle: float = 0.0) -> QPointF:
        rad = math.radians(angle)
        cx, cy = box.center().x(), box.center().y()
        py = -box.height() / 2.0 - 16.0
        return QPointF(cx - py * math.sin(rad), cy + py * math.cos(rad))

    def _widget_index_at(self, pos: QPointF, margin: float = 0.0) -> int:
        point = self.to_screen(pos)
        for index in range(len(self.widgets) - 1, -1, -1):
            if self.widgets[index]["rect"].adjusted(-margin, -margin, margin, margin).contains(point):
                return index
        return -1

    def _widget_at(self, pos: QPointF) -> int:
        for index in range(len(self.widgets) - 1, -1, -1):
            w = self.widgets[index]
            c, hw, hh, ang = self._widget_frame(w)
            dx, dy = pos.x() - c.x(), pos.y() - c.y()
            if ang % 360:
                rad = math.radians(-ang)
                ca, sa = math.cos(rad), math.sin(rad)
                lx = dx * ca - dy * sa
                ly = dx * sa + dy * ca
            else:
                lx, ly = dx, dy
            if abs(lx) <= hw + 4.0 and abs(ly) <= hh + 4.0:
                return index
        return -1

    def _item_at(self, pos: QPointF) -> Item | None:
        order = list(range(len(self.widgets)))
        if 0 <= self.active < len(self.widgets):
            order.remove(self.active)
            order.append(self.active)
        for wi in reversed(order):
            for item in reversed(self.widgets[wi]["layout"].items):
                if not getattr(item, "visible", True) or getattr(item, "locked", False):
                    continue
                box = self._item_box(item)
                if box is not None and self._hit_rotated_box(pos, box, self._effective_item_angle(item), pad=6.0):
                    return item
        return None

    def _loose_at(self, pos: QPointF) -> Item | None:
        for item in reversed(self.loose):
            if not getattr(item, "visible", True) or getattr(item, "locked", False):
                continue
            box = self._loose_box(item)
            if self._hit_rotated_box(pos, box, item.angle, pad=9.0):
                return item
        return None

    def _hit_rotated_box(self, pos: QPointF, box: QRectF, angle: float, pad: float = 4.0) -> bool:
        c = box.center()
        rad = math.radians(-angle)
        dx, dy = pos.x() - c.x(), pos.y() - c.y()
        lx = c.x() + dx * math.cos(rad) - dy * math.sin(rad)
        ly = c.y() + dx * math.sin(rad) + dy * math.cos(rad)
        return box.adjusted(-pad, -pad, pad, pad).contains(QPointF(lx, ly))

    # ------------------------------------------------------------------ #
    #  painting
    # ------------------------------------------------------------------ #
    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.TextAntialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )
        dark = self.pal.bg_top.startswith("#1") or self.pal.bg_top.startswith("#0")

        # 1. Studio backdrop
        studio = QLinearGradient(0, 0, 0, self.height())
        if dark:
            studio.setColorAt(0.0, QColor("#0B0F17"))
            studio.setColorAt(1.0, QColor("#0E141E"))
        else:
            studio.setColorAt(0.0, QColor("#E2E6EE"))
            studio.setColorAt(1.0, QColor("#D7DCE6"))
        p.fillRect(self.rect(), studio)

        ox, oy, s, w, h = self._offset()
        art = QRectF(ox, oy, w, h)

        # 2. Monitor artboard shadow + surface
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 80 if dark else 34))
        p.drawRoundedRect(art.translated(0, 4), 12, 12)

        p.save()
        clip = QPainterPath()
        clip.addRoundedRect(art, 10, 10)
        p.setClipPath(clip)

        if self.backdrop == "checker":
            c1 = QColor("#1F2630" if dark else "#FFFFFF")
            c2 = QColor("#181E26" if dark else "#E5E7EB")
            p.fillRect(art, c1)
            cell = 14.0
            p.setBrush(c2)
            p.setPen(Qt.PenStyle.NoPen)
            rows_n = int(h / cell) + 2
            cols_n = int(w / cell) + 2
            for rr in range(rows_n):
                for cc in range(cols_n):
                    if (rr + cc) % 2:
                        p.drawRect(QRectF(ox + cc * cell, oy + rr * cell, cell, cell))
        else:
            wall = QLinearGradient(ox, oy, ox + w, oy + h)
            if dark:
                wall.setColorAt(0.0, QColor("#121D2B"))
                wall.setColorAt(0.55, QColor("#152432"))
                wall.setColorAt(1.0, QColor("#182C2B"))
            else:
                wall.setColorAt(0.0, QColor("#F5F8FC"))
                wall.setColorAt(0.55, QColor("#EDF3F8"))
                wall.setColorAt(1.0, QColor("#E4EFEA"))
            p.fillRect(art, wall)

            orb = QRadialGradient(QPointF(ox + w * 0.78, oy + h * 0.22), max(w, h) * 0.45)
            orb.setColorAt(0.0, QColor(34, 197, 139, 26 if dark else 22))
            orb.setColorAt(1.0, QColor(34, 197, 139, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(orb)
            p.drawEllipse(art)

            self._paint_desktop_shell(p, ox, oy, w, h, s, dark)

        # Architectural grid
        step = self.grid_size * s
        if step >= 8.0:
            alpha = 36 if self.snap_to_grid else 14
            p.setPen(QPen(theme.qc(self.pal.text, alpha), 1.0))
            gx = ox
            while gx <= ox + w:
                p.drawLine(QPointF(gx, oy), QPointF(gx, oy + h))
                gx += step
            gy = oy
            while gy <= oy + h:
                p.drawLine(QPointF(ox, gy), QPointF(ox + w, gy))
                gy += step

        # Resolution caption (avoid overlapping bottom/left taskbars)
        _os_k, _tb_edge, _tb_raw, _ = self._desktop_shell_info()
        cap_y_pad = max(14.0, min(42.0, _tb_raw * max(0.35, s))) + 18.0 if _tb_edge == "bottom" else 20.0
        cap_x_pad = max(14.0, min(42.0, _tb_raw * max(0.35, s))) + 10.0 if _tb_edge == "left" else 10.0
        rf = QFont(self.family)
        rf.setPixelSize(10)
        p.setFont(rf)
        p.setPen(theme.qc(self.pal.muted, 150))
        p.drawText(
            QRectF(ox + cap_x_pad, oy + h - cap_y_pad, 130, 16),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"{int(self.screen.width())} × {int(self.screen.height())}",
        )

        # 3. Widgets on desktop
        for index, widget in enumerate(self.widgets):
            self._paint_widget(p, index, widget, s, dark)
            p.save()
            p.setOpacity(1.0 if index == self.active else 0.45)
            self._paint_widget_move_handles(p, widget)
            p.restore()

        # 4. Loose items floating on canvas
        for item in self.loose:
            if not getattr(item, "visible", True):
                continue
            if self._mode == "item" and self._drag_detached and item is self.selected:
                continue
            self._paint_loose(p, item, s)

        # 5. Alignment snap guides inside active widget
        if self._guides:
            p.setPen(QPen(QColor("#22D3EE"), 1.1, Qt.PenStyle.DashLine))
            for kind, pos_val, w_board in self._guides:
                if kind == "v":
                    x_b = w_board.x() + pos_val * s
                    p.drawLine(QPointF(x_b, w_board.top()), QPointF(x_b, w_board.bottom()))
                else:
                    y_b = w_board.y() + pos_val * s
                    p.drawLine(QPointF(w_board.left(), y_b), QPointF(w_board.right(), y_b))

        p.restore()  # unclip artboard
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(theme.qc(self.pal.border), 1.2))
        p.drawRoundedRect(art, 10, 10)

        # 6. Floating Widget Title Badges
        for index, widget in enumerate(self.widgets):
            self._paint_widget_badge(p, index, widget)

        for index, item in enumerate(self.loose):
            if item.visible:
                box = layout_mod.rotated_rect_bounds(self._loose_box(item), item.angle)
                self._paint_badge(p, box.adjusted(-6, -4, 6, 4), self.loose_label(index),
                                  item is self.selected, theme.qc(self.pal.accent))

        # 7. Detached item preview while dragging out of a widget
        if self._mode == "item" and self._drag_detached and self.selected is not None:
            self._paint_floating_drag(p, self.selected, s)

        # 8. Drop target highlight
        if 0 <= self._drop_target < len(self.widgets):
            drop_rect = self.to_board(self.widgets[self._drop_target]["rect"])
            pulse = 0.5 + 0.5 * abs(math.sin(time.monotonic() * 5.0))
            p.setPen(QPen(QColor(34, 197, 139, int(200 + 55 * pulse)), 2.6))
            p.setBrush(QColor(34, 197, 139, int(36 + 32 * pulse)))
            p.drawRoundedRect(drop_rect.adjusted(-5, -5, 5, 5), 11, 11)
            pill = QRectF(drop_rect.center().x() - 62, max(self._ruler_off() + 4, drop_rect.top() - 26), 124, 20)
            p.setBrush(QColor("#10B981"))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(pill, 10, 10)
            bf = QFont(self.family)
            bf.setPixelSize(10)
            bf.setWeight(QFont.Weight.Bold)
            p.setFont(bf)
            p.setPen(QColor("#FFFFFF"))
            p.drawText(pill, Qt.AlignmentFlag.AlignCenter, f"رها کنید ← ویجت {jalali.fa_num(self._drop_target + 1)}")

        # 9. Feedback pulse
        if self._feedback is not None:
            _label, ends_at, screen_rect = self._feedback
            remaining = ends_at - time.monotonic()
            if remaining > 0:
                pulse = int(100 + 130 * abs(math.sin(remaining * 8.0)))
                glow = self.to_board(screen_rect)
                p.setPen(QPen(theme.qc(self.pal.accent, pulse), 2.8))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(glow.adjusted(-4, -4, 4, 4), 10, 10)

        # 10. Rubber-band selection
        if self._rubber is not None:
            p.setPen(QPen(theme.qc(self.pal.accent, 210), 1.3, Qt.PenStyle.DashLine))
            p.setBrush(QColor(34, 197, 139, 28))
            p.drawRoundedRect(self._rubber, 4, 4)
        for index in getattr(self, "multi_widgets", []):
            if 0 <= index < len(self.widgets):
                rect = self.to_board(self.widgets[index]["rect"])
                p.setPen(QPen(QColor(61, 220, 151, 230), 2.6))
                p.setBrush(QColor(61, 220, 151, 26))
                p.drawRoundedRect(rect.adjusted(-4, -4, 4, 4), 12, 12)

        # 11. Selected item handles, Alt distance measurements & floating toolbar
        if not self._drag_detached:
            drawn = set()
            for sel in ([self.selected] if self.selected is not None else []) + list(self.multi):
                if sel is None or id(sel) in drawn or not getattr(sel, "visible", True):
                    continue
                drawn.add(id(sel))
                box = self._loose_box(sel) if sel in self.loose else self._item_box(sel)
                if box is None or box.isNull():
                    continue
                self._paint_item_selection(p, sel, box, sel is self.selected)
            if self._alt_down and self.selected is not None:
                self._paint_alt_distances(p, self.selected)

        # 12. Active widget resize/rotate & left/right move handles
        if 0 <= self.active < len(self.widgets) and not self.multi_widgets:
            w_entry = self.widgets[self.active]
            # Widget handles stay on top even when a full-size item is selected.
            self._paint_widget_handles(p, w_entry)

        # 13. Pixel Rulers (Photoshop top + left bars)
        if self.show_rulers:
            self._paint_rulers(p, ox, oy, s, dark)

        # 14. Floating Zoom HUD
        self._paint_zoom_hud(p, dark)

        # 15. Floating Trash drop pill
        if self._mode in ("item", "loose") and (self._drag_detached or self._mode == "loose"):
            self._paint_trash_zone(p)

        # 16. Live dimension/action pill
        if self._live_pill:
            self._paint_live_pill(p, self._live_pill)

        p.end()

    def _paint_rulers(self, p: QPainter, ox: float, oy: float, s: float, dark: bool) -> None:
        r = RULER
        bg = QColor("#121721" if dark else "#ECEFF5")
        border = theme.qc(self.pal.border)
        tick_col = theme.qc(self.pal.muted, 175)
        txt_col = theme.qc(self.pal.muted, 220)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRect(QRectF(0, 0, self.width(), r))
        p.drawRect(QRectF(0, 0, r, self.height()))

        # Highlight active widget/item span on rulers
        span_rect = None
        if self.selected is not None:
            span_rect = self._loose_box(self.selected) if self.selected in self.loose else self._item_box(self.selected)
        elif 0 <= self.active < len(self.widgets):
            span_rect = self.to_board(self.widgets[self.active]["rect"])
        if span_rect is not None and not span_rect.isNull():
            p.setBrush(theme.qc(self.pal.accent, 45))
            p.drawRect(QRectF(max(r, span_rect.left()), 0, max(0.0, span_rect.right() - max(r, span_rect.left())), r))
            p.drawRect(QRectF(0, max(r, span_rect.top()), r, max(0.0, span_rect.bottom() - max(r, span_rect.top()))))

        # Choose clean tick spacing in desktop pixels
        for cand in (20, 50, 100, 200, 400, 500):
            if cand * s >= 42:
                major = cand
                break
        else:
            major = 500
        minor = major / 5.0

        rf = QFont(self.family)
        rf.setPixelSize(8)
        p.setFont(rf)

        # Top horizontal ruler
        start_x = math.floor(((r - ox) / max(1e-4, s)) / minor) * minor
        end_x = math.ceil(((self.width() - ox) / max(1e-4, s)) / minor) * minor
        x_val = start_x
        while x_val <= end_x:
            px = ox + x_val * s
            if px >= r:
                is_maj = abs(x_val % major) < 0.5
                p.setPen(QPen(tick_col, 1.0))
                p.drawLine(QPointF(px, r - (7 if is_maj else 3)), QPointF(px, r))
                if is_maj:
                    p.setPen(txt_col)
                    p.drawText(QPointF(px + 2, 10), str(int(round(x_val + self.screen.x()))))
            x_val += minor

        # Left vertical ruler
        start_y = math.floor(((r - oy) / max(1e-4, s)) / minor) * minor
        end_y = math.ceil(((self.height() - oy) / max(1e-4, s)) / minor) * minor
        y_val = start_y
        while y_val <= end_y:
            py = oy + y_val * s
            if py >= r:
                is_maj = abs(y_val % major) < 0.5
                p.setPen(QPen(tick_col, 1.0))
                p.drawLine(QPointF(r - (7 if is_maj else 3), py), QPointF(r, py))
                if is_maj:
                    p.save()
                    p.translate(10, py + 2)
                    p.rotate(-90)
                    p.setPen(txt_col)
                    p.drawText(QPointF(-24, 0), str(int(round(y_val + self.screen.y()))))
                    p.restore()
            y_val += minor

        # Cursor hairlines on rulers
        if self._cursor_pos.x() >= r and self._cursor_pos.y() >= r:
            p.setPen(QPen(theme.qc(self.pal.accent), 1.3))
            p.drawLine(QPointF(self._cursor_pos.x(), 0), QPointF(self._cursor_pos.x(), r))
            p.drawLine(QPointF(0, self._cursor_pos.y()), QPointF(r, self._cursor_pos.y()))

        # Corner square + borders
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRect(QRectF(0, 0, r, r))
        p.setPen(QPen(border, 1.0))
        p.drawLine(QPointF(r, 0), QPointF(r, self.height()))
        p.drawLine(QPointF(0, r), QPointF(self.width(), r))
        p.setPen(txt_col)
        p.drawText(QRectF(0, 0, r, r), Qt.AlignmentFlag.AlignCenter, "px")

    def _paint_alt_distances(self, p: QPainter, item: Item) -> None:
        owner = self.owner_of(item)
        if owner < 0:
            return
        wrect = self.widgets[owner]["rect"]
        wbox = self.to_board(wrect)
        ibox = self._item_box(item)
        if ibox is None:
            return
        bounds = layout_mod.item_bounds(item, self.snap, self.family)
        d_left = max(0, int(round(bounds.left())))
        d_right = max(0, int(round(wrect.width() - bounds.right())))
        d_top = max(0, int(round(bounds.top())))
        d_bottom = max(0, int(round(wrect.height() - bounds.bottom())))

        col = QColor("#F43F5E")
        p.setPen(QPen(col, 1.2, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(wbox.left(), ibox.center().y()), QPointF(ibox.left(), ibox.center().y()))
        p.drawLine(QPointF(ibox.right(), ibox.center().y()), QPointF(wbox.right(), ibox.center().y()))
        p.drawLine(QPointF(ibox.center().x(), wbox.top()), QPointF(ibox.center().x(), ibox.top()))
        p.drawLine(QPointF(ibox.center().x(), ibox.bottom()), QPointF(ibox.center().x(), wbox.bottom()))

        f = QFont(self.family)
        f.setPixelSize(9)
        f.setWeight(QFont.Weight.Bold)
        p.setFont(f)
        for val, pt in (
            (d_left, QPointF((wbox.left() + ibox.left()) / 2, ibox.center().y() - 4)),
            (d_right, QPointF((ibox.right() + wbox.right()) / 2, ibox.center().y() - 4)),
            (d_top, QPointF(ibox.center().x() + 6, (wbox.top() + ibox.top()) / 2 + 3)),
            (d_bottom, QPointF(ibox.center().x() + 6, (ibox.bottom() + wbox.bottom()) / 2 + 3)),
        ):
            p.setPen(col)
            p.drawText(pt, str(val))

    def _widget_shape_path(self, rect: QRectF, index: int) -> QPainterPath:
        """Soft, cornerless and slightly irregular outline for a widget card."""
        cx, cy = rect.center().x(), rect.center().y()
        rx, ry = rect.width() / 2.0, rect.height() / 2.0
        count = 18
        points = []
        for i in range(count):
            a = 2.0 * math.pi * i / count
            wobble = (1.0 + 0.085 * math.sin(3.0 * a + index * 0.9)
                      + 0.045 * math.cos(5.0 * a + index * 1.4)
                      + 0.018 * math.sin(7.0 * a - index * 0.6))
            points.append(QPointF(cx + rx * wobble * math.cos(a),
                                  cy + ry * wobble * math.sin(a)))
        path = QPainterPath()
        start = (points[-1] + points[0]) / 2.0
        path.moveTo(start)
        for i in range(count):
            current = points[i]
            following = points[(i + 1) % count]
            path.quadTo(current, (current + following) / 2.0)
        path.closeSubpath()
        return path

    def _paint_widget(self, p: QPainter, index: int, widget: dict, s: float, dark: bool) -> None:
        rect = self.to_board(widget["rect"])
        active = index == self.active
        tint = QColor(widget.get("color") or "#7DE3FF")
        lay: Layout = widget["layout"]
        angle = int(widget.get("rotation", 0) or 0)
        wtheme = styles.resolve_theme(widget.get("theme", "silver"), tint.name())
        opacity = max(0.25, min(1.0, float(widget.get("opacity", 1.0))))
        use_shadow = bool(widget.get("shadow", True))

        p.save()
        if angle % 360:
            size = widget.get("size") or (lay.w, lay.h)
            card_rect = QRectF(
                rect.center().x() - size[0] * s / 2.0,
                rect.center().y() - size[1] * s / 2.0,
                size[0] * s,
                size[1] * s,
            )
            p.translate(rect.center())
            p.rotate(angle)
            p.translate(-rect.center())
        else:
            card_rect = rect

        p.setOpacity(opacity)
        shape = self._widget_shape_path(card_rect, index)
        bg_style = styles.resolve_bg_style(widget.get("bg_style"), bool(lay.card), True)
        bg_scale = float(widget.get("bg_scale", 1.0))
        bg_spread = float(widget.get("bg_spread", 0.55))
        bg_alpha = float(widget.get("bg_alpha", 0.60))
        if bg_style != "none":
            styles.paint_backdrop(
                p,
                card_rect,
                bg_style,
                wtheme,
                base_size=24.0 * s,
                draw_card_border=False,
                bg_scale=bg_scale,
                bg_spread=bg_spread,
                bg_alpha=bg_alpha,
            )
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(tint.red(), tint.green(), tint.blue(), 22 if active else 12))
            p.drawRoundedRect(card_rect, 9, 9)

        border_col = QColor(tint.red(), tint.green(), tint.blue(), 245 if active else 145)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(border_col, 2.0 if active else 1.2,
                      Qt.PenStyle.SolidLine if active else Qt.PenStyle.DashLine))
        p.drawRoundedRect(card_rect, 9, 9)

        if lay.accent:
            bar_w = max(2.0, 3.0 * s)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(tint)
            p.drawRoundedRect(
                QRectF(card_rect.left() + 5.0 * s, card_rect.top() + card_rect.height() * 0.18,
                       bar_w, card_rect.height() * 0.64),
                bar_w / 2.0, bar_w / 2.0,
            )

        if not lay.items:
            p.setPen(QPen(QColor(tint.red(), tint.green(), tint.blue(), 95), 1.0, Qt.PenStyle.DotLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            inner = card_rect.adjusted(5, 5, -5, -5)
            if inner.width() > 16 and inner.height() > 12:
                p.drawRoundedRect(inner, 6, 6)
            ef = QFont(self.family)
            ef.setPixelSize(max(9, min(12, int(card_rect.height() * 0.18))))
            p.setFont(ef)
            p.setPen(theme.qc(self.pal.muted, 200))
            hint_txt = "ویجت خالی — آیتم بکشید" if card_rect.width() > 110 else "خالی"
            p.drawText(card_rect, Qt.AlignmentFlag.AlignCenter, hint_txt)
        else:
            p.save()
            p.setClipRect(card_rect)
            p.translate(card_rect.topLeft())
            p.scale(s, s)
            default_col = QColor(wtheme.fg)
            grad_cols = getattr(wtheme, "grad_colors", ())
            shadow_col = QColor(wtheme.shadow)
            shadow_col.setAlpha(max(0, min(255, int(wtheme.shadow_alpha * 0.45))))
            for item in reversed(lay.items):
                if not getattr(item, "visible", True):
                    continue
                if self._mode == "item" and self._drag_detached and item is self.selected:
                    continue
                if use_shadow and item.kind not in layout_mod.RICH_KINDS and item.kind not in layout_mod.ICON_SIZED_KINDS:
                    self._paint_item_local(p, item, layout=lay, override_col=shadow_col, dx=0.9, dy=1.4)
                self._paint_item_local(
                    p, item, layout=lay, default_col=default_col, accent_col=QColor(wtheme.accent),
                    grad_colors=grad_cols if not item.color else (),
                )
            p.restore()
        p.restore()

    def _paint_widget_badge(self, p: QPainter, index: int, widget: dict) -> None:
        rect = self.to_board(widget["rect"])
        active = index == self.active
        tint = QColor(widget.get("color") or "#7DE3FF")
        lay: Layout = widget["layout"]
        badge_text = f"ویجت {jalali.fa_num(index + 1)}" + (" • خالی" if not lay.items else "")
        self._paint_badge(p, rect, badge_text, active, tint, widget)

    @staticmethod
    def loose_label(index: int) -> str:
        return f"آواره {jalali.fa_num(index + 1)}"

    def _paint_badge(self, p, rect, badge_text, active, tint, widget=None):
        bf = QFont(self.family)
        bf.setPixelSize(10)
        bf.setWeight(QFont.Weight.Bold if active else QFont.Weight.Medium)
        fm = QFontMetricsF(bf)
        bw = fm.horizontalAdvance(badge_text) + 14.0
        bh = 18.0
        angle = float(widget.get("rotation", 0) or 0) if widget else 0.0

        p.save()
        if abs(angle) > 0.01:
            c, hw, hh, ang = self._widget_frame(widget)
            lx = hw - bw * 0.5 if hw * 2.0 >= bw else 0.0
            if active and abs(lx) < bw * 0.5 + 14.0:
                lx = hw * 0.52 + bw * 0.42
            anchor = self._rot_offset(c, lx, -hh - bh * 0.5 - 6.0, ang)
            p.translate(anchor)
            p.rotate(ang)
            pill = QRectF(-bw / 2.0, -bh / 2.0, bw, bh)
        else:
            r = self._ruler_off()
            bx = max(r + 4.0, min(rect.right() - bw, self.width() - bw - 4.0))
            if widget is None and active:
                bx = min(self.width() - bw - 4.0, max(bx, rect.center().x() + 12.0))
            by = rect.top() - bh - 5.0
            if by < r + 4.0:
                by = rect.bottom() + 5.0
                if widget is None and active:
                    by += 38.0
            pill = QRectF(bx, by, bw, bh)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(tint if active else QColor(theme._mix(self.pal.bg_top, self.pal.text, 0.18)))
        p.drawRoundedRect(pill, 6, 6)
        p.setFont(bf)
        active_text = QColor("#091A16" if tint.lightnessF() > 0.6 or tint.green() > 160 else "#FFFFFF")
        p.setPen(active_text if active else theme.qc(self.pal.text))
        p.drawText(pill, Qt.AlignmentFlag.AlignCenter, badge_text)
        p.restore()

    def _paint_item_local(
        self, p: QPainter, item: Item, default_col: QColor | None = None,
        override_col: QColor | None = None, dx: float = 0.0, dy: float = 0.0,
        accent_col: QColor | None = None, grad_colors: tuple[str, ...] = (), layout=None,
    ) -> None:
        if self.snap is None:
            return
        if item.kind in layout_mod.ICON_SIZED_KINDS:
            import richwidgets
            rect, _ = layout_mod.item_rect(item, self.snap, self.family)
            col = override_col if override_col is not None else (
                QColor(item.color) if item.color else (default_col or theme.qc(self.pal.text))
            )
            ac = accent_col or theme.qc(self.pal.accent)
            p.save()
            if item.angle % 360:
                p.translate(rect.center() + QPointF(dx, dy))
                p.rotate(item.angle)
                draw_r = QRectF(-rect.width() / 2.0, -rect.height() / 2.0, rect.width(), rect.height())
            else:
                draw_r = rect.translated(dx, dy)
            richwidgets.paint_icon_item(
                p, item.kind, draw_r, col, ac, self.family,
                weather=self.weather, weather_anim=self.weather_anim,
                reminders=getattr(self, "reminders", None),
                target_id=getattr(item, "target_id", ""),
                phase=time.monotonic(),
            )
            p.restore()
            return
        if item.kind in layout_mod.RICH_KINDS and override_col is None:
            import richwidgets
            rect, _ = layout_mod.item_rect(item, self.snap, self.family)
            fg = QColor(item.color) if item.color else (default_col or theme.qc(self.pal.text))
            ac = accent_col or theme.qc(self.pal.accent)
            p.save()
            if item.angle % 360:
                p.translate(rect.center() + QPointF(dx, dy))
                p.rotate(item.angle)
                draw_r = QRectF(-rect.width() / 2.0, -rect.height() / 2.0, rect.width(), rect.height())
            else:
                draw_r = rect.translated(dx, dy)
            if item.kind == "weather_card":
                richwidgets.paint_weather_card(
                    p, draw_r, self.weather, self.family, fg, ac,
                    animated=self.weather_anim, phase=time.monotonic(), city_fallback=self.city_name, shadow=True,
                )
            elif item.kind == "reminder_card":
                richwidgets.paint_reminder_card(
                    p, draw_r, getattr(self, "reminders", None), self.family, fg, ac,
                    phase=time.monotonic(), animated=True, shadow=True,
                    target_id=getattr(item, "target_id", ""),
                )
            elif item.kind == "rem_gauge":
                richwidgets.paint_rem_gauge(
                    p, draw_r, getattr(self, "reminders", None),
                    getattr(item, "target_id", ""), ac, phase=time.monotonic(), animated=True,
                )
            elif item.kind == "world_clock_card":
                richwidgets.paint_world_clock_card(
                    p, draw_r, getattr(item, "target_id", ""), self.family, fg, ac,
                )
            elif item.kind == "world_clock_list":
                richwidgets.paint_world_clock_list(
                    p, draw_r, getattr(self, "world_clocks", None), self.family, fg, ac, shadow=True,
                )
            elif item.kind == "market_ticker":
                richwidgets.paint_market_ticker(
                    p, draw_r, self.market, getattr(item, "target_id", ""), self.family, fg, ac,
                    currency_mode=self.market_currency, shadow=True,
                )
            else:
                richwidgets.paint_market_card(
                    p, draw_r, self.market, item.kind, self.family, fg, ac,
                    currency_mode=self.market_currency, shadow=True,
                )
            p.restore()
            return
        text = layout_mod.item_text(item, self.snap)
        is_placeholder = not bool(text)
        if is_placeholder:
            text = f"[{layout_mod.KIND_LABEL.get(item.kind, item.kind)}]"
        if override_col is not None:
            col = override_col
        elif item.color:
            col = QColor(item.color)
        elif default_col is not None:
            col = default_col
        else:
            col = theme.qc(self.pal.text)
        if is_placeholder and override_col is None:
            col = QColor(col)
            col.setAlpha(130)
        layout_mod.draw_text_item(p, item, text, self.family, layout, col,
                                  () if is_placeholder or override_col is not None else grad_colors, dx, dy)

    def _paint_loose(self, p: QPainter, item: Item, s: float) -> None:
        if self.snap is None:
            return
        box = self._loose_box(item)
        if box.isNull():
            return
        chip_col = QColor(item.color) if item.color else theme.qc(self.pal.accent)
        p.save()
        p.setPen(QPen(chip_col, 1.3, Qt.PenStyle.DashLine))
        p.setBrush(QColor(chip_col.red(), chip_col.green(), chip_col.blue(), 26))
        p.drawRoundedRect(box.adjusted(-6, -4, 6, 4), 6, 6)
        ox, oy, _s, _w, _h = self._offset()
        p.translate(ox - self.screen.x() * s, oy - self.screen.y() * s)
        p.scale(s, s)
        self._paint_item_local(p, item)
        p.restore()

    def _paint_floating_drag(self, p: QPainter, item: Item, s: float) -> None:
        if self.snap is None:
            return
        rect = self._item_rect(item)
        if rect is None:
            return
        scr = QRectF(self._drag_screen_pos.x(), self._drag_screen_pos.y(), rect.width(), rect.height())
        box = self.to_board(scr)
        p.save()
        col = QColor("#EF4444") if self._trash_hover else QColor("#22C58B")
        p.setPen(QPen(col, 1.5, Qt.PenStyle.DashLine))
        p.setBrush(QColor(col.red(), col.green(), col.blue(), 34))
        p.drawRoundedRect(box.adjusted(-7, -5, 7, 5), 7, 7)
        p.translate(box.topLeft())
        p.scale(s, s)
        clone = Item(item.kind, 0.0, 0.0, item.size, item.weight, item.color, item.angle,
                     target_id=getattr(item, "target_id", ""))
        self._paint_item_local(p, clone)
        p.restore()

    def _paint_item_selection(self, p: QPainter, item: Item, box: QRectF, primary: bool) -> None:
        accent = theme.qc(self.pal.accent)
        eff_ang = self._effective_item_angle(item)
        p.save()
        p.translate(box.center())
        p.rotate(eff_ang)
        local = QRectF(-box.width() / 2.0, -box.height() / 2.0, box.width(), box.height())
        p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 18))
        p.setPen(QPen(accent, 1.3, Qt.PenStyle.SolidLine if primary else Qt.PenStyle.DashLine))
        p.drawRoundedRect(local.adjusted(-2, -2, 2, 2), 3, 3)
        p.restore()

        if not primary or getattr(item, "locked", False):
            return

        for key, pt in self._item_handles(box, eff_ang).items():
            hovered = self._hover_handle == ("item", key)
            r = 5.0 if hovered else 3.8
            p.setBrush(QColor("#FFFFFF"))
            p.setPen(QPen(accent, 1.8))
            p.drawEllipse(pt, r, r)

        rot_pt = self._item_rotate_handle(box, eff_ang)
        rad = math.radians(eff_ang)
        top_mid = QPointF(
            box.center().x() - (-box.height() / 2.0) * math.sin(rad),
            box.center().y() + (-box.height() / 2.0) * math.cos(rad),
        )
        p.setPen(QPen(accent, 1.2))
        p.drawLine(top_mid, rot_pt)
        hovered_rot = self._hover_handle == ("item", "rotate")
        p.setBrush(accent if hovered_rot else theme.qc(self.pal.bg_top))
        p.setPen(QPen(accent, 1.6))
        p.drawEllipse(rot_pt, 5.2 if hovered_rot else 4.2, 5.2 if hovered_rot else 4.2)

        if self._mode is None and len(self.multi) <= 1:
            rects = self._item_toolbar_rects(box)
            bg = rects["bg"]
            p.setPen(QPen(theme.qc(self.pal.border), 1.0))
            p.setBrush(theme.qc(self.pal.bg_top, 240))
            p.drawRoundedRect(bg, 8, 8)
            in_widget = self.owner_of(item) >= 0
            for key in ("bold", "color", "dup", "detach", "delete"):
                r = rects[key]
                if self._hover_hud == f"itb:{key}":
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(theme.qc(self.pal.hover))
                    p.drawRoundedRect(r, 5, 5)
                if key == "bold":
                    if item.weight >= 700:
                        p.setPen(Qt.PenStyle.NoPen)
                        p.setBrush(theme.qc(self.pal.accent, 60))
                        p.drawRoundedRect(r, 5, 5)
                    uikit.draw_icon(p, "bold", r.adjusted(6, 5, -6, -5), theme.qc(self.pal.text))
                elif key == "color":
                    c = QColor(item.color) if item.color else theme.qc(self.pal.text)
                    p.setBrush(c)
                    p.setPen(QPen(theme.qc(self.pal.border), 1.2))
                    p.drawEllipse(r.center(), 6.5, 6.5)
                elif key == "dup":
                    uikit.draw_icon(p, "copy", r.adjusted(5, 4, -5, -4), theme.qc(self.pal.text))
                elif key == "detach":
                    icon = "unlink" if in_widget else "link"
                    uikit.draw_icon(p, icon, r.adjusted(5, 4, -5, -4), theme.qc(self.pal.text))
                elif key == "delete":
                    uikit.draw_icon(p, "trash", r.adjusted(5, 4, -5, -4), theme.qc(self.pal.holiday))

    def _paint_widget_move_handles(self, p: QPainter, target) -> None:
        accent = theme.qc(self.pal.accent)
        c, hw, _hh, ang = self._widget_frame(target)
        for key, pt in self._widget_move_handles(target).items():
            hovered = self._hover_handle == ("widget", key)
            rad = 8.0 if hovered else 7.0
            sign = -1.0 if key == "move_l" else 1.0
            edge_pt = self._rot_offset(c, sign * hw, 0.0, ang)
            stem_end = self._rot_offset(c, sign * (hw + 26.0 - rad), 0.0, ang)
            p.setPen(QPen(accent, 1.3))
            p.drawLine(edge_pt, stem_end)

            p.setBrush(accent if hovered else theme.qc(self.pal.bg_top))
            p.setPen(QPen(accent, 1.6))
            p.drawEllipse(pt, rad, rad)

            # Miniature 4-way move crosshair inside handle (tilted with widget)
            fg = QColor("#FFFFFF") if hovered else accent
            p.save()
            p.translate(pt)
            p.rotate(ang)
            p.setPen(QPen(fg, 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            arm = 3.8
            p.drawLine(QPointF(-arm, 0.0), QPointF(arm, 0.0))
            p.drawLine(QPointF(0.0, -arm), QPointF(0.0, arm))
            p.restore()

    def _paint_widget_handles(self, p: QPainter, target) -> None:
        accent = theme.qc(self.pal.accent)
        c, _hw, hh, ang = self._widget_frame(target)
        for key, pt in self._widget_handles(target).items():
            hovered = self._hover_handle == ("widget", key)
            sz = HANDLE + (2.5 if hovered else 0.0)
            p.save()
            p.translate(pt)
            p.rotate(ang)
            p.setBrush(QColor("#FFFFFF") if hovered else accent)
            p.setPen(QPen(accent if hovered else QColor("#FFFFFF"), 1.3))
            p.drawRoundedRect(QRectF(-sz / 2.0, -sz / 2.0, sz, sz), 2.5, 2.5)
            p.restore()

        top = self._widget_rotate_handle(target)
        top_edge = self._rot_offset(c, 0.0, -hh, ang)
        p.setPen(QPen(accent, 1.3))
        p.drawLine(top_edge, top)
        hovered_rot = self._hover_handle == ("widget", "rotate")
        p.setBrush(accent if hovered_rot else theme.qc(self.pal.bg_top))
        p.setPen(QPen(accent, 1.6))
        p.drawEllipse(top, 6.5 if hovered_rot else 5.5, 6.5 if hovered_rot else 5.5)

        self._paint_widget_move_handles(p, target)

    def _paint_zoom_hud(self, p: QPainter, dark: bool) -> None:
        rects = self._zoom_hud_rects()
        bar = rects["bar"]
        p.setPen(QPen(theme.qc(self.pal.border), 1.0))
        p.setBrush(QColor(22, 27, 36, 232) if dark else QColor(255, 255, 255, 236))
        p.drawRoundedRect(bar, 10, 10)

        for key in ("zoom_out", "zoom_in", "fit", "focus"):
            r = rects[key]
            if self._hover_hud == key:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(theme.qc(self.pal.hover))
                p.drawRoundedRect(r, 6, 6)

        fg = theme.qc(self.pal.text)
        uikit.draw_icon(p, "zoom_out", rects["zoom_out"].adjusted(4, 4, -4, -4), fg)
        uikit.draw_icon(p, "zoom_in", rects["zoom_in"].adjusted(4, 4, -4, -4), fg)

        f = QFont(self.family)
        f.setPixelSize(11)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(fg)
        pct = jalali.fa_num(int(round(self.zoom * 100))) + "٪"
        p.drawText(rects["zoom_pct"], Qt.AlignmentFlag.AlignCenter, pct)

        p.setPen(theme.qc(self.pal.accent))
        p.drawText(rects["fit"], Qt.AlignmentFlag.AlignCenter, "تناسب")
        p.setPen(fg)
        p.drawText(rects["focus"], Qt.AlignmentFlag.AlignCenter, "تمرکز")

    def _paint_trash_zone(self, p: QPainter) -> None:
        r = self._trash_rect()
        hot = self._trash_hover
        bg = QColor("#EF4444" if hot else "#2A161B")
        bg.setAlpha(235 if hot else 200)
        p.setBrush(bg)
        p.setPen(QPen(QColor("#FCA5A5" if hot else "#EF4444"), 1.5))
        p.drawRoundedRect(r, 11, 11)
        fg = QColor("#FFFFFF") if hot else QColor("#FCA5A5")
        uikit.draw_icon(p, "trash", QRectF(r.right() - 26, r.center().y() - 8, 16, 16), fg)
        f = QFont(self.family)
        f.setPixelSize(11)
        f.setWeight(QFont.Weight.Bold)
        p.setFont(f)
        p.setPen(fg)
        p.drawText(r.adjusted(8, 0, -28, 0), Qt.AlignmentFlag.AlignCenter, "رها کنید برای حذف")

    def _paint_live_pill(self, p: QPainter, text: str) -> None:
        f = QFont(self.family)
        f.setPixelSize(11)
        f.setWeight(QFont.Weight.DemiBold)
        fm = QFontMetricsF(f)
        w = fm.horizontalAdvance(text) + 22.0
        r_off = self._ruler_off()
        r = QRectF(r_off + (self.width() - r_off - w) / 2.0, r_off + 10.0, w, 24.0)
        p.setPen(QPen(theme.qc(self.pal.accent, 180), 1.0))
        p.setBrush(theme.qc(self.pal.bg_top, 235))
        p.drawRoundedRect(r, 12, 12)
        p.setFont(f)
        p.setPen(theme.qc(self.pal.text))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)

    # ------------------------------------------------------------------ #
    #  hit-testing & cursor updates
    # ------------------------------------------------------------------ #
    _HUD_TIPS = {
        "zoom_out": "کوچک‌نمایی (Ctrl+-)",
        "zoom_pct": "بزرگنمایی ۱۰۰٪ واقعی (Ctrl+1)",
        "zoom_in": "بزرگ‌نمایی (Ctrl+=)",
        "fit": "نمایش کل صفحه در بوم (Ctrl+0)",
        "focus": "تمرکز روی ویجت فعال (Ctrl+2)",
        "itb:bold": "ضخیم / معمولی کردن قلم (B)",
        "itb:color": "انتخاب رنگ آیتم",
        "itb:dup": "تکثیر آیتم (Ctrl+D)",
        "itb:detach": "جداکردن در یک ویجت مستقل",
        "itb:delete": "حذف آیتم (Delete)",
    }

    def _hover_tooltip(self, kind: str, key: str) -> str:
        if kind == "hud":
            return self._HUD_TIPS.get(key, "")
        if kind == "handle_widget":
            if key in ("move_l", "move_r", "move_left", "move_right"):
                return "بکشید برای جابه‌جایی کل ویجت"
            if key == "rotate":
                return "بکشید برای چرخش ویجت (با Shift گام ۱۵°)"
            return "بکشید برای تغییر اندازه ویجت"
        if kind == "handle_item":
            if key == "rotate":
                return "بکشید برای چرخش آیتم (با Shift گام ۱۵°)"
            return "بکشید برای بزرگ و کوچک کردن متن"
        return ""

    def event(self, ev):  # noqa: N802
        if ev.type() == QEvent.Type.ToolTip:
            pos = QPointF(ev.pos())
            kind, key, _cur = self._hit_test_hover(pos)
            tip = self._hover_tooltip(kind, key)
            if not tip and kind == "item_body":
                it = self._item_at(pos) or self._loose_at(pos)
                if it is not None and getattr(it, "kind", "") in ("event", "intl") and self.snap is not None:
                    full_txt = layout_mod.item_text(it, self.snap).strip()
                    if full_txt:
                        tip = f"<div dir='rtl' style='max-width:340px; text-align:right;'>{html.escape(full_txt)}</div>"
            if tip:
                QToolTip.showText(ev.globalPos(), tip, self)
            else:
                QToolTip.hideText()
            return True
        return super().event(ev)

    def _hit_test_hover(self, pos: QPointF):
        for key, rect in self._zoom_hud_rects().items():
            if key != "bar" and rect.contains(pos):
                return ("hud", key, Qt.CursorShape.PointingHandCursor)

        if self.tool == "hand" or self._space_down:
            return ("hand", "", Qt.CursorShape.OpenHandCursor)

        if 0 <= self.active < len(self.widgets):
            w_entry = self.widgets[self.active]
            for key, pt in self._widget_move_handles(w_entry).items():
                if (pt - pos).manhattanLength() <= 11.5:
                    return ("handle_widget", key, Qt.CursorShape.SizeAllCursor)

        if self.selected is not None and not self._drag_detached and len(self.multi) <= 1:
            box = self._loose_box(self.selected) if self.selected in self.loose else self._item_box(self.selected)
            if box is not None and not box.isNull() and not getattr(self.selected, "locked", False):
                eff_ang = self._effective_item_angle(self.selected)
                for key, rect in self._item_toolbar_rects(box).items():
                    if key != "bg" and rect.contains(pos):
                        return ("hud", f"itb:{key}", Qt.CursorShape.PointingHandCursor)

                rot_pt = self._item_rotate_handle(box, eff_ang)
                if (rot_pt - pos).manhattanLength() <= 10.0:
                    return ("handle_item", "rotate", Qt.CursorShape.CrossCursor)
                for key, pt in self._item_handles(box, eff_ang).items():
                    if (pt - pos).manhattanLength() <= 10.0:
                        cur = (
                            Qt.CursorShape.SizeFDiagCursor
                            if key in ("nw", "se")
                            else Qt.CursorShape.SizeBDiagCursor
                        )
                        return ("handle_item", key, cur)

        if self.selected is None and not self.multi and 0 <= self.active < len(self.widgets):
            w_entry = self.widgets[self.active]
            if (self._widget_rotate_handle(w_entry) - pos).manhattanLength() <= 11.0:
                return ("handle_widget", "rotate", Qt.CursorShape.CrossCursor)
            w_ang = float(w_entry.get("rotation", 0) or 0)
            for key, pt in self._widget_handles(w_entry).items():
                if (pt - pos).manhattanLength() <= 10.0:
                    base_a = {"e": 0, "w": 0, "se": 45, "nw": 45, "s": 90, "n": 90, "sw": 135, "ne": 135}[key]
                    a = int(round((base_a + w_ang) / 45.0) * 45) % 180
                    cur = (
                        Qt.CursorShape.SizeHorCursor if a == 0
                        else Qt.CursorShape.SizeFDiagCursor if a == 45
                        else Qt.CursorShape.SizeVerCursor if a == 90
                        else Qt.CursorShape.SizeBDiagCursor
                    )
                    return ("handle_widget", key, cur)

        if self._item_at(pos) is not None or self._loose_at(pos) is not None:
            return ("item_body", "", Qt.CursorShape.OpenHandCursor)

        if self._widget_at(pos) >= 0:
            return ("widget_body", "", Qt.CursorShape.SizeAllCursor)

        return (None, "", Qt.CursorShape.ArrowCursor)

    # ------------------------------------------------------------------ #
    #  interaction
    # ------------------------------------------------------------------ #
    def _begin_widget_resize(self, w_entry: dict, key: str) -> None:
        self._feedback = None
        self._mode = "resize"
        self._handle = key
        self._origin = QRectF(w_entry["rect"])
        self._origin_size = tuple(
            w_entry.get("size") or base_size(
                w_entry["rect"].width(), w_entry["rect"].height(), w_entry.get("rotation", 0)
            )
        )
        self._items_origin = [(it.x, it.y) for it in w_entry["layout"].items]
        self._items_full0 = [(it.x, it.y, it.size) for it in w_entry["layout"].items]

    def mousePressEvent(self, event):  # noqa: N802
        QToolTip.hideText()
        pos = event.position()
        self.setFocus()
        self._cursor_pos = pos

        if event.button() == Qt.MouseButton.LeftButton:
            # Zoom HUD clicks always remain interactive even in Pan/Hand mode
            hud = self._zoom_hud_rects()
            if hud["zoom_out"].contains(pos):
                self.set_zoom(self.zoom / 1.2)
                return
            if hud["zoom_in"].contains(pos):
                self.set_zoom(self.zoom * 1.2)
                return
            if hud["fit"].contains(pos) or hud["zoom_pct"].contains(pos):
                self.reset_view()
                return
            if hud["focus"].contains(pos):
                self.focus_active_widget()
                return

        if (
            event.button() == Qt.MouseButton.MiddleButton
            or event.button() == Qt.MouseButton.RightButton
            or (event.button() == Qt.MouseButton.LeftButton and (self._space_down or self.tool == "hand"))
        ):
            self._mode = "pan"
            self._grab = pos
            self._pan_origin = QPointF(self.pan)
            self._pan_moved = False
            self._right_pan = event.button() == Qt.MouseButton.RightButton
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return

        if event.button() != Qt.MouseButton.LeftButton:
            return
        self._grab = pos
        self._guides = []

        # 2. Any widget's left/right move grips activate that widget and drag it.
        for index, w_entry in enumerate(self.widgets):
            for key, pt in self._widget_move_handles(w_entry).items():
                if (pt - pos).manhattanLength() <= 11.5:
                    if index != self.active:
                        self.active = index
                        self.selected_widget.emit(index)
                    if self.selected is not None or self.multi or self.multi_widgets:
                        self.selected = None
                        self.multi = []
                        self.multi_widgets = []
                        self.selected_item.emit(None)
                    self._feedback = None
                    self._mode = "move"
                    self._handle = key
                    self._origin = QRectF(w_entry["rect"])
                    self.setCursor(Qt.CursorShape.SizeAllCursor)
                    return

        # 2a. Widget resize/rotate handles keep priority over a full-size item.
        if 0 <= self.active < len(self.widgets):
            w_entry = self.widgets[self.active]
            if (self._widget_rotate_handle(w_entry) - pos).manhattanLength() <= 11.0:
                self._feedback = None
                self._mode = "rotate"
                self._angle0 = float(w_entry.get("rotation", 0) or 0)
                self.setCursor(Qt.CursorShape.CrossCursor)
                return
            for key, pt in self._widget_handles(w_entry).items():
                if (pt - pos).manhattanLength() <= 10.0:
                    self._begin_widget_resize(w_entry, key)
                    return

        # 2b. Floating Item Toolbar & Handles
        if self.selected is not None and len(self.multi) <= 1 and not getattr(self.selected, "locked", False):
            box = self._loose_box(self.selected) if self.selected in self.loose else self._item_box(self.selected)
            if box is not None and not box.isNull():
                eff_ang = self._effective_item_angle(self.selected)
                for key, rect in self._item_toolbar_rects(box).items():
                    if key != "bg" and rect.contains(pos):
                        self._run_item_toolbar(key)
                        return

                rot_pt = self._item_rotate_handle(box, eff_ang)
                if (rot_pt - pos).manhattanLength() <= 10.0:
                    self._mode = "item_rotate"
                    self._angle0 = float(self.selected.angle)
                    self.setCursor(Qt.CursorShape.CrossCursor)
                    return

                for key, pt in self._item_handles(box, eff_ang).items():
                    if (pt - pos).manhattanLength() <= 10.0:
                        self._start_item_resize(self.selected, key)
                        return

        # 3. Active widget resize & rotate handles
        if self.selected is None and not self.multi and 0 <= self.active < len(self.widgets):
            w_entry = self.widgets[self.active]
            if (self._widget_rotate_handle(w_entry) - pos).manhattanLength() <= 11.0:
                self._mode = "rotate"
                self._angle0 = float(w_entry.get("rotation", 0) or 0)
                self.setCursor(Qt.CursorShape.CrossCursor)
                return
            for key, pt in self._widget_handles(w_entry).items():
                if (pt - pos).manhattanLength() <= 10.0:
                    self._begin_widget_resize(w_entry, key)
                    return

        shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        alt = bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)

        # Loose items paint above the widget contents.
        loose = self._loose_at(pos)
        item = self._item_at(pos) if loose is None else None
        if item is not None:
            owner = self.owner_of(item)
            if alt and owner >= 0:
                clone = Item(item.kind, item.x, item.y, item.size, item.weight, item.color, item.angle,
                             item.visible, item.locked, getattr(item, "target_id", ""))
                self.widgets[owner]["layout"].items.append(clone)
                item = clone
                self.hint.emit("کپی آیتم ساخته شد (Alt+Drag)")
            if shift:
                if item in self.multi:
                    self.multi.remove(item)
                    if self.selected is item:
                        self.selected = self.multi[0] if self.multi else None
                else:
                    if self.selected is not None and self.selected not in self.multi:
                        self.multi.append(self.selected)
                    self.multi.append(item)
                    self.selected = item
                self.selected_item.emit(self.selected)
                self.update()
                return
            if item not in self.multi:
                self.multi = []
            self.multi_widgets = []
            if owner >= 0 and owner != self.active:
                self.active = owner
                self.selected_widget.emit(owner)
            self.selected = item
            self.selected_item.emit(item)
            self._mode = "item"
            self._drag_owner = owner
            self._drag_detached = False
            self._item_home = (item.x, item.y)
            self._multi_homes = {id(m): (m.x, m.y) for m in self.multi}
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.update()
            return

        # 5. Click on a loose item
        if loose is not None:
            if alt:
                clone = Item(loose.kind, loose.x, loose.y, loose.size, loose.weight, loose.color, loose.angle,
                          loose.visible, loose.locked, getattr(loose, "target_id", ""))
                self.loose.append(clone)
                loose = clone
            self.selected = loose
            self.multi = []
            self.multi_widgets = []
            self.selected_item.emit(loose)
            self._mode = "loose"
            self._item_home = (loose.x, loose.y)
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.update()
            return

        # 6. Click on empty widget body -> select only. Moving is reserved for
        #    the two left/right grip handles handled above.
        index = self._widget_at(pos)
        if index >= 0:
            if alt:
                self.duplicate_widget(index)
                index = self.active
                self.hint.emit("کپی ویجت ساخته شد (Alt+Click)")
            if self.selected is not None or self.multi or self.multi_widgets:
                self.selected = None
                self.multi = []
                self.multi_widgets = []
                self.selected_item.emit(None)
            if index != self.active:
                self.active = index
                self.selected_widget.emit(index)
            self._mode = None
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
            return

        # 7. Empty canvas -> clear selection immediately & start rubber-band
        if self.selected is not None or self.multi or self.multi_widgets:
            self.selected = None
            self.multi = []
            self.multi_widgets = []
            self.selected_item.emit(None)
        if self.active >= 0:
            self.active = -1
            self.selected_widget.emit(-1)
        self._mode = "rubber"
        self._rubber = QRectF(pos, pos)
        self.update()

    def _start_item_resize(self, item: Item, corner: str) -> None:
        rect = self._item_rect(item)
        if rect is None:
            return
        self._mode = "item_resize"
        self._handle = corner
        self._resize_size0 = float(item.size)
        self._resize_box0 = QRectF(rect)
        ax = rect.left() if "e" in corner else rect.right()
        ay = rect.top() if "s" in corner else rect.bottom()
        self._resize_anchor = QPointF(ax, ay)
        self.setCursor(
            Qt.CursorShape.SizeFDiagCursor if corner in ("nw", "se")
            else Qt.CursorShape.SizeBDiagCursor
        )

    def _run_item_toolbar(self, key: str) -> None:
        if self.selected is None:
            return
        if key == "bold":
            self.selected.weight = 400 if self.selected.weight >= 700 else 700
            self.selected_item.emit(self.selected)
            self.changed.emit()
            self.update()
        elif key == "color":
            cur = QColor(self.selected.color or self.pal.text)
            col = QColorDialog.getColor(cur, self, "انتخاب رنگ آیتم")
            if col.isValid():
                self.selected.color = col.name()
                self.selected_item.emit(self.selected)
                self.changed.emit()
                self.update()
        elif key == "dup":
            self.duplicate_selected()
        elif key == "detach":
            if self.selected in self.loose:
                if self.active >= 0:
                    self.attach_loose(self.active)
                else:
                    self.hint.emit("ابتدا یک ویجت انتخاب کنید")
            else:
                self.detach_selected()
        elif key == "delete":
            self.delete_selected()

    def mouseMoveEvent(self, event):  # noqa: N802
        pos = event.position()
        self._cursor_pos = pos
        self._alt_down = bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)

        if self._mode is None:
            kind, key, cur = self._hit_test_hover(pos)
            new_hh = (kind.replace("handle_", ""), key) if kind and kind.startswith("handle_") else None
            new_hud = key if kind == "hud" else None
            if new_hh != self._hover_handle or new_hud != self._hover_hud or self.show_rulers:
                self._hover_handle = new_hh
                self._hover_hud = new_hud
                self.update()
            self.setCursor(Qt.CursorShape.OpenHandCursor if self._space_down else cur)
            return

        if self._mode == "pan":
            if (pos - self._grab).manhattanLength() > 4.0:
                self._pan_moved = True
            self.pan = QPointF(self._pan_origin) + (pos - self._grab)
            self._clamp_pan()
            self.update()
            return

        if self._mode == "rubber":
            self._rubber = QRectF(self._grab, pos).normalized()
            self.update()
            return

        s = self._scale()
        if s <= 0:
            return
        delta = pos - self._grab

        if self._mode == "move" and 0 <= self.active < len(self.widgets) and self._origin is not None:
            base = self._origin
            x = base.x() + delta.x() / s
            y = base.y() + delta.y() / s
            if self.snap_to_grid:
                x = self._snap(x)
                y = self._snap(y)
            entry = self.widgets[self.active]
            entry["rect"] = QRectF(x, y, base.width(), base.height())
            self._clamp(entry)
            self._live_pill = f"X: {jalali.fa_num(int(entry['rect'].x()))}   Y: {jalali.fa_num(int(entry['rect'].y()))}"
            self._dirty = True

        elif self._mode == "resize" and 0 <= self.active < len(self.widgets) and self._origin is not None:
            self._do_widget_resize(delta.x() / s, delta.y() / s)

        elif self._mode == "rotate" and 0 <= self.active < len(self.widgets):
            entry = self.widgets[self.active]
            rect = self.to_board(entry["rect"])
            c = rect.center()
            angle = math.degrees(math.atan2(pos.y() - c.y(), pos.x() - c.x())) + 90.0
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                angle = round(angle / 15.0) * 15.0
            value = int(round(angle)) % 360
            size = entry.get("size") or base_size(
                entry["rect"].width(), entry["rect"].height(), entry.get("rotation", 0)
            )
            bw, bh = rotated_bounds(size[0], size[1], value)
            entry["rotation"] = value
            entry["size"] = (float(size[0]), float(size[1]))
            cs = entry["rect"].center()
            entry["rect"] = QRectF(cs.x() - bw / 2.0, cs.y() - bh / 2.0, bw, bh)
            self._clamp(entry)
            self._live_pill = f"چرخش {jalali.fa_num(value)}°"
            self._dirty = True

        elif self._mode == "item" and self.selected is not None and self._item_home is not None:
            self._do_item_move(pos, delta, s)

        elif self._mode == "loose" and self.selected is not None and self._item_home is not None:
            nx = self._item_home[0] + delta.x() / s
            ny = self._item_home[1] + delta.y() / s
            rect_it = self._item_rect(self.selected)
            iw = rect_it.width() if rect_it else 24.0
            ih = rect_it.height() if rect_it else 24.0
            self.selected.x = round(max(self.screen.left(), min(nx, self.screen.right() - iw)), 1)
            self.selected.y = round(max(self.screen.top(), min(ny, self.screen.bottom() - ih)), 1)
            self._drop_target = self._widget_index_at(pos, 14)
            self._trash_hover = self._trash_rect().contains(pos)
            self._dirty = True

        elif self._mode == "item_resize" and self.selected is not None:
            self._do_item_resize(pos)

        elif self._mode == "item_rotate" and self.selected is not None:
            box = self._loose_box(self.selected) if self.selected in self.loose else self._item_box(self.selected)
            if box is not None:
                c = box.center()
                angle = math.degrees(math.atan2(pos.y() - c.y(), pos.x() - c.x())) + 90.0
                if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    angle = round(angle / 15.0) * 15.0
                self.selected.angle = round(angle % 360, 1)
                owner = self.owner_of(self.selected)
                if owner >= 0:
                    wr = self.widgets[owner]["rect"]
                    layout_mod.clamp_item_in_bounds(
                        self.selected, wr.width(), wr.height(), self.snap, self.family, INNER_PAD
                    )
                self._live_pill = f"چرخش {jalali.fa_num(int(round(self.selected.angle)))}°"
                self._dirty = True

        if self._dirty:
            self.preview.emit()
        self.update()

    def _do_widget_resize(self, dx: float, dy: float) -> None:
        entry = self.widgets[self.active]
        origin_rect = QRectF(self._origin)
        w0, h0 = self._origin_size
        angle = int(entry.get("rotation", 0) or 0)
        key = self._handle or "se"
        lay: Layout = entry["layout"]
        items = lay.items

        # Project drag delta into widget's local rotated space
        if angle % 360:
            rad = math.radians(-angle)
            ca, sa = math.cos(rad), math.sin(rad)
            ldx = dx * ca - dy * sa
            ldy = dx * sa + dy * ca
        else:
            ldx, ldy = dx, dy

        single_rich = len(items) == 1 and items[0].kind in layout_mod.RICH_KINDS and not (items[0].angle % 360)
        single_icon = len(items) == 1 and items[0].kind in layout_mod.ICON_SIZED_KINDS and not (items[0].angle % 360)
        if single_rich:
            # A widget holding one graphical card scales that card cleanly so users can shrink/expand it via widget edges!
            import richwidgets
            it = items[0]
            bw, bh = richwidgets.RICH_BASE_DIMS.get(it.kind, (240.0, 110.0))
            min_w = max(MIN_W, bw * 0.28 + INNER_PAD * 2.0)
            min_h = max(MIN_H, bh * 0.28 + INNER_PAD * 2.0)
            l_left, l_top, l_right, l_bottom = 0.0, 0.0, float(w0), float(h0)
            if "w" in key:
                l_left = min(ldx, l_right - min_w)
            if "e" in key:
                l_right = max(l_right + ldx, l_left + min_w)
            if "n" in key:
                l_top = min(ldy, l_bottom - min_h)
            if "s" in key:
                l_bottom = max(l_bottom + ldy, l_top + min_h)
            new_w = max(min_w, l_right - l_left)
            new_h = max(min_h, l_bottom - l_top)
            scale = max(0.28, min(2.6, min((new_w - INNER_PAD * 2.0) / bw, (new_h - INNER_PAD * 2.0) / bh)))
            it.size = round(max(10.6, math.floor(scale * 38.0 * 10.0) / 10.0), 1)
            rw, rh = richwidgets.rich_box_size(it.kind, it.size)
            it.x = round(max(INNER_PAD * 0.5, (new_w - rw) / 2.0), 1)
            it.y = round(max(INNER_PAD * 0.5, (new_h - rh) / 2.0), 1)
        elif single_icon:
            it = items[0]
            min_w = max(MIN_W, 24.0)
            min_h = max(MIN_H, 24.0)
            l_left, l_top, l_right, l_bottom = 0.0, 0.0, float(w0), float(h0)
            if "w" in key:
                l_left = min(ldx, l_right - min_w)
            if "e" in key:
                l_right = max(l_right + ldx, l_left + min_w)
            if "n" in key:
                l_top = min(ldy, l_bottom - min_h)
            if "s" in key:
                l_bottom = max(l_bottom + ldy, l_top + min_h)
            raw_w = max(min_w, l_right - l_left)
            raw_h = max(min_h, l_bottom - l_top)
            if key in ("nw", "ne", "sw", "se"):
                sq = max(24.0, min(420.0, round(0.5 * (raw_w + raw_h), 1)))
                new_w, new_h = sq, sq
                if "w" in key:
                    l_left = l_right - sq
                else:
                    l_right = l_left + sq
                if "n" in key:
                    l_top = l_bottom - sq
                else:
                    l_bottom = l_top + sq
            else:
                new_w, new_h = raw_w, raw_h
            it.size = round(max(14.0, min(new_w - INNER_PAD * 2.0, new_h - INNER_PAD * 2.0)), 1)
            it.x = round((new_w - it.size) / 2.0, 1)
            it.y = round((new_h - it.size) / 2.0, 1)
        elif items and key in ("nw", "ne", "sw", "se"):
            # Corner handles scale multi-item cards (e.g. Tokyo world clock) freely & proportionally
            min_sc = 0.35
            max_sc = 3.2
            l_left, l_top, l_right, l_bottom = 0.0, 0.0, float(w0), float(h0)
            min_w = max(MIN_W, float(w0) * min_sc)
            min_h = max(MIN_H, float(h0) * min_sc)
            if "w" in key:
                l_left = min(ldx, l_right - min_w)
            if "e" in key:
                l_right = max(l_right + ldx, l_left + min_w)
            if "n" in key:
                l_top = min(ldy, l_bottom - min_h)
            if "s" in key:
                l_bottom = max(l_bottom + ldy, l_top + min_h)
            raw_w = max(min_w, l_right - l_left)
            raw_h = max(min_h, l_bottom - l_top)
            sc = max(min_sc, min(max_sc, 0.5 * (raw_w / max(1.0, float(w0)) + raw_h / max(1.0, float(h0)))))
            new_w = max(MIN_W, round(float(w0) * sc, 1))
            new_h = max(MIN_H, round(float(h0) * sc, 1))
            if "w" in key:
                l_left = l_right - new_w
            else:
                l_right = l_left + new_w
            if "n" in key:
                l_top = l_bottom - new_h
            else:
                l_bottom = l_top + new_h
            items_full0 = getattr(self, "_items_full0", None) or [(it.x, it.y, it.size) for it in items]
            for idx, it in enumerate(items):
                ox0, oy0, osz = items_full0[idx] if idx < len(items_full0) else (it.x, it.y, it.size)
                it.x = round(ox0 * sc, 1)
                it.y = round(oy0 * sc, 1)
                it.size = round(max(7.0, osz * sc), 1)
                layout_mod.clamp_item_in_bounds(
                    it, new_w, new_h, self.snap, self.family, min(INNER_PAD, max(1.0, new_w * 0.04))
                )
        else:
            orig_bounds = []
            for idx, it in enumerate(items):
                ox0, oy0 = self._items_origin[idx] if idx < len(self._items_origin) else (it.x, it.y)
                tmp = Item(it.kind, ox0, oy0, it.size, it.weight, it.color, it.angle, target_id=it.target_id)
                orig_bounds.append(layout_mod.item_bounds(tmp, self.snap, self.family))

            l_left, l_top, l_right, l_bottom = 0.0, 0.0, float(w0), float(h0)
            if "w" in key:
                max_left = l_right - MIN_W
                if orig_bounds:
                    min_x_room = min(b.left() - INNER_PAD for b in orig_bounds)
                    max_left = min(max_left, max(0.0, min_x_room))
                new_left = min(ldx, max_left)
                if self.snap_to_grid and not (angle % 360):
                    new_left = min(self._snap(origin_rect.left() + new_left) - origin_rect.left(), max_left)
                l_left = new_left
                for idx, it in enumerate(items):
                    ox0 = self._items_origin[idx][0] if idx < len(self._items_origin) else it.x
                    it.x = round(ox0 - l_left, 1)

            if "e" in key:
                min_right = l_left + MIN_W
                if orig_bounds:
                    min_right = max(min_right, max(b.right() + INNER_PAD for b in orig_bounds))
                new_right = max(l_right + ldx, min_right)
                if self.snap_to_grid and not (angle % 360):
                    new_right = max(self._snap(origin_rect.left() + new_right) - origin_rect.left(), min_right)
                l_right = new_right

            if "n" in key:
                max_top = l_bottom - MIN_H
                if orig_bounds:
                    min_y_room = min(b.top() - INNER_PAD for b in orig_bounds)
                    max_top = min(max_top, max(0.0, min_y_room))
                new_top = min(ldy, max_top)
                if self.snap_to_grid and not (angle % 360):
                    new_top = min(self._snap(origin_rect.top() + new_top) - origin_rect.top(), max_top)
                l_top = new_top
                for idx, it in enumerate(items):
                    oy0 = self._items_origin[idx][1] if idx < len(self._items_origin) else it.y
                    it.y = round(oy0 - l_top, 1)

            if "s" in key:
                min_bottom = l_top + MIN_H
                if orig_bounds:
                    min_bottom = max(min_bottom, max(b.bottom() + INNER_PAD for b in orig_bounds))
                new_bottom = max(l_bottom + ldy, min_bottom)
                if self.snap_to_grid and not (angle % 360):
                    new_bottom = max(self._snap(origin_rect.top() + new_bottom) - origin_rect.top(), min_bottom)
                l_bottom = new_bottom

            new_w = max(MIN_W, l_right - l_left)
            new_h = max(MIN_H, l_bottom - l_top)
        dcx_local = (l_left + l_right) / 2.0 - float(w0) / 2.0
        dcy_local = (l_top + l_bottom) / 2.0 - float(h0) / 2.0
        new_c = self._rot_offset(origin_rect.center(), dcx_local, dcy_local, angle)
        bw, bh = rotated_bounds(new_w, new_h, angle)

        entry["size"] = (round(new_w, 1), round(new_h, 1))
        entry["layout"].w, entry["layout"].h = new_w, new_h
        entry["rect"] = QRectF(new_c.x() - bw / 2.0, new_c.y() - bh / 2.0, bw, bh)
        self._clamp(entry)
        self._live_pill = f"{jalali.fa_num(int(round(new_w)))} × {jalali.fa_num(int(round(new_h)))}"
        self._dirty = True

    def _do_item_move(self, pos: QPointF, delta: QPointF, s: float) -> None:
        item = self.selected
        owner = self._drag_owner
        if item is None or not (0 <= owner < len(self.widgets)):
            return
        wrect = self.widgets[owner]["rect"]

        # Group move when multi-selection active
        if len(self.multi) > 1:
            dx_l, dy_l = delta.x() / s, delta.y() / s
            for m in self.multi:
                hx, hy = self._multi_homes.get(id(m), (m.x, m.y))
                m.x = round(hx + dx_l, 1)
                m.y = round(hy + dy_l, 1)
                mo = self.owner_of(m)
                if mo >= 0:
                    wr = self.widgets[mo]["rect"]
                    layout_mod.clamp_item_in_bounds(
                        m, wr.width(), wr.height(), self.snap, self.family, INNER_PAD
                    )
            self._live_pill = f"جابه‌جایی {jalali.fa_num(len(self.multi))} آیتم"
            self._dirty = True
            return

        scr_pos = self.to_screen(pos)
        self._trash_hover = False
        self._guides = []

        if not wrect.adjusted(-DETACH_MARGIN, -DETACH_MARGIN, DETACH_MARGIN, DETACH_MARGIN).contains(scr_pos):
            self._drag_detached = True
            rect_it = self._item_rect(item)
            iw = rect_it.width() if rect_it else 20.0
            ih = rect_it.height() if rect_it else 20.0
            self._drag_screen_pos = QPointF(scr_pos.x() - iw / 2.0, scr_pos.y() - ih / 2.0)
            target = self._widget_index_at(pos, 14)
            self._drop_target = target if target != owner else -1
            self._trash_hover = self._trash_rect().contains(pos)
            if self._trash_hover:
                self._live_pill = "رها کنید برای حذف آیتم"
            elif self._drop_target >= 0:
                self._live_pill = f"انتقال به ویجت {jalali.fa_num(self._drop_target + 1)}"
            else:
                self._live_pill = "خارج از ویجت — رها کنید تا جدا شود"
            self._dirty = True
            return

        self._drag_detached = False
        self._drop_target = -1
        nx = self._item_home[0] + delta.x() / s
        ny = self._item_home[1] + delta.y() / s
        if self.snap_to_grid:
            nx = round(nx / 4.0) * 4.0
            ny = round(ny / 4.0) * 4.0

        item.x = round(nx, 1)
        item.y = round(ny, 1)

        if not self.snap_to_grid:
            bounds = layout_mod.item_bounds(item, self.snap, self.family)
            w_board = self.to_board(wrect)
            thresh = 4.0
            x_targets = [wrect.width() / 2.0]
            y_targets = [wrect.height() / 2.0]
            for other in self.widgets[owner]["layout"].items:
                if other is item or not getattr(other, "visible", True):
                    continue
                ob = layout_mod.item_bounds(other, self.snap, self.family)
                x_targets.extend([ob.left(), ob.center().x(), ob.right()])
                y_targets.extend([ob.top(), ob.center().y(), ob.bottom()])

            dx_off = bounds.x() - item.x
            dy_off = bounds.y() - item.y
            for xt in x_targets:
                if abs(bounds.center().x() - xt) <= thresh:
                    item.x = round(xt - bounds.width() / 2.0 - dx_off, 1)
                    self._guides.append(("v", xt, w_board))
                    break
                if abs(bounds.left() - xt) <= thresh:
                    item.x = round(xt - dx_off, 1)
                    self._guides.append(("v", xt, w_board))
                    break
                if abs(bounds.right() - xt) <= thresh:
                    item.x = round(xt - bounds.width() - dx_off, 1)
                    self._guides.append(("v", xt, w_board))
                    break

            for yt in y_targets:
                if abs(bounds.center().y() - yt) <= thresh:
                    item.y = round(yt - bounds.height() / 2.0 - dy_off, 1)
                    self._guides.append(("h", yt, w_board))
                    break
                if abs(bounds.top() - yt) <= thresh:
                    item.y = round(yt - dy_off, 1)
                    self._guides.append(("h", yt, w_board))
                    break
                if abs(bounds.bottom() - yt) <= thresh:
                    item.y = round(yt - bounds.height() - dy_off, 1)
                    self._guides.append(("h", yt, w_board))
                    break

        layout_mod.clamp_item_in_bounds(
            item, wrect.width(), wrect.height(), self.snap, self.family, INNER_PAD
        )
        self._live_pill = f"X: {jalali.fa_num(int(item.x))}   Y: {jalali.fa_num(int(item.y))}"
        self._dirty = True

    def _do_item_resize(self, pos: QPointF) -> None:
        item = self.selected
        key = self._handle or "se"
        if item is None:
            return
        owner = self.owner_of(item)
        scr_pos = self.to_screen(pos)
        if owner >= 0:
            wrect = self.widgets[owner]["rect"]
            local_pos = QPointF(scr_pos.x() - wrect.x(), scr_pos.y() - wrect.y())
        else:
            local_pos = scr_pos

        # Project cursor into item's unrotated local frame around box0 center
        if item.angle % 360:
            c0 = self._resize_box0.center()
            rad = math.radians(-item.angle)
            dx0, dy0 = local_pos.x() - c0.x(), local_pos.y() - c0.y()
            local_pos = QPointF(
                c0.x() + dx0 * math.cos(rad) - dy0 * math.sin(rad),
                c0.y() + dx0 * math.sin(rad) + dy0 * math.cos(rad),
            )

        ax, ay = self._resize_anchor.x(), self._resize_anchor.y()
        req_w = max(6.0, (local_pos.x() - ax) if "e" in key else (ax - local_pos.x()))
        req_h = max(6.0, (local_pos.y() - ay) if "s" in key else (ay - local_pos.y()))
        w0 = max(1.0, self._resize_box0.width())
        h0 = max(1.0, self._resize_box0.height())
        scale_factor = 0.5 * (req_w / w0 + req_h / h0)
        target_size = max(8.0, min(200.0, round(self._resize_size0 * scale_factor, 1)))

        if owner >= 0:
            wrect = self.widgets[owner]["rect"]
            avail_w = max(8.0, (wrect.width() - INNER_PAD - ax) if "e" in key else (ax - INNER_PAD))
            avail_h = max(8.0, (wrect.height() - INNER_PAD - ay) if "s" in key else (ay - INNER_PAD))
            item.size = target_size
            r = self._item_rect(item)
            if r is not None and (r.width() > avail_w or r.height() > avail_h):
                lo, hi = 8.0, target_size
                for _ in range(12):
                    mid = (lo + hi) / 2.0
                    item.size = mid
                    rm = self._item_rect(item)
                    if rm is not None and rm.width() <= avail_w and rm.height() <= avail_h:
                        lo = mid
                    else:
                        hi = mid
                item.size = max(8.0, round(lo, 1))
        else:
            item.size = target_size

        new_rect = self._item_rect(item)
        if new_rect is not None:
            item.x = round(ax if "e" in key else ax - new_rect.width(), 1)
            item.y = round(ay if "s" in key else ay - new_rect.height(), 1)
        if owner >= 0:
            wrect = self.widgets[owner]["rect"]
            layout_mod.clamp_item_in_bounds(
                item, wrect.width(), wrect.height(), self.snap, self.family, INNER_PAD
            )

        self._live_pill = f"اندازه فونت: {jalali.fa_num(int(round(item.size)))} px"
        self.selected_item.emit(item)
        self._dirty = True

    def mouseReleaseEvent(self, event):  # noqa: N802
        if self._mode == "pan":
            was_right_click = self._right_pan and not self._pan_moved
            self._mode = None
            self._right_pan = False
            self.setCursor(Qt.CursorShape.OpenHandCursor if self.tool == "hand" else Qt.CursorShape.ArrowCursor)
            self.update()
            if was_right_click:
                self._show_context_menu(event.position(), event.globalPosition().toPoint())
            return

        if self._mode == "rubber":
            box = self._rubber
            if box is not None and (box.width() > 4 or box.height() > 4):
                # A rubber band around widgets selects the widgets themselves.
                widget_hits = [
                    index for index, widget in enumerate(self.widgets)
                    if self.to_board(widget["rect"]).intersects(box)
                ]
                hits = []
                for widget in self.widgets:
                    for item in widget["layout"].items:
                        if not getattr(item, "visible", True) or getattr(item, "locked", False):
                            continue
                        rect = self._item_box(item)
                        if rect is not None and rect.intersects(box):
                            hits.append(item)
                for item in self.loose:
                    if not getattr(item, "visible", True) or getattr(item, "locked", False):
                        continue
                    if self._loose_box(item).intersects(box):
                        hits.append(item)
                self.multi_widgets = widget_hits
                self.multi = hits
                self.selected = hits[0] if hits else None
                self.selected_item.emit(self.selected)
                if widget_hits:
                    self.active = widget_hits[-1]
                    self.selected_widget.emit(self.active)
                if hits and widget_hits:
                    self.hint.emit(
                        f"{jalali.fa_num(len(widget_hits))} ویجت و "
                        f"{jalali.fa_num(len(hits))} آیتم انتخاب شدند"
                    )
                elif widget_hits:
                    self.hint.emit(f"{jalali.fa_num(len(widget_hits))} ویجت انتخاب شدند")
                elif hits:
                    self.hint.emit(f"{jalali.fa_num(len(hits))} آیتم انتخاب شدند")
            else:
                self.multi = []
                self.multi_widgets = []
                self.selected = None
                self.selected_item.emit(None)
                if self.active >= 0:
                    self.active = -1
                    self.selected_widget.emit(-1)
            self._rubber = None
            self._mode = None
            self._dirty = False
            self.update()
            return

        if self._mode == "item" and self.selected is not None and self._drag_detached:
            item = self.selected
            owner = self._drag_owner
            if self._trash_hover:
                if 0 <= owner < len(self.widgets) and item in self.widgets[owner]["layout"].items:
                    self.widgets[owner]["layout"].items.remove(item)
                self.selected = None
                self.selected_item.emit(None)
                self.hint.emit("آیتم حذف شد")
                self._dirty = True
            elif 0 <= self._drop_target < len(self.widgets):
                target = self._drop_target
                if 0 <= owner < len(self.widgets) and item in self.widgets[owner]["layout"].items:
                    self.widgets[owner]["layout"].items.remove(item)
                t_entry = self.widgets[target]
                t_lay = t_entry["layout"]
                if item.kind in layout_mod.RICH_KINDS:
                    self._expand_for_item(t_entry, item)
                trect = t_entry["rect"]
                item.x = round(self._drag_screen_pos.x() - trect.x(), 1)
                item.y = round(self._drag_screen_pos.y() - trect.y(), 1)
                layout_mod.clamp_item_in_bounds(
                    item, float(t_lay.w), float(t_lay.h), self.snap, self.family, INNER_PAD
                )
                t_lay.items.append(item)
                self.active = target
                self.selected_widget.emit(target)
                self.selected_item.emit(item)
                label = layout_mod.KIND_LABEL.get(item.kind, item.kind)
                msg = f"«{label}» به ویجت {jalali.fa_num(target + 1)} منتقل شد"
                self._feedback = (msg, time.monotonic() + 1.4, QRectF(trect))
                self.hint.emit(msg)
                self._dirty = True
            else:
                if 0 <= owner < len(self.widgets) and item in self.widgets[owner]["layout"].items:
                    self.widgets[owner]["layout"].items.remove(item)
                item.x = round(max(self.screen.left(), min(self._drag_screen_pos.x(), self.screen.right() - 24)), 1)
                item.y = round(max(self.screen.top(), min(self._drag_screen_pos.y(), self.screen.bottom() - 24)), 1)
                self.loose.append(item)
                self.selected_item.emit(item)
                label = layout_mod.KIND_LABEL.get(item.kind, item.kind)
                self.hint.emit(f"«{label}» از ویجت جدا شد")
                self._dirty = True

        elif self._mode == "loose" and self.selected is not None:
            if self._trash_hover:
                if self.selected in self.loose:
                    self.loose.remove(self.selected)
                self.selected = None
                self.selected_item.emit(None)
                self.hint.emit("آیتم حذف شد")
                self._dirty = True
            else:
                index = self._widget_index_at(event.position(), 14)
                if index >= 0 and self._dirty:
                    self.attach_loose(index, commit=False)

        needs_commit = self._dirty
        self._dirty = False
        self._mode = None
        self._handle = None
        self._drag_owner = -1
        self._drag_detached = False
        self._drop_target = -1
        self._trash_hover = False
        self._guides = []
        self._live_pill = ""
        self.setCursor(Qt.CursorShape.OpenHandCursor if self.tool == "hand" else Qt.CursorShape.ArrowCursor)
        if needs_commit:
            self.changed.emit()
        self.update()

    def _show_context_menu(self, pos: QPointF, global_pos) -> None:
        menu = QMenu(self)
        menu.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        hit_item = self._loose_at(pos) or self._item_at(pos)
        hit_widget = self._widget_at(pos)

        if hit_item is not None:
            self.select_item(hit_item)
            if hit_item in self.loose:
                icon = uikit.svg_qicon("plus", theme.qc(self.pal.accent).name(), 18)
                wrap = menu.addAction(icon, self.wrap_label(hit_item))
                font = wrap.font()
                font.setBold(True)
                wrap.setFont(font)
                wrap.triggered.connect(lambda: self.convert_loose_to_widget(hit_item))
                menu.addSeparator()
            t_lbl, t_opts, is_icon_m = layout_mod.target_options_for_kind(
                hit_item.kind, getattr(self, "reminders", None)
            )
            if t_opts:
                sub = menu.addMenu(f"انتخاب {t_lbl}")
                sub.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
                cur_tid = getattr(hit_item, "target_id", "") or layout_mod.default_target_id(hit_item.kind, self.snap)
                ac_hex = theme.qc(self.pal.accent).name()
                for val, txt in t_opts[:26]:
                    act_t = sub.addAction(uikit.svg_qicon(val, ac_hex, 16), txt) if is_icon_m else sub.addAction(txt)
                    act_t.setCheckable(True)
                    act_t.setChecked(val == cur_tid)
                    def _pick_target(_c=False, v=val, it=hit_item):
                        it.target_id = str(v)
                        ow = self.owner_of(it)
                        if ow >= 0:
                            lw = self.widgets[ow]["layout"]
                            layout_mod.clamp_item_in_bounds(it, float(lw.w), float(lw.h), self.snap, self.family, INNER_PAD)
                        self.selected_item.emit(it)
                        self.changed.emit()
                        self.update()
                    act_t.triggered.connect(_pick_target)
                menu.addSeparator()
            if hit_item.kind in layout_mod.COMPOSITE_KINDS:
                act_exp = menu.addAction("تفکیک به اجزای مستقل")
                act_exp.triggered.connect(lambda _c=False, it=hit_item: self.explode_item(it))
                menu.addSeparator()
            a_dup = menu.addAction("تکثیر آیتم (Ctrl+D)")
            a_dup.triggered.connect(self.duplicate_selected)
            a_bold = menu.addAction("بولد / معمولی")
            a_bold.triggered.connect(lambda: self._run_item_toolbar("bold"))
            a_col = menu.addAction("تغییر رنگ…")
            a_col.triggered.connect(lambda: self._run_item_toolbar("color"))
            menu.addSeparator()
            a_up = menu.addAction("آوردن به جلو")
            a_up.triggered.connect(self.bring_forward)
            a_dn = menu.addAction("فرستادن به عقب")
            a_dn.triggered.connect(self.send_backward)
            if hit_item not in self.loose:
                a_det = menu.addAction("جدا کردن از ویجت")
                a_det.triggered.connect(self.detach_selected)
            elif self.active >= 0:
                a_att = menu.addAction(f"افزودن به ویجت {jalali.fa_num(self.active + 1)}")
                a_att.triggered.connect(lambda: self.attach_loose(self.active))
            menu.addSeparator()
            a_del = menu.addAction("حذف آیتم (Delete)")
            a_del.triggered.connect(self.delete_selected)

        elif hit_widget >= 0:
            self.select_widget(hit_widget)
            a_focus = menu.addAction("تمرکز روی این ویجت (Ctrl+2)")
            a_focus.triggered.connect(self.focus_active_widget)
            a_fit = menu.addAction("تنظیم خودکار ابعاد بر اساس محتوا")
            a_fit.triggered.connect(self.fit_active_widget)
            a_dup = menu.addAction("تکثیر ویجت (Ctrl+D)")
            a_dup.triggered.connect(lambda: self.duplicate_widget(hit_widget))
            menu.addSeparator()
            a_new = menu.addAction("افزودن ویجت خالی جدید")
            a_new.triggered.connect(lambda: self.add_widget())
            a_del = menu.addAction("حذف ویجت")
            a_del.triggered.connect(lambda: self.delete_widget(hit_widget))

        else:
            scr_pt = self.to_screen(pos)
            a_new = menu.addAction("افزودن ویجت خالی اینجا")
            a_new.triggered.connect(lambda: self.add_widget(at_screen=scr_pt))
            menu.addSeparator()
            a_fit = menu.addAction("نمایش کل صفحه (Ctrl+0)")
            a_fit.triggered.connect(self.reset_view)
            a_100 = menu.addAction("بزرگنمایی ۱۰۰٪ واقعی (Ctrl+1)")
            a_100.triggered.connect(self.zoom_actual_pixels)
            a_bg = menu.addAction("پس‌زمینه شطرنجی شفاف" if self.backdrop != "checker" else "پس‌زمینه والپیپر")
            a_bg.triggered.connect(
                lambda: self.set_backdrop("checker" if self.backdrop != "checker" else "wallpaper")
            )

        menu.exec(global_pos)

    def wrap_label(self, item: Item) -> str:
        return f"تبدیل {self.loose_label(self.loose.index(item))} به ویجت"

    def convert_loose_to_widget(self, item: Item | None = None) -> bool:
        """Wrap a loose addition in a widget exactly the size of that text."""
        item = item if item is not None else self.selected
        if item is None or item not in self.loose:
            return False
        if self.snap is None:
            return False
        bounds = layout_mod.item_bounds(item, self.snap, self.family)
        pad_x, pad_y = (4.0, 4.0) if item.kind in layout_mod.ICON_SIZED_KINDS else (14.0, 10.0)
        width = max(MIN_W, bounds.width() + pad_x * 2)
        height = max(MIN_H, bounds.height() + pad_y * 2)
        rect = QRectF(0, 0, width, height)
        rect.moveCenter(bounds.center())
        self.loose.remove(item)
        item.x -= rect.x()
        item.y -= rect.y()
        lay = Layout(width, height, [item])
        lay.card = True
        widget = {
            "rect": rect,
            "size": (width, height),
            "rotation": 0,
            "color": "#3DDC97",
            "theme": "silver",
            "bg_style": "card",
            "bg_scale": 1.0,
            "bg_spread": 0.55,
            "bg_alpha": 0.60,
            "opacity": 1.0,
            "shadow": True,
            "layout": lay,
        }
        self.widgets.append(widget)
        self._clamp(widget)
        self.selected = None
        self.multi = []
        self.multi_widgets = []
        self.select_widget(len(self.widgets) - 1)
        self.changed.emit()
        self.hint.emit(f"ویجت {jalali.fa_num(self.active + 1)} از آیتم آواره ساخته شد")
        return True

    def wheelEvent(self, event):  # noqa: N802
        ad = event.angleDelta()
        pd = event.pixelDelta()
        dy = ad.y()
        if dy == 0 and pd.y() != 0:
            dy = pd.y() * 2
        if dy == 0:
            dx = ad.x() if ad.x() != 0 else pd.x()
            if dx != 0 and self.zoom > 1.0:
                self.pan.setX(self.pan.x() + dx * 0.4)
                self._clamp_pan()
                self.update()
                event.accept()
                return
            event.ignore()
            return
        factor = max(0.72, min(1.38, 1.0012 ** dy))
        self.set_zoom(self.zoom * factor, event.position())
        self.hint.emit(f"بزرگنمایی {jalali.fa_num(int(round(self.zoom * 100)))}٪")
        event.accept()

    def mouseDoubleClickEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()
            kind, key, _cur = self._hit_test_hover(pos)
            if kind == "handle_widget" and key == "rotate" and 0 <= self.active < len(self.widgets):
                self.widgets[self.active]["rotation"] = 0
                self.selected_widget.emit(self.active)
                self.changed.emit()
                self.hint.emit("چرخش ویجت بازنشانی شد")
                self.update()
                event.accept()
                return
            if kind == "handle_item" and key == "rotate" and self.selected is not None:
                self.selected.angle = 0.0
                self.selected_item.emit(self.selected)
                self.changed.emit()
                self.hint.emit("چرخش آیتم بازنشانی شد")
                self.update()
                event.accept()
                return
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event):  # noqa: N802
        if event.key() == Qt.Key.Key_Alt:
            self._alt_down = True
            self.update()
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space_down = True
            if self._mode is None:
                self.setCursor(Qt.CursorShape.OpenHandCursor)
            return
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            key = event.key()
            if key == Qt.Key.Key_Z:
                self.shortcut.emit(
                    "redo" if (event.modifiers() & Qt.KeyboardModifier.ShiftModifier) else "undo"
                )
                return
            if key == Qt.Key.Key_Y:
                self.shortcut.emit("redo")
                return
            if key == Qt.Key.Key_D:
                self.duplicate_selected()
                return
            if key == Qt.Key.Key_A:
                self.shortcut.emit("select_all")
                return
            if key == Qt.Key.Key_0:
                self.reset_view()
                return
            if key == Qt.Key.Key_1:
                self.zoom_actual_pixels()
                return
            if key == Qt.Key.Key_2:
                self.focus_active_widget()
                return
            if key in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
                self.set_zoom(self.zoom * 1.2)
                return
            if key == Qt.Key.Key_Minus:
                self.set_zoom(self.zoom / 1.2)
                return

        if not event.modifiers():
            if event.key() == Qt.Key.Key_V:
                self.set_tool("select")
                return
            if event.key() == Qt.Key.Key_H:
                self.set_tool("hand")
                return

        if event.key() == Qt.Key.Key_Escape:
            self.selected = None
            self.multi = []
            self.selected_item.emit(None)
            self.update()
            return
        arrows = {
            Qt.Key.Key_Left: (-1, 0),
            Qt.Key.Key_Right: (1, 0),
            Qt.Key.Key_Up: (0, -1),
            Qt.Key.Key_Down: (0, 1),
        }
        if event.key() in arrows:
            step = 10 if (event.modifiers() & Qt.KeyboardModifier.ShiftModifier) else 1
            dx, dy = arrows[event.key()]
            targets = self.targets()
            if targets:
                for it in targets:
                    if getattr(it, "locked", False):
                        continue
                    it.x = round(it.x + dx * step, 1)
                    it.y = round(it.y + dy * step, 1)
                    owner = self.owner_of(it)
                    if owner >= 0:
                        wr = self.widgets[owner]["rect"]
                        layout_mod.clamp_item_in_bounds(
                            it, wr.width(), wr.height(), self.snap, self.family, INNER_PAD
                        )
            elif 0 <= self.active < len(self.widgets):
                entry = self.widgets[self.active]
                rect = entry["rect"]
                entry["rect"] = QRectF(
                    rect.x() + dx * step, rect.y() + dy * step, rect.width(), rect.height()
                )
                self._clamp(entry)
            else:
                return
            self.changed.emit()
            self.update()
            return
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            if self.selected is not None or self.multi:
                self.delete_selected()
                self.hint.emit("آیتم انتخاب‌شده حذف شد")
            elif 0 <= self.active < len(self.widgets):
                self.delete_widget(self.active)
                self.hint.emit("ویجت حذف شد")
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):  # noqa: N802
        if event.key() == Qt.Key.Key_Alt:
            self._alt_down = False
            self.update()
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space_down = False
            if self._mode is None:
                self.setCursor(Qt.CursorShape.OpenHandCursor if self.tool == "hand" else Qt.CursorShape.ArrowCursor)
        super().keyReleaseEvent(event)

    # ------------------------------------------------------------------ #
    #  drag & drop from the parts catalogue
    # ------------------------------------------------------------------ #
    def dragEnterEvent(self, event):  # noqa: N802
        kind = event.mimeData().text() if event.mimeData().hasText() else ""
        if kind in layout_mod.KIND_LABEL:
            event.acceptProposedAction()
            self._drop_target = self._widget_index_at(event.position(), 14)
            self.update()
        else:
            event.ignore()

    def dragMoveEvent(self, event):  # noqa: N802
        kind = event.mimeData().text() if event.mimeData().hasText() else ""
        if kind not in layout_mod.KIND_LABEL:
            event.ignore()
            return
        index = self._widget_index_at(event.position(), 14)
        if index != self._drop_target:
            self._drop_target = index
            label = layout_mod.KIND_LABEL.get(kind, kind)
            if index >= 0:
                self.hint.emit(f"رها کنید تا «{label}» به ویجت {jalali.fa_num(index + 1)} اضافه شود")
            else:
                self.hint.emit(f"رها کنید تا «{label}» آزادانه روی بوم قرار گیرد")
            self.update()
        event.acceptProposedAction()

    def dragLeaveEvent(self, event):  # noqa: N802
        self._drop_target = -1
        self.update()

    def dropEvent(self, event):  # noqa: N802
        kind = event.mimeData().text() if event.mimeData().hasText() else ""
        if kind not in layout_mod.KIND_LABEL:
            event.ignore()
            return
        point = self.to_screen(event.position())
        target = self._widget_index_at(event.position(), 14)
        if target >= 0:
            entry = self.widgets[target]
            layout = entry["layout"]
            rect = entry["rect"]
            was_empty = len(layout.items) == 0
            tid_def = layout_mod.default_target_id(kind, self.snap)
            if was_empty and kind in layout_mod.COMPOSITE_KINDS:
                parts = layout_mod.compose_composite_items(kind, 8.0, 8.0, 1.0, self.snap, self.family, target_id=tid_def)
                if parts:
                    layout.items.extend(parts)
                    layout_mod.fit_canvas(layout, self.snap, self.family, pad=10.0)
                    entry["size"] = (round(layout.w, 1), round(layout.h, 1))
                    angle = int(entry.get("rotation", 0) or 0)
                    bw, bh = rotated_bounds(layout.w, layout.h, angle)
                    entry["rect"] = QRectF(rect.x(), rect.y(), bw, bh)
                    self._clamp(entry)
                    self.active = target
                    self.selected = parts[0]
                    self.multi = []
                    self.selected_widget.emit(target)
                    self.selected_item.emit(parts[0])
                    self.changed.emit()
                    label = layout_mod.KIND_LABEL.get(kind, kind)
                    self._feedback = None
                    self.hint.emit(f"«{label}» با اجزای قابل ویرایش به ویجت {jalali.fa_num(target + 1)} اضافه شد")
                    self._drop_target = -1
                    self.update()
                    event.acceptProposedAction()
                    return
            item = Item(
                kind, 0.0, 0.0, layout_mod.default_item_size(kind), 700,
                target_id=tid_def,
            )
            if was_empty and kind in layout_mod.ICON_SIZED_KINDS:
                self._fit_empty_icon_widget(entry, item)
            elif kind in layout_mod.RICH_KINDS or (was_empty and kind in ("event", "intl")):
                self._expand_for_item(entry, item)
            rect = entry["rect"]
            lw, lh = float(layout.w), float(layout.h)
            r0 = self._item_rect(item)
            iw = r0.width() if r0 else 40.0
            ih = r0.height() if r0 else 38.0
            if was_empty and (kind in layout_mod.RICH_KINDS or kind in layout_mod.ICON_SIZED_KINDS or kind in ("event", "intl")):
                item.x = round(max(INNER_PAD, (lw - iw) / 2.0), 1)
                item.y = round(max(INNER_PAD, (lh - ih) / 2.0), 1)
            else:
                item.x = round(point.x() - rect.x() - iw / 2.0, 1)
                item.y = round(point.y() - rect.y() - ih / 2.0, 1)
            layout_mod.clamp_item_in_bounds(
                item, lw, lh, self.snap, self.family, INNER_PAD
            )
            layout.items.append(item)
            self.active = target
            self.selected = item
            self.multi = []
            self.selected_widget.emit(target)
            self.selected_item.emit(item)
            self.changed.emit()
            label = layout_mod.KIND_LABEL.get(kind, kind)
            msg = f"«{label}» به ویجت {jalali.fa_num(target + 1)} اضافه شد"
            self._feedback = None
            self.hint.emit(msg)
            self._drop_target = -1
            self.update()
            event.acceptProposedAction()
            return

        item = Item(
            kind,
            round(max(self.screen.left(), min(point.x() - 16, self.screen.right() - 40)), 1),
            round(max(self.screen.top(), min(point.y() - 16, self.screen.bottom() - 32)), 1),
            layout_mod.default_item_size(kind),
            700,
            target_id=layout_mod.default_target_id(kind, self.snap),
        )
        bounds = layout_mod.item_bounds(item, self.snap, self.family)
        item.x = max(self.screen.left(), min(item.x, self.screen.right() - bounds.width() - 6))
        item.y = max(self.screen.top(), min(item.y, self.screen.bottom() - bounds.height() - 6))
        self.loose.append(item)
        self.selected = item
        self.multi = []
        self.selected_item.emit(item)
        self.changed.emit()
        label = layout_mod.KIND_LABEL.get(kind, kind)
        msg = f"«{label}» روی بوم قرار گرفت — به داخل ویجت بکشید"
        self._feedback = None
        self.hint.emit(msg)
        self._drop_target = -1
        self.update()
        event.acceptProposedAction()

    # ------------------------------------------------------------------ #
    #  commands & helpers
    # ------------------------------------------------------------------ #
    def _snap(self, value: float) -> float:
        return round(float(value) / self.grid_size) * self.grid_size

    def _clamp(self, widget: dict) -> None:
        bound = self.avail_screen if not self.avail_screen.isNull() else self.screen
        rect = QRectF(widget["rect"])
        w = min(rect.width(), bound.width())
        h = min(rect.height(), bound.height())
        x = max(bound.left(), min(rect.x(), bound.right() - w))
        y = max(bound.top(), min(rect.y(), bound.bottom() - h))
        widget["rect"] = QRectF(x, y, w, h)

    def fit_active_widget(self) -> None:
        if not (0 <= self.active < len(self.widgets)):
            return
        obj = self.widgets[self.active]
        lay: Layout = obj["layout"]
        if not lay.items:
            return
        min_x = min(layout_mod.item_bounds(it, self.snap, self.family).left() for it in lay.items)
        min_y = min(layout_mod.item_bounds(it, self.snap, self.family).top() for it in lay.items)
        pad = 4.0 if (len(lay.items) == 1 and lay.items[0].kind in layout_mod.ICON_SIZED_KINDS) else 10.0
        for it in lay.items:
            it.x = round(it.x - min_x + pad, 1)
            it.y = round(it.y - min_y + pad, 1)
        max_r = max(layout_mod.item_bounds(it, self.snap, self.family).right() for it in lay.items)
        max_b = max(layout_mod.item_bounds(it, self.snap, self.family).bottom() for it in lay.items)
        w = max(MIN_W, round(max_r + pad, 1))
        h = max(MIN_H, round(max_b + pad, 1))
        angle = int(obj.get("rotation", 0) or 0)
        bw, bh = rotated_bounds(w, h, angle)
        rect = QRectF(obj["rect"])
        obj["size"] = (w, h)
        obj["layout"].w, obj["layout"].h = w, h
        obj["rect"] = QRectF(rect.x(), rect.y(), bw, bh)
        self._clamp(obj)
        self.changed.emit()
        self.update()
        self.hint.emit(f"ابعاد ویجت متناسب با محتوا تنظیم شد ({jalali.fa_num(int(w))}×{jalali.fa_num(int(h))})")

    def _reorder_selected(self, step: int) -> None:
        """Move the selected item in paint order (index 0 paints on top)."""
        if self.selected is None:
            return
        owner = self.owner_of(self.selected)
        if owner >= 0:
            seq = self.widgets[owner]["layout"].items
        else:
            seq = self.loose
        if self.selected not in seq:
            return
        idx = seq.index(self.selected)
        new_idx = idx + step
        if 0 <= new_idx < len(seq):
            seq[idx], seq[new_idx] = seq[new_idx], seq[idx]
            self.changed.emit()
            self.update()

    def bring_forward(self) -> None:
        # lower index = closer to the viewer
        self._reorder_selected(-1)

    def send_backward(self) -> None:
        self._reorder_selected(1)

    def duplicate_selected(self) -> None:
        if self.selected is not None:
            it = self.selected
            clone = Item(it.kind, it.x + 12.0, it.y + 12.0, it.size, it.weight, it.color, it.angle,
                      it.visible, it.locked, getattr(it, "target_id", ""))
            owner = self.owner_of(it)
            if owner >= 0:
                wr = self.widgets[owner]["rect"]
                layout_mod.clamp_item_in_bounds(clone, wr.width(), wr.height(), self.snap, self.family, INNER_PAD)
                self.widgets[owner]["layout"].items.append(clone)
            else:
                self.loose.append(clone)
            self.selected = clone
            self.multi = []
            self.selected_item.emit(clone)
            self.changed.emit()
            self.update()
            self.hint.emit("آیتم تکثیر شد")
        elif 0 <= self.active < len(self.widgets):
            self.duplicate_widget(self.active)
            self.hint.emit("ویجت تکثیر شد")

    def detach_selected(self, commit: bool = True) -> bool:
        if self.selected is None or not (0 <= self.active < len(self.widgets)):
            return False
        layout = self.active_layout()
        if layout is None or self.selected not in layout.items:
            return False
        rect = self.widgets[self.active]["rect"]
        layout.items.remove(self.selected)
        self.selected.x = round(rect.x() + self.selected.x, 1)
        self.selected.y = round(rect.y() + self.selected.y, 1)
        self.loose.append(self.selected)
        self.selected_item.emit(self.selected)
        label = layout_mod.KIND_LABEL.get(self.selected.kind, self.selected.kind)
        msg = f"«{label}» از ویجت {jalali.fa_num(self.active + 1)} جدا شد"
        self._feedback = (msg, time.monotonic() + 1.4, QRectF(rect))
        self.hint.emit(msg)
        if commit:
            self.changed.emit()
        else:
            self._dirty = True
        self.update()
        return True

    def attach_loose(self, index: int, commit: bool = True) -> bool:
        if not (0 <= index < len(self.widgets)) or self.selected is None:
            return False
        item = self.selected
        if item not in self.loose:
            return False
        rect = self.widgets[index]["rect"]
        self.loose.remove(item)
        item.x = round(item.x - rect.x(), 1)
        item.y = round(item.y - rect.y(), 1)
        layout_mod.clamp_item_in_bounds(
            item, rect.width(), rect.height(), self.snap, self.family, INNER_PAD
        )
        self.widgets[index]["layout"].items.append(item)
        self.active = index
        self.selected_widget.emit(index)
        self.selected_item.emit(item)
        label = layout_mod.KIND_LABEL.get(item.kind, item.kind)
        msg = f"«{label}» داخل ویجت {jalali.fa_num(index + 1)} قرار گرفت"
        self._feedback = (msg, time.monotonic() + 1.4, QRectF(rect))
        self.hint.emit(msg)
        if commit:
            self.changed.emit()
        else:
            self._dirty = True
        self.update()
        return True

    def select_widget(self, index: int) -> None:
        self.active = index
        self.selected = None
        self.multi = []
        self.multi_widgets = []
        self.selected_widget.emit(index)
        self.selected_item.emit(None)
        self.update()

    def delete_widget(self, index: int) -> None:
        if 0 <= index < len(self.widgets):
            self.widgets.pop(index)
            self.active = min(self.active, len(self.widgets) - 1)
            self.selected = None
            self.multi = []
            self.multi_widgets = []
            self.selected_item.emit(None)
            self.selected_widget.emit(self.active)
            self.changed.emit()
            self.update()

    def duplicate_widget(self, index: int) -> None:
        if not (0 <= index < len(self.widgets)):
            return
        source = self.widgets[index]
        clone = {
            "rect": QRectF(source["rect"]).translated(-40, 40),
            "size": tuple(source.get("size") or (source["rect"].width(), source["rect"].height())),
            "rotation": source.get("rotation", 0),
            "color": source.get("color", "#7DE3FF"),
            "theme": source.get("theme", "silver"),
            "bg_style": str(source.get("bg_style") or ("card" if source["layout"].card else "aura")),
            "bg_scale": float(source.get("bg_scale", 1.0)),
            "bg_spread": float(source.get("bg_spread", 0.55)),
            "bg_alpha": float(source.get("bg_alpha", 0.60)),
            "opacity": float(source.get("opacity", 1.0)),
            "shadow": bool(source.get("shadow", True)),
            "layout": Layout.from_json(source["layout"].to_json()),
        }
        self._clamp(clone)
        self.widgets.append(clone)
        self.select_widget(len(self.widgets) - 1)
        self.changed.emit()

    def reset_widget(self, index: int) -> None:
        if not (0 <= index < len(self.widgets)):
            return
        widget = self.widgets[index]
        size = widget.get("size") or base_size(
            widget["rect"].width(), widget["rect"].height(), widget.get("rotation", 0)
        )
        widget["size"] = (float(size[0]), float(size[1]))
        widget["rotation"] = 0
        cs = widget["rect"].center()
        widget["rect"] = QRectF(
            cs.x() - float(size[0]) / 2.0,
            cs.y() - float(size[1]) / 2.0,
            float(size[0]),
            float(size[1]),
        )
        self._clamp(widget)
        self.changed.emit()
        self.update()
        self.hint.emit("چرخش ویجت بازنشانی شد")

    def add_widget(self, style_id: str | None = None, at_screen: QPointF | None = None) -> None:
        if style_id:
            try:
                lay = layout_mod.build_from_style(style_id, 48, self.snap, self.family)
            except Exception:
                lay = Layout(240.0, 110.0, [])
        else:
            lay = Layout(240.0, 110.0, [])

        w, h = float(lay.w), float(lay.h)
        if at_screen is not None:
            rx, ry = at_screen.x() - w / 2.0, at_screen.y() - h / 2.0
        else:
            offset = 34.0 * len(self.widgets)
            rx = self.screen.center().x() - w / 2.0 + offset
            ry = self.screen.center().y() - h / 2.0 + offset
        rect = QRectF(rx, ry, w, h)
        palette_cycle = ("#22C58B", "#7DE3FF", "#FFD166", "#F4978E", "#C792EA")
        widget = {
            "rect": rect,
            "size": (w, h),
            "rotation": 0,
            "color": palette_cycle[len(self.widgets) % len(palette_cycle)],
            "theme": "silver",
            "bg_style": "aura",
            "bg_scale": 1.0,
            "bg_spread": 0.55,
            "bg_alpha": 0.60,
            "opacity": 1.0,
            "shadow": True,
            "layout": lay,
        }
        self.widgets.append(widget)
        self._clamp(widget)
        self.select_widget(len(self.widgets) - 1)
        self.changed.emit()
        self.hint.emit("ویجت خالی اضافه شد — افزودنی‌ها را داخلش بکشید")

    def select_item(self, item: Item) -> None:
        for index, widget in enumerate(self.widgets):
            if item in widget["layout"].items:
                self.active = index
                self.selected = item
                self.multi = []
                self.multi_widgets = []
                self.selected_widget.emit(index)
                self.selected_item.emit(item)
                self.update()
                return
        if item in self.loose:
            self.selected = item
            self.multi = []
            self.multi_widgets = []
            self.selected_item.emit(item)
            self.update()

    def clear_all(self) -> None:
        self.widgets.clear()
        self.loose.clear()
        self.active = -1
        self.selected = None
        self.multi = []
        self.selected_item.emit(None)
        self.selected_widget.emit(-1)
        self.changed.emit()
        self.update()

    def targets(self) -> list[Item]:
        if self.multi:
            return list(self.multi)
        return [self.selected] if self.selected is not None else []

    def delete_selected_widgets(self) -> int:
        indices = sorted({i for i in getattr(self, "multi_widgets", [])
                          if 0 <= i < len(self.widgets)}, reverse=True)
        if not indices:
            return 0
        self.selected = None
        self.multi = []
        self.multi_widgets = []
        for index in indices:
            self.widgets.pop(index)
        self.active = min(self.active, len(self.widgets) - 1) if self.widgets else -1
        self.selected_item.emit(None)
        self.selected_widget.emit(self.active)
        self.changed.emit()
        self.update()
        return len(indices)

    def delete_selected(self) -> None:
        targets = self.targets()
        if not targets:
            return
        for item in targets:
            if item in self.loose:
                self.loose.remove(item)
                continue
            for widget in self.widgets:
                layout = widget["layout"]
                if item in layout.items:
                    layout.items.remove(item)
                    break
        self.selected = None
        self.multi = []
        self.multi_widgets = []
        self.selected_item.emit(None)
        self.changed.emit()
        self.update()

    def _fit_empty_icon_widget(self, entry: dict, item: Item) -> None:
        """Snug-fit an empty widget container closely around a standalone icon or dial."""
        sz = max(12.0, float(item.size))
        pad = INNER_PAD
        nw = max(MIN_W, round(sz + pad * 2.0, 1))
        nh = max(MIN_H, round(sz + pad * 2.0, 1))
        layout = entry["layout"]
        wrect = entry["rect"]
        layout.w, layout.h = nw, nh
        entry["size"] = (nw, nh)
        angle = int(entry.get("rotation", 0) or 0)
        bw, bh = rotated_bounds(nw, nh, angle)
        if angle % 360:
            c = wrect.center()
            entry["rect"] = QRectF(c.x() - bw / 2.0, c.y() - bh / 2.0, bw, bh)
        else:
            entry["rect"] = QRectF(wrect.x(), wrect.y(), bw, bh)
        self._clamp(entry)

    def explode_item(self, item: Item | None = None) -> bool:
        """Break a composite item into independent movable/deletable sub-items."""
        it = item if item is not None else self.selected
        if it is None or it.kind not in layout_mod.COMPOSITE_KINDS:
            return False
        scale = max(0.35, float(it.size) / 38.0)
        parts = layout_mod.compose_composite_items(
            it.kind, it.x, it.y, scale, self.snap, self.family,
            target_id=getattr(it, "target_id", ""),
        )
        if not parts:
            return False
        owner = self.owner_of(it)
        if owner >= 0:
            entry = self.widgets[owner]
            lay = entry["layout"]
            idx = lay.items.index(it) if it in lay.items else len(lay.items)
            lay.items.remove(it)
            for p_i, pt in enumerate(parts):
                lay.items.insert(idx + p_i, pt)
            if len(lay.items) == len(parts):
                layout_mod.fit_canvas(lay, self.snap, self.family, pad=10.0)
                entry["size"] = (round(lay.w, 1), round(lay.h, 1))
                wrect = entry["rect"]
                angle = int(entry.get("rotation", 0) or 0)
                bw, bh = rotated_bounds(lay.w, lay.h, angle)
                entry["rect"] = QRectF(wrect.x(), wrect.y(), bw, bh)
                self._clamp(entry)
        elif it in self.loose:
            self.loose.remove(it)
            self.loose.extend(parts)
        self.selected = parts[0]
        self.multi = []
        self.selected_item.emit(parts[0])
        self.changed.emit()
        self.update()
        self.hint.emit("آیتم به اجزای قابل ویرایش تفکیک شد")
        return True

    def _expand_for_item(self, entry: dict, item: Item) -> None:
        """Make room for a graphical card or a new multi-line occasion."""
        layout = entry["layout"]
        wrect = entry["rect"]
        base_size = entry.get("size") or (layout.w, layout.h)
        cur_w = max(float(layout.w), float(base_size[0]))
        cur_h = max(float(layout.h), float(base_size[1]))
        bounds = layout_mod.item_bounds(item, self.snap, self.family)
        need_w = bounds.width() + INNER_PAD * 2 + 8.0
        need_h = bounds.height() + INNER_PAD * 2 + 8.0
        if need_w > cur_w or need_h > cur_h:
            nw = round(max(cur_w, need_w), 1)
            nh = round(max(cur_h, need_h), 1)
            layout.w, layout.h = nw, nh
            entry["size"] = (nw, nh)
            angle = int(entry.get("rotation", 0) or 0)
            bw, bh = rotated_bounds(nw, nh, angle)
            if angle % 360:
                c = wrect.center()
                entry["rect"] = QRectF(c.x() - bw / 2.0, c.y() - bh / 2.0, bw, bh)
            else:
                entry["rect"] = QRectF(wrect.x(), wrect.y(), bw, bh)
            self._clamp(entry)

    def add_item(self, kind: str) -> None:
        if not (0 <= self.active < len(self.widgets)):
            self.add_widget()
        layout = self.active_layout()
        if layout is None or not (0 <= self.active < len(self.widgets)):
            return
        entry = self.widgets[self.active]
        was_empty = len(layout.items) == 0
        tid_def = layout_mod.default_target_id(kind, self.snap)
        if was_empty and kind in layout_mod.COMPOSITE_KINDS:
            parts = layout_mod.compose_composite_items(kind, 8.0, 8.0, 1.0, self.snap, self.family, target_id=tid_def)
            if parts:
                layout.items.extend(parts)
                layout_mod.fit_canvas(layout, self.snap, self.family, pad=10.0)
                entry["size"] = (round(layout.w, 1), round(layout.h, 1))
                wrect = entry["rect"]
                angle = int(entry.get("rotation", 0) or 0)
                bw, bh = rotated_bounds(layout.w, layout.h, angle)
                entry["rect"] = QRectF(wrect.x(), wrect.y(), bw, bh)
                self._clamp(entry)
                self.selected = parts[0]
                self.multi = []
                self.selected_item.emit(parts[0])
                self.changed.emit()
                self.update()
                return
        item = Item(
            kind=kind,
            x=12.0,
            y=10.0 + (26.0 * (len(layout.items) % 4) if kind not in layout_mod.RICH_KINDS else 0.0),
            size=layout_mod.default_item_size(kind),
            weight=700,
            target_id=tid_def,
        )
        if was_empty and kind in layout_mod.ICON_SIZED_KINDS:
            self._fit_empty_icon_widget(entry, item)
            item.x = round(max(INNER_PAD, (layout.w - item.size) / 2.0), 1)
            item.y = round(max(INNER_PAD, (layout.h - item.size) / 2.0), 1)
        elif kind in layout_mod.RICH_KINDS or (was_empty and kind in ("event", "intl")):
            self._expand_for_item(entry, item)
            if was_empty:
                r0 = self._item_rect(item)
                if r0 is not None:
                    item.x = round(max(INNER_PAD, (layout.w - r0.width()) / 2.0), 1)
                    item.y = round(max(INNER_PAD, (layout.h - r0.height()) / 2.0), 1)
        layout_mod.clamp_item_in_bounds(
            item, float(layout.w), float(layout.h), self.snap, self.family, INNER_PAD
        )
        layout.items.append(item)
        self.selected = item
        self.multi = []
        self.selected_item.emit(item)
        self.changed.emit()
        self.update()
