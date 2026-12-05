"""Display styles (طرح) and colour themes."""
from __future__ import annotations

from dataclasses import dataclass

# Relative size of each typographic role, multiplied by config.font_size.
ROLE_RATIO = {"xl": 1.0, "lg": 0.78, "md": 0.54, "sm": 0.38, "xs": 0.30}

# (weight, is_bold_look)
ROLE_WEIGHT = {"xl": 700, "lg": 700, "md": 500, "sm": 400, "xs": 400}


@dataclass(frozen=True)
class Style:
    id: str
    name: str
    rows: tuple[tuple[tuple[str, str], ...], ...]
    card: bool = False
    accent: bool = False


# Parts are painted right-to-left, so the first part of a row is the right-most
# word - exactly how a Persian sentence reads.
STYLES: tuple[Style, ...] = (
    Style("day", "فقط روز", ((("day", "xl"),),)),
    Style("day_weekday", "روز + روزِ هفته", ((("weekday", "sm"), ("day", "xl")),)),
    Style("day_month", "روز + ماه", ((("day", "xl"), ("month", "md")),)),
    Style(
        "day_month_year",
        "روز + ماه + سال",
        ((("day", "xl"), ("month", "md"), ("year", "xs")),),
    ),
    Style(
        "full",
        "کامل + روزِ هفته",
        ((("weekday", "xs"), ("day", "lg"), ("month", "sm"), ("year", "xs")),),
    ),
    Style("numeric", "عددی ۱۴۰۵/۰۹/۰۹", ((("numeric", "md"),),)),
    Style("numeric_short", "عددی کوتاه ۰۹/۰۹", ((("numeric_short", "xl"),),)),
    Style(
        "stack",
        "عمودی (روز بالای ماه)",
        ((("day", "xl"),), (("month", "sm"), ("year", "xs"))),
    ),
    Style("line", "مینیمال با خط", ((("day", "xl"), ("month", "sm")),), accent=True),
    Style(
        "day_prayer",
        "روز + اذان بعدی",
        ((("day", "xl"), ("nextprayer", "sm")),),
    ),
    Style("sun_times", "طلوع و غروب", ((("sunrise", "sm"), ("sunset", "sm")),)),
    Style(
        "card",
        "کارت شیشه‌ای",
        (
            (("weekday", "sm"), ("day", "xl")),
            (("month", "md"), ("year", "xs")),
            (("event", "xs"),),
        ),
        card=True,
    ),
    Style(
        "card_intl",
        "کارت + اذان و روز جهانی",
        (
            (("weekday", "xs"), ("day", "xl")),
            (("month", "sm"), ("year", "xs")),
            (("nextprayer", "xs"),),
            (("intl", "xs"),),
        ),
        card=True,
    ),
    Style(
        "card_line",
        "کارت + خط تأکید",
        ((("weekday", "xs"), ("day", "xl")), (("month", "sm"), ("year", "xs"))),
        card=True,
        accent=True,
    ),
    # -- extra presets added for the widget library ---------------------
    Style("event_day", "مناسبت + روز", ((("event", "xs"), ("day", "lg")),)),
    Style(
        "prayer_focus",
        "اوقات شرعی",
        ((("sunrise", "sm"),), (("sunset", "sm"),), (("nextprayer", "sm"),)),
    ),
    Style("month_year", "ماه + سال", ((("month", "md"), ("year", "xs")),)),
    Style("day_intl", "روز + روز جهانی", ((("day", "xl"),), (("intl", "xs"),))),
    Style("mini_date", "تاریخ فشرده", ((("weekday", "xs"), ("numeric_short", "md")),)),
    # -- weather & market rich graphical cards --------------------------
    Style("weather_widget", "کارت آب‌وهوا", ((("weather_card", "xl"),),), card=True),
    Style("market_full", "تابلو کامل بازار", ((("market_board", "xl"),),), card=True),
    Style("market_iran_card", "کارت دلار، سکه و طلا", ((("market_iran", "xl"),),), card=True),
    Style("market_crypto_card", "کارت رمزارزها", ((("market_crypto", "xl"),),), card=True),
    Style("market_global_card", "کارت طلا، مس و نفت", ((("market_global", "xl"),),), card=True),
    Style("reminder_widget", "کارت یادآور زنده", ((("reminder_card", "xl"),),), card=True),
    Style("world_clock_widget", "نوار ساعت‌های جهانی", ((("world_clock_list", "xl"),),), card=True),
    Style("world_clock_single", "ساعت جهانی آنالوگ", ((("world_clock_card", "xl"),),), card=True),
    Style("prayer_single", "کارت وقت شرعی", ((("prayer_item", "md"),),), card=True, accent=True),
)

STYLES_BY_ID = {s.id: s for s in STYLES}


@dataclass(frozen=True)
class Theme:
    id: str
    name: str
    fg: str
    accent: str
    shadow: str
    shadow_alpha: int = 150
    glow: bool = False
    card_fill_top: tuple[int, int, int, int] = (255, 255, 255, 30)
    card_fill_bottom: tuple[int, int, int, int] = (255, 255, 255, 8)
    card_border: tuple[int, int, int, int] = (255, 255, 255, 46)
    grad_colors: tuple[str, ...] = ()


THEMES: tuple[Theme, ...] = (
    Theme("silver", "نقره‌ای", "#F3F6FB", "#9CC1FF", "#000000", 170),
    Theme("white", "سفید", "#FFFFFF", "#FFFFFF", "#000000", 190),
    Theme("gold", "طلایی", "#EFCB80", "#F0B429", "#000000", 190),
    Theme("ink", "مشکی", "#15171C", "#3B4252", "#FFFFFF", 210),
    Theme(
        "neon", "نئون آبی", "#8FEBFF", "#22D3EE", "#001E2B", 120, glow=True,
        card_fill_top=(20, 200, 240, 26), card_fill_bottom=(20, 200, 240, 6),
        card_border=(120, 230, 255, 70),
    ),
    Theme("rose", "رز", "#FFB6C9", "#FF7A9C", "#2A0713", 150),
    Theme("mint", "نعنایی", "#A9F0CE", "#34D399", "#00281C", 150),
    Theme(
        "royal_gold_grad", "طلای شاهنشاهی", "#FDE68A", "#F59E0B", "#1A0D02", 205, glow=True,
        card_fill_top=(250, 204, 21, 32), card_fill_bottom=(180, 83, 9, 12),
        card_border=(253, 224, 71, 88),
        grad_colors=("#FFF7CD", "#FACC15", "#D97706"),
    ),
    Theme(
        "chrome_ice", "کروم یخی", "#E0F2FE", "#38BDF8", "#041629", 180, glow=True,
        card_fill_top=(186, 230, 253, 30), card_fill_bottom=(56, 189, 248, 10),
        card_border=(186, 230, 253, 76),
        grad_colors=("#FFFFFF", "#BAE6FD", "#38BDF8"),
    ),
    Theme(
        "sunset_flame", "شعلهٔ غروب", "#FED7AA", "#FB7185", "#240610", 185, glow=True,
        card_fill_top=(251, 146, 60, 30), card_fill_bottom=(225, 29, 72, 12),
        card_border=(253, 186, 116, 80),
        grad_colors=("#FEF08A", "#FB923C", "#F43F5E"),
    ),
    Theme(
        "peacock_silk", "ابریشم طاووسی", "#99F6E4", "#2DD4BF", "#042322", 175, glow=True,
        card_fill_top=(94, 234, 212, 28), card_fill_bottom=(14, 116, 144, 12),
        card_border=(94, 234, 212, 76),
        grad_colors=("#A7F3D0", "#2DD4BF", "#38BDF8"),
    ),
    Theme(
        "royal_bronze", "برنز و مس صیقلی", "#FDE2CF", "#E08E6D", "#1E0B05", 195, glow=True,
        card_fill_top=(253, 226, 207, 28), card_fill_bottom=(154, 77, 51, 14),
        card_border=(244, 162, 126, 78),
        grad_colors=("#FFF0E5", "#F4A27E", "#B4532A"),
    ),
    Theme(
        "neon_prism", "نئون هولوگرافیک", "#C4B5FD", "#E879F9", "#0E0726", 155, glow=True,
        card_fill_top=(167, 139, 250, 30), card_fill_bottom=(56, 189, 248, 12),
        card_border=(232, 121, 249, 82),
        grad_colors=("#67E8F9", "#C084FC", "#F472B6"),
    ),
    Theme(
        "obsidian_pearl", "مروارید شب", "#E2E8F0", "#94A3B8", "#020617", 215, glow=True,
        card_fill_top=(248, 250, 252, 26), card_fill_bottom=(30, 41, 59, 18),
        card_border=(203, 213, 225, 68),
        grad_colors=("#FFFFFF", "#CBD5E1", "#64748B"),
    ),
)

THEMES_BY_ID = {t.id: t for t in THEMES}


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    text = (value or "").strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    try:
        return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)
    except Exception:
        return 243, 246, 251


def resolve_theme(theme_id: str, custom: str = "#7DE3FF") -> Theme:
    """Theme by id; 'custom' builds one from the colour picked by the user."""
    if theme_id == "custom":
        red, green, blue = _hex_to_rgb(custom)
        luminance = (0.299 * red + 0.587 * green + 0.114 * blue) / 255.0
        shadow = "#000000" if luminance > 0.55 else "#FFFFFF"
        return Theme("custom", "رنگ دلخواه", custom, custom, shadow, 175)
    return THEMES_BY_ID.get(theme_id, THEMES_BY_ID["silver"])


# --------------------------------------------------------------------------- #
#  Desktop-blended widget backgrounds (edge-feathered shapes + glass card)
# --------------------------------------------------------------------------- #
BG_STYLES: tuple[tuple[str, str], ...] = (
    ("none", "بدون پس‌زمینه"),
    ("aura", "هاله محو کلاسیک"),
    ("aurora", "شفق قطبی محو"),
    ("nebula", "سحابی دوگانه محو"),
    ("capsule", "کپسول لبه‌محو"),
    ("blob", "سایه‌روشن ارگانیک"),
    ("silk_wave", "موج ابریشمی محو"),
    ("crescent_mist", "مه هلالی محو"),
    ("prism_bloom", "تلالو منشوری محو"),
    ("amber_ember", "پرتو کهربایی محو"),
    ("starlight_veil", "حریر شبانه محو"),
    ("diamond", "منشور / لوزی محو"),
    ("halo_ring", "حلقه نورانی محو"),
    ("frost_feather", "شیشه لبه‌محو"),
    ("card", "کارت شیشه‌ای کادردار"),
)
BG_STYLE_IDS = {k for k, _ in BG_STYLES}


def resolve_bg_style(cfg_bg: str | None, layout_card: bool, glow: bool = True) -> str:
    if layout_card:
        return "card"
    if cfg_bg in BG_STYLE_IDS:
        return str(cfg_bg)
    return "aura" if glow else "none"


def _apply_elliptical_feather(
    img,
    inner_stop: float = 0.42,
    mid_stop: float = 0.74,
    spread: float = 0.55,
) -> None:
    """Multiply alpha smoothly down to 0 at edges so any shape melts into wallpaper.

    *spread* in [0.1, 1.0] blends between a defined edge (low spread) and
    ultra-soft wide diffusion (high spread).
    """
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QPainter, QRadialGradient

    w, h = img.width(), img.height()
    if w <= 2 or h <= 2:
        return
    sp = max(0.05, min(1.0, float(spread)))
    in_s = max(0.05, min(0.76, inner_stop * (1.28 - 0.85 * sp)))
    mid_s = max(in_s + 0.08, min(0.90, mid_stop + (0.55 - sp) * 0.16))

    mp = QPainter(img)
    mp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    mp.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    mp.translate(w / 2.0, h / 2.0)
    mp.scale(w / 2.0, h / 2.0)
    mask = QRadialGradient(QPointF(0.0, 0.0), 1.0)
    mask.setColorAt(0.0, QColor(255, 255, 255, 255))
    mask.setColorAt(in_s, QColor(255, 255, 255, 238))
    mask.setColorAt(mid_s, QColor(255, 255, 255, 118))
    mask.setColorAt(0.98, QColor(255, 255, 255, 0))
    mask.setColorAt(1.0, QColor(255, 255, 255, 0))
    mp.setPen(Qt.PenStyle.NoPen)
    mp.setBrush(mask)
    # Cover the entire surface (including all 4 corners outside r=1) so DestinationIn zeroes corner alpha.
    mp.drawRect(QRectF(-1.25, -1.25, 2.5, 2.5))
    mp.end()


def paint_backdrop(
    p,
    rect,
    bg_style: str,
    theme_obj: Theme,
    base_size: float = 32.0,
    draw_card_border: bool = True,
    bg_scale: float = 1.0,
    bg_spread: float = 0.55,
    bg_alpha: float = 0.60,
) -> None:
    """Render *bg_style* inside *rect* with customizable size, spread & intensity."""
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient

    if bg_style == "none" or rect.width() < 4 or rect.height() < 4:
        return

    sc = max(0.40, min(1.60, float(bg_scale)))
    sp = max(0.10, min(1.00, float(bg_spread)))
    am = max(0.20, min(1.65, float(bg_alpha) / 0.60))

    def ca(base_a: int) -> int:
        return max(0, min(255, int(round(base_a * am))))

    accent = QColor(theme_obj.accent)
    fg_col = QColor(theme_obj.fg)

    if bg_style == "card":
        r = QRectF(rect).adjusted(1.0, 1.0, -1.0, -1.0)
        if sc < 1.0:
            r = QRectF(
                r.center().x() - r.width() * sc / 2.0,
                r.center().y() - r.height() * sc / 2.0,
                r.width() * sc,
                r.height() * sc,
            )
        radius = min(r.width(), r.height()) * 0.22
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        sh_mul = 0.4 + sp * 1.1
        for spread_f, alpha in ((base_size * 0.20 * sh_mul, 18), (base_size * 0.11 * sh_mul, 28), (base_size * 0.05 * sh_mul, 40)):
            p.setBrush(QColor(0, 0, 0, ca(alpha)))
            p.drawRoundedRect(
                r.adjusted(-spread_f, -spread_f + base_size * 0.04, spread_f, spread_f + base_size * 0.04),
                radius + spread_f, radius + spread_f,
            )
        top_t = theme_obj.card_fill_top
        bot_t = theme_obj.card_fill_bottom
        grad = QLinearGradient(r.topLeft(), r.bottomLeft())
        grad.setColorAt(0.0, QColor(top_t[0], top_t[1], top_t[2], ca(top_t[3])))
        grad.setColorAt(1.0, QColor(bot_t[0], bot_t[1], bot_t[2], ca(bot_t[3])))
        p.setBrush(grad)
        p.drawRoundedRect(r, radius, radius)

        highlight = QLinearGradient(r.topLeft(), r.topRight())
        highlight.setColorAt(0.0, QColor(255, 255, 255, 0))
        highlight.setColorAt(0.5, QColor(255, 255, 255, ca(70)))
        highlight.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(highlight, 1.2))
        p.drawLine(QPointF(r.left() + radius, r.top() + 0.5), QPointF(r.right() - radius, r.top() + 0.5))
        if draw_card_border:
            bc = theme_obj.card_border
            p.setPen(QPen(QColor(bc[0], bc[1], bc[2], ca(bc[3])), 1.2))
            p.drawRoundedRect(r.adjusted(0.6, 0.6, -0.6, -0.6), max(2.0, radius - 0.6), max(2.0, radius - 0.6))
        p.restore()
        return

    # Clamp radial extents strictly inside rect (< 0.50 half-size) so zero soft glow gets clipped at edges/corners.
    rx_scale = min(0.49, 0.46 * sc)
    ry_scale = min(0.49, 0.47 * sc)
    mid_r = max(0.25, min(0.84, 0.42 + 0.25 * sp + max(0.0, sc - 1.0) * 0.22))

    if bg_style == "aura":
        p.save()
        p.translate(rect.center())
        p.scale(rect.width() * rx_scale, rect.height() * ry_scale)
        core = QColor(
            min(255, int(accent.red() * 0.72 + fg_col.red() * 0.28)),
            min(255, int(accent.green() * 0.72 + fg_col.green() * 0.28)),
            min(255, int(accent.blue() * 0.72 + fg_col.blue() * 0.28)),
        )
        grad = QRadialGradient(QPointF(0.0, 0.0), 1.0)
        grad.setColorAt(0.0, QColor(core.red(), core.green(), core.blue(), ca(96)))
        grad.setColorAt(mid_r * 0.65, QColor(accent.red(), accent.green(), accent.blue(), ca(62)))
        grad.setColorAt(mid_r, QColor(accent.red(), accent.green(), accent.blue(), ca(24)))
        grad.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawEllipse(QPointF(0.0, 0.0), 1.0, 1.0)
        p.restore()
        return

    if bg_style == "blob":
        hue = accent.hslHue()
        comp = QColor.fromHsl((hue + 52) % 360 if hue >= 0 else 190, 210, 165)
        blobs = (
            (-0.16 * min(1.15, sc), -0.06, min(0.49, 0.40 * sc), min(0.50, 0.44 * sc), accent, 92),
            (0.18 * min(1.15, sc), 0.08, min(0.48, 0.39 * sc), min(0.49, 0.42 * sc), comp, 78),
            (0.0, 0.0, min(0.44, 0.34 * sc), min(0.42, 0.32 * sc), fg_col, 30),
        )
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        for ox_f, oy_f, rx_f, ry_f, col, a in blobs:
            p.save()
            p.translate(rect.center().x() + rect.width() * ox_f, rect.center().y() + rect.height() * oy_f)
            p.scale(rect.width() * rx_f, rect.height() * ry_f)
            g = QRadialGradient(QPointF(0.0, 0.0), 1.0)
            g.setColorAt(0.0, QColor(col.red(), col.green(), col.blue(), ca(a)))
            g.setColorAt(mid_r, QColor(col.red(), col.green(), col.blue(), ca(int(a * 0.38))))
            g.setColorAt(1.0, QColor(col.red(), col.green(), col.blue(), 0))
            p.setBrush(g)
            p.drawEllipse(QPointF(0.0, 0.0), 1.0, 1.0)
            p.restore()
        p.restore()
        return

    if bg_style == "halo_ring":
        p.save()
        p.translate(rect.center())
        p.scale(rect.width() * min(0.53, 0.48 * sc), rect.height() * min(0.53, 0.48 * sc))
        ring_peak = max(0.46, min(0.74, 0.65 - (1.0 - min(1.0, sc)) * 0.08))
        ring_half = 0.08 + sp * 0.14
        grad = QRadialGradient(QPointF(0.0, 0.0), 1.0)
        grad.setColorAt(0.0, QColor(fg_col.red(), fg_col.green(), fg_col.blue(), ca(22)))
        grad.setColorAt(max(0.14, ring_peak - ring_half * 1.4), QColor(accent.red(), accent.green(), accent.blue(), ca(16)))
        grad.setColorAt(ring_peak, QColor(accent.red(), accent.green(), accent.blue(), ca(112)))
        grad.setColorAt(min(0.90, ring_peak + ring_half), QColor(fg_col.red(), fg_col.green(), fg_col.blue(), ca(52)))
        grad.setColorAt(0.97, QColor(accent.red(), accent.green(), accent.blue(), 0))
        grad.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawEllipse(QPointF(0.0, 0.0), 1.0, 1.0)
        p.restore()
        return

    # Offscreen feathered shape renderer (guarantees alpha == 0 cleanly around perimeter)
    iw = max(64, min(520, int(round(rect.width() * 1.4))))
    ih = max(44, min(420, int(round(rect.height() * 1.4))))
    img = QImage(iw, ih, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    ip = QPainter(img)
    ip.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    ip.setPen(Qt.PenStyle.NoPen)
    frac_w = max(0.46, min(0.94, 0.86 * (0.65 + 0.35 * sc)))
    frac_h = max(0.46, min(0.92, 0.84 * (0.65 + 0.35 * sc)))
    ir = QRectF(iw * (1.0 - frac_w) / 2.0, ih * (1.0 - frac_h) / 2.0, iw * frac_w, ih * frac_h)
    hue = accent.hslHue()
    if hue < 0:
        hue = 195

    if bg_style == "capsule":
        rad = min(ir.width(), ir.height()) * 0.48
        g = QLinearGradient(ir.topLeft(), ir.bottomRight())
        g.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), ca(84)))
        g.setColorAt(0.5, QColor(15, 23, 42, ca(86)))
        g.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), ca(70)))
        ip.setBrush(g)
        ip.drawRoundedRect(ir, rad, rad)
        sheen = QLinearGradient(ir.topLeft(), ir.center())
        sheen.setColorAt(0.0, QColor(255, 255, 255, ca(66)))
        sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
        ip.setBrush(sheen)
        ip.drawRoundedRect(ir.adjusted(4, 3, -4, -ir.height() * 0.45), rad * 0.7, rad * 0.7)
        ip.end()
        _apply_elliptical_feather(img, 0.46, 0.78, sp)

    elif bg_style == "aurora":
        c_a = QColor(accent.red(), accent.green(), accent.blue(), ca(108))
        c_b = QColor.fromHsl((hue + 58) % 360, 215, 148, ca(104))
        c_c = QColor.fromHsl((hue + 135) % 360, 200, 160, ca(88))
        g = QLinearGradient(ir.left(), ir.top() + ir.height() * 0.12, ir.right(), ir.top() + ir.height() * 0.88)
        g.setColorAt(0.0, c_a)
        g.setColorAt(0.48, c_b)
        g.setColorAt(1.0, c_c)
        ip.setBrush(g)
        ip.drawRoundedRect(ir, ir.height() * 0.40, ir.height() * 0.40)
        veil = QLinearGradient(ir.center().x(), ir.top(), ir.center().x(), ir.bottom())
        veil.setColorAt(0.0, QColor(255, 255, 255, ca(42)))
        veil.setColorAt(0.5, QColor(255, 255, 255, 0))
        veil.setColorAt(1.0, QColor(10, 16, 28, ca(44)))
        ip.setBrush(veil)
        ip.drawRoundedRect(ir, ir.height() * 0.40, ir.height() * 0.40)
        ip.end()
        _apply_elliptical_feather(img, 0.36, 0.74, sp)

    elif bg_style == "nebula":
        c_1 = QColor.fromHsl((hue + 18) % 360, 225, 138, ca(122))
        c_2 = QColor.fromHsl((hue + 150) % 360, 210, 132, ca(112))
        c_3 = QColor.fromHsl((hue + 285) % 360, 195, 168, ca(78))
        for cx_f, cy_f, rx_m, ry_m, col_n in (
            (0.32, 0.42, 0.46, 0.44, c_1),
            (0.68, 0.56, 0.46, 0.44, c_2),
            (0.50, 0.32, 0.34, 0.30, c_3),
        ):
            rg = QRadialGradient(QPointF(iw * cx_f, ih * cy_f), max(iw, ih) * 0.46)
            rg.setColorAt(0.0, col_n)
            rg.setColorAt(1.0, QColor(col_n.red(), col_n.green(), col_n.blue(), 0))
            ip.setBrush(rg)
            ip.drawRect(QRectF(0.0, 0.0, float(iw), float(ih)))
        ip.end()
        _apply_elliptical_feather(img, 0.38, 0.76, sp)

    elif bg_style == "crescent_mist":
        rg = QRadialGradient(QPointF(iw * 0.74, ih * 0.38), iw * 0.52)
        rg.setColorAt(0.0, QColor(fg_col.red(), fg_col.green(), fg_col.blue(), ca(95)))
        rg.setColorAt(0.38, QColor(accent.red(), accent.green(), accent.blue(), ca(92)))
        rg.setColorAt(0.75, QColor(15, 23, 42, ca(56)))
        rg.setColorAt(1.0, QColor(0, 0, 0, 0))
        ip.setBrush(rg)
        ip.drawEllipse(ir)
        ip.end()
        _apply_elliptical_feather(img, 0.40, 0.76, sp)

    elif bg_style == "prism_bloom":
        g = QLinearGradient(ir.topRight(), ir.bottomLeft())
        g.setColorAt(0.0, QColor(244, 114, 182, ca(78)))
        g.setColorAt(0.35, QColor(accent.red(), accent.green(), accent.blue(), ca(84)))
        g.setColorAt(0.7, QColor(56, 189, 248, ca(80)))
        g.setColorAt(1.0, QColor(250, 204, 21, ca(64)))
        ip.setBrush(g)
        ip.drawRoundedRect(ir, min(ir.width(), ir.height()) * 0.36, min(ir.width(), ir.height()) * 0.36)
        ip.end()
        _apply_elliptical_feather(img, 0.36, 0.74, sp)

    elif bg_style == "silk_wave":
        g = QLinearGradient(ir.left(), ir.center().y(), ir.right(), ir.center().y())
        g.setColorAt(0.0, QColor(15, 23, 42, ca(72)))
        g.setColorAt(0.5, QColor(accent.red(), accent.green(), accent.blue(), ca(84)))
        g.setColorAt(1.0, QColor(15, 23, 42, ca(72)))
        ip.setBrush(g)
        ip.drawRoundedRect(ir, ir.height() * 0.34, ir.height() * 0.34)
        wave = QPainterPath()
        wave.moveTo(ir.left(), ir.center().y() + ir.height() * 0.14)
        wave.cubicTo(
            ir.left() + ir.width() * 0.32, ir.top() - ir.height() * 0.10,
            ir.left() + ir.width() * 0.68, ir.bottom() + ir.height() * 0.10,
            ir.right(), ir.center().y() - ir.height() * 0.14,
        )
        wave.lineTo(ir.right(), ir.bottom())
        wave.lineTo(ir.left(), ir.bottom())
        wave.closeSubpath()
        ip.setBrush(QColor(255, 255, 255, ca(44)))
        ip.drawPath(wave)
        ip.end()
        _apply_elliptical_feather(img, 0.34, 0.72, sp)

    elif bg_style == "amber_ember":
        rg = QRadialGradient(QPointF(iw * 0.5, ih * 0.56), max(iw, ih) * 0.52)
        rg.setColorAt(0.0, QColor(251, 191, 36, ca(105)))
        rg.setColorAt(0.42, QColor(234, 88, 12, ca(86)))
        rg.setColorAt(0.78, QColor(45, 22, 32, ca(76)))
        rg.setColorAt(1.0, QColor(15, 10, 15, 0))
        ip.setBrush(rg)
        ip.drawRoundedRect(ir, min(ir.width(), ir.height()) * 0.38, min(ir.width(), ir.height()) * 0.38)
        ip.end()
        _apply_elliptical_feather(img, 0.40, 0.76, sp)

    elif bg_style == "starlight_veil":
        g = QLinearGradient(ir.topLeft(), ir.bottomRight())
        g.setColorAt(0.0, QColor(17, 24, 39, ca(118)))
        g.setColorAt(0.55, QColor(30, 41, 59, ca(106)))
        g.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), ca(68)))
        ip.setBrush(g)
        ip.drawRoundedRect(ir, min(ir.width(), ir.height()) * 0.30, min(ir.width(), ir.height()) * 0.30)
        for sx, sy, sr, sa in (
            (0.24, 0.34, 1.4, 145), (0.38, 0.25, 1.1, 120), (0.58, 0.30, 1.6, 155),
            (0.74, 0.42, 1.2, 130), (0.31, 0.66, 1.2, 115), (0.64, 0.70, 1.4, 135),
        ):
            ip.setBrush(QColor(255, 255, 255, ca(sa)))
            ip.drawEllipse(QPointF(iw * sx, ih * sy), sr, sr)
        ip.end()
        _apply_elliptical_feather(img, 0.44, 0.78, sp)

    elif bg_style == "diamond":
        cx, cy = iw / 2.0, ih / 2.0
        dx, dy = ir.width() * 0.48, ir.height() * 0.48
        poly = QPainterPath()
        poly.moveTo(cx, cy - dy)
        poly.quadTo(cx + dx * 0.55, cy - dy * 0.55, cx + dx, cy)
        poly.quadTo(cx + dx * 0.55, cy + dy * 0.55, cx, cy + dy)
        poly.quadTo(cx - dx * 0.55, cy + dy * 0.55, cx - dx, cy)
        poly.quadTo(cx - dx * 0.55, cy - dy * 0.55, cx, cy - dy)
        g = QLinearGradient(QPointF(cx, cy - dy), QPointF(cx, cy + dy))
        g.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), ca(105)))
        g.setColorAt(0.55, QColor(20, 32, 48, ca(92)))
        g.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), ca(52)))
        ip.setBrush(g)
        ip.drawPath(poly)
        ip.end()
        _apply_elliptical_feather(img, 0.44, 0.78, sp)

    else:  # "frost_feather"
        rad = min(ir.width(), ir.height()) * 0.28
        g = QLinearGradient(ir.topLeft(), ir.bottomLeft())
        g.setColorAt(0.0, QColor(255, 255, 255, ca(74)))
        g.setColorAt(0.45, QColor(accent.red(), accent.green(), accent.blue(), ca(56)))
        g.setColorAt(1.0, QColor(15, 23, 42, ca(70)))
        ip.setBrush(g)
        ip.drawRoundedRect(ir, rad, rad)
        spec = QLinearGradient(ir.topLeft(), ir.topRight())
        spec.setColorAt(0.0, QColor(255, 255, 255, 0))
        spec.setColorAt(0.5, QColor(255, 255, 255, ca(64)))
        spec.setColorAt(1.0, QColor(255, 255, 255, 0))
        ip.setBrush(spec)
        ip.drawRoundedRect(QRectF(ir.left() + 6, ir.top() + 3, ir.width() - 12, 5), 2.5, 2.5)
        ip.end()
        _apply_elliptical_feather(img, 0.48, 0.78, sp)

    p.drawImage(QRectF(rect), img)
