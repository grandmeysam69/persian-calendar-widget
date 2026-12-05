"""Day reminders engine: persistence, recurrence, smart alerts, proximity spectrum & vector icons."""
from __future__ import annotations

import datetime as _dt
import json
import math
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)

import datasource
import jalali


# --------------------------------------------------------------------------- #
#  Catalogs & Metadata
# --------------------------------------------------------------------------- #
CATEGORIES: tuple[tuple[str, str, str], ...] = (
    ("birthday", "تولد", "#EC4899"),
    ("anniversary", "سالگرد", "#F43F5E"),
    ("installment", "قسط", "#F59E0B"),
    ("monthly", "ماهگرد", "#A855F7"),
    ("medicine", "دارو", "#10B981"),
    ("meeting", "جلسه", "#38BDF8"),
    ("call", "تماس", "#6366F1"),
    ("other", "سایر", "#14B8A6"),
)
CATEGORY_MAP: dict[str, tuple[str, str]] = {cid: (label, col) for cid, label, col in CATEGORIES}

ALERT_OPTIONS: tuple[tuple[int, str], ...] = (
    (0, "در همان لحظه"),
    (10, "۱۰ دقیقه قبل"),
    (20, "۲۰ دقیقه قبل"),
    (30, "۳۰ دقیقه قبل"),
    (60, "۱ ساعت قبل"),
    (120, "۲ ساعت قبل"),
    (1440, "۱ روز قبل"),
    (10080, "۱ هفته قبل"),
)
ALERT_LABEL: dict[int, str] = dict(ALERT_OPTIONS)

RECURRENCE_OPTIONS: tuple[tuple[str, str], ...] = (
    ("none", "بدون تکرار"),
    ("daily", "هر روز"),
    ("weekly", "هر هفته"),
    ("monthly", "هر ماه"),
    ("yearly", "هر سال"),
    ("range", "بازه تاریخی"),
)
RECURRENCE_LABEL: dict[str, str] = dict(RECURRENCE_OPTIONS)

EXTRA_KINDS: tuple[tuple[str, str], ...] = (
    ("note", "توضیحات"),
    ("location", "مکان"),
    ("link", "لینک"),
    ("custom", "مورد دلخواه"),
)
EXTRA_LABEL: dict[str, str] = dict(EXTRA_KINDS)

REMINDER_COLORS: tuple[str, ...] = (
    "#EC4899",
    "#F43F5E",
    "#F59E0B",
    "#A855F7",
    "#10B981",
    "#38BDF8",
    "#6366F1",
    "#14B8A6",
)


def category_info(cat_id: str) -> tuple[str, str]:
    return CATEGORY_MAP.get(cat_id, ("سایر", "#14B8A6"))


def reminders_path() -> Path:
    return datasource.APP_DIR / "reminders.json"


# --------------------------------------------------------------------------- #
#  Model
# --------------------------------------------------------------------------- #
@dataclass
class Reminder:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    title: str = ""
    category: str = "other"
    jy: int = 1405
    jm: int = 1
    jd: int = 1
    hour: int = 9
    minute: int = 0
    alert_minutes: int = 0
    recurrence: str = "none"          # none | daily | weekly | monthly | yearly | range
    range_end_jy: int = 0
    range_end_jm: int = 0
    range_end_jd: int = 0
    range_step_days: int = 1
    color: str = "#14B8A6"
    extras: list[dict[str, str]] = field(default_factory=list)
    completed: bool = False
    deleted: bool = False
    archived_at: float = 0.0
    fired_keys: list[str] = field(default_factory=list)
    snooze_until: float = 0.0          # epoch seconds when snoozed
    created_at: float = 0.0

    def target_date(self) -> _dt.date:
        jy = max(1300, min(1500, int(self.jy or 1405)))
        jm = max(1, min(12, int(self.jm or 1)))
        jd = max(1, min(jalali.month_length(jy, jm), int(self.jd or 1)))
        gy, gm, gd = jalali.jalali_to_gregorian(jy, jm, jd)
        return _dt.date(gy, gm, gd)

    def target_datetime(self) -> _dt.datetime:
        d = self.target_date()
        hr = max(0, min(23, int(self.hour or 0)))
        mn = max(0, min(59, int(self.minute or 0)))
        return _dt.datetime(d.year, d.month, d.day, hr, mn)

    def range_end_date(self) -> _dt.date | None:
        if int(self.range_end_jy or 0) > 0 and int(self.range_end_jm or 0) > 0 and int(self.range_end_jd or 0) > 0:
            jy = max(1300, min(1500, int(self.range_end_jy)))
            jm = max(1, min(12, int(self.range_end_jm)))
            jd = max(1, min(jalali.month_length(jy, jm), int(self.range_end_jd)))
            gy, gm, gd = jalali.jalali_to_gregorian(jy, jm, jd)
            return _dt.date(gy, gm, gd)
        return None

    def to_json(self) -> dict:
        return asdict(self)

    @classmethod
    def from_json(cls, raw: dict) -> "Reminder":
        known = set(cls.__dataclass_fields__)  # type: ignore[attr-defined]
        clean = {k: v for k, v in (raw if isinstance(raw, dict) else {}).items() if k in known}
        def _int(k: str, dflt: int, lo: int, hi: int) -> None:
            if k in clean:
                try:
                    clean[k] = max(lo, min(hi, int(clean[k])))
                except Exception:
                    clean[k] = dflt
        _int("jy", 1405, 1300, 1500)
        _int("jm", 1, 1, 12)
        _int("jd", 1, 1, 31)
        _int("hour", 9, 0, 23)
        _int("minute", 0, 0, 59)
        _int("alert_minutes", 0, 0, 10080)
        _int("range_step_days", 1, 1, 3650)
        if "title" in clean and clean["title"] is None:
            clean["title"] = ""
        if "color" in clean and (not isinstance(clean["color"], str) or not QColor(clean["color"]).isValid()):
            clean["color"] = category_info(str(clean.get("category", "other")))[1]
        if "extras" in clean and not isinstance(clean["extras"], list):
            clean["extras"] = []
        if "fired_keys" in clean and not isinstance(clean["fired_keys"], list):
            clean["fired_keys"] = []
        return cls(**clean)


# --------------------------------------------------------------------------- #
#  Persistence
# --------------------------------------------------------------------------- #
def load_reminders(path: Path | None = None) -> list[Reminder]:
    target = path or reminders_path()
    try:
        if not target.exists():
            return []
        raw = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            return []
        out: list[Reminder] = []
        for item in raw:
            if isinstance(item, dict) and str(item.get("title") or "").strip():
                try:
                    out.append(Reminder.from_json(item))
                except Exception:
                    continue
        return out
    except Exception:
        return []


def save_reminders(items: list[Reminder], path: Path | None = None) -> None:
    target = path or reminders_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = [r.to_json() for r in items]
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


# --------------------------------------------------------------------------- #
#  Smart Temporal Validation
# --------------------------------------------------------------------------- #
def is_alert_offset_valid(
    jy: int,
    jm: int,
    jd: int,
    hour: int,
    minute: int,
    offset_minutes: int,
    now: _dt.datetime | None = None,
) -> bool:
    """Return True only if (target_datetime - offset_minutes) is strictly in the future."""
    cur = now or _dt.datetime.now()
    try:
        max_d = jalali.month_length(int(jy), int(jm))
        safe_d = max(1, min(int(jd), max_d))
        gy, gm, gd = jalali.jalali_to_gregorian(int(jy), int(jm), safe_d)
        target = _dt.datetime(gy, gm, gd, int(hour), int(minute))
    except Exception:
        return False
    if target <= cur:
        return False
    trigger = target - _dt.timedelta(minutes=max(0, int(offset_minutes)))
    return trigger > cur


def valid_alert_options(
    jy: int,
    jm: int,
    jd: int,
    hour: int,
    minute: int,
    now: _dt.datetime | None = None,
) -> list[tuple[int, str, bool]]:
    """Return [(minutes, label, enabled)] validated against current local time."""
    cur = now or _dt.datetime.now()
    return [
        (mins, lbl, is_alert_offset_valid(jy, jm, jd, hour, minute, mins, now=cur))
        for mins, lbl in ALERT_OPTIONS
    ]


def best_valid_alert_offset(
    jy: int,
    jm: int,
    jd: int,
    hour: int,
    minute: int,
    preferred: int,
    now: _dt.datetime | None = None,
) -> int:
    cur = now or _dt.datetime.now()
    if is_alert_offset_valid(jy, jm, jd, hour, minute, preferred, now=cur):
        return preferred
    # Fall back smoothly: prefer largest smaller valid offset, else 0
    for mins, _lbl in reversed(ALERT_OPTIONS):
        if mins <= preferred and is_alert_offset_valid(jy, jm, jd, hour, minute, mins, now=cur):
            return mins
    for mins, _lbl in ALERT_OPTIONS:
        if is_alert_offset_valid(jy, jm, jd, hour, minute, mins, now=cur):
            return mins
    return 0


# --------------------------------------------------------------------------- #
#  Smart Daily Prayer / Azan Alerts
# --------------------------------------------------------------------------- #
PRAYER_LABELS: dict[str, str] = {
    "fajr": "اذان صبح",
    "sunrise": "طلوع آفتاب",
    "dhuhr": "اذان ظهر",
    "sunset": "غروب آفتاب",
    "maghrib": "اذان مغرب",
    "midnight": "نیمه‌شب شرعی",
}

PRAYER_ALERT_OPTIONS: tuple[tuple[int, str], ...] = (
    (0, "در همان لحظه"),
    (5, "\u200f۵ دقیقه قبل"),
    (10, "\u200f۱۰ دقیقه قبل"),
    (15, "\u200f۱۵ دقیقه قبل"),
    (30, "\u200f۳۰ دقیقه قبل"),
)


def _parse_hhmm(raw: str) -> tuple[int, int] | None:
    txt = str(raw or "").strip()
    if ":" not in txt:
        return None
    parts = txt.split(":", 1)
    try:
        hr = int("".join(ch for ch in parts[0] if ch.isdigit())[:2])
        mn = int("".join(ch for ch in parts[1] if ch.isdigit())[:2])
    except Exception:
        return None
    if 0 <= hr <= 23 and 0 <= mn <= 59:
        return hr, mn
    return None


def prayer_occurrence_today(
    snap, prayer_key: str, now: _dt.datetime | None = None
) -> _dt.datetime | None:
    """Return today's datetime for *prayer_key* from live snapshot prayer times."""
    prayers = getattr(snap, "prayers", {}) or {}
    parsed = _parse_hhmm(prayers.get(prayer_key, ""))
    if parsed is None:
        return None
    cur = now or _dt.datetime.now()
    hr, mn = parsed
    return _dt.datetime(cur.year, cur.month, cur.day, hr, mn)


def due_prayer_alerts(
    snap,
    enabled_map: dict[str, bool] | None,
    alert_minutes: int = 0,
    fired_map: dict[str, str] | None = None,
    now: _dt.datetime | None = None,
) -> list[tuple[str, str, _dt.datetime, str, str]]:
    """Evaluate smart daily prayer alerts that follow the city's shifting prayer times.

    Returns ``[(prayer_key, label_fa, occ_dt, fire_token, alert_kind)]``.
    """
    if not isinstance(enabled_map, dict):
        return []
    cur = now or _dt.datetime.now()
    lead_min = max(0, min(60, int(alert_minutes or 0)))
    fired = fired_map if isinstance(fired_map, dict) else {}
    hits: list[tuple[str, str, _dt.datetime, str, str]] = []
    for pkey, plabel in PRAYER_LABELS.items():
        if not enabled_map.get(pkey):
            continue
        occ = prayer_occurrence_today(snap, pkey, now=cur)
        if occ is None:
            continue
        trigger_dt = occ - _dt.timedelta(minutes=lead_min)
        elapsed = (cur - trigger_dt).total_seconds()
        token = f"{cur.date().isoformat()}@{occ.hour:02d}:{occ.minute:02d}:{lead_min}"
        if fired.get(pkey) == token:
            continue
        if 0.0 <= elapsed <= 30 * 60:
            kind = "pre" if lead_min > 0 and cur < occ else "due"
            hits.append((pkey, plabel, occ, token, kind))
    return hits


# --------------------------------------------------------------------------- #
#  Recurrence & Occurrence Resolver
# --------------------------------------------------------------------------- #
def matches_jalali_day(rem: Reminder, jy: int, jm: int, jd: int) -> bool:
    """Return True if *rem* falls on Jalali day (jy, jm, jd)."""
    try:
        gy, gm, gd = jalali.jalali_to_gregorian(jy, jm, jd)
        day_d = _dt.date(gy, gm, gd)
        start_d = rem.target_date()
    except Exception:
        return False
    if day_d < start_d:
        return False

    rec = rem.recurrence or "none"
    if rec == "none":
        return (jy, jm, jd) == (rem.jy, rem.jm, rem.jd)
    if rec == "daily":
        return True
    if rec == "weekly":
        return (day_d - start_d).days % 7 == 0
    if rec == "monthly":
        expected_d = min(rem.jd, jalali.month_length(jy, jm))
        return jd == expected_d
    if rec == "yearly":
        expected_d = min(rem.jd, jalali.month_length(jy, rem.jm))
        return jm == rem.jm and jd == expected_d
    if rec == "range":
        end_d = rem.range_end_date()
        if end_d is not None and day_d > end_d:
            return False
        step = max(1, int(rem.range_step_days or 1))
        return (day_d - start_d).days % step == 0
    return (jy, jm, jd) == (rem.jy, rem.jm, rem.jd)


def reminders_for_jalali_day(
    items: list[Reminder], jy: int, jm: int, jd: int, include_completed: bool = True
) -> list[Reminder]:
    matched = [
        r for r in items
        if not getattr(r, "deleted", False)
        and (include_completed or not r.completed)
        and matches_jalali_day(r, jy, jm, jd)
    ]
    matched.sort(key=lambda r: (r.completed, int(r.hour), int(r.minute), r.title))
    return matched


def archived_reminders(items: list[Reminder], limit: int = 50) -> list[Reminder]:
    """Return completed or soft-deleted reminders sorted newest-first for the Archive view."""
    rows = [
        r for r in (items or [])
        if r is not None and (getattr(r, "completed", False) or getattr(r, "deleted", False))
    ]
    rows.sort(
        key=lambda r: (
            float(getattr(r, "archived_at", 0.0) or 0.0),
            float(getattr(r, "created_at", 0.0) or 0.0),
        ),
        reverse=True,
    )
    return rows[:limit]


def reminders_in_jalali_month(
    items: list[Reminder], jy: int, jm: int, include_completed: bool = False
) -> dict[int, list[Reminder]]:
    out: dict[int, list[Reminder]] = {}
    mlen = jalali.month_length(jy, jm)
    for d in range(1, mlen + 1):
        day_list = reminders_for_jalali_day(items, jy, jm, d, include_completed=include_completed)
        if day_list:
            out[d] = day_list
    return out


def next_occurrence(rem: Reminder, now: _dt.datetime | None = None) -> _dt.datetime | None:
    """Compute the next relevant occurrence datetime (>= start of today or next active slot)."""
    if rem.completed or getattr(rem, "deleted", False):
        return None
    cur = now or _dt.datetime.now()
    rec = rem.recurrence or "none"
    try:
        start_dt = rem.target_datetime()
    except Exception:
        return None

    if rec == "none":
        return start_dt

    # For recurring reminders, find earliest occurrence >= cur - 15 minutes (keeps active trigger visible briefly)
    grace = cur - _dt.timedelta(minutes=15)
    if start_dt >= grace:
        return start_dt

    today_jy, today_jm, today_jd = jalali.gregorian_to_jalali(cur.year, cur.month, cur.day)
    if rec == "daily":
        cand = _dt.datetime(cur.year, cur.month, cur.day, rem.hour, rem.minute)
        if cand < grace:
            cand += _dt.timedelta(days=1)
        return cand

    if rec == "weekly":
        delta_days = (cur.date() - start_dt.date()).days
        weeks = max(0, delta_days // 7)
        cand = start_dt + _dt.timedelta(weeks=weeks)
        while cand < grace:
            cand += _dt.timedelta(days=7)
        return cand

    if rec == "monthly":
        jy, jm = today_jy, today_jm
        for _ in range(24):
            d = min(rem.jd, jalali.month_length(jy, jm))
            gy, gm, gd = jalali.jalali_to_gregorian(jy, jm, d)
            cand = _dt.datetime(gy, gm, gd, rem.hour, rem.minute)
            if cand >= grace and cand >= start_dt:
                return cand
            jm += 1
            if jm > 12:
                jm = 1
                jy += 1
        return None

    if rec == "yearly":
        jy = max(rem.jy, today_jy)
        for _ in range(5):
            d = min(rem.jd, jalali.month_length(jy, rem.jm))
            gy, gm, gd = jalali.jalali_to_gregorian(jy, rem.jm, d)
            cand = _dt.datetime(gy, gm, gd, rem.hour, rem.minute)
            if cand >= grace and cand >= start_dt:
                return cand
            jy += 1
        return None

    if rec == "range":
        end_d = rem.range_end_date()
        step = max(1, int(rem.range_step_days or 1))
        delta_days = (cur.date() - start_dt.date()).days
        steps = max(0, delta_days // step)
        cand = start_dt + _dt.timedelta(days=steps * step)
        while cand < grace:
            cand += _dt.timedelta(days=step)
        if end_d is not None and cand.date() > end_d:
            # Return last day if still ongoing today within grace, else finished
            return None
        return cand

    return start_dt


def upcoming_reminders(
    items: list[Reminder], now: _dt.datetime | None = None, limit: int = 8
) -> list[tuple[Reminder, _dt.datetime]]:
    """Return active upcoming [(Reminder, next_occ_dt)] sorted soonest-first."""
    cur = now or _dt.datetime.now()
    cutoff_past = cur - _dt.timedelta(hours=12)
    rows: list[tuple[Reminder, _dt.datetime]] = []
    for rem in (items or []):
        if rem is None or getattr(rem, "completed", False) or getattr(rem, "deleted", False):
            continue
        occ = next_occurrence(rem, now=cur)
        if occ is None:
            continue
        if rem.recurrence == "none" and occ < cutoff_past:
            continue
        rows.append((rem, occ))
    rows.sort(key=lambda pair: pair[1])
    return rows[:limit]


# --------------------------------------------------------------------------- #
#  Alert Scheduler Logic
# --------------------------------------------------------------------------- #
def due_alerts(
    items: list[Reminder], now: _dt.datetime | None = None
) -> list[tuple[Reminder, _dt.datetime, str, str]]:
    """Return [(Reminder, occ_dt, fire_key, kind)] where kind is 'pre' or 'due'."""
    cur = now or _dt.datetime.now()
    cur_ts = cur.timestamp()
    out: list[tuple[Reminder, _dt.datetime, str, str]] = []

    for rem in (items or []):
        if rem is None or getattr(rem, "completed", False) or getattr(rem, "deleted", False):
            continue
        fired = set(rem.fired_keys or [])
        # 1) Active snooze
        if rem.snooze_until > 0:
            if cur_ts >= rem.snooze_until:
                occ = next_occurrence(rem, now=cur) or rem.target_datetime()
                out.append((rem, occ, f"snooze:{int(rem.snooze_until)}", "due"))
            continue

        occ = next_occurrence(rem, now=cur)
        if occ is None:
            continue
        base_key = occ.strftime("%Y-%m-%dT%H:%M")
        offset = max(0, int(rem.alert_minutes or 0))
        if offset > 0:
            trigger = occ - _dt.timedelta(minutes=offset)
            pre_key = f"pre:{base_key}"
            if pre_key not in fired and trigger <= cur < occ - _dt.timedelta(seconds=30):
                out.append((rem, occ, pre_key, "pre"))

        due_key = f"due:{base_key}"
        if due_key not in fired and base_key not in fired:
            if occ <= cur <= occ + _dt.timedelta(hours=3):
                out.append((rem, occ, due_key, "due"))
    return out


def mark_fired(rem: Reminder, fire_key: str) -> None:
    if fire_key.startswith("snooze:"):
        rem.snooze_until = 0.0
    elif fire_key not in rem.fired_keys:
        rem.fired_keys.append(fire_key)
        if len(rem.fired_keys) > 30:
            rem.fired_keys = rem.fired_keys[-20:]
    if (rem.recurrence or "none") == "none" and int(rem.alert_minutes or 0) == 0:
        # Leave uncompleted until user clicks Done or naturally ages out
        pass


# --------------------------------------------------------------------------- #
#  Chromatic Proximity Countdown (Visual Color Morphing — No Raw Timer Clutter)
# --------------------------------------------------------------------------- #
def _lerp_color(a: QColor, b: QColor, t: float) -> QColor:
    u = max(0.0, min(1.0, float(t)))
    return QColor(
        int(round(a.red() + (b.red() - a.red()) * u)),
        int(round(a.green() + (b.green() - a.green()) * u)),
        int(round(a.blue() + (b.blue() - a.blue()) * u)),
        int(round(a.alpha() + (b.alpha() - a.alpha()) * u)),
    )


def _boost_vibrance(
    c: QColor, min_sat: int = 225, l_min: int = 122, l_max: int = 176
) -> QColor:
    """Push HSL chroma into a jewel-bright band without blowing out contrast."""
    h, s, l, a = c.getHsl()
    if h < 0:
        return QColor(c)
    s2 = min(255, max(min_sat, int(round(s * 1.24))))
    l2 = max(l_min, min(l_max, l))
    out = QColor()
    out.setHsl(h, s2, l2, a)
    return out


def proximity_metrics(
    rem: Reminder, occ: _dt.datetime, now: _dt.datetime | None = None
) -> tuple[float, QColor, QColor, str, bool]:
    """Compute non-numeric visual proximity state for *rem* at *occ*.

    Returns ``(closeness [0..1], primary_col, glow_col, stage_fa, urgent_pulse)``.
    As remaining time approaches zero, *closeness* rises continuously toward 1.0 and
    color morphs across high-vibrance aqua -> sky -> amber-gold -> coral -> neon crimson.
    """
    cur = now or _dt.datetime.now()
    sec = (occ - cur).total_seconds()
    base = QColor(rem.color or category_info(rem.category)[1])
    if not base.isValid():
        base = QColor(category_info(rem.category)[1])
    base = _boost_vibrance(base, min_sat=215, l_min=118, l_max=172)

    if sec <= 0:
        return 1.0, QColor("#FF175E"), QColor("#FF6B9D"), "زمان یادآور رسید", True

    # Smooth logarithmic/piecewise closeness mapping across [14 days -> 0 sec]
    if sec >= 14 * 86400:
        closeness = 0.08
    elif sec >= 7 * 86400:
        closeness = 0.08 + 0.14 * (14 * 86400 - sec) / (7 * 86400)
    elif sec >= 3 * 86400:
        closeness = 0.22 + 0.18 * (7 * 86400 - sec) / (4 * 86400)
    elif sec >= 86400:
        closeness = 0.40 + 0.22 * (3 * 86400 - sec) / (2 * 86400)
    elif sec >= 3 * 3600:
        closeness = 0.62 + 0.18 * (86400 - sec) / (21 * 3600)
    elif sec >= 1800:
        closeness = 0.80 + 0.13 * (3 * 3600 - sec) / (2.5 * 3600)
    else:
        closeness = 0.93 + 0.07 * (1800 - sec) / 1800

    # High-vibrance spectrum stops: saturated base/emerald -> electric sky -> marigold -> coral -> neon rose
    c_far = _lerp_color(base, QColor("#06E5B5"), 0.34)
    c_mid = QColor("#00D2FF")
    c_warm = QColor("#FF9F0A")
    c_near = QColor("#FF4D6D")
    c_now = QColor("#FF175E")

    if closeness < 0.35:
        t = closeness / 0.35
        col = _lerp_color(c_far, c_mid, t)
    elif closeness < 0.65:
        t = (closeness - 0.35) / 0.30
        col = _lerp_color(c_mid, c_warm, t)
    elif closeness < 0.88:
        t = (closeness - 0.65) / 0.23
        col = _lerp_color(c_warm, c_near, t)
    else:
        t = (closeness - 0.88) / 0.12
        col = _lerp_color(c_near, c_now, t)

    col = _boost_vibrance(col, min_sat=232, l_min=126, l_max=172)
    glow = _boost_vibrance(_lerp_color(col, QColor("#FFFFFF"), 0.14), min_sat=238, l_min=152, l_max=204)
    if sec <= 1800:
        stage = "بسیار نزدیک"
        pulse = True
    elif sec <= 3 * 3600:
        stage = "تا ساعاتی دیگر"
        pulse = False
    elif occ.date() == cur.date():
        stage = "امروز"
        pulse = False
    elif occ.date() == cur.date() + _dt.timedelta(days=1):
        stage = "فردا"
        pulse = False
    elif sec <= 7 * 86400:
        stage = "همین هفته"
        pulse = False
    else:
        stage = "پیشِ رو"
        pulse = False

    return closeness, col, glow, stage, pulse


def format_occ_persian(occ: _dt.datetime, now: _dt.datetime | None = None) -> str:
    cur = now or _dt.datetime.now()
    jy, jm, jd = jalali.gregorian_to_jalali(occ.year, occ.month, occ.day)
    clock = f"{jalali.fa_num(occ.hour, 2)}:{jalali.fa_num(occ.minute, 2)}"
    if occ.date() == cur.date():
        return f"\u200fامروز · \u200e{clock}\u200f"
    if occ.date() == cur.date() + _dt.timedelta(days=1):
        return f"\u200fفردا · \u200e{clock}\u200f"
    return f"\u200f{jalali.fa_num(jd)} {jalali.MONTHS[jm - 1]} · \u200e{clock}\u200f"


# --------------------------------------------------------------------------- #
#  Shared Vector Category Icon Painter
# --------------------------------------------------------------------------- #
def paint_category_icon(
    p: QPainter,
    rect: QRectF,
    cat_id: str,
    color: QColor | str,
    with_badge: bool = True,
) -> None:
    """Draw a sharp vector category icon inside *rect* (reused across UI & widgets)."""
    p.save()
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    c = QColor(color) if isinstance(color, str) else QColor(color)
    s = min(rect.width(), rect.height())
    cx, cy = rect.center().x(), rect.center().y()

    if with_badge:
        rad = s * 0.46
        bg = QLinearGradient(rect.topLeft(), rect.bottomRight())
        c_top = QColor(c)
        c_top.setAlpha(68)
        c_bot = QColor(c)
        c_bot.setAlpha(28)
        bg.setColorAt(0.0, c_top)
        bg.setColorAt(1.0, c_bot)
        p.setPen(QPen(QColor(c.red(), c.green(), c.blue(), 170), max(1.0, s * 0.045)))
        p.setBrush(bg)
        p.drawEllipse(QPointF(cx, cy), rad, rad)
        fg = QColor("#FFFFFF") if c.lightness() < 175 else QColor("#0F172A")
        fg = _lerp_color(c, QColor("#FFFFFF"), 0.58)
    else:
        fg = c

    u = s * (0.31 if with_badge else 0.42)
    stroke = max(1.3, s * 0.068)
    pen = QPen(fg, stroke, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if cat_id == "birthday":
        # Cake base + frosting + candle flame
        p.drawRoundedRect(QRectF(cx - u * 0.72, cy - u * 0.12, u * 1.44, u * 0.82), u * 0.18, u * 0.18)
        p.drawLine(QPointF(cx - u * 0.72, cy + u * 0.25), QPointF(cx + u * 0.72, cy + u * 0.25))
        p.drawLine(QPointF(cx, cy - u * 0.12), QPointF(cx, cy - u * 0.48))
        p.setBrush(QColor("#FDE047"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy - u * 0.70), u * 0.16, u * 0.22)
    elif cat_id == "anniversary":
        # Interlocked rings
        p.drawEllipse(QPointF(cx - u * 0.28, cy + u * 0.08), u * 0.44, u * 0.44)
        p.drawEllipse(QPointF(cx + u * 0.28, cy + u * 0.08), u * 0.44, u * 0.44)
        p.setBrush(fg)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy - u * 0.56), u * 0.12, u * 0.12)
    elif cat_id == "installment":
        # Stacked coin / card badge
        p.drawRoundedRect(QRectF(cx - u * 0.76, cy - u * 0.48, u * 1.52, u * 0.96), u * 0.22, u * 0.22)
        p.drawLine(QPointF(cx - u * 0.76, cy - u * 0.12), QPointF(cx + u * 0.76, cy - u * 0.12))
        p.drawLine(QPointF(cx + u * 0.18, cy + u * 0.22), QPointF(cx + u * 0.48, cy + u * 0.22))
    elif cat_id == "monthly":
        # Crescent moon + star spark
        moon = QPainterPath()
        moon.addEllipse(QPointF(cx - u * 0.05, cy), u * 0.68, u * 0.68)
        cut = QPainterPath()
        cut.addEllipse(QPointF(cx + u * 0.28, cy - u * 0.18), u * 0.58, u * 0.58)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fg)
        p.drawPath(moon.subtracted(cut))
        p.drawEllipse(QPointF(cx + u * 0.48, cy - u * 0.36), u * 0.14, u * 0.14)
    elif cat_id == "medicine":
        # Pill capsule
        p.save()
        p.translate(cx, cy)
        p.rotate(-35)
        p.drawRoundedRect(QRectF(-u * 0.72, -u * 0.34, u * 1.44, u * 0.68), u * 0.34, u * 0.34)
        p.drawLine(QPointF(0.0, -u * 0.34), QPointF(0.0, u * 0.34))
        p.restore()
    elif cat_id == "meeting":
        # Two silhouettes
        p.drawEllipse(QPointF(cx - u * 0.24, cy - u * 0.36), u * 0.26, u * 0.26)
        arc1 = QPainterPath()
        arc1.moveTo(cx - u * 0.70, cy + u * 0.62)
        arc1.quadTo(QPointF(cx - u * 0.24, cy + u * 0.05), QPointF(cx + u * 0.22, cy + u * 0.62))
        p.drawPath(arc1)
        p.drawEllipse(QPointF(cx + u * 0.38, cy - u * 0.26), u * 0.20, u * 0.20)
        arc2 = QPainterPath()
        arc2.moveTo(cx + u * 0.14, cy + u * 0.60)
        arc2.quadTo(QPointF(cx + u * 0.46, cy + u * 0.16), QPointF(cx + u * 0.74, cy + u * 0.60))
        p.drawPath(arc2)
    elif cat_id == "call":
        # Handset arc
        hand = QPainterPath()
        hand.moveTo(cx - u * 0.48, cy - u * 0.48)
        hand.quadTo(QPointF(cx - u * 0.62, cy + u * 0.42), QPointF(cx + u * 0.48, cy + u * 0.56))
        p.drawPath(hand)
        p.drawArc(QRectF(cx - u * 0.10, cy - u * 0.56, u * 0.66, u * 0.66), 0, 90 * 16)
    else:
        # Crisp bell
        bell = QPainterPath()
        bell.moveTo(cx - u * 0.54, cy + u * 0.36)
        bell.lineTo(cx - u * 0.42, cy - u * 0.18)
        bell.quadTo(QPointF(cx, cy - u * 0.80), QPointF(cx + u * 0.42, cy - u * 0.18))
        bell.lineTo(cx + u * 0.54, cy + u * 0.36)
        bell.closeSubpath()
        p.drawPath(bell)
        p.drawEllipse(QPointF(cx, cy + u * 0.54), u * 0.13, u * 0.13)

    p.restore()


def _draw_heart(p: QPainter, cx: float, cy: float, size: float) -> None:
    path = QPainterPath()
    path.moveTo(cx, cy + size * 0.42)
    path.cubicTo(
        QPointF(cx - size * 0.95, cy - size * 0.05),
        QPointF(cx - size * 0.52, cy - size * 0.72),
        QPointF(cx, cy - size * 0.24),
    )
    path.cubicTo(
        QPointF(cx + size * 0.52, cy - size * 0.72),
        QPointF(cx + size * 0.95, cy - size * 0.05),
        QPointF(cx, cy + size * 0.42),
    )
    p.drawPath(path)


def _draw_star4(p: QPainter, cx: float, cy: float, r_outer: float) -> None:
    r_in = r_outer * 0.36
    pts = []
    for i in range(8):
        ang = i * (math.pi / 4.0)
        rad = r_outer if i % 2 == 0 else r_in
        pts.append(QPointF(cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    p.drawPolygon(QPolygonF(pts))


def paint_category_backdrop(
    p: QPainter,
    rect: QRectF,
    cat_id: str,
    color: QColor | str,
    closeness: float = 0.5,
    phase: float = 0.0,
    animated: bool = True,
    corner_r: float = 12.0,
) -> None:
    """Paint a distinct, category-specific atmospheric vector motif clipped inside *rect*."""
    c = QColor(color) if isinstance(color, str) else QColor(color)
    ph = phase if animated else 0.0
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    clip = QPainterPath()
    clip.addRoundedRect(rect, corner_r, corner_r)
    p.setClipPath(clip)

    w, h = rect.width(), rect.height()
    lx = rect.left()
    ty = rect.top()
    # Focus secondary artwork on left/bottom-left so RTL title on right stays 100% legible
    ax = lx + w * 0.22
    ay = ty + h * 0.56

    if cat_id == "birthday":
        # Festive floating balloons + twinkling confetti stars
        confetti_cols = (c, QColor("#FDE047"), QColor("#38BDF8"), QColor("#F472B6"))
        for idx_b, (rx, ry, br, col_i) in enumerate((
            (0.11, 0.34, 0.11, 0), (0.19, 0.24, 0.09, 1), (0.07, 0.52, 0.075, 2)
        )):
            bob = math.sin(ph * 1.9 + idx_b * 1.4) * (h * 0.03) if animated else 0.0
            bx, by = lx + w * rx, ty + h * ry + bob
            rad = min(w, h) * br
            bc = QColor(confetti_cols[col_i])
            bc.setAlpha(46)
            p.setPen(QPen(QColor(bc.red(), bc.green(), bc.blue(), 82), 1.0))
            p.setBrush(bc)
            p.drawEllipse(QPointF(bx, by), rad * 0.85, rad)
            p.setPen(QPen(QColor(255, 255, 255, 42), 0.9))
            p.drawLine(QPointF(bx, by + rad), QPointF(bx + rad * 0.18, by + rad * 2.1))
        for idx_s, (sx, sy, sr) in enumerate((
            (0.28, 0.22, 4.5), (0.14, 0.68, 3.6), (0.34, 0.72, 3.2), (0.05, 0.20, 3.5)
        )):
            p.setPen(Qt.PenStyle.NoPen)
            sc = QColor(confetti_cols[idx_s % len(confetti_cols)])
            sc.setAlpha(int(85 + 45 * math.sin(ph * 2.6 + idx_s)) if animated else 105)
            p.setBrush(sc)
            _draw_star4(p, lx + w * sx, ty + h * sy, sr * (h / 110.0 + 0.35))

    elif cat_id == "anniversary":
        # Twin translucent floating hearts + romantic silk orbital ribbons
        for i_arc in range(2):
            arc_pen = QPen(QColor(c.red(), c.green(), c.blue(), 46 - i_arc * 16), 1.4)
            p.setPen(arc_pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(lx - w * 0.15, ty + h * (0.1 + i_arc * 0.14), w * 0.68, h * 0.95), -20 * 16, 130 * 16)
        hc1 = QColor(c)
        hc1.setAlpha(42)
        p.setPen(QPen(QColor(255, 255, 255, 58), 1.0))
        p.setBrush(hc1)
        _draw_heart(p, lx + w * 0.16, ty + h * 0.44, min(w, h) * 0.22)
        hc2 = QColor("#FDE047")
        hc2.setAlpha(36)
        p.setBrush(hc2)
        _draw_heart(p, lx + w * 0.24, ty + h * 0.56, min(w, h) * 0.14)

    elif cat_id == "medicine":
        # Clean ECG heartbeat waveform across bottom half + subtle medical cross watermark
        cr_x, cr_y = lx + w * 0.13, ty + h * 0.34
        cr_sz = min(w, h) * 0.14
        mc = QColor(c)
        mc.setAlpha(42)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(mc)
        p.drawRoundedRect(QRectF(cr_x - cr_sz * 0.28, cr_y - cr_sz, cr_sz * 0.56, cr_sz * 2.0), 3, 3)
        p.drawRoundedRect(QRectF(cr_x - cr_sz, cr_y - cr_sz * 0.28, cr_sz * 2.0, cr_sz * 0.56), 3, 3)

        ecg_y = ty + h * 0.56
        ecg = QPainterPath()
        ecg.moveTo(lx, ecg_y)
        ecg.lineTo(lx + w * 0.12, ecg_y)
        ecg.lineTo(lx + w * 0.16, ecg_y - h * 0.10)
        ecg.lineTo(lx + w * 0.20, ecg_y + h * 0.18)
        ecg.lineTo(lx + w * 0.25, ecg_y - h * 0.28)
        ecg.lineTo(lx + w * 0.30, ecg_y + h * 0.14)
        ecg.lineTo(lx + w * 0.34, ecg_y)
        ecg.lineTo(lx + w * 0.62, ecg_y)
        ep = QPen(QColor(c.red(), c.green(), c.blue(), 82), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(ep)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(ecg)

    elif cat_id == "installment":
        # Stacked gold/amber coin arcs + fine geometric ledger grid corner watermark
        gp = QPen(QColor(c.red(), c.green(), c.blue(), 26), 1.0)
        p.setPen(gp)
        for gx in range(3):
            xline = lx + w * (0.06 + gx * 0.08)
            p.drawLine(QPointF(xline, ty + h * 0.12), QPointF(xline, ty + h * 0.78))
        for gy in range(3):
            yline = ty + h * (0.20 + gy * 0.18)
            p.drawLine(QPointF(lx + w * 0.03, yline), QPointF(lx + w * 0.32, yline))
        # Stacked coin ellipses
        for ic in range(3):
            cc = QColor(c)
            cc.setAlpha(46 - ic * 10)
            p.setPen(QPen(QColor(255, 255, 255, 55), 1.0))
            p.setBrush(cc)
            p.drawEllipse(QPointF(lx + w * 0.14, ty + h * (0.58 - ic * 0.11)), w * 0.075, h * 0.07)

    elif cat_id == "monthly":
        # Lunar glow + connected constellation stars
        pts = ((0.09, 0.30), (0.19, 0.22), (0.28, 0.36), (0.16, 0.56), (0.27, 0.62))
        p.setPen(QPen(QColor(c.red(), c.green(), c.blue(), 55), 0.9, Qt.PenStyle.DotLine))
        for i in range(len(pts) - 1):
            p.drawLine(
                QPointF(lx + w * pts[i][0], ty + h * pts[i][1]),
                QPointF(lx + w * pts[i + 1][0], ty + h * pts[i + 1][1]),
            )
        p.setPen(Qt.PenStyle.NoPen)
        for idx_p, (px, py) in enumerate(pts):
            sc = QColor(c).lighter(145)
            sc.setAlpha(int(95 + 55 * math.sin(ph * 2.1 + idx_p)) if animated else 120)
            p.setBrush(sc)
            _draw_star4(p, lx + w * px, ty + h * py, 3.8 if idx_p % 2 == 0 else 2.6)

    elif cat_id == "meeting":
        # Clean diagonal glass stripes + agenda timeline ticks
        p.setPen(Qt.PenStyle.NoPen)
        for islice in range(3):
            sc = QColor(c)
            sc.setAlpha(20 + islice * 8)
            p.setBrush(sc)
            ox = lx + w * (0.04 + islice * 0.09)
            poly = QPolygonF([
                QPointF(ox, ty + h),
                QPointF(ox + w * 0.055, ty + h),
                QPointF(ox + w * 0.14, ty),
                QPointF(ox + w * 0.085, ty),
            ])
            p.drawPolygon(poly)

    elif cat_id == "call":
        # Concentric acoustic signal arcs rippling softly outward
        p.setBrush(Qt.BrushStyle.NoBrush)
        for iw in range(1, 4):
            rr = min(w, h) * (0.12 * iw + (0.04 * ((ph * 0.8 + iw * 0.25) % 1.0) if animated else 0.0))
            wc = QColor(c)
            wc.setAlpha(max(18, 92 - iw * 22))
            p.setPen(QPen(wc, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(QRectF(ax - rr, ay - rr, rr * 2.0, rr * 2.0), -35 * 16, 130 * 16)

    else:
        # Aurora prism fan rays
        rg = QRadialGradient(QPointF(lx + w * 0.15, ty + h * 0.35), max(w, h) * 0.45)
        c0 = QColor(c)
        c0.setAlpha(48)
        c1 = QColor(c)
        c1.setAlpha(0)
        rg.setColorAt(0.0, c0)
        rg.setColorAt(1.0, c1)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(rg)
        p.drawRect(rect)

    p.restore()
