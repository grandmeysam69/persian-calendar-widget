"""Free-form layout model.

A widget layout is simply a canvas size plus a list of absolutely positioned
text items.  The built-in styles are only *presets* that generate such a layout
once; after that the user owns it (designer in the settings window).
"""
from __future__ import annotations

from dataclasses import dataclass, field
import datetime as _dt
from functools import lru_cache

from PySide6.QtCore import QDateTime, QPointF, QRectF, Qt, QTimeZone
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPen

import hijri
import jalali
import styles
import worlddays

WEIGHTS = (400, 500, 700)

KINDS = (
    ("day", "روز"),
    ("weekday", "روز هفته"),
    ("month", "ماه"),
    ("year", "سال"),
    ("numeric", "تاریخ عددی"),
    ("numeric_short", "تاریخ کوتاه"),
    ("greg_date", "تاریخ میلادی"),
    ("hijri_date", "تاریخ قمری"),
    ("time", "ساعت دیجیتال"),
    ("time_sec", "ساعت + ثانیه"),
    ("sunrise", "طلوع"),
    ("sunset", "غروب"),
    ("nextprayer", "اذان بعدی"),
    ("prayer_item", "وقت شرعی تکی"),
    ("event", "مناسبت رسمی تقویم"),
    ("intl", "مناسبت غیررسمی / جهانی"),
    ("year_progress", "پیشرفت سال"),
    ("season", "فصل و شمارش"),
    ("reminder_card", "یادآور و شمارش رنگی"),
    ("rem_icon", "آیکن یادآور"),
    ("rem_stage", "وضعیت یادآور"),
    ("rem_title", "عنوان یادآور"),
    ("rem_time", "زمان یادآور"),
    ("rem_gauge", "نوار افق یادآور"),
    ("world_clock_card", "ساعت جهانی آنالوگ"),
    ("world_clock_list", "نوار ساعت‌های جهانی"),
    ("world_dial", "صفحه ساعت آنالوگ"),
    ("world_city_name", "نام شهر جهانی"),
    ("world_city_time", "ساعت دیجیتال شهر"),
    ("world_city_phase", "فاز روز/شب شهر"),
    ("world_city_date", "تاریخ محلی شهر"),
    ("world_city_diff", "اختلاف ساعت جهانی"),
    ("world_city_clock", "ساعت دیجیتال یک شهر"),
    ("world_clock", "ساعت جهانی دیجیتال"),
    ("icon", "آیکن دلخواه"),
    ("weather_card", "کارت آب‌وهوا"),
    ("weather_icon", "آیکن متحرک هوا"),
    ("weather_city", "نام شهر آب‌وهوا"),
    ("weather_temp", "دمای فعلی"),
    ("weather_cond", "وضعیت هوا"),
    ("weather_metric", "جزئیات آب‌وهوا"),
    ("market_board", "تابلو کامل بازار"),
    ("market_iran", "دلار، سکه و طلا"),
    ("market_crypto", "رمزارزها"),
    ("market_global", "طلا، مس و نفت جهانی"),
    ("market_ticker", "تک‌نماد بازار (کارت)"),
    ("market_value", "قیمت تک‌نماد (متن)"),
)

PRAYER_OPTIONS: tuple[tuple[str, str], ...] = (
    ("dhuhr", "اذان ظهر"),
    ("fajr", "اذان صبح"),
    ("sunrise", "طلوع آفتاب"),
    ("sunset", "غروب آفتاب"),
    ("maghrib", "اذان مغرب"),
    ("midnight", "نیمه‌شب شرعی"),
    ("next", "اذان بعدی"),
)

WEATHER_METRIC_OPTIONS: tuple[tuple[str, str], ...] = (
    ("humidity", "رطوبت"),
    ("wind", "سرعت باد"),
    ("feels", "دمای حس‌شده"),
    ("hi_lo", "کمینه / بیشینه"),
    ("forecast1", "پیش‌بینی فردا"),
)

MARKET_ASSET_OPTIONS: tuple[tuple[str, str], ...] = (
    ("global_copper", "مس جهانی (MCU)"),
    ("global_gold", "انس طلا (XAU)"),
    ("global_silver", "نقره جهانی (XAG)"),
    ("global_oil", "نفت برنت"),
    ("btc", "بیت‌کوین (BTC)"),
    ("eth", "اتریوم (ETH)"),
    ("usdt", "تتر (USDT)"),
    ("usd_free", "دلار آزاد"),
    ("coin_emami", "سکه امامی"),
    ("gold_18k", "طلای ۱۸ عیار"),
)

OCCASION_MODE_OPTIONS: tuple[tuple[str, str], ...] = (
    ("first", "اولین مورد"),
    ("all", "همه موارد روز"),
)

PARAMETERIZED_KINDS = frozenset({
    "prayer_item", "world_clock_card", "world_city_clock", "icon",
    "world_dial", "world_city_name", "world_city_time", "world_city_phase",
    "world_city_date", "world_city_diff",
    "weather_metric", "market_ticker", "market_value", "event", "intl",
    "reminder_card", "rem_icon", "rem_stage", "rem_title", "rem_time", "rem_gauge",
})

ICON_SIZED_KINDS = frozenset({"icon", "world_dial", "weather_icon", "rem_icon"})
COMPOSITE_KINDS = frozenset({
    "world_clock_card", "world_clock_list", "weather_card",
    "market_board", "market_iran", "market_crypto", "market_global", "reminder_card",
})
PALETTE_HIDDEN_KINDS = frozenset({
    "world_city_name", "world_city_time", "world_city_phase", "world_city_date", "world_city_diff",
    "weather_city", "rem_icon", "rem_stage", "rem_title", "rem_time", "rem_gauge",
})

LIVE_CLOCK_KINDS = frozenset({
    "time", "time_sec", "world_clock", "world_clock_card", "world_clock_list",
    "world_city_clock", "world_dial", "world_city_time",
})
RICH_KINDS = frozenset({
    "weather_card", "market_board", "market_iran", "market_crypto", "market_global",
    "reminder_card", "world_clock_card", "world_clock_list", "market_ticker", "rem_gauge",
})
WEATHER_KINDS = frozenset({
    "weather_card", "weather_icon", "weather_city", "weather_temp", "weather_cond", "weather_metric",
})
MARKET_KINDS = frozenset({
    "market_board", "market_iran", "market_crypto", "market_global",
    "market_ticker", "market_value",
})
WORLD_ICON_KINDS = frozenset({
    "world_clock_card", "world_clock_list", "world_dial",
    "world_city_name", "world_city_time", "world_city_phase", "world_city_date", "world_city_diff",
    "world_city_clock", "world_clock", "icon",
})
KIND_CATEGORY = {
    k: (
        "weather" if k in WEATHER_KINDS else (
            "market" if k in MARKET_KINDS else (
                "world_icons" if k in WORLD_ICON_KINDS else "calendar"
            )
        )
    )
    for k, _ in KINDS
}
_GREG_MONTHS_FA = (
    "ژانویه", "فوریه", "مارس", "آوریل", "مه", "ژوئن",
    "ژوئیه", "اوت", "سپتامبر", "اکتبر", "نوامبر", "دسامبر",
)
_SEASONS = ("بهار", "تابستان", "پاییز", "زمستان")

KIND_LABEL = dict(KINDS)


@dataclass(eq=False)
class Item:
    kind: str
    x: float
    y: float
    size: float
    weight: int = 400
    color: str = ""
    angle: float = 0.0
    visible: bool = True
    locked: bool = False
    target_id: str = ""


@dataclass
class Layout:
    w: float
    h: float
    items: list[Item] = field(default_factory=list)
    card: bool = False
    accent: bool = False

    def to_json(self) -> dict:
        return {
            "w": round(self.w, 1),
            "h": round(self.h, 1),
            "card": self.card,
            "accent": self.accent,
            "items": [
                {
                    "k": i.kind,
                    "x": round(i.x, 1),
                    "y": round(i.y, 1),
                    "s": round(i.size, 1),
                    "w": i.weight,
                    "c": i.color,
                    "a": round(i.angle, 1),
                    **({} if i.visible else {"v": False}),
                    **({"l": True} if i.locked else {}),
                    **({"tid": i.target_id} if i.target_id else {}),
                }
                for i in self.items
            ],
        }

    @classmethod
    def from_json(cls, raw: dict | str) -> "Layout":
        import json as _json
        import math as _math

        if isinstance(raw, str):
            try:
                raw = _json.loads(raw)
            except Exception:
                raw = {}
        if not isinstance(raw, dict):
            raw = {}

        def _f(v, default: float, lo: float | None = None, hi: float | None = None) -> float:
            try:
                n = float(v)
                if not _math.isfinite(n):
                    n = default
            except Exception:
                n = default
            if lo is not None:
                n = max(lo, n)
            if hi is not None:
                n = min(hi, n)
            return n

        def _w(v) -> int:
            try:
                n = int(float(v))
            except Exception:
                return 400
            return n if n in (400, 500, 700) else (700 if n >= 600 else (500 if n >= 450 else 400))

        raw_items = raw.get("items")
        items: list[Item] = []
        if isinstance(raw_items, list):
            for d in raw_items:
                if not isinstance(d, dict):
                    continue
                kind = str(d.get("k") or d.get("kind") or "day")
                items.append(
                    Item(
                        kind,
                        _f(d.get("x", 0.0), 0.0, -5000.0, 5000.0),
                        _f(d.get("y", 0.0), 0.0, -5000.0, 5000.0),
                        _f(d.get("s", d.get("size", 32.0)), 32.0, 8.0, 400.0),
                        _w(d.get("w", d.get("weight", 400))),
                        str(d.get("c") if "c" in d else d.get("color", "") or ""),
                        _f(d.get("a", d.get("angle", 0.0)), 0.0, -3600.0, 3600.0),
                        bool(d.get("v", True)),
                        bool(d.get("l", False)),
                        str(d.get("tid", d.get("target_id", "")) or ""),
                    )
                )
        return cls(
            _f(raw.get("w", 200.0), 200.0, 24.0, 4000.0),
            _f(raw.get("h", 90.0), 90.0, 24.0, 4000.0),
            items,
            bool(raw.get("card")),
            bool(raw.get("accent")),
        )


# --------------------------------------------------------------------------- #
#  text + metrics
# --------------------------------------------------------------------------- #
@lru_cache(maxsize=64)
def _occasion_groups(day, events, international, calendar_events):
    """Split the calendar's combined list without losing unofficial days."""
    official, other = {}, {}
    for raw in worlddays.fun_for_date(day) + list(international) + worlddays.for_date(day):
        title = worlddays.to_persian_or_skip(raw)
        if title:
            other.setdefault(worlddays.normalize_key(title), title)
    for raw in events + calendar_events:
        title = worlddays.to_persian_or_skip(raw)
        if not title:
            continue
        key = worlddays.normalize_key(title)
        if key in other or worlddays.is_fun_day(title) or any(h in title for h in worlddays.INTL_HINTS):
            other.setdefault(key, title)
        else:
            official.setdefault(key, title)
    return tuple(official.values()), tuple(other.values())


def occasion_texts(snap, first=False):
    day = _dt.date(*jalali.jalali_to_gregorian(snap.jy, snap.jm, snap.jd))
    month = getattr(snap, "month_events", None) or {}
    groups = _occasion_groups(day, tuple(getattr(snap, "events", ()) or ()),
                              tuple(getattr(snap, "intl", ()) or ()), tuple(month.get(str(snap.jd)) or ()))
    empty = ("امروز مناسبت رسمی ندارد", "امروز مناسبت غیررسمی ثبت نشده")
    return tuple((titles[0] if first else "  ·  ".join(titles)) if titles else fallback
                 for titles, fallback in zip(groups, empty))


def texts_for(snap) -> dict[str, str]:

    prayers = getattr(snap, "prayers", {}) or {}

    def clock(key: str) -> str:
        value = prayers.get(key, "")
        return jalali.fa_digits(value) if value else ""

    label, when = snap.next_prayer() if hasattr(snap, "next_prayer") else ("", "")

    now = _dt.datetime.now()
    gy, gm, gd = jalali.jalali_to_gregorian(snap.jy, snap.jm, snap.jd)
    hijri_t = hijri.from_gregorian(gy, gm, gd)
    hijri_str = (
        f"{jalali.fa_num(hijri_t[2])} {hijri.HIJRI_MONTHS[hijri_t[1] - 1]} {jalali.fa_num(hijri_t[0])}"
        if hijri_t
        else ""
    )

    utc_now = QDateTime.currentDateTimeUtc()
    import worldclock as _wc
    chosen_wc = [
        c for c in (getattr(snap, "_world_clocks", None) or [])
        if c in _wc.CITIES_BY_ID and c != "Asia/Tehran"
    ][:3]
    if not chosen_wc:
        chosen_wc = ["Europe/London", "America/New_York", "Asia/Tokyo"]
    wc_parts: list[str] = []
    for tz_name in chosen_wc:
        fa_city = _wc.CITIES_BY_ID[tz_name][1]
        lt = utc_now.toTimeZone(_wc._zone(tz_name)).time()
        wc_parts.append(f"{fa_city} {jalali.fa_num(lt.hour(), 2)}:{jalali.fa_num(lt.minute(), 2)}")

    elapsed = sum(jalali.month_length(snap.jy, m) for m in range(1, snap.jm)) + snap.jd
    total_days = 366 if jalali.is_leap_jalali(snap.jy) else 365
    pct = max(1, min(100, int(round((elapsed / total_days) * 100))))

    s_idx = (snap.jm - 1) // 3
    s_start_m = s_idx * 3 + 1
    s_next_idx = (s_idx + 1) % 4
    season_len = sum(jalali.month_length(snap.jy, m) for m in range(s_start_m, s_start_m + 3))
    in_season = sum(jalali.month_length(snap.jy, m) for m in range(s_start_m, snap.jm)) + snap.jd
    rem_season = max(1, season_len - in_season + 1)

    official, international = occasion_texts(snap)
    w = getattr(snap, "_weather", None)
    if w is not None:
        w_temp = f"{jalali.fa_num(w.temp_c)}°"
        w_cond = f"{w.city} · {w.cond_fa} {jalali.fa_num(w.temp_c)}°"
    else:
        w_temp = "—°"
        w_cond = "آب‌وهوا"
    return {
        "day": jalali.fa_num(snap.jd),
        "weekday": snap.weekday_name,
        "month": snap.month_name,
        "year": jalali.fa_num(snap.jy),
        "numeric": "\u200e" + f"{jalali.fa_num(snap.jy)}/{jalali.fa_num(snap.jm, 2)}/{jalali.fa_num(snap.jd, 2)}",
        "numeric_short": "\u200e" + f"{jalali.fa_num(snap.jm, 2)}/{jalali.fa_num(snap.jd, 2)}",
        "greg_date": f"{jalali.fa_num(gd)} {_GREG_MONTHS_FA[gm - 1]} {jalali.fa_num(gy)}",
        "hijri_date": hijri_str,
        "time": "\u200e" + f"{jalali.fa_num(now.hour, 2)}:{jalali.fa_num(now.minute, 2)}",
        "time_sec": "\u200e" + f"{jalali.fa_num(now.hour, 2)}:{jalali.fa_num(now.minute, 2)}:{jalali.fa_num(now.second, 2)}",
        "world_clock": "  ·  ".join(wc_parts),
        "sunrise": f"طلوع {clock('sunrise')}" if clock("sunrise") else "طلوع —",
        "sunset": f"غروب {clock('sunset')}" if clock("sunset") else "غروب —",
        "nextprayer": f"{label} {jalali.fa_digits(when)}" if label and when else "اذان —",
        "event": official,
        "intl": international,
        "year_progress": f"{jalali.fa_num(pct)}٪ از {jalali.fa_num(snap.jy)}",
        "season": f"{_SEASONS[s_idx]} · {jalali.fa_num(rem_season)} روز تا {_SEASONS[s_next_idx]}",
        "weather_temp": w_temp,
        "weather_cond": w_cond,
        "weather_card": "کارت آب‌وهوا",
        "market_board": "تابلو بازار",
        "market_iran": "دلار و طلا",
        "market_crypto": "رمزارزها",
        "market_global": "بازار جهانی",
        "reminder_card": "یادآور زنده",
        "world_clock_card": "ساعت جهانی",
        "world_clock_list": "ساعت‌های جهانی",
        "world_city_clock": wc_parts[0] if wc_parts else "لندن",
        "prayer_item": f"اذان ظهر {clock('dhuhr')}" if clock("dhuhr") else "اذان ظهر —",
        "weather_metric": f"رطوبت {jalali.fa_num(w.humidity)}٪" if w is not None else "رطوبت —",
        "market_ticker": "مس جهانی",
        "market_value": "مس جهانی —",
        "icon": "",
    }


def _prayer_text(snap, target_id: str) -> str:
    key = target_id or "dhuhr"
    prayers = getattr(snap, "prayers", {}) or {}
    if key == "next":
        label, when = snap.next_prayer() if hasattr(snap, "next_prayer") else ("", "")
        return f"اذان {label} {jalali.fa_digits(when)}" if label and when else "اذان —"
    lbl = dict(PRAYER_OPTIONS).get(key, "اذان ظهر")
    val = prayers.get(key, "")
    return f"{lbl} {jalali.fa_digits(val)}" if val else f"{lbl} —"


def _weather_metric_text(snap, target_id: str) -> str:
    metric = target_id or "humidity"
    w = getattr(snap, "_weather", None)
    if metric == "humidity":
        return f"رطوبت {jalali.fa_num(w.humidity)}٪\u200f" if w is not None else "رطوبت —"
    if metric == "wind":
        return f"باد {jalali.fa_num(w.wind_kmh)} km/h" if w is not None else "باد —"
    if metric == "feels":
        return f"حس دما {jalali.fa_num(w.feels_c)}°" if w is not None else "حس دما —"
    if metric == "hi_lo":
        return f"{jalali.fa_num(w.high_c)}° / {jalali.fa_num(w.low_c)}°" if w is not None else "—° / —°"
    if metric == "forecast1":
        fc = getattr(w, "forecast", None) or [] if w is not None else []
        if len(fc) > 1:
            f1 = fc[1]
            return f"{f1.day_fa}: {f1.cond_fa} {jalali.fa_num(f1.high_c)}°"
        if fc:
            f0 = fc[0]
            return f"{f0.day_fa}: {f0.cond_fa} {jalali.fa_num(f0.high_c)}°"
        return "پیش‌بینی فردا —"
    return "—"


def _market_value_text(snap, target_id: str) -> str:
    aid = target_id or "global_copper"
    import market_weather as mw
    m = getattr(snap, "_market", None)
    curr = str(getattr(snap, "_market_currency", "both") or "both")
    name_fa = dict(MARKET_ASSET_OPTIONS).get(aid, aid).split(" (")[0]
    asset = m.assets.get(aid) if m is not None else None
    if asset is None:
        return f"{name_fa}: —"
    if aid.startswith("global_"):
        if asset.usd:
            return f"{name_fa}: \u200e{mw.fmt_usd(asset.usd)}\u200f"
        return f"{name_fa}: —"
    if aid in ("usd_free", "coin_emami", "gold_18k") or curr == "toman":
        if asset.toman:
            return f"{name_fa}: {mw.fmt_toman(asset.toman)} تومان"
        if asset.usd:
            return f"{name_fa}: \u200e{mw.fmt_usd(asset.usd)}\u200f"
        return f"{name_fa}: —"
    if asset.usd:
        return f"{name_fa}: \u200e{mw.fmt_usd(asset.usd)}\u200f"
    if asset.toman:
        return f"{name_fa}: {mw.fmt_toman(asset.toman)} تومان"
    return f"{name_fa}: —"


def item_font(item: Item, family: str) -> QFont:
    font = QFont(family)
    font.setPixelSize(max(6, int(round(item.size))))
    font.setWeight(
        {400: QFont.Weight.Normal, 500: QFont.Weight.Medium, 700: QFont.Weight.Bold}.get(
            item.weight, QFont.Weight.Normal
        )
    )
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    return font


def _world_city_texts(cid: str) -> dict[str, str]:
    import worldclock as _wc
    city_id = cid if cid in _wc.CITIES_BY_ID else "Europe/London"
    _id, fa_name, _en, country_fa, _lon, _lat = _wc.CITIES_BY_ID[city_id]
    tz = _wc._zone(city_id)
    ref_tz = QTimeZone(b"Asia/Tehran")
    utc_now = QDateTime.currentDateTimeUtc()
    local_dt = utc_now.toTimeZone(tz) if tz.isValid() else utc_now
    ref_dt = utc_now.toTimeZone(ref_tz) if ref_tz.isValid() else utc_now
    lt = local_dt.time()
    h24, m, sec = lt.hour(), lt.minute(), lt.second()
    _ph, _acc, phase_lbl = _wc._solar_phase_style(h24 + m / 60.0 + sec / 3600.0)
    utc_off = tz.offsetFromUtc(utc_now) if tz.isValid() else 0
    ref_off = ref_tz.offsetFromUtc(utc_now) if ref_tz.isValid() else 12600
    rel_txt = _wc._format_rel_diff(utc_off - ref_off)
    day_diff = ref_dt.date().daysTo(local_dt.date())
    day_txt = "امروز" if day_diff == 0 else ("فردا" if day_diff > 0 else "دیروز")
    ldate = local_dt.date()
    gy, gm, gd = ldate.year(), ldate.month(), ldate.day()
    _jy, jm, jd = jalali.gregorian_to_jalali(gy, gm, gd)
    wday = jalali.WEEKDAYS[(ldate.dayOfWeek() + 1) % 7]
    return {
        "name": f"{fa_name} · {country_fa}" if country_fa else fa_name,
        "short_name": fa_name,
        "clock": f"{fa_name} \u200e{jalali.fa_num(h24, 2)}:{jalali.fa_num(m, 2)}",
        "time": "\u200e" + f"{jalali.fa_num(h24, 2)}:{jalali.fa_num(m, 2)}:{jalali.fa_num(sec, 2)}",
        "phase": phase_lbl,
        "date": f"\u200f{wday} {jalali.fa_num(jd)} {jalali.MONTHS[jm - 1]} · \u200e{jalali.fa_num(gd)} {jalali.GREG_MONTHS_SHORT[gm - 1]}\u200f",
        "diff": f"\u200f{day_txt} · {rel_txt} · \u200e{_wc._format_offset(utc_off)}\u200f",
    }


def _rem_texts(snap, tid: str) -> dict[str, str]:
    import reminders as rem_mod
    import richwidgets
    rems = getattr(snap, "_reminders", None) or []
    rem, occ = richwidgets._resolve_reminder_occ(rems, tid)
    if rem is None or getattr(rem, "deleted", False):
        return {
            "stage": "یادآور",
            "title": "یادآوری ثبت نشده" if not tid else "یادآور حذف شده",
            "time": "راست‌کلیک روی روز تقویم",
        }
    if rem.completed or occ is None:
        return {"stage": "انجام شد", "title": rem.title, "time": "به اتمام رسید"}
    _cl, _pc, _gc, stage, _pl = rem_mod.proximity_metrics(rem, occ)
    return {
        "stage": stage,
        "title": rem.title,
        "time": rem_mod.format_occ_persian(occ),
    }


def item_text(item: Item, snap) -> str:
    tid = getattr(item, "target_id", "") or ""
    if item.kind == "prayer_item":
        return _prayer_text(snap, tid)
    if item.kind in ("world_city_clock", "world_city_name", "world_city_time", "world_city_phase", "world_city_date", "world_city_diff"):
        info = _world_city_texts(tid)
        sub_k = {
            "world_city_clock": "clock",
            "world_city_name": "name",
            "world_city_time": "time",
            "world_city_phase": "phase",
            "world_city_date": "date",
            "world_city_diff": "diff",
        }[item.kind]
        return info[sub_k]
    if item.kind == "weather_city":
        w = getattr(snap, "_weather", None)
        return w.city if w is not None else getattr(snap, "city", "تهران")
    if item.kind in ("rem_stage", "rem_title", "rem_time"):
        rinfo = _rem_texts(snap, tid)
        return rinfo[item.kind.split("_")[1]]
    if item.kind == "weather_metric":
        return _weather_metric_text(snap, tid)
    if item.kind == "market_value":
        return _market_value_text(snap, tid)
    if item.kind in ("event", "intl"):
        official, international = occasion_texts(snap, first=tid == "first")
        return official if item.kind == "event" else international
    return texts_for(snap).get(item.kind, "")


def default_target_id(kind: str, snap=None) -> str:
    """Sensible default sub-target for newly created modular items."""
    if kind in ("event", "intl"):
        return "all"
    if kind == "icon":
        return "sparkles"
    if kind == "prayer_item":
        return "dhuhr"
    if kind in (
        "world_clock_card", "world_city_clock", "world_dial",
        "world_city_name", "world_city_time", "world_city_phase", "world_city_date", "world_city_diff",
    ):
        wc = [c for c in (getattr(snap, "_world_clocks", None) or []) if c != "Asia/Tehran"]
        return wc[0] if wc else "Europe/London"
    if kind == "weather_metric":
        return "humidity"
    if kind in ("market_ticker", "market_value"):
        return "global_copper"
    return ""


def default_item_size(kind: str) -> float:
    """Crisp default pixel size when adding an item to Canvas."""
    if kind == "world_dial":
        return 92.0
    if kind == "weather_icon":
        return 64.0
    if kind == "rem_icon":
        return 42.0
    if kind == "icon":
        return 32.0
    if kind in ("event", "intl", "prayer_item", "market_value", "weather_metric", "world_city_clock",
                "world_city_name", "world_city_time", "world_city_phase", "world_city_date",
                "world_city_diff", "weather_city", "rem_stage", "rem_title", "rem_time"):
        return 20.0
    return 38.0


def target_options_for_kind(kind: str, reminders: list | None = None) -> tuple[str, list[tuple[str, str]], bool]:
    """Return (label_fa, [(id, label_fa), ...], is_icon_mode) for *kind*."""
    if kind == "icon":
        import uikit
        return "آیکن", list(uikit.DECOR_ICON_CATALOG), True
    if kind == "prayer_item":
        return "وقت شرعی", list(PRAYER_OPTIONS), False
    if kind in (
        "world_clock_card", "world_city_clock", "world_dial",
        "world_city_name", "world_city_time", "world_city_phase", "world_city_date", "world_city_diff",
    ):
        import worldclock as wc
        opts = [(cid, f"{fa} ({co})") for cid, fa, _en, co, _lon, _lat in wc.CITY_CATALOG]
        return "شهر", opts, False
    if kind == "weather_metric":
        return "شاخص", list(WEATHER_METRIC_OPTIONS), False
    if kind in ("market_ticker", "market_value"):
        return "دارایی", list(MARKET_ASSET_OPTIONS), False
    if kind in ("event", "intl"):
        return "نمایش", list(OCCASION_MODE_OPTIONS), False
    if kind in ("reminder_card", "rem_icon", "rem_stage", "rem_title", "rem_time", "rem_gauge"):
        opts = [("", "نزدیک‌ترین یادآور پیش‌رو (خودکار)")] + [
            (r.id, r.title) for r in (reminders or []) if not getattr(r, "completed", False)
        ]
        return "یادآور", opts, False
    return "", [], False


def item_rect(item: Item, snap, family: str):
    """(x, y, width, height) of the drawn text or rich card, in layout coordinates."""
    if item.kind in ICON_SIZED_KINDS:
        sz = max(10.0, float(item.size))
        return QRectF(item.x, item.y, sz, sz), sz * 0.85

    if item.kind in RICH_KINDS:
        import richwidgets
        rw, rh = richwidgets.rich_box_size(item.kind, item.size)
        return QRectF(item.x, item.y, rw, rh), rh * 0.78

    return text_rect(item, item_text(item, snap), family)


_WRAP_FLAGS = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap


def text_rect(item, text, family):
    font = item_font(item, family)
    fm = QFontMetricsF(font)
    width = fm.horizontalAdvance(text) if text else item.size * 0.5
    height = fm.height()
    # Wrap at a fixed number of em so resizing the font scales the whole block.
    if item.kind in ("event", "intl") and width > 20 * font.pixelSize():
        width = 20 * font.pixelSize()
        bounds = fm.boundingRect(QRectF(0, 0, width, 100000), _WRAP_FLAGS, text)
        width = max(width, bounds.width()) + 1
        height = bounds.height() + 1
    return QRectF(item.x, item.y, width, height), fm.ascent()


def fitted_text_rect(item, rect, layout):
    """Fit changed live text at paint time without rewriting the saved design."""
    if layout is None:
        return QRectF(rect)
    bounds = rotated_rect_bounds(rect, item.angle)
    scale = min(1.0, layout.w / max(1, bounds.width()), layout.h / max(1, bounds.height()))
    if item.kind in ("event", "intl") and len(layout.items) > 1 and not item.angle % 360:
        # Keep a longer day's text below/beside neighbouring preset fields.
        if 0 <= rect.x() < layout.w - 8 and 0 <= rect.y() < layout.h - 8:
            scale = min(scale, (layout.w - rect.x()) / max(1, rect.width()),
                        (layout.h - rect.y()) / max(1, rect.height()))
    hw, hh = bounds.width() * scale / 2, bounds.height() * scale / 2
    fit = QRectF(rect.x(), rect.y(), rect.width() * scale, rect.height() * scale)
    fit.moveCenter(QPointF(max(hw, min(layout.w - hw, fit.center().x())),
                           max(hh, min(layout.h - hh, fit.center().y()))))
    return fit


def draw_text_item(p, item, text, family, layout, color, grad_colors=(), dx=0, dy=0):
    """Use the same geometry for the studio, desktop, shadows and hit testing."""
    rect, ascent = text_rect(item, text, family)
    fit = fitted_text_rect(item, rect, layout)
    scale = fit.width() / max(0.01, rect.width())
    p.save()
    p.translate(fit.center() + QPointF(dx, dy))
    p.rotate(item.angle)
    p.scale(scale, scale)
    rect.moveCenter(QPointF())
    p.setFont(item_font(item, family))
    if len(grad_colors) >= 2:
        gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
        for index, value in enumerate(grad_colors):
            gradient.setColorAt(index / (len(grad_colors) - 1), QColor(value))
        p.setPen(QPen(gradient, 0))
    else:
        p.setPen(color)
    if item.kind in ("event", "intl"):
        p.drawText(rect.adjusted(0, 0, 0.5, 0.5), _WRAP_FLAGS | Qt.TextFlag.TextDontClip, text)
    else:
        p.drawText(rect.topLeft() + QPointF(0, ascent), text)
    p.restore()


def rotated_rect_bounds(rect, angle_deg: float):
    """Axis-aligned bounding QRectF of *rect* rotated around its center."""
    import math

    if not angle_deg % 360:
        return QRectF(rect)
    rad = math.radians(angle_deg)
    c, s = abs(math.cos(rad)), abs(math.sin(rad))
    bw = rect.width() * c + rect.height() * s
    bh = rect.width() * s + rect.height() * c
    cx, cy = rect.center().x(), rect.center().y()
    return QRectF(cx - bw / 2.0, cy - bh / 2.0, bw, bh)


def item_bounds(item: Item, snap, family: str):
    """Axis-aligned bounding box of *item* in layout coordinates (accounts for angle)."""
    rect, _ = item_rect(item, snap, family)
    return rotated_rect_bounds(rect, item.angle)


def clamp_item_in_bounds(
    item: Item, w: float, h: float, snap, family: str, pad: float = 4.0
) -> bool:
    """Keep *item* strictly inside [0..w, 0..h] with inner margin *pad*.

    Returns True if the item had to be clamped or shrunk to fit.
    """
    changed = False
    bounds = item_bounds(item, snap, family)
    max_w = max(8.0, w - pad * 2)
    max_h = max(8.0, h - pad * 2)
    if (bounds.width() > max_w or bounds.height() > max_h) and item.size > 8.0:
        ratio = min(max_w / max(1.0, bounds.width()), max_h / max(1.0, bounds.height()))
        item.size = max(8.0, round(item.size * ratio * 0.96, 1))
        bounds = item_bounds(item, snap, family)
        while (bounds.width() > max_w or bounds.height() > max_h) and item.size > 8.0:
            item.size = max(8.0, round(item.size - 1.0, 1))
            bounds = item_bounds(item, snap, family)
        changed = True

    eff_pad_x = min(pad, max(0.0, (w - bounds.width()) / 2.0))
    eff_pad_y = min(pad, max(0.0, (h - bounds.height()) / 2.0))
    dx = bounds.x() - item.x
    dy = bounds.y() - item.y
    min_x = eff_pad_x - dx
    max_x = max(min_x, w - eff_pad_x - bounds.width() - dx)
    min_y = eff_pad_y - dy
    max_y = max(min_y, h - eff_pad_y - bounds.height() - dy)
    nx = max(min_x, min(item.x, max_x))
    ny = max(min_y, min(item.y, max_y))
    if abs(nx - item.x) > 1e-3 or abs(ny - item.y) > 1e-3:
        item.x = round(nx, 1)
        item.y = round(ny, 1)
        changed = True
    return changed


def baseline(item: Item, snap, family: str) -> float:
    _, ascent = item_rect(item, snap, family)
    return item.y + ascent


# --------------------------------------------------------------------------- #
#  preset & modular composite builder (styles/composite -> editable atomic items)
# --------------------------------------------------------------------------- #
def _place_centered(it: Item, cx: float, y: float, snap, family: str) -> Item:
    r, _ = item_rect(it, snap, family)
    it.x = round(cx - r.width() / 2.0, 1)
    it.y = round(y, 1)
    return it


def _place_right(it: Item, rx: float, y: float, snap, family: str) -> Item:
    r, _ = item_rect(it, snap, family)
    it.x = round(rx - r.width(), 1)
    it.y = round(y, 1)
    return it


def compose_composite_items(
    kind: str,
    ox: float,
    oy: float,
    scale: float,
    snap,
    family: str,
    target_id: str = "",
) -> list[Item]:
    """Decompose a composite card (*kind*) into individual movable/deletable Items."""
    s = max(0.35, float(scale))

    if kind == "world_clock_card":
        cid = target_id or default_target_id("world_clock_card", snap)
        cx = ox + 106.0 * s
        return [
            _place_right(Item("world_city_phase", 0, 0, round(10.5 * s, 1), 700, target_id=cid), ox + 196.0 * s, oy + 6.0 * s, snap, family),
            Item("world_dial", round(cx - 48.0 * s, 1), round(oy + 24.0 * s, 1), round(96.0 * s, 1), 700, target_id=cid),
            _place_centered(Item("world_city_name", 0, 0, round(12.5 * s, 1), 700, target_id=cid), cx, oy + 126.0 * s, snap, family),
            _place_centered(Item("world_city_time", 0, 0, round(17.5 * s, 1), 700, target_id=cid), cx, oy + 146.0 * s, snap, family),
            _place_centered(Item("world_city_date", 0, 0, round(10.0 * s, 1), 500, target_id=cid), cx, oy + 172.0 * s, snap, family),
            _place_centered(Item("world_city_diff", 0, 0, round(9.6 * s, 1), 400, target_id=cid), cx, oy + 190.0 * s, snap, family),
        ]

    if kind == "world_clock_list":
        import worldclock as wc
        chosen = [c for c in (getattr(snap, "_world_clocks", None) or []) if c in wc.CITIES_BY_ID][:4]
        if not chosen:
            chosen = list(wc.DEFAULT_CLOCK_IDS[:4])
        col_w = 80.0 * s
        total_w = col_w * len(chosen)
        out: list[Item] = []
        for idx, cid in enumerate(chosen):
            col_cx = ox + total_w - (idx + 0.5) * col_w
            out.append(Item("world_dial", round(col_cx - 25.0 * s, 1), round(oy + 8.0 * s, 1), round(50.0 * s, 1), 700, target_id=cid))
            out.append(_place_centered(Item("world_city_name", 0, 0, round(10.5 * s, 1), 700, target_id=cid), col_cx, oy + 64.0 * s, snap, family))
            out.append(_place_centered(Item("world_city_time", 0, 0, round(12.5 * s, 1), 700, target_id=cid), col_cx, oy + 82.0 * s, snap, family))
            out.append(_place_centered(Item("world_city_phase", 0, 0, round(9.5 * s, 1), 700, target_id=cid), col_cx, oy + 102.0 * s, snap, family))
        return out

    if kind == "weather_card":
        rx = ox + 244.0 * s
        return [
            Item("weather_icon", round(ox + 12.0 * s, 1), round(oy + 12.0 * s, 1), round(64.0 * s, 1), 700),
            _place_centered(Item("weather_metric", 0, 0, round(10.5 * s, 1), 500, target_id="hi_lo"), ox + 44.0 * s, oy + 82.0 * s, snap, family),
            _place_right(Item("weather_city", 0, 0, round(12.0 * s, 1), 700), rx, oy + 8.0 * s, snap, family),
            _place_right(Item("weather_temp", 0, 0, round(32.0 * s, 1), 700), rx, oy + 24.0 * s, snap, family),
            _place_right(Item("weather_cond", 0, 0, round(11.5 * s, 1), 500), rx, oy + 66.0 * s, snap, family),
            _place_right(Item("weather_metric", 0, 0, round(10.5 * s, 1), 400, target_id="humidity"), rx, oy + 86.0 * s, snap, family),
        ]

    def _ticker_stack(aids: tuple[str, ...], t_size: float = 32.0) -> list[Item]:
        import richwidgets
        sz = round(t_size * s, 1)
        _rw, rh = richwidgets.rich_box_size("market_ticker", sz)
        gap_y = 6.0 * s
        return [
            Item("market_ticker", round(ox + 6.0 * s, 1), round(oy + 6.0 * s + i * (rh + gap_y), 1), sz, 700, target_id=aid)
            for i, aid in enumerate(aids)
        ]

    if kind == "market_iran":
        return _ticker_stack(("usd_free", "coin_emami", "gold_18k"), 32.0)
    if kind == "market_crypto":
        return _ticker_stack(("btc", "eth", "usdt"), 32.0)
    if kind == "market_global":
        return _ticker_stack(("global_gold", "global_silver", "global_copper", "global_oil"), 30.0)
    if kind == "market_board":
        import richwidgets
        sz = round(29.0 * s, 1)
        rw, rh = richwidgets.rich_box_size("market_ticker", sz)
        gap_x, gap_y = 8.0 * s, 5.0 * s
        col_right = ("usd_free", "coin_emami", "gold_18k", "global_gold", "global_silver")
        col_left = ("btc", "eth", "usdt", "global_copper", "global_oil")
        out: list[Item] = []
        for i, aid in enumerate(col_left):
            out.append(Item("market_ticker", round(ox + 6.0 * s, 1), round(oy + 6.0 * s + i * (rh + gap_y), 1), sz, 700, target_id=aid))
        for i, aid in enumerate(col_right):
            out.append(Item("market_ticker", round(ox + 6.0 * s + rw + gap_x, 1), round(oy + 6.0 * s + i * (rh + gap_y), 1), sz, 700, target_id=aid))
        return out

    if kind == "reminder_card":
        rx = ox + 204.0 * s
        return [
            Item("rem_icon", round(ox + 214.0 * s, 1), round(oy + 12.0 * s, 1), round(44.0 * s, 1), 700, target_id=target_id),
            Item("rem_stage", round(ox + 12.0 * s, 1), round(oy + 14.0 * s, 1), round(11.0 * s, 1), 700, target_id=target_id),
            _place_right(Item("rem_title", 0, 0, round(13.5 * s, 1), 700, target_id=target_id), rx, oy + 16.0 * s, snap, family),
            _place_right(Item("rem_time", 0, 0, round(10.5 * s, 1), 500, target_id=target_id), rx, oy + 42.0 * s, snap, family),
            Item("rem_gauge", round(ox + 12.0 * s, 1), round(oy + 82.0 * s, 1), round(42.0 * s, 1), 700, target_id=target_id),
        ]

    return []


def build_from_style(style_id: str, base: float, snap, family: str, target_id: str = "") -> Layout:
    style = styles.STYLES_BY_ID.get(style_id, styles.STYLES[0])
    if style_id == "prayer_single":
        pkey = target_id or "dhuhr"
        _p_icons = {
            "fajr": "mosque", "sunrise": "sunrise", "dhuhr": "sun",
            "sunset": "sunset", "maghrib": "mosque", "midnight": "moon", "next": "mosque",
        }
        ic_name = _p_icons.get(pkey, "sun")
        lbl_it = Item("prayer_item", 14.0, 12.0, 18.0, 700, target_id=pkey)
        r_lbl, _ = item_rect(lbl_it, snap, family)
        ic_sz = 26.0
        ic_it = Item("icon", round(14.0 + r_lbl.width() + 10.0, 1), round(12.0 + (r_lbl.height() - ic_sz) * 0.5, 1), ic_sz, 700, target_id=ic_name)
        return fit_canvas(Layout(120.0, 48.0, [lbl_it, ic_it], card=style.card, accent=style.accent), snap, family, pad=12.0)
    # Single-card studio presets automatically build modular atomic items so every element can be edited/deleted/moved
    if len(style.rows) == 1 and len(style.rows[0]) == 1 and style.rows[0][0][0] in COMPOSITE_KINDS:
        comp_kind = style.rows[0][0][0]
        items = compose_composite_items(comp_kind, 8.0, 8.0, 1.0, snap, family, target_id=target_id)
        if items:
            lay = Layout(100.0, 80.0, items, card=style.card, accent=style.accent)
            return fit_canvas(lay, snap, family, pad=10.0)
    texts = texts_for(snap)
    gap_x = base * 0.20
    row_gap = base * 0.10

    rows: list[list[Item]] = []
    row_metrics: list[tuple[float, float]] = []  # (height, ascent)
    for row in style.rows:
        items: list[Item] = []
        for key, role in row:
            if key in RICH_KINDS:
                items.append(Item(key, 0, 0, 38.0, 500))
                continue
            text = texts.get(key, "")
            if not text:
                continue
            items.append(Item(key, 0, 0, base * styles.ROLE_RATIO[role],
                              styles.ROLE_WEIGHT[role]))
        if not items:
            continue
        ascents, descents = [], []
        for item in items:
            rect, ascent = item_rect(item, snap, family)
            if item.kind in RICH_KINDS:
                ascent = rect.height()
            ascents.append(ascent)
            descents.append(rect.height() - ascent)
        rows.append(items)
        row_metrics.append((max(ascents) + max(descents), max(ascents)))

    if not rows:
        return Layout(base * 1.2, base * 1.6, [Item("day", base * 0.2, base * 0.2, base, 700)])

    row_widths = []
    for items in rows:
        total = 0.0
        for index, item in enumerate(items):
            total += item_rect(item, snap, family)[0].width()
            if index:
                total += gap_x
        row_widths.append(total)

    content_w = max(row_widths)
    content_h = sum(h for h, _ in row_metrics) + row_gap * (len(rows) - 1)

    has_rich = any(it.kind in RICH_KINDS for r in rows for it in r)
    if has_rich:
        pad_x, pad_y = 10.0, 10.0
    elif style.card:
        pad_x, pad_y = base * 0.78, base * 0.60
    else:
        pad_x, pad_y = base * 0.28, base * 0.22

    bar_w = max(2.5, base * 0.055) if style.accent else 0.0
    bar_gap = base * 0.30 if style.accent else 0.0
    left_extra = (bar_w + bar_gap) if style.accent else 0.0

    right = pad_x + left_extra + content_w
    y = pad_y
    out: list[Item] = []
    for items, (height, ascent) in zip(rows, row_metrics):
        x = right
        for item in items:
            if item.kind in RICH_KINDS:
                import richwidgets
                rw, _ = richwidgets.rich_box_size(item.kind, item.size)
                x -= rw
                item.x = x
                item.y = y
            else:
                rect, baseline_offset = item_rect(item, snap, family)
                x -= rect.width()
                item.x = x
                item.y = y + (ascent - baseline_offset)
            out.append(item)
            x -= gap_x
        y += height + row_gap

    layout = Layout(
        w=content_w + pad_x * 2 + left_extra,
        h=content_h + pad_y * 2,
        items=out,
        card=style.card,
        accent=style.accent,
    )
    return layout


def fit_canvas(layout: Layout, snap, family: str, pad: float = 8.0) -> Layout:
    """Grow/shrink the canvas so every item fits with a small margin."""
    if not layout.items:
        return layout
    right = 0.0
    bottom = 0.0
    for item in layout.items:
        rect, _ = item_rect(item, snap, family)
        right = max(right, rect.right())
        bottom = max(bottom, rect.bottom())
    layout.w = max(24.0, right + pad)
    layout.h = max(24.0, bottom + pad)
    return layout
