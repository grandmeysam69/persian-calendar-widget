"""Gregorian -> Hijri (tabular Islamic calendar, Kuwaiti algorithm)."""
from __future__ import annotations

import datetime as _dt

HIJRI_MONTHS = [
    "محرم", "صفر", "ربیع‌الاول", "ربیع‌الثانی", "جمادی‌الاول", "جمادی‌الثانی",
    "رجب", "شعبان", "رمضان", "شوال", "ذی‌القعده", "ذی‌الحجه",
]

# Official Iranian crescent-calibrated lunar month start dates (1446-06 .. 1449-10)
# Cross-verified against official Iranian calendar occasions (1403..1406 SH).
_IRAN_HIJRI_STARTS: tuple[tuple[_dt.date, int, int], ...] = (
    (_dt.date(2024, 12, 3), 1446, 6),
    (_dt.date(2025, 1, 2), 1446, 7),
    (_dt.date(2025, 1, 31), 1446, 8),
    (_dt.date(2025, 3, 2), 1446, 9),
    (_dt.date(2025, 3, 31), 1446, 10),
    (_dt.date(2025, 4, 29), 1446, 11),
    (_dt.date(2025, 5, 28), 1446, 12),
    # 1447 AH
    (_dt.date(2025, 6, 27), 1447, 1),
    (_dt.date(2025, 7, 26), 1447, 2),
    (_dt.date(2025, 8, 25), 1447, 3),
    (_dt.date(2025, 9, 24), 1447, 4),
    (_dt.date(2025, 10, 23), 1447, 5),
    (_dt.date(2025, 11, 22), 1447, 6),
    (_dt.date(2025, 12, 22), 1447, 7),
    (_dt.date(2026, 1, 21), 1447, 8),
    (_dt.date(2026, 2, 19), 1447, 9),
    (_dt.date(2026, 3, 21), 1447, 10),
    (_dt.date(2026, 4, 19), 1447, 11),
    (_dt.date(2026, 5, 18), 1447, 12),
    # 1448 AH
    (_dt.date(2026, 6, 16), 1448, 1),
    (_dt.date(2026, 7, 16), 1448, 2),
    (_dt.date(2026, 8, 14), 1448, 3),
    (_dt.date(2026, 9, 13), 1448, 4),
    (_dt.date(2026, 10, 12), 1448, 5),
    (_dt.date(2026, 11, 11), 1448, 6),
    (_dt.date(2026, 12, 11), 1448, 7),
    (_dt.date(2027, 1, 10), 1448, 8),
    (_dt.date(2027, 2, 8), 1448, 9),
    (_dt.date(2027, 3, 10), 1448, 10),
    (_dt.date(2027, 4, 9), 1448, 11),
    (_dt.date(2027, 5, 8), 1448, 12),
    # 1449 AH
    (_dt.date(2027, 6, 7), 1449, 1),
    (_dt.date(2027, 7, 6), 1449, 2),
    (_dt.date(2027, 8, 4), 1449, 3),
    (_dt.date(2027, 9, 3), 1449, 4),
    (_dt.date(2027, 10, 2), 1449, 5),
    (_dt.date(2027, 11, 1), 1449, 6),
    (_dt.date(2027, 11, 30), 1449, 7),
    (_dt.date(2027, 12, 30), 1449, 8),
    (_dt.date(2028, 1, 29), 1449, 9),
    (_dt.date(2028, 2, 27), 1449, 10),
)
_IRAN_END = _dt.date(2028, 3, 27)


def _gregorian_to_jd(gy: int, gm: int, gd: int) -> int:
    a = (14 - gm) // 12
    y = gy + 4800 - a
    m = gm + 12 * a - 3
    return (
        gd
        + (153 * m + 2) // 5
        + 365 * y
        + y // 4
        - y // 100
        + y // 400
        - 32045
    )


def from_gregorian(gy: int, gm: int, gd: int) -> tuple[int, int, int] | None:
    """(year, month, day) in the Hijri calendar, or None if out of range."""
    if (gy, gm, gd) < (622, 7, 16):
        return None

    target = _dt.date(gy, gm, gd)
    if _IRAN_HIJRI_STARTS[0][0] <= target <= _IRAN_END:
        lo, hi = 0, len(_IRAN_HIJRI_STARTS) - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            if _IRAN_HIJRI_STARTS[mid][0] <= target:
                lo = mid + 1
            else:
                hi = mid - 1
        if hi >= 0:
            start_d, iy, im = _IRAN_HIJRI_STARTS[hi]
            day_i = (target - start_d).days + 1
            if 1 <= day_i <= 30:
                return iy, im, day_i

    jd = _gregorian_to_jd(gy, gm, gd)
    l = jd - 1948440 + 10632
    n = (l - 1) // 10631
    l = l - 10631 * n + 354
    j = (
        ((10985 - l) // 5316) * ((50 * l) // 17719)
        + (l // 5670) * ((43 * l) // 15238)
    )
    l = (
        l
        - ((30 - j) // 15) * ((17719 * j) // 50)
        - (j // 16) * ((15238 * j) // 43)
        + 29
    )
    month = (24 * l) // 709
    day = l - (709 * month) // 24
    year = 30 * n + j - 30
    if not (1 <= month <= 12 and 1 <= day <= 30):
        return None
    return year, month, day


def to_fa(year: int, month: int, day: int) -> str:
    """'۹ رجب ۱۴۴۷'"""
    import jalali

    return f"{jalali.fa_num(day)} {HIJRI_MONTHS[month - 1]} {jalali.fa_num(year)}"
