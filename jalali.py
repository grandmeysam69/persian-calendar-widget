"""Jalali (Solar Hijri / Persian) calendar math and Persian text helpers.

Pure standard library - no external dependencies, so the widget still works
with no internet connection.
"""
from __future__ import annotations

import datetime as _dt

# --------------------------------------------------------------------------- #
#  Names
# --------------------------------------------------------------------------- #
MONTHS = [
    "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
    "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
]

WEEKDAYS = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]
WEEKDAYS_SHORT = ["ش", "ی", "د", "س", "چ", "پ", "ج"]

GREG_MONTHS_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                     "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

_FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹"


# --------------------------------------------------------------------------- #
#  Text helpers
# --------------------------------------------------------------------------- #
def fa_digits(value: object) -> str:
    """Convert every ASCII digit in *value* to a Persian digit."""
    return "".join(_FA_DIGITS[int(ch)] if "0" <= ch <= "9" else ch for ch in str(value))


def fa_num(number: int, width: int = 0) -> str:
    """Persian numeral, optionally zero padded (width=2 -> ۰۹)."""
    return fa_digits(str(int(number)).zfill(width))


# --------------------------------------------------------------------------- #
#  Conversion
# --------------------------------------------------------------------------- #
def gregorian_to_jalali(gy: int, gm: int, gd: int) -> tuple[int, int, int]:
    """Gregorian -> Jalali (Behrang Noruzi Niya's jalaali-js algorithm)."""
    g_days = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = (
        355666
        + 365 * gy
        + (gy2 + 3) // 4
        - (gy2 + 99) // 100
        + (gy2 + 399) // 400
        + gd
        + g_days[gm - 1]
    )
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm = 1 + days // 31
        jd = 1 + days % 31
    else:
        jm = 7 + (days - 186) // 30
        jd = 1 + (days - 186) % 30
    return jy, jm, jd


def jalali_to_gregorian(jy: int, jm: int, jd: int) -> tuple[int, int, int]:
    """Jalali -> Gregorian."""
    jy += 1595
    days = (
        -355668
        + 365 * jy
        + (jy // 33) * 8
        + ((jy % 33) + 3) // 4
        + jd
        + (31 * (jm - 1) if jm < 7 else 30 * (jm - 7) + 186)
    )
    gy = 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        days -= 1
        gy += 100 * (days // 36524)
        days %= 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    gd = days + 1
    leap = (gy % 4 == 0 and gy % 100 != 0) or gy % 400 == 0
    sal_a = [0, 31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    gm = 0
    while gm < 13 and gd > sal_a[gm]:
        gd -= sal_a[gm]
        gm += 1
    return gy, gm, gd


def _days_before_year(jy: int) -> int:
    """Days from the algorithm's epoch to 1 Farvardin of *jy* (33-year cycle)."""
    y = jy + 1595
    return 365 * y + (y // 33) * 8 + ((y % 33) + 3) // 4


def is_leap_jalali(jy: int) -> bool:
    """True when the Jalali year has 366 days.

    Uses exactly the same arithmetic as ``jalali_to_gregorian`` so month
    lengths, the month grid and date conversion never disagree.
    """
    return _days_before_year(jy + 1) - _days_before_year(jy) == 366


def month_length(jy: int, jm: int) -> int:
    if jm <= 6:
        return 31
    if jm <= 11:
        return 30
    return 30 if is_leap_jalali(jy) else 29


# --------------------------------------------------------------------------- #
#  Today / weekday
# --------------------------------------------------------------------------- #
def today_jalali(day: _dt.date | None = None) -> tuple[int, int, int]:
    d = day or _dt.date.today()
    return gregorian_to_jalali(d.year, d.month, d.day)


def weekday_index(jy: int, jm: int, jd: int) -> int:
    """0 = Saturday ... 6 = Friday (Persian week starts on Saturday)."""
    gy, gm, gd = jalali_to_gregorian(jy, jm, jd)
    return (_dt.date(gy, gm, gd).weekday() + 2) % 7


def is_friday(jy: int, jm: int, jd: int) -> bool:
    return weekday_index(jy, jm, jd) == 6


def jalali_ordinal(jy: int, jm: int, jd: int) -> int:
    """Days elapsed since 1/1/1 of the Jalali calendar (useful for grid math)."""
    return _dt.date(*jalali_to_gregorian(jy, jm, jd)).toordinal()


def month_grid(jy: int, jm: int) -> list[list[int | None]]:
    """Calendar matrix for a Jalali month, weeks starting on Saturday."""
    first = weekday_index(jy, jm, 1)
    total = month_length(jy, jm)
    cells: list[int | None] = [None] * first + list(range(1, total + 1))
    while len(cells) % 7:
        cells.append(None)
    return [cells[i:i + 7] for i in range(0, len(cells), 7)]


def persian_date_text(jy: int, jm: int, jd: int) -> str:
    return f"{WEEKDAYS[weekday_index(jy, jm, jd)]} {fa_num(jd)} {MONTHS[jm - 1]} {fa_num(jy)}"
