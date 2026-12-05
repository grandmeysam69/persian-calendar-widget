"""Small Persian typography fixes applied to occasion titles."""
from __future__ import annotations

import re

MONTHS = (
    "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
    "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
)

_PUNCT = "،؛:؟!"

# a few recurring typos in the upstream dataset
_WORDS = {
    "په له": "پله",
    "په‌له": "پله",
    "برنامه ریزی": "برنامه‌ریزی",
    "خودرو سازی": "خودروسازی",
    "صنعت‌گر": "صنعتگر",
    "بازیگر ی": "بازیگری",
}


def fix(text: str) -> str:
    s = str(text).strip()
    if not s:
        return s

    # no space before punctuation
    s = re.sub(r"\s+([" + _PUNCT + r"])", r"\1", s)
    # exactly one space after punctuation
    s = re.sub(r"([" + _PUNCT + r"])\s*", r"\1 ", s)
    # latin comma between Persian words -> Persian comma
    s = re.sub(r"(?<=[\u0600-\u06FF])\s*,\s*(?=[\u0600-\u06FF])", "، ", s)
    for wrong, right in _WORDS.items():
        s = s.replace(wrong, right)
    # collapse repeats
    s = re.sub(r"[ \t]{2,}", " ", s)
    # "آذر جشن" -> "جشن آذر"
    match = re.fullmatch(r"(" + "|".join(MONTHS) + r")\s+جشن", s)
    if match:
        s = f"جشن {match.group(1)}"

    return s.strip()
