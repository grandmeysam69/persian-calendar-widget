"""The desktop widget: a fully transparent, per-pixel-alpha text overlay.

It renders a free-form layout (see layout.py): a canvas of a given size with
absolutely positioned text items.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QPixmap,
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QWidget

from dataclasses import replace
import math
import random
import time

import layout as layout_mod
import win_utils
from layout import Layout
from styles import paint_backdrop, resolve_bg_style, resolve_theme


class DateWidget(QWidget):
    context_requested = Signal(QPoint)
    position_changed = Signal()

    def __init__(self, cfg: dict, snapshot, family: str, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.snap = snapshot
        self.family = family
        self._drag_origin: QPoint | None = None
        self.moving = False
        self.layout = Layout.from_json(cfg.get("layout") or {})

        self.setWindowTitle("Persian Calendar Widget")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, bool(cfg.get("locked")))
        self._apply_window_flags()
        self.relayout()

        self._z_timer = QTimer(self)
        self._z_timer.timeout.connect(self._keep_on_desktop)
        self._z_timer.start(1500)

        self._glitch_start = -100.0
        self._glitch_dur = 2.0
        self._glitch_done = False
        self._applied_opacity: float | None = None
        self._glitch_timer = QTimer(self)
        self._glitch_timer.timeout.connect(self.update)
        self._glitch_timer.setInterval(33)
        self._glitch_stop_timer = QTimer(self)
        self._glitch_stop_timer.setSingleShot(True)
        self._glitch_stop_timer.timeout.connect(self._finish_glitch)
        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self.update)
        self._fx_timer = QTimer(self)
        self._fx_timer.setInterval(65)
        self._fx_timer.timeout.connect(self.update)
        self.weather = None
        self.market = None
        self.reminders: list = []
        self._price_flash: dict[str, tuple[float, int]] = {}
        self._price_timer = QTimer(self)
        self._price_timer.setInterval(40)
        self._price_timer.timeout.connect(self._tick_price_flash)
        self._sync_clock_timer()

    # ------------------------------------------------------------------ #
    #  window plumbing
    # ------------------------------------------------------------------ #
    def _apply_window_flags(self) -> None:
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.NoDropShadowWindowHint
        )
        mode = self.cfg.get("z_mode", "desktop")
        if mode == "top":
            flags |= Qt.WindowType.WindowStaysOnTopHint
        elif mode in ("bottom", "desktop"):
            flags |= Qt.WindowType.WindowStaysOnBottomHint
        self.setWindowFlags(flags)

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        hwnd = int(self.winId())
        win_utils.hide_from_taskbar(hwnd)
        win_utils.set_click_through(hwnd, bool(self.cfg.get("locked")))
        op = float(self.cfg.get("opacity", 1.0))
        if op < 0.999 or (self._applied_opacity is not None and abs(self._applied_opacity - op) > 1e-3):
            self.setWindowOpacity(op)
            self._applied_opacity = op
        self._apply_z_mode(self.cfg.get("z_mode", "desktop"))
        # Flush layered surface immediately after Win32 ExStyle/parent setup so DWM composites soft alpha from frame 1
        QTimer.singleShot(0, self, self.repaint)
        QTimer.singleShot(140, self, self.update)
        if not self._glitch_done:
            self._glitch_done = True
            QTimer.singleShot(220, self, self._replay_startup_glitch)

    def _apply_z_mode(self, mode: str) -> None:
        hwnd = int(self.winId())
        if mode == "desktop":
            if win_utils.attach_to_desktop(hwnd):
                return
            win_utils.set_z_order(hwnd, "normal")
            win_utils.set_z_order(hwnd, "bottom")
            return
        win_utils.detach_from_desktop(hwnd)
        if mode != "top":
            win_utils.set_z_order(hwnd, "normal")
        win_utils.set_z_order(hwnd, mode)
        if mode == "top":
            self.raise_()

    def set_z_mode(self, mode: str) -> None:
        self.cfg["z_mode"] = mode
        visible = self.isVisible()
        pos = self.pos()
        if self.winId():
            win_utils.detach_from_desktop(int(self.winId()))
        self._apply_window_flags()
        if visible:
            self.show()
            self.move(pos)
            win_utils.set_click_through(int(self.winId()), bool(self.cfg.get("locked")))
        self._apply_z_mode(mode)

    def raise_for_move(self) -> None:
        """Temporarily bring the widget to the front so it can be grabbed."""
        self.moving = True
        hwnd = int(self.winId())
        win_utils.detach_from_desktop(hwnd)
        win_utils.set_z_order(hwnd, "top")

    def restore_layer(self) -> None:
        self.moving = False
        self._apply_z_mode(self.cfg.get("z_mode", "desktop"))

    def _keep_on_desktop(self) -> None:
        if self.moving or self.cfg.get("z_mode") != "desktop" or not self.isVisible():
            return
        # Once attached to classic sibling WorkerW OR configured with WindowStaysOnBottomHint
        # (Win11 24H2+), the OS maintains the bottom Z-order cleanly without stealing focus.
        return

    def set_locked(self, locked: bool) -> None:
        self.cfg["locked"] = bool(locked)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, bool(locked))
        win_utils.set_click_through(int(self.winId()), bool(locked))
        self.update()

    def set_opacity(self, value: float) -> None:
        val = float(value)
        self.cfg["opacity"] = val
        if val < 0.999 or (self._applied_opacity is not None and abs(self._applied_opacity - val) > 1e-3):
            self.setWindowOpacity(val)
            self._applied_opacity = val

    # ------------------------------------------------------------------ #
    #  layout
    # ------------------------------------------------------------------ #
    def set_layout(self, layout: Layout) -> None:
        self.layout = layout
        self._sync_clock_timer()
        self.relayout()

    def _sync_clock_timer(self) -> None:
        has_clock = any(
            getattr(it, "kind", "") in layout_mod.LIVE_CLOCK_KINDS and getattr(it, "visible", True)
            for it in self.layout.items
        )
        if has_clock and not self._clock_timer.isActive():
            self._clock_timer.start()
        elif not has_clock and self._clock_timer.isActive():
            self._clock_timer.stop()

        anim_on = bool(self.cfg.get("weather_anim", True))
        has_fx = (anim_on and any(
            getattr(it, "kind", "") in ("weather_card", "weather_icon") and getattr(it, "visible", True)
            for it in self.layout.items
        )) or any(
            getattr(it, "kind", "") in ("reminder_card", "rem_gauge") and getattr(it, "visible", True)
            for it in self.layout.items
        )
        if has_fx and not self._fx_timer.isActive():
            self._fx_timer.start()
        elif not has_fx and self._fx_timer.isActive():
            self._fx_timer.stop()

    def set_reminders(self, items: list | None) -> None:
        self.reminders = list(items or [])
        if self.snap is not None:
            self.snap._reminders = list(self.reminders)
        self._sync_clock_timer()
        self.update()

    def set_world_clocks(self, city_ids: list[str] | None) -> None:
        self.world_clocks = list(city_ids or [])
        if self.snap is not None:
            self.snap._world_clocks = list(self.world_clocks)
        self._sync_clock_timer()
        self.update()

    def _price_snapshot(self) -> dict[str, float]:
        result: dict[str, float] = {}
        assets = getattr(self.market, "assets", {}) or {}
        for aid, asset in assets.items():
            value = asset.usd if asset.usd is not None else asset.toman
            if value is not None:
                result[aid] = float(value)
        return result

    def _tick_price_flash(self) -> None:
        now = time.monotonic()
        self._price_flash = {
            aid: entry for aid, entry in self._price_flash.items()
            if (now - entry[0]) < (entry[3] if len(entry) >= 4 else 1.5)
        }
        if not self._price_flash:
            self._price_timer.stop()
        self.update()

    def set_market_weather(self, weather, market, weather_anim: bool | None = None, currency_mode: str | None = None) -> None:
        import random
        previous = self._price_snapshot()
        prev_ts = float(getattr(self.market, "fetched_at", 0.0) or 0.0)
        self.weather = weather
        self.market = market
        if self.snap is not None:
            self.snap._weather = weather
            self.snap._market = market
            if currency_mode is not None:
                self.snap._market_currency = currency_mode
        current = self._price_snapshot()
        cur_ts = float(getattr(market, "fetched_at", 0.0) or 0.0)
        moved = any(
            previous.get(aid) is None or abs(val - previous[aid]) > 1e-9
            for aid, val in current.items()
        )
        if previous and current and (cur_ts > prev_ts or moved):
            now = time.monotonic()
            assets = getattr(market, "assets", {}) or {}
            rng = random.Random()
            for aid, value in current.items():
                old = previous.get(aid)
                change = getattr(assets.get(aid), "change_pct", None)
                if old is not None and abs(value - old) > 1e-9:
                    direction = 1 if value > old else -1
                elif change is not None and abs(change) > 0.001:
                    direction = 1 if change > 0 else -1
                else:
                    direction = rng.choice((-1, 1))
                # Randomized subtle number-only refresh effect + slight per-asset stagger
                fx_kind = rng.randint(0, 3)
                delay = rng.uniform(0.0, 0.24)
                dur = rng.uniform(0.95, 1.35)
                seed = rng.uniform(0.0, 6.283)
                self._price_flash[aid] = (now + delay, direction, fx_kind, dur, seed)
        if self._price_flash and not self._price_timer.isActive():
            self._price_timer.start()
        if weather_anim is not None:
            self.cfg["weather_anim"] = bool(weather_anim)
        if currency_mode is not None:
            self.cfg["market_currency"] = currency_mode
        self._sync_clock_timer()
        self.update()

    def relayout(self) -> None:
        w0 = max(20, int(round(self.layout.w)))
        h0 = max(16, int(round(self.layout.h)))
        angle = float(self.cfg.get("rotation", 0) or 0)
        if angle % 360:
            rad = math.radians(angle)
            bw, bh = w0, h0
            w0 = int(abs(bw * math.cos(rad)) + abs(bh * math.sin(rad))) + 2
            h0 = int(abs(bw * math.sin(rad)) + abs(bh * math.cos(rad))) + 2
        size = QSize(w0, h0)
        old = self.size()
        if size != old:
            geo = self.geometry()
            self.setFixedSize(size)
            if old.width() > 1 and self.isVisible():
                self.move(geo.right() - size.width() + 1, geo.top())
        self.update()

    def set_snapshot(self, snap) -> None:
        self.snap = snap
        self.update()

    # ------------------------------------------------------------------ #
    #  painting
    # ------------------------------------------------------------------ #
    def paintEvent(self, event):  # noqa: N802
        if self._glitch_active():
            self._paint_glitched()
            return

        p = QPainter(self)
        p.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.TextAntialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )
        self._apply_rotation(p)
        self._paint_content(p)
        p.end()

    def _apply_rotation(self, p: QPainter) -> None:
        angle = float(self.cfg.get("rotation", 0) or 0)
        if not angle % 360:
            return
        p.translate(self.width() / 2.0, self.height() / 2.0)
        p.rotate(angle)
        p.translate(-self.layout.w / 2.0, -self.layout.h / 2.0)

    def _paint_content(self, p: QPainter) -> None:
        theme = resolve_theme(self.cfg.get("theme", "silver"), self.cfg.get("custom_color", "#7DE3FF"))
        widget_color = self.cfg.get("widget_color")
        if widget_color:
            theme = replace(theme, accent=widget_color)

        bg_style = resolve_bg_style(
            self.cfg.get("bg_style"), bool(self.layout.card), bool(self.cfg.get("glow", True))
        )
        bg_rect = QRectF(0.0, 0.0, float(self.layout.w), float(self.layout.h))
        base = max((i.size for i in self.layout.items), default=32.0)
        paint_backdrop(
            p,
            bg_rect,
            bg_style,
            theme,
            base_size=base,
            draw_card_border=True,
            bg_scale=float(self.cfg.get("bg_scale", 1.0)),
            bg_spread=float(self.cfg.get("bg_spread", 0.55)),
            bg_alpha=float(self.cfg.get("bg_alpha", 0.60)),
        )

        if self.cfg.get("shadow", True):
            self._paint_shadow(p, theme)

        default_color = QColor(theme.fg)
        accent_color = QColor(theme.accent)
        use_shadow = bool(self.cfg.get("shadow", True))
        w_anim = bool(self.cfg.get("weather_anim", True))
        m_curr = str(self.cfg.get("market_currency", "both") or "both")
        city_name = str(self.cfg.get("city", "تهران"))
        p.save()
        p.setClipRect(QRectF(0.0, 0.0, float(self.layout.w), float(self.layout.h)))
        for item in reversed(self.layout.items):
            if not getattr(item, "visible", True):
                continue
            if item.kind in layout_mod.ICON_SIZED_KINDS:
                import richwidgets
                rect, _ = layout_mod.item_rect(item, self.snap, self.family)
                col = QColor(item.color) if item.color else default_color
                p.save()
                if item.angle % 360:
                    p.translate(rect.center())
                    p.rotate(item.angle)
                    draw_r = QRectF(-rect.width() / 2.0, -rect.height() / 2.0, rect.width(), rect.height())
                else:
                    draw_r = rect
                richwidgets.paint_icon_item(
                    p, item.kind, draw_r, col, accent_color, self.family,
                    weather=self.weather, weather_anim=w_anim,
                    reminders=getattr(self, "reminders", None),
                    target_id=getattr(item, "target_id", ""),
                    phase=time.monotonic(),
                )
                p.restore()
                continue
            if item.kind in layout_mod.RICH_KINDS:
                import richwidgets
                rect, _ = layout_mod.item_rect(item, self.snap, self.family)
                fg = QColor(item.color) if item.color else default_color
                p.save()
                if item.angle % 360:
                    p.translate(rect.center())
                    p.rotate(item.angle)
                    draw_r = QRectF(-rect.width() / 2.0, -rect.height() / 2.0, rect.width(), rect.height())
                else:
                    draw_r = rect
                if item.kind == "weather_card":
                    richwidgets.paint_weather_card(
                        p, draw_r, self.weather, self.family, fg, accent_color,
                        animated=w_anim, phase=time.monotonic(), city_fallback=city_name, shadow=use_shadow,
                    )
                elif item.kind == "reminder_card":
                    richwidgets.paint_reminder_card(
                        p, draw_r, getattr(self, "reminders", None), self.family, fg, accent_color,
                        phase=time.monotonic(), animated=True, shadow=use_shadow,
                        target_id=getattr(item, "target_id", ""),
                    )
                elif item.kind == "rem_gauge":
                    richwidgets.paint_rem_gauge(
                        p, draw_r, getattr(self, "reminders", None),
                        getattr(item, "target_id", ""), accent_color, phase=time.monotonic(), animated=True,
                    )
                elif item.kind == "world_clock_card":
                    richwidgets.paint_world_clock_card(
                        p, draw_r, getattr(item, "target_id", ""), self.family, fg, accent_color,
                    )
                elif item.kind == "world_clock_list":
                    richwidgets.paint_world_clock_list(
                        p, draw_r, getattr(self, "world_clocks", None), self.family, fg, accent_color, shadow=use_shadow,
                    )
                elif item.kind == "market_ticker":
                    richwidgets.paint_market_ticker(
                        p, draw_r, self.market, getattr(item, "target_id", ""), self.family, fg, accent_color,
                        currency_mode=m_curr, shadow=use_shadow,
                        flash=self._price_flash, flash_phase=time.monotonic(),
                    )
                else:
                    richwidgets.paint_market_card(
                        p, draw_r, self.market, item.kind, self.family, fg, accent_color,
                        currency_mode=m_curr, shadow=use_shadow,
                        flash=self._price_flash, flash_phase=time.monotonic(),
                    )
                p.restore()
                continue
            text = layout_mod.item_text(item, self.snap)
            if not text:
                continue
            grad_cols = getattr(theme, "grad_colors", ()) if not item.color else ()
            item_col = QColor(item.color) if item.color else default_color
            if item.kind == "market_value" and ": " in text and self._price_flash:
                aid = getattr(item, "target_id", "") or "global_copper"
                f_entry = self._price_flash.get(aid)
                if f_entry:
                    import richwidgets
                    lbl_part, _, num_part = text.partition(": ")
                    prefix = f"\u200f{lbl_part}:"
                    font = layout_mod.item_font(item, self.family)
                    fm = QFontMetricsF(font)
                    rect, _ascent = layout_mod.item_rect(item, self.snap, self.family)
                    prefix_w = fm.horizontalAdvance(prefix) + 5.0
                    num_w = max(12.0, rect.width() - prefix_w)
                    p.save()
                    if item.angle % 360:
                        p.translate(rect.center())
                        p.rotate(item.angle)
                        r_pfx = QRectF(rect.width() / 2.0 - prefix_w, -rect.height() / 2.0, prefix_w, rect.height())
                        r_num = QRectF(-rect.width() / 2.0, -rect.height() / 2.0, num_w, rect.height())
                    else:
                        r_pfx = QRectF(rect.right() - prefix_w, rect.top(), prefix_w, rect.height())
                        r_num = QRectF(rect.left(), rect.top(), num_w, rect.height())
                    p.setFont(font)
                    p.setPen(item_col)
                    p.drawText(r_pfx, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, prefix)
                    richwidgets.draw_refreshed_number(
                        p, r_num, num_part, font, item_col,
                        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                        f_entry, time.monotonic(), scale=max(0.6, item.size / 16.0),
                    )
                    p.restore()
                    continue
            self._draw_item(p, item, text, 0.0, 0.0, item_col, grad_colors=grad_cols)
        p.restore()

        if self.layout.accent:
            self._paint_accent(p, theme)

        if not self.cfg.get("locked"):
            self._paint_edit_frame(p, theme)

    # -- glitch intro ---------------------------------------------------
    def _replay_startup_glitch(self) -> None:
        self.replay_glitch(1.0)

    def replay_glitch(self, duration: float = 2.0) -> None:
        """Replay the intro glitch animation on demand or startup."""
        self._glitch_timer.stop()
        self._glitch_stop_timer.stop()
        self._glitch_done = True
        self._glitch_dur = max(0.25, float(duration))
        self._glitch_start = time.monotonic()
        self._glitch_timer.start()
        self._glitch_stop_timer.start(int(round(self._glitch_dur * 1000)) + 50)

    def _finish_glitch(self) -> None:
        self._glitch_timer.stop()
        self._glitch_start = -100.0
        self.update()

    def _glitch_active(self) -> bool:
        return 0.0 <= time.monotonic() - self._glitch_start < getattr(self, "_glitch_dur", 2.0)

    def _tinted(self, pix: QPixmap, color: QColor) -> QPixmap:
        out = QPixmap(pix.size())
        out.fill(Qt.GlobalColor.transparent)
        tp = QPainter(out)
        tp.drawPixmap(0, 0, pix)
        tp.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        tp.fillRect(out.rect(), color)
        tp.end()
        return out

    def _paint_glitched(self) -> None:
        elapsed = time.monotonic() - self._glitch_start
        dur = max(0.25, getattr(self, "_glitch_dur", 2.0))
        k = max(0.0, 1.0 - elapsed / dur)

        pix = QPixmap(self.size())
        pix.fill(Qt.GlobalColor.transparent)
        bp = QPainter(pix)
        bp.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.TextAntialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )
        self._apply_rotation(bp)
        self._paint_content(bp)
        bp.end()

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        w, h = pix.width(), pix.height()

        split = (1.5 + 5.0 * k) * (0.5 + 0.5 * math.sin(elapsed * 37.0))
        p.setOpacity(0.55 * k)
        p.drawPixmap(int(-split), 0, self._tinted(pix, QColor(255, 60, 96)))
        p.drawPixmap(int(split), 0, self._tinted(pix, QColor(60, 226, 255)))
        p.setOpacity(1.0)

        bands = 9
        band_h = max(6, h // bands)
        y = 0
        while y < h:
            height = min(band_h, h - y)
            roll = math.sin(elapsed * 23.0 + y * 0.13)
            dx = int((3.0 + 14.0 * k) * roll * (1.0 if (y // band_h) % 2 else -1))
            p.drawPixmap(QRectF(dx, y, w, height), pix, QRectF(0, y, w, height))
            y += height

        if k > 0.25:
            for _ in range(2):
                band_y = (elapsed * 640.0 + random.random() * h) % h
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, int(45 * k)))
                p.drawRect(QRectF(0.0, band_y, float(w), 2.0))

        p.end()

    def _paint_glitch(self, p: QPainter) -> None:
        elapsed = time.monotonic() - self._glitch_start
        if not 0.0 <= elapsed < 1.05:
            return
        intensity = 1.0 - elapsed / 1.05
        if intensity <= 0.02:
            return

        wobble = math.sin(elapsed * 42.0)
        for sign, color in (
            (-1, QColor(255, 72, 110, int(165 * intensity))),
            (1, QColor(72, 224, 255, int(165 * intensity))),
        ):
            dx = sign * (2.0 + 4.0 * intensity) * (0.6 + 0.4 * wobble)
            for item in self.layout.items:
                text = layout_mod.item_text(item, self.snap)
                if text:
                    self._draw_item(p, item, text, dx, 0.0, color)

        if intensity > 0.3:
            band = (elapsed * 520.0) % max(1.0, self.height())
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, int(38 * intensity)))
            p.drawRect(QRectF(0.0, band, float(self.width()), 2.0))

    def _draw_item(self, p: QPainter, item, text: str, dx: float, dy: float, color, grad_colors: tuple[str, ...] = ()) -> None:
        font = layout_mod.item_font(item, self.family)
        fm = QFontMetricsF(font)
        p.setFont(font)
        if grad_colors and len(grad_colors) >= 2:
            rect, ascent = layout_mod.item_rect(item, self.snap, self.family)
            if item.angle:
                r_box = QRectF(-rect.width() / 2.0, -rect.height() / 2.0, rect.width(), rect.height())
            else:
                r_box = QRectF(item.x + dx, item.y + dy, rect.width(), rect.height())
            lg = QLinearGradient(r_box.topLeft(), r_box.bottomRight())
            for gi, gc in enumerate(grad_colors):
                lg.setColorAt(gi / max(1, len(grad_colors) - 1), QColor(gc))
            p.setPen(QPen(lg, 0))
        else:
            p.setPen(color)
        if item.angle:
            rect, ascent = layout_mod.item_rect(item, self.snap, self.family)
            p.save()
            p.translate(rect.center() + QPointF(dx, dy))
            p.rotate(item.angle)
            p.drawText(QPointF(-rect.width() / 2, -rect.height() / 2 + ascent), text)
            p.restore()
        else:
            p.drawText(QPointF(item.x + dx, item.y + fm.ascent() + dy), text)

    def _accent_rect(self) -> QRectF:
        base = max((i.size for i in self.layout.items), default=32.0)
        width = max(2.0, base * 0.05)
        return QRectF(6.0, self.height() * 0.18, width, self.height() * 0.64)

    def _paint_card(self, p: QPainter, theme) -> None:
        base = max((i.size for i in self.layout.items), default=32.0)
        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        radius = min(rect.width(), rect.height()) * 0.22

        p.setPen(Qt.PenStyle.NoPen)
        for spread, alpha in ((base * 0.22, 20), (base * 0.12, 30), (base * 0.05, 42)):
            p.setBrush(QColor(0, 0, 0, alpha))
            p.drawRoundedRect(
                rect.adjusted(-spread, -spread + base * 0.05, spread, spread + base * 0.05),
                radius + spread, radius + spread,
            )

        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0.0, QColor(*theme.card_fill_top))
        grad.setColorAt(1.0, QColor(*theme.card_fill_bottom))
        p.setBrush(grad)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(rect, radius, radius)

        # top highlight line for a glassy feel
        highlight = QLinearGradient(0, 0, rect.width(), 0)
        highlight.setColorAt(0.0, QColor(255, 255, 255, 0))
        highlight.setColorAt(0.5, QColor(255, 255, 255, 70))
        highlight.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(highlight, 1.2))
        p.drawLine(QPointF(radius, 1.4), QPointF(rect.width() - radius, 1.4))

        p.setPen(QPen(QColor(*theme.card_border), 1.2))
        p.drawRoundedRect(rect.adjusted(0.6, 0.6, -0.6, -0.6), radius - 0.6, radius - 0.6)

    def _paint_aura(self, p: QPainter, theme) -> None:
        """Soft coloured light behind the text - makes it pop on any wallpaper."""
        if not self.layout.items:
            return
        accent = QColor(theme.accent)
        centre = QRectF()
        for item in self.layout.items:
            rect, _ = layout_mod.item_rect(item, self.snap, self.family)
            centre = rect if centre.isNull() else centre.united(rect)
        grad = QRadialGradient(centre.center(), max(centre.width(), centre.height()) * 0.72)
        accent.setAlpha(46)
        grad.setColorAt(0.0, accent)
        accent.setAlpha(0)
        grad.setColorAt(1.0, accent)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawEllipse(centre.adjusted(-centre.width() * 0.35, -centre.height() * 0.55,
                                      centre.width() * 0.35, centre.height() * 0.55))

    def _paint_shadow(self, p: QPainter, theme) -> None:
        halo = max(1.0, max((i.size for i in self.layout.items), default=32.0) * 0.024)
        col = QColor(theme.shadow)
        col.setAlpha(max(0, min(255, int(theme.shadow_alpha * 0.50))))
        p.setPen(col)
        for item in self.layout.items:
            if not getattr(item, "visible", True) or item.kind in layout_mod.RICH_KINDS:
                continue
            text = layout_mod.item_text(item, self.snap)
            if not text:
                continue
            for dx, dy in ((-halo, 0), (halo, 0), (0, -halo), (0, halo),
                           (-halo, -halo), (halo, -halo), (-halo, halo), (halo, halo)):
                self._draw_item(p, item, text, dx, dy, col)

        dy = max(1.0, halo * 1.6)
        for off_y, alpha in ((dy, int(theme.shadow_alpha * 0.5)),
                             (dy * 2.1, int(theme.shadow_alpha * 0.24))):
            col = QColor(theme.shadow)
            col.setAlpha(max(0, min(255, alpha)))
            p.setPen(col)
            for item in self.layout.items:
                if not getattr(item, "visible", True) or item.kind in layout_mod.RICH_KINDS:
                    continue
                text = layout_mod.item_text(item, self.snap)
                if not text:
                    continue
                self._draw_item(p, item, text, 0.0, off_y, col)

    def _paint_accent(self, p: QPainter, theme) -> None:
        rect = self._accent_rect()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.accent))
        p.drawRoundedRect(rect, rect.width() / 2, rect.width() / 2)

    def _paint_edit_frame(self, p: QPainter, theme) -> None:
        pen = QPen(QColor(theme.accent), 1.0)
        pen.setStyle(Qt.PenStyle.DashLine)
        pen.setDashPattern([4, 3])
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0), 8, 8)

    # ------------------------------------------------------------------ #
    #  mouse
    # ------------------------------------------------------------------ #
    def mousePressEvent(self, event):  # noqa: N802
        if self.cfg.get("locked"):
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self.context_requested.emit(event.globalPosition().toPoint())
            event.accept()

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._drag_origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_origin)
            event.accept()

    def mouseReleaseEvent(self, event):  # noqa: N802
        if self._drag_origin is not None:
            self._drag_origin = None
            self.position_changed.emit()
            event.accept()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(int(self.layout.w), int(self.layout.h))
