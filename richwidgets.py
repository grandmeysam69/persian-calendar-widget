"""Shared high-graphics vector painters for Weather & Market items/widgets.

Used identically by DateWidget (desktop), Board (studio canvas), and the Settings preview.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)

import jalali
import market_weather as mw
import reminders as rem_mod


# Base pixel dimensions at item.size == 100 (or baseline size scale=1.0)
RICH_BASE_DIMS: dict[str, tuple[float, float]] = {
    "weather_card": (252.0, 114.0),
    "market_board": (316.0, 268.0),
    "market_iran": (256.0, 108.0),
    "market_crypto": (272.0, 108.0),
    "market_global": (196.0, 112.0),
    "reminder_card": (272.0, 128.0),
    "world_clock_card": (176.0, 210.0),
    "world_clock_list": (324.0, 128.0),
    "market_ticker": (204.0, 58.0),
    "rem_gauge": (220.0, 22.0),
}


def rich_box_size(kind: str, item_size: float) -> tuple[float, float]:
    """Compute (width, height) for a graphical card item driven by *item_size*."""
    bw, bh = RICH_BASE_DIMS.get(kind, (240.0, 110.0))
    # Default chip add size ~38 -> scale=1.0 cleanly matches desktop ergonomics
    scale = max(0.28, min(2.6, float(item_size) / 38.0))
    return bw * scale, bh * scale


def _draw_cloud(p: QPainter, cx: float, cy: float, w: float, c_top: QColor, c_bot: QColor) -> None:
    h = w * 0.44
    path = QPainterPath()
    r_base = h * 0.42
    path.addRoundedRect(QRectF(cx - w * 0.44, cy - r_base * 0.25, w * 0.88, r_base * 1.45), r_base * 0.7, r_base * 0.7)
    p.save()
    grad = QLinearGradient(QPointF(cx, cy - h * 0.6), QPointF(cx, cy + h * 0.6))
    grad.setColorAt(0.0, c_top)
    grad.setColorAt(1.0, c_bot)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(grad)
    p.drawPath(path)
    p.drawEllipse(QPointF(cx - w * 0.16, cy - h * 0.16), w * 0.23, w * 0.23)
    p.drawEllipse(QPointF(cx + w * 0.12, cy - h * 0.06), w * 0.18, w * 0.18)
    p.restore()


def paint_weather_icon(
    p: QPainter,
    rect: QRectF,
    icon_kind: str,
    is_day: bool = True,
    phase: float = 0.0,
    animated: bool = True,
) -> None:
    """Paint an illustrated vector weather icon (optionally animated)."""
    ph = phase if animated else 0.0
    p.save()
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    s = min(rect.width(), rect.height())
    cx, cy = rect.center().x(), rect.center().y()

    sun_shift = QPointF(-s * 0.12, -s * 0.10) if icon_kind == "partly" else QPointF(0.0, 0.0)
    if icon_kind in ("clear", "partly"):
        scx = cx + sun_shift.x()
        scy = cy + sun_shift.y()
        r_core = s * (0.20 if icon_kind == "partly" else 0.25)
        if is_day:
            pulse = 1.0 + (0.08 * math.sin(ph * 2.2) if animated else 0.0)
            aura = QRadialGradient(QPointF(scx, scy), r_core * 2.1 * pulse)
            aura.setColorAt(0.0, QColor(253, 224, 71, 145))
            aura.setColorAt(0.55, QColor(251, 191, 36, 52))
            aura.setColorAt(1.0, QColor(251, 191, 36, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(aura)
            p.drawEllipse(QPointF(scx, scy), r_core * 2.1 * pulse, r_core * 2.1 * pulse)

            # Rotating rays
            ray_pen = QPen(QColor("#FDE047"), max(1.6, s * 0.036))
            ray_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(ray_pen)
            rot = ph * 0.55 if animated else 0.0
            for i in range(8):
                ang = rot + i * (math.pi / 4.0)
                r0 = r_core * 1.28
                r1 = r_core * (1.62 + (0.08 * math.sin(ph * 3.0 + i) if animated else 0.0))
                p.drawLine(
                    QPointF(scx + math.cos(ang) * r0, scy + math.sin(ang) * r0),
                    QPointF(scx + math.cos(ang) * r1, scy + math.sin(ang) * r1),
                )

            sg = QLinearGradient(QPointF(scx, scy - r_core), QPointF(scx, scy + r_core))
            sg.setColorAt(0.0, QColor("#FEF08A"))
            sg.setColorAt(1.0, QColor("#F59E0B"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(sg)
            p.drawEllipse(QPointF(scx, scy), r_core, r_core)
        else:
            # Crescent moon + stars
            mg = QRadialGradient(QPointF(scx, scy), r_core * 1.9)
            mg.setColorAt(0.0, QColor(147, 197, 253, 90))
            mg.setColorAt(1.0, QColor(147, 197, 253, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(mg)
            p.drawEllipse(QPointF(scx, scy), r_core * 1.9, r_core * 1.9)

            moon = QPainterPath()
            moon.addEllipse(QPointF(scx, scy), r_core * 1.05, r_core * 1.05)
            cut = QPainterPath()
            cut.addEllipse(QPointF(scx + r_core * 0.42, scy - r_core * 0.28), r_core * 0.90, r_core * 0.90)
            p.setBrush(QColor("#E2E8F0"))
            p.drawPath(moon.subtracted(cut))

            for idx_st, (dx, dy, sr) in enumerate(((-0.32, -0.22, 1.8), (0.28, -0.34, 1.5), (0.34, 0.16, 1.4))):
                alpha = int(150 + 95 * math.sin(ph * 2.5 + idx_st * 1.4)) if animated else 210
                p.setBrush(QColor(248, 250, 252, alpha))
                p.drawEllipse(QPointF(cx + dx * s, cy + dy * s), sr, sr)

    drift = (math.sin(ph * 1.4) * s * 0.045) if animated else 0.0
    if icon_kind == "partly":
        _draw_cloud(
            p, cx + s * 0.06 + drift, cy + s * 0.13, s * 0.62,
            QColor(255, 255, 255, 245), QColor(203, 213, 225, 235),
        )
    elif icon_kind == "cloudy":
        _draw_cloud(
            p, cx - s * 0.08 - drift * 0.6, cy - s * 0.04, s * 0.56,
            QColor(203, 213, 225, 210), QColor(148, 163, 184, 210),
        )
        _draw_cloud(
            p, cx + s * 0.06 + drift, cy + s * 0.08, s * 0.68,
            QColor(248, 250, 252, 245), QColor(186, 198, 216, 240),
        )
    elif icon_kind == "fog":
        _draw_cloud(
            p, cx + drift * 0.7, cy - s * 0.08, s * 0.64,
            QColor(226, 232, 240, 225), QColor(148, 163, 184, 220),
        )
        fpen = QPen(QColor(203, 213, 225, 210), max(2.0, s * 0.042))
        fpen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(fpen)
        for row_i, yoff in enumerate((0.18, 0.29)):
            sh = (math.sin(ph * 1.8 + row_i) * s * 0.05) if animated else 0.0
            p.drawLine(QPointF(cx - s * 0.26 + sh, cy + s * yoff), QPointF(cx + s * 0.26 + sh, cy + s * yoff))
    elif icon_kind in ("rain", "snow", "storm"):
        cloud_top = QColor(148, 163, 184, 235) if icon_kind == "storm" else QColor(226, 232, 240, 245)
        cloud_bot = QColor(71, 85, 105, 240) if icon_kind == "storm" else QColor(148, 163, 184, 235)
        _draw_cloud(p, cx + drift * 0.7, cy - s * 0.08, s * 0.68, cloud_top, cloud_bot)

        if icon_kind == "rain":
            rpen = QPen(QColor("#38BDF8"), max(1.8, s * 0.04))
            rpen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(rpen)
            for idx_d, xoff in enumerate((-0.18, 0.0, 0.18)):
                t = ((ph * 1.3 + idx_d * 0.33) % 1.0) if animated else (idx_d * 0.2)
                y0 = cy + s * (0.10 + t * 0.16)
                x0 = cx + s * xoff - t * s * 0.04
                p.drawLine(QPointF(x0, y0), QPointF(x0 - s * 0.05, y0 + s * 0.13))
        elif icon_kind == "snow":
            p.setPen(Qt.PenStyle.NoPen)
            for idx_s, xoff in enumerate((-0.18, 0.0, 0.18)):
                t = ((ph * 0.8 + idx_s * 0.35) % 1.0) if animated else (idx_s * 0.25)
                x0 = cx + s * xoff + math.sin(ph * 2.0 + idx_s) * s * 0.03
                y0 = cy + s * (0.12 + t * 0.22)
                p.setBrush(QColor(224, 242, 254, 235))
                p.drawEllipse(QPointF(x0, y0), max(2.0, s * 0.042), max(2.0, s * 0.042))
        else:
            # Lightning bolt
            flash = 255 if (not animated or math.sin(ph * 5.0) > -0.2) else 120
            bolt = QPolygonF([
                QPointF(cx + s * 0.03, cy + s * 0.04),
                QPointF(cx - s * 0.08, cy + s * 0.21),
                QPointF(cx + s * 0.01, cy + s * 0.21),
                QPointF(cx - s * 0.05, cy + s * 0.37),
                QPointF(cx + s * 0.12, cy + s * 0.16),
                QPointF(cx + s * 0.02, cy + s * 0.16),
            ])
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(250, 204, 21, flash))
            p.drawPolygon(bolt)
    p.restore()


def paint_weather_card(
    p: QPainter,
    rect: QRectF,
    weather: mw.WeatherData | None,
    family: str,
    text_col: QColor,
    accent_col: QColor,
    animated: bool = True,
    phase: float = 0.0,
    city_fallback: str = "تهران",
    shadow: bool = True,
) -> None:
    """Paint the desktop/studio Weather Card widget cleanly inside *rect*."""
    p.save()
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    p.setClipRect(rect)
    s = min(rect.width() / 252.0, rect.height() / 114.0)

    city = weather.city if weather else city_fallback
    temp = jalali.fa_num(weather.temp_c) if weather else "—"
    cond = weather.cond_fa if weather else "در حال دریافت..."
    hi = jalali.fa_num(weather.high_c) if weather else "—"
    lo = jalali.fa_num(weather.low_c) if weather else "—"
    hum = jalali.fa_num(weather.humidity) if weather else "—"
    wind = jalali.fa_num(weather.wind_kmh) if weather else "—"
    kind = weather.icon_kind if weather else "partly"
    is_day = weather.is_day if weather else True

    # Left-side icon box
    icon_sz = 68.0 * s
    icon_rect = QRectF(
        rect.left() + 8.0 * s,
        rect.center().y() - icon_sz * 0.54,
        icon_sz,
        icon_sz,
    )
    paint_weather_icon(p, icon_rect, kind, is_day, phase, animated)

    # High / low chip under icon
    hl_font = QFont(family)
    hl_font.setPixelSize(max(8, int(round(10.0 * s))))
    p.setFont(hl_font)
    muted = QColor(text_col)
    muted.setAlpha(185)
    p.setPen(muted)
    p.drawText(
        QRectF(rect.left() + 4.0 * s, icon_rect.bottom() - 2.0 * s, icon_sz + 8.0 * s, 16.0 * s),
        Qt.AlignmentFlag.AlignCenter,
        f"{hi}° / {lo}°",
    )

    # Right-side telemetry (RTL)
    rx = icon_rect.right() + 6.0 * s
    rw = max(60.0, rect.right() - rx - 10.0 * s)

    def _draw_txt(box: QRectF, font: QFont, col: QColor, align: int, txt: str) -> None:
        p.setFont(font)
        if shadow:
            sc = QColor(0, 0, 0, 120)
            p.setPen(sc)
            p.drawText(box.translated(0, 1.0), align, txt)
        p.setPen(col)
        p.drawText(box, align, txt)

    f_city = QFont(family)
    f_city.setPixelSize(max(9, int(round(12.0 * s))))
    f_city.setWeight(QFont.Weight.DemiBold)
    _draw_txt(
        QRectF(rx, rect.top() + 8.0 * s, rw, 18.0 * s),
        f_city,
        accent_col,
        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
        city,
    )

    f_temp = QFont(family)
    f_temp.setPixelSize(max(16, int(round(34.0 * s))))
    f_temp.setWeight(QFont.Weight.Bold)
    _draw_txt(
        QRectF(rx, rect.top() + 26.0 * s, rw, 40.0 * s),
        f_temp,
        text_col,
        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
        f"{temp}°",
    )

    f_cond = QFont(family)
    f_cond.setPixelSize(max(9, int(round(11.5 * s))))
    f_cond.setWeight(QFont.Weight.Medium)
    _draw_txt(
        QRectF(rx, rect.top() + 68.0 * s, rw, 18.0 * s),
        f_cond,
        text_col,
        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
        cond,
    )

    f_meta = QFont(family)
    f_meta.setPixelSize(max(8, int(round(9.5 * s))))
    _draw_txt(
        QRectF(rx, rect.top() + 88.0 * s, rw, 16.0 * s),
        f_meta,
        muted,
        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
        f"رطوبت {hum}٪ · باد {wind}",
    )
    p.restore()


def draw_refreshed_number(
    p: QPainter,
    box: QRectF,
    text: str,
    font: QFont,
    colour: QColor,
    align: Qt.AlignmentFlag,
    flash_entry,
    now_phase: float,
    scale: float = 1.0,
    shadow: bool = False,
) -> None:
    """Draw a market number with subtle randomized refresh micro-effects on digits only."""
    p.setFont(font)
    s = max(0.5, float(scale))
    if not flash_entry:
        if shadow:
            p.setPen(QColor(0, 0, 0, 110))
            p.drawText(box.translated(0, 1.0), align, text)
        p.setPen(colour)
        p.drawText(box, align, text)
        return

    if len(flash_entry) >= 5:
        started, direction, fx_kind, dur, seed = flash_entry[:5]
    else:
        started, direction = flash_entry[:2]
        fx_kind, dur, seed = 1, 0.95, 0.0

    elapsed = now_phase - started
    if elapsed < 0.0:
        if shadow:
            p.setPen(QColor(0, 0, 0, 110))
            p.drawText(box.translated(0, 1.0), align, text)
        p.setPen(colour)
        p.drawText(box, align, text)
        return

    progress = max(0.0, min(1.0, elapsed / max(0.3, dur)))
    if progress >= 1.0:
        if shadow:
            p.setPen(QColor(0, 0, 0, 110))
            p.drawText(box.translated(0, 1.0), align, text)
        p.setPen(colour)
        p.drawText(box, align, text)
        return

    fade = (1.0 - progress) ** 1.6
    tint_hex = "#34D399" if direction > 0 else ("#F87171" if direction < 0 else "#38BDF8")
    tint = QColor(tint_hex)

    if fx_kind == 0:
        # Soft directional glow sheen sweeping cleanly across only the numbers
        if shadow:
            p.setPen(QColor(0, 0, 0, 110))
            p.drawText(box.translated(0, 1.0), align, text)
        p.setPen(colour)
        p.drawText(box, align, text)
        glint = QLinearGradient(box.left(), box.center().y(), box.right(), box.center().y())
        sweep = max(0.05, min(0.95, 1.0 - progress * 1.15))
        c_mid = QColor(tint)
        c_mid.setAlpha(int(215 * fade))
        c_edge = QColor(tint.red(), tint.green(), tint.blue(), 0)
        glint.setColorAt(max(0.0, sweep - 0.18), c_edge)
        glint.setColorAt(sweep, c_mid)
        glint.setColorAt(min(1.0, sweep + 0.18), c_edge)
        p.setPen(QPen(glint, 0))
        p.drawText(box, align, text)
    elif fx_kind == 1:
        # Crisp micro chromatic tick right behind the refreshed number
        jitter = 1.5 * s * fade * math.sin(now_phase * 48.0 + seed)
        c1 = QColor("#22D3EE")
        c1.setAlpha(int(125 * fade))
        c2 = QColor(tint)
        c2.setAlpha(int(115 * fade))
        p.setPen(c1)
        p.drawText(box.translated(jitter, 0.0), align, text)
        p.setPen(c2)
        p.drawText(box.translated(-jitter, 0.4 * s), align, text)
        p.setPen(colour)
        p.drawText(box, align, text)
    elif fx_kind == 2:
        # Subtle micro scale-pop around number center
        pop = 1.0 + 0.075 * math.sin(math.pi * progress)
        p.save()
        p.translate(box.center())
        p.scale(pop, pop)
        local_b = QRectF(-box.width() / 2.0, -box.height() / 2.0, box.width(), box.height())
        if shadow:
            p.setPen(QColor(0, 0, 0, 110))
            p.drawText(local_b.translated(0, 1.0), align, text)
        p.setPen(QColor(
            min(255, int(colour.red() + (tint.red() - colour.red()) * 0.45 * fade)),
            min(255, int(colour.green() + (tint.green() - colour.green()) * 0.45 * fade)),
            min(255, int(colour.blue() + (tint.blue() - colour.blue()) * 0.45 * fade)),
            colour.alpha(),
        ))
        p.drawText(local_b, align, text)
        p.restore()
    else:
        # Smooth micro vertical tick-glide + fade-in
        dy = (-3.2 if direction >= 0 else 3.2) * s * ((1.0 - progress) ** 2.0)
        col_g = QColor(colour)
        col_g.setAlpha(max(95, min(255, int(colour.alpha() * (0.55 + 0.45 * progress)))))
        if shadow:
            p.setPen(QColor(0, 0, 0, int(110 * progress)))
            p.drawText(box.translated(0.0, dy + 1.0), align, text)
        p.setPen(col_g)
        p.drawText(box.translated(0.0, dy), align, text)


def paint_market_card(
    p: QPainter,
    rect: QRectF,
    market: mw.MarketSnapshot | None,
    kind: str,
    family: str,
    text_col: QColor,
    accent_col: QColor,
    currency_mode: str = "both",
    shadow: bool = True,
    flash: dict | None = None,
    flash_phase: float = 0.0,
) -> None:
    """Paint structured market board / section card with USD & Toman values cleanly."""
    p.save()
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    p.setClipRect(rect)
    bw, bh = RICH_BASE_DIMS.get(kind, (286.0, 108.0))
    s = min(rect.width() / bw, rect.height() / bh)

    if kind == "market_board":
        rows_spec = [
            ("hdr", "بازار ایران"),
            ("row", "usd_free"),
            ("row", "coin_emami"),
            ("row", "gold_18k"),
            ("hdr", "رمزارزها"),
            ("row", "btc"),
            ("row", "eth"),
            ("row", "usdt"),
            ("hdr", "بازار جهانی"),
            ("row", "global_gold"),
            ("row", "global_silver"),
            ("row", "global_copper"),
            ("row", "global_oil"),
        ]
    elif kind == "market_iran":
        rows_spec = [("hdr", "دلار، سکه و طلا"), ("row", "usd_free"), ("row", "coin_emami"), ("row", "gold_18k")]
    elif kind == "market_crypto":
        rows_spec = [("hdr", "رمزارزها"), ("row", "btc"), ("row", "eth"), ("row", "usdt")]
    else:
        rows_spec = [("hdr", "طلا، نقره، مس و نفت جهانی"), ("row", "global_gold"),
                     ("row", "global_silver"), ("row", "global_copper"), ("row", "global_oil")]

    pad_x = 10.0 * s
    pad_y = 6.0 * s
    inner_w = max(80.0, rect.width() - pad_x * 2)
    step_y = (rect.height() - pad_y * 2) / max(1, len(rows_spec))

    f_hdr = QFont(family)
    f_hdr.setPixelSize(max(8, int(round(10.5 * s))))
    f_hdr.setWeight(QFont.Weight.Bold)

    f_name = QFont(family)
    f_name.setPixelSize(max(8, int(round(11.0 * s))))
    f_name.setWeight(QFont.Weight.DemiBold)

    f_val = QFont(family)
    f_val.setPixelSize(max(9, int(round(11.8 * s))))
    f_val.setWeight(QFont.Weight.Bold)

    f_sub = QFont(family)
    f_sub.setPixelSize(max(7, int(round(9.5 * s))))

    assets = market.assets if market else {}
    muted = QColor(text_col)
    muted.setAlpha(175)
    div_col = QColor(text_col)
    div_col.setAlpha(34)
    flashes = flash or {}

    def flash_state(aid: str):
        entry = flashes.get(aid)
        if not entry:
            return None
        started, direction = entry
        progress = max(0.0, min(1.0, (flash_phase - started) / 0.9))
        return (direction, progress) if progress < 1.0 else None

    for idx, (rtype, rkey) in enumerate(rows_spec):
        y = rect.top() + pad_y + idx * step_y
        row_rect = QRectF(rect.left() + pad_x, y, inner_w, step_y)
        if rtype == "hdr":
            p.setFont(f_hdr)
            p.setPen(accent_col)
            p.drawText(
                row_rect,
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
                rkey,
            )
            p.setPen(QPen(div_col, 0.8))
            p.drawLine(QPointF(row_rect.left(), row_rect.bottom() - 1.0), QPointF(row_rect.right(), row_rect.bottom() - 1.0))
            continue

        asset = assets.get(rkey)
        fallback_names = {
            "usd_free": "دلار آزاد", "coin_emami": "سکه امامی", "gold_18k": "طلای ۱۸ عیار",
            "btc": "بیت‌کوین", "eth": "اتریوم", "usdt": "تتر",
            "global_gold": "انس طلا", "global_silver": "نقره جهانی",
            "global_copper": "مس جهانی", "global_oil": "نفت برنت",
        }
        name_txt = asset.name_fa if asset else fallback_names.get(rkey, rkey)
        tmn_txt = (mw.fmt_toman(asset.toman) + " ت") if (asset and asset.toman) else "—"
        usd_txt = mw.fmt_usd(asset.usd) if (asset and asset.usd) else "—"
        chg_val = asset.change_pct if asset else None
        chg_txt = mw.fmt_change(chg_val)

        # Split horizontal space cleanly in RTL:
        # [Left: USD ($) + chg badge] | [Mid: Toman] | [Right: Name]
        mode = "usd" if rkey.startswith("global_") else currency_mode
        name_w = inner_w * (0.44 if mode in ("usd", "toman") else 0.34)
        right_box = QRectF(row_rect.right() - name_w, y, name_w, step_y)
        if mode == "both":
            usd_w = inner_w * 0.25
            tmn_w = inner_w - name_w - usd_w - 6.0 * s
            tmn_box = QRectF(row_rect.left() + usd_w + 3.0 * s, y, tmn_w, step_y)
            usd_box = QRectF(row_rect.left(), y, usd_w, step_y)
        elif mode == "usd":
            tmn_box = None
            usd_box = QRectF(row_rect.left(), y, inner_w - name_w - 4.0 * s, step_y)
        else:
            usd_box = None
            tmn_box = QRectF(row_rect.left(), y, inner_w - name_w - 4.0 * s, step_y)

        p.setFont(f_name)
        if shadow:
            p.setPen(QColor(0, 0, 0, 110))
            p.drawText(right_box.translated(0, 0.8), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute, name_txt)
        p.setPen(text_col)
        p.drawText(right_box, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute, name_txt)

        flash_entry = flashes.get(rkey) if rtype == "row" else None
        is_crypto_or_global = rkey in ("btc", "eth", "usdt") or rkey.startswith("global_")

        if mode == "both" and is_crypto_or_global and usd_txt != "—" and tmn_txt != "—":
            primary_txt, secondary_txt = usd_txt, tmn_txt
        else:
            primary_txt, secondary_txt = tmn_txt, usd_txt

        if tmn_box is not None:
            draw_refreshed_number(
                p, tmn_box, primary_txt, f_val, text_col,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                flash_entry, flash_phase, scale=s, shadow=shadow,
            )

        if usd_box is not None:
            if chg_val is not None and chg_txt and mode != "both":
                txt_disp = f"{secondary_txt} ({chg_txt})"
            else:
                txt_disp = secondary_txt
            col_u = QColor("#34D399") if (chg_val is not None and chg_val > 0.05) else (
                QColor("#F87171") if (chg_val is not None and chg_val < -0.05) else muted
            )
            draw_refreshed_number(
                p, usd_box, txt_disp, f_sub if mode == "both" else f_val,
                col_u if mode == "both" else text_col,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                flash_entry, flash_phase, scale=s, shadow=False,
            )

    p.restore()


def _resolve_reminder_occ(reminders_list: list | None, target_id: str = ""):
    if target_id:
        rem = next((r for r in (reminders_list or []) if r is not None and getattr(r, "id", "") == target_id), None)
        if rem is None or rem.completed or getattr(rem, "deleted", False):
            return rem, None
        occ = rem_mod.next_occurrence(rem)
        if occ is None:
            occ = rem.target_datetime()
        return rem, occ
    up = rem_mod.upcoming_reminders(reminders_list or [], limit=1)
    return up[0] if up else (None, None)


def _paint_horizon_gauge_bar(
    p: QPainter,
    bar_r: QRectF,
    s: float,
    rem,
    closeness: float,
    p_col: QColor,
    glow_col: QColor,
    cat_col: QColor,
    pulse: bool,
    breath: float,
) -> None:
    cat_viv = rem_mod._boost_vibrance(cat_col, min_sat=225, l_min=122, l_max=176)
    if rem.category == "installment":
        segs = 6
        seg_gap = 4.0 * s
        seg_w = (bar_r.width() - seg_gap * (segs - 1)) / segs
        lit = max(1, int(round(closeness * segs)))
        for idx_sg in range(segs):
            sx = bar_r.right() - (idx_sg + 1) * seg_w - idx_sg * seg_gap
            sr = QRectF(sx, bar_r.top(), seg_w, bar_r.height())
            p.setPen(Qt.PenStyle.NoPen)
            if idx_sg < lit:
                t_s = idx_sg / max(1, segs - 1)
                sc = rem_mod._lerp_color(cat_viv, glow_col, t_s)
                p.setBrush(QColor(sc.red(), sc.green(), sc.blue(), 82))
                p.drawRoundedRect(sr.adjusted(-1.0 * s, -1.6 * s, 1.0 * s, 1.6 * s), 3.2 * s, 3.2 * s)
                p.setBrush(sc)
            else:
                p.setBrush(QColor(255, 255, 255, 34))
            p.drawRoundedRect(sr, 2.5 * s, 2.5 * s)
    else:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 34))
        p.drawRoundedRect(bar_r, 3.0 * s, 3.0 * s)

        fill_w = max(12.0 * s, bar_r.width() * closeness)
        fill_r = QRectF(bar_r.right() - fill_w, bar_r.top(), fill_w, bar_r.height())
        # Luminous chromatic underglow beneath the progress fill
        p.setBrush(QColor(p_col.red(), p_col.green(), p_col.blue(), int(72 + 40 * closeness)))
        p.drawRoundedRect(fill_r.adjusted(-1.5 * s, -2.0 * s, 1.5 * s, 2.0 * s), 4.0 * s, 4.0 * s)

        lg = QLinearGradient(fill_r.topRight(), fill_r.topLeft())
        lg.setColorAt(0.0, cat_viv)
        lg.setColorAt(0.55, p_col)
        lg.setColorAt(1.0, glow_col)
        p.setBrush(lg)
        p.drawRoundedRect(fill_r, 3.0 * s, 3.0 * s)

        orb_x = fill_r.left() + 3.0 * s
        orb_y = bar_r.center().y()
        orb_rad = (5.0 if not pulse else 5.0 + 1.5 * breath) * s
        og = QRadialGradient(QPointF(orb_x, orb_y), orb_rad * 2.4)
        og_c = QColor(glow_col)
        og_c.setAlpha(int(205 + 48 * breath))
        og.setColorAt(0.0, og_c)
        og.setColorAt(1.0, QColor(glow_col.red(), glow_col.green(), glow_col.blue(), 0))
        p.setBrush(og)
        p.drawEllipse(QPointF(orb_x, orb_y), orb_rad * 2.4, orb_rad * 2.4)
        p.setBrush(QColor("#FFFFFF"))
        if rem.category in ("birthday", "anniversary", "monthly"):
            rem_mod._draw_star4(p, orb_x, orb_y, 3.8 * s)
        else:
            p.drawEllipse(QPointF(orb_x, orb_y), 2.5 * s, 2.5 * s)


def paint_reminder_card(
    p: QPainter,
    rect: QRectF,
    reminders_list: list | None,
    family: str,
    text_col: QColor,
    accent_col: QColor,
    phase: float = 0.0,
    animated: bool = True,
    shadow: bool = True,
    target_id: str = "",
) -> None:
    """Paint the graphical Reminder + Chromatic Proximity Countdown card inside *rect*."""
    p.save()
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    p.setClipRect(rect)
    s = min(rect.width() / 272.0, rect.height() / 128.0)

    muted = QColor(text_col)
    muted.setAlpha(182)

    is_pinned = bool(target_id)
    pinned_rem = None
    upcoming = []
    if is_pinned:
        pinned_rem = next((r for r in (reminders_list or []) if r is not None and getattr(r, "id", "") == target_id), None)
        if pinned_rem is not None and not pinned_rem.completed and not getattr(pinned_rem, "deleted", False):
            occ = rem_mod.next_occurrence(pinned_rem)
            if occ is None:
                occ = pinned_rem.target_datetime()
            upcoming = [(pinned_rem, occ)]
    else:
        upcoming = rem_mod.upcoming_reminders(reminders_list or [], limit=2)

    if is_pinned and (pinned_rem is None or pinned_rem.completed or getattr(pinned_rem, "deleted", False)):
        icon_sz = 44.0 * s
        icon_r = QRectF(rect.right() - icon_sz - 12.0 * s, rect.center().y() - icon_sz * 0.5, icon_sz, icon_sz)
        if pinned_rem is not None and not getattr(pinned_rem, "deleted", False):
            cat_col = QColor(pinned_rem.color or rem_mod.category_info(pinned_rem.category)[1])
            if not cat_col.isValid():
                cat_col = QColor(rem_mod.category_info(pinned_rem.category)[1])
            rem_mod.paint_category_icon(p, icon_r, pinned_rem.category, cat_col, with_badge=True)
            head_txt = pinned_rem.title
            sub_txt = "انجام شد"
        else:
            rem_mod.paint_category_icon(p, icon_r, "other", accent_col, with_badge=True)
            head_txt = "یادآور حذف شده"
            sub_txt = "برای جایگزینی از تب تقویم انتخاب کنید"

        tx_w = max(40.0, icon_r.left() - rect.left() - 20.0 * s)
        f1 = QFont(family)
        f1.setPixelSize(max(10, int(round(13.0 * s))))
        f1.setWeight(QFont.Weight.Bold)
        p.setFont(f1)
        p.setPen(text_col)
        el1 = QFontMetricsF(f1).elidedText(head_txt, Qt.TextElideMode.ElideRight, tx_w)
        p.drawText(
            QRectF(rect.left() + 12.0 * s, rect.top() + 34.0 * s, tx_w, 24.0 * s),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            el1,
        )
        f2 = QFont(family)
        f2.setPixelSize(max(8, int(round(10.5 * s))))
        p.setFont(f2)
        p.setPen(QColor("#34D399") if pinned_rem is not None else muted)
        el2 = QFontMetricsF(f2).elidedText(sub_txt, Qt.TextElideMode.ElideRight, tx_w)
        p.drawText(
            QRectF(rect.left() + 12.0 * s, rect.top() + 62.0 * s, tx_w, 20.0 * s),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            el2,
        )
        p.restore()
        return

    if not upcoming:
        icon_sz = 44.0 * s
        icon_r = QRectF(rect.right() - icon_sz - 12.0 * s, rect.center().y() - icon_sz * 0.52, icon_sz, icon_sz)
        rem_mod.paint_category_icon(p, icon_r, "other", accent_col, with_badge=True)

        f1 = QFont(family)
        f1.setPixelSize(max(10, int(round(13.0 * s))))
        f1.setWeight(QFont.Weight.Bold)
        p.setFont(f1)
        p.setPen(text_col)
        tx_r = QRectF(rect.left() + 12.0 * s, rect.top() + 34.0 * s, max(40.0, icon_r.left() - rect.left() - 20.0 * s), 24.0 * s)
        p.drawText(tx_r, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute, "یادآور فعالی ثبت نشده")

        f2 = QFont(family)
        f2.setPixelSize(max(8, int(round(10.5 * s))))
        p.setFont(f2)
        p.setPen(muted)
        sub_r = QRectF(rect.left() + 12.0 * s, rect.top() + 60.0 * s, max(40.0, icon_r.left() - rect.left() - 20.0 * s), 20.0 * s)
        p.drawText(sub_r, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute, "با راست‌کلیک روی روز تقویم بسازید")
        p.restore()
        return

    rem, occ = upcoming[0]
    closeness, p_col, glow_col, stage, pulse = rem_mod.proximity_metrics(rem, occ)
    cat_lbl, cat_def = rem_mod.category_info(rem.category)
    cat_col = QColor(rem.color or cat_def)
    breath = (0.5 + 0.5 * math.sin(phase * 3.4)) if (pulse and animated) else 0.45

    # Soft chromatic thermal aura radiating behind the card interior
    card_inner = rect.adjusted(2.0 * s, 2.0 * s, -2.0 * s, -2.0 * s)
    aura_c = QRadialGradient(QPointF(rect.right() - 40.0 * s, rect.center().y()), max(rect.width(), rect.height()) * 0.76)
    ac_0 = QColor(p_col)
    ac_0.setAlpha(int((58 + 64 * closeness) * (0.78 + 0.35 * breath)))
    ac_1 = QColor(p_col)
    ac_1.setAlpha(0)
    aura_c.setColorAt(0.0, ac_0)
    aura_c.setColorAt(1.0, ac_1)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(aura_c)
    p.drawRoundedRect(card_inner, 12.0 * s, 12.0 * s)

    # Distinct category-specific illustrated motif backdrop
    rem_mod.paint_category_backdrop(p, card_inner, rem.category, cat_col, closeness, phase, animated, corner_r=12.0 * s)

    # Category badge + radial proximity ring on the right (kept cleanly inside rect)
    icon_sz = 44.0 * s
    icon_r = QRectF(rect.right() - icon_sz - 12.0 * s, rect.top() + 14.0 * s, icon_sz, icon_sz)
    halo_pen = QPen(QColor(glow_col.red(), glow_col.green(), glow_col.blue(), 95), max(3.0, 4.4 * s))
    halo_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(halo_pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(icon_r.adjusted(-2.5 * s, -2.5 * s, 2.5 * s, 2.5 * s), 90 * 16, -int(round(360 * 16 * closeness)))
    ring_pen = QPen(p_col, max(1.8, 2.5 * s))
    ring_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(ring_pen)
    p.drawArc(icon_r.adjusted(-2.5 * s, -2.5 * s, 2.5 * s, 2.5 * s), 90 * 16, -int(round(360 * 16 * closeness)))
    rem_mod.paint_category_icon(p, icon_r, rem.category, cat_col, with_badge=True)

    # Text block on the left of icon badge
    content_l = rect.left() + 12.0 * s
    content_r = icon_r.left() - 10.0 * s
    content_w = max(40.0, content_r - content_l)

    # Top row: stage badge (left) + category pill (right)
    f_pill = QFont(family)
    f_pill.setPixelSize(max(8, int(round(10.0 * s))))
    f_pill.setWeight(QFont.Weight.Bold)
    p.setFont(f_pill)
    fm_pill = QFontMetricsF(f_pill)

    st_w = min(content_w * 0.56, fm_pill.horizontalAdvance(stage) + 14.0 * s)
    st_r = QRectF(content_l, rect.top() + 14.0 * s, st_w, 18.0 * s)
    st_bg = QColor(p_col.red(), p_col.green(), p_col.blue(), 228)
    p.setPen(QPen(QColor(glow_col.red(), glow_col.green(), glow_col.blue(), 190), 1.0))
    p.setBrush(st_bg)
    p.drawRoundedRect(st_r, 6.0 * s, 6.0 * s)
    p.setPen(QColor("#FFFFFF"))
    p.drawText(st_r, Qt.AlignmentFlag.AlignCenter, stage)

    p.setPen(QColor(cat_col).lighter(128))
    p.drawText(
        QRectF(st_r.right() + 4.0 * s, rect.top() + 14.0 * s, max(20.0, content_r - st_r.right() - 4.0 * s), 18.0 * s),
        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
        cat_lbl,
    )

    # Title
    f_title = QFont(family)
    f_title.setPixelSize(max(11, int(round(14.5 * s))))
    f_title.setWeight(QFont.Weight.Bold)
    p.setFont(f_title)
    t_str = QFontMetricsF(f_title).elidedText(rem.title, Qt.TextElideMode.ElideRight, content_w)
    t_r = QRectF(content_l, rect.top() + 36.0 * s, content_w, 22.0 * s)
    if shadow:
        p.setPen(QColor(0, 0, 0, 120))
        p.drawText(t_r.translated(0, 1.0), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute, t_str)
    p.setPen(text_col)
    p.drawText(t_r, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute, t_str)

    # Occurrence subtitle + optional location/note snippet
    sub = rem_mod.format_occ_persian(occ)
    loc_val = next((str(e.get("value", "")).strip() for e in (rem.extras or []) if e.get("value")), "")
    if loc_val:
        sub += f"  •  {loc_val}"
    f_sub = QFont(family)
    f_sub.setPixelSize(max(8, int(round(10.5 * s))))
    p.setFont(f_sub)
    p.setPen(muted)
    s_str = QFontMetricsF(f_sub).elidedText(sub, Qt.TextElideMode.ElideRight, content_w)
    p.drawText(
        QRectF(content_l, rect.top() + 58.0 * s, content_w, 16.0 * s),
        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
        s_str,
    )

    # Chromatic Proximity Horizon Gauge (signature style per category, zero raw timer numbers)
    has_second = len(upcoming) > 1
    bar_y = rect.top() + (81.0 if has_second else 92.0) * s
    bar_r = QRectF(rect.left() + 12.0 * s, bar_y, rect.width() - 24.0 * s, 6.0 * s)
    _paint_horizon_gauge_bar(p, bar_r, s, rem, closeness, p_col, glow_col, cat_col, pulse, breath)

    # Optional compact footer only when a 2nd upcoming reminder exists
    if has_second:
        footer_y = rect.top() + 97.0 * s
        f_foot = QFont(family)
        f_foot.setPixelSize(max(8, int(round(10.0 * s))))
        p.setFont(f_foot)
        r2, o2 = upcoming[1]
        c2 = QColor(r2.color or rem_mod.category_info(r2.category)[1])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c2)
        p.drawEllipse(QPointF(rect.right() - 16.0 * s, footer_y + 9.0 * s), 3.0 * s, 3.0 * s)
        txt2 = f"بعدی: {r2.title} ({rem_mod.format_occ_persian(o2)})"
        el2 = QFontMetricsF(f_foot).elidedText(txt2, Qt.TextElideMode.ElideRight, rect.width() - 40.0 * s)
        p.setPen(muted)
        p.drawText(
            QRectF(rect.left() + 12.0 * s, footer_y, rect.width() - 36.0 * s, 18.0 * s),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            el2,
        )

    p.restore()


def paint_market_ticker(
    p: QPainter,
    rect: QRectF,
    market: mw.MarketSnapshot | None,
    asset_id: str,
    family: str,
    text_col: QColor,
    accent_col: QColor,
    currency_mode: str = "both",
    shadow: bool = True,
    flash: dict | None = None,
    flash_phase: float = 0.0,
) -> None:
    """Paint a compact single-asset financial card inside *rect*."""
    p.save()
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    p.setClipRect(rect)

    aid = asset_id or "global_copper"
    s = min(rect.width() / 204.0, rect.height() / 58.0)
    dark = text_col.lightness() > 128
    muted = QColor(text_col)
    muted.setAlpha(182)

    meta = mw._ASSET_META.get(aid, ("global", aid, aid.upper(), ""))
    grp, name_fa, sym, _unit = meta
    badge_hex = {
        "iran": "#F59E0B",
        "crypto": "#38BDF8",
        "global": "#F97316" if aid == "global_copper" else "#FBBF24",
    }.get(grp, accent_col.name())
    badge_col = QColor(badge_hex)

    p.setPen(QPen(QColor(badge_col.red(), badge_col.green(), badge_col.blue(), 85), 1.0))
    p.setBrush(QColor(badge_col.red(), badge_col.green(), badge_col.blue(), 22 if dark else 14))
    p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 10.0 * s, 10.0 * s)

    import uikit
    ic_key = {
        "global_copper": "copper",
        "global_gold": "gold_bar",
        "global_silver": "coin",
        "global_oil": "oil_drop",
        "btc": "bitcoin",
        "eth": "chart",
        "usdt": "coin",
        "usd_free": "globe_usd",
        "coin_emami": "coin",
        "gold_18k": "gold_bar",
    }.get(aid, "chart")
    ic_sz = 26.0 * s
    ic_box = QRectF(rect.right() - ic_sz - 10.0 * s, rect.center().y() - ic_sz / 2.0, ic_sz, ic_sz)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(badge_col.red(), badge_col.green(), badge_col.blue(), 42))
    p.drawRoundedRect(ic_box.adjusted(-3.0 * s, -3.0 * s, 3.0 * s, 3.0 * s), 8.0 * s, 8.0 * s)
    uikit.draw_icon(p, ic_key, ic_box, badge_col)

    asset = market.assets.get(aid) if market else None
    tmn_sub = ""
    if asset is not None:
        eff_mode = "usd" if aid.startswith("global_") else ("toman" if aid in ("usd_free", "coin_emami", "gold_18k") else currency_mode)
        if eff_mode == "toman" and asset.toman:
            val_txt = f"{mw.fmt_toman(asset.toman)} ت"
        elif eff_mode == "both" and asset.usd and asset.toman:
            val_txt = mw.fmt_usd(asset.usd)
            tmn_sub = f"{mw.fmt_toman(asset.toman)} ت"
        elif asset.usd:
            val_txt = mw.fmt_usd(asset.usd)
        elif asset.toman:
            val_txt = f"{mw.fmt_toman(asset.toman)} ت"
        else:
            val_txt = "—"
        chg = asset.change_pct
        chg_txt = mw.fmt_change(chg) if chg is not None else ""
    else:
        val_txt = "—"
        chg = None
        chg_txt = ""

    tx_r = ic_box.left() - 10.0 * s
    tx_l = rect.left() + 10.0 * s
    tx_w = max(40.0, tx_r - tx_l)

    fn = QFont(family)
    fn.setPixelSize(max(8, int(round(11.0 * s))))
    fn.setWeight(QFont.Weight.Bold)
    p.setFont(fn)
    p.setPen(text_col)
    p.drawText(
        QRectF(tx_l, rect.top() + 8.0 * s, tx_w, 18.0 * s),
        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
        QFontMetricsF(fn).elidedText(name_fa, Qt.TextElideMode.ElideRight, tx_w),
    )

    flashes = flash or {}
    flash_entry = flashes.get(aid)

    fv = QFont(family)
    fv.setPixelSize(max(10, int(round(14.5 * s))))
    fv.setWeight(QFont.Weight.ExtraBold)
    draw_refreshed_number(
        p, QRectF(tx_l, rect.top() + 29.0 * s, tx_w, 20.0 * s),
        val_txt, fv, text_col,
        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
        flash_entry, flash_phase, scale=s, shadow=shadow,
    )

    if tmn_sub:
        fc2 = QFont(family)
        fc2.setPixelSize(max(7, int(round(8.8 * s))))
        draw_refreshed_number(
            p, QRectF(tx_l, rect.top() + 31.0 * s, tx_w * 0.52, 18.0 * s),
            tmn_sub, fc2, muted,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            flash_entry, flash_phase, scale=s, shadow=False,
        )

    if chg_txt:
        fc = QFont(family)
        fc.setPixelSize(max(7, int(round(9.5 * s))))
        fc.setWeight(QFont.Weight.Bold)
        c_col = QColor("#34D399") if (chg is not None and chg > 0.05) else (
            QColor("#F87171") if (chg is not None and chg < -0.05) else muted
        )
        draw_refreshed_number(
            p, QRectF(tx_l, rect.top() + 8.0 * s, tx_w, 18.0 * s),
            chg_txt, fc, c_col,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute,
            flash_entry, flash_phase, scale=s, shadow=False,
        )

    p.restore()


def paint_world_clock_card(
    p: QPainter,
    rect: QRectF,
    city_id: str,
    family: str,
    text_col: QColor,
    accent_col: QColor,
) -> None:
    import worldclock as wc
    cid = city_id if city_id in wc.CITIES_BY_ID else "Europe/London"
    wc.paint_analog_clock_card(
        p, rect, cid, family, pal=None, draw_card_chrome=False,
        text_col=text_col, muted_col=QColor(text_col.red(), text_col.green(), text_col.blue(), 182),
    )


def paint_world_clock_list(
    p: QPainter,
    rect: QRectF,
    city_ids: list[str] | None,
    family: str,
    text_col: QColor,
    accent_col: QColor,
    shadow: bool = True,
) -> None:
    import worldclock as wc
    wc.paint_world_clocks_strip(p, rect, city_ids, family, text_col, accent_col, shadow=shadow)


def paint_world_dial(
    p: QPainter,
    rect: QRectF,
    city_id: str,
    family: str,
    text_col: QColor,
) -> None:
    """Paint standalone circular analog watch dial for *city_id* inside *rect*."""
    from PySide6.QtCore import QDateTime
    import worldclock as wc

    cid = city_id if city_id in wc.CITIES_BY_ID else "Europe/London"
    _c, _fa, en_name, _country, _lon, _lat = wc.CITIES_BY_ID[cid]
    utc_now = QDateTime.currentDateTimeUtc()
    lt = utc_now.toTimeZone(wc._zone(cid)).time()
    h24, m, sec = lt.hour(), lt.minute(), lt.second() + lt.msec() / 1000.0
    phase, phase_accent, _lbl = wc._solar_phase_style(h24 + m / 60.0 + sec / 3600.0)
    dark = text_col.lightness() > 128

    p.save()
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    p.setClipRect(rect)
    r = max(10.0, min(rect.width(), rect.height()) * 0.48)
    wc._paint_horological_dial(
        p, rect.center(), r, h24, m, sec, phase, phase_accent,
        en_name, family, dark, is_tehran=(cid == "Asia/Tehran"), show_seconds=True,
    )
    p.restore()


def paint_rem_icon(
    p: QPainter,
    rect: QRectF,
    reminders_list: list | None,
    target_id: str,
    accent_col: QColor,
) -> None:
    rem, _occ = _resolve_reminder_occ(reminders_list, target_id)
    if rem is not None:
        cat_col = QColor(rem.color or rem_mod.category_info(rem.category)[1])
        cat_id = rem.category
    else:
        cat_col = accent_col
        cat_id = "other"
    p.save()
    p.setClipRect(rect)
    rem_mod.paint_category_icon(p, rect, cat_id, cat_col, with_badge=True)
    p.restore()


def paint_rem_gauge(
    p: QPainter,
    rect: QRectF,
    reminders_list: list | None,
    target_id: str,
    accent_col: QColor,
    phase: float = 0.0,
    animated: bool = True,
) -> None:
    rem, occ = _resolve_reminder_occ(reminders_list, target_id)
    s = min(rect.width() / 220.0, rect.height() / 22.0)
    bar_r = QRectF(rect.left() + 6.0 * s, rect.center().y() - 3.0 * s, max(24.0, rect.width() - 12.0 * s), 6.0 * s)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setClipRect(rect)
    if rem is None or occ is None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(accent_col.red(), accent_col.green(), accent_col.blue(), 42))
        p.drawRoundedRect(bar_r, 3.0 * s, 3.0 * s)
        p.restore()
        return
    closeness, p_col, glow_col, _stage, pulse = rem_mod.proximity_metrics(rem, occ)
    cat_col = QColor(rem.color or rem_mod.category_info(rem.category)[1])
    breath = (0.5 + 0.5 * math.sin(phase * 3.4)) if (pulse and animated) else 0.45
    _paint_horizon_gauge_bar(p, bar_r, s, rem, closeness, p_col, glow_col, cat_col, pulse, breath)
    p.restore()


def paint_icon_item(
    p: QPainter,
    kind: str,
    draw_r: QRectF,
    col: QColor,
    accent: QColor,
    family: str,
    weather: mw.WeatherData | None = None,
    weather_anim: bool = True,
    reminders: list | None = None,
    target_id: str = "",
    phase: float = 0.0,
) -> None:
    """Shared painter for standalone atomic icon-sized items (`icon`, `world_dial`, `weather_icon`, `rem_icon`)."""
    if kind == "icon":
        import uikit
        sz = min(draw_r.width(), draw_r.height())
        # Slight expansion fills the SVG viewBox padding cleanly edge-to-edge inside selection bounds
        pad = -sz * 0.08
        uikit.draw_icon(p, target_id or "sparkles", draw_r.adjusted(pad, pad, -pad, -pad), col)
    elif kind == "world_dial":
        paint_world_dial(p, draw_r, target_id, family, col)
    elif kind == "weather_icon":
        w_kind = weather.icon_kind if weather else "partly"
        is_day = weather.is_day if weather else True
        paint_weather_icon(p, draw_r, w_kind, is_day, phase=phase, animated=weather_anim)
    elif kind == "rem_icon":
        paint_rem_icon(p, draw_r, reminders, target_id, accent)
