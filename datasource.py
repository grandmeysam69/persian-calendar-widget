"""Calendar data: Jalali date, official occasions, prayer times, world days.

Several independent online sources are queried in parallel and merged into one
result, so the user never has to pick a source:

    time.ir          official Iranian occasions + holiday flags (primary)
    holidayapi.ir    same data as clean JSON (secondary / fallback)
    aladhan.com      prayer times + sunrise / sunset for the chosen city
    Wikipedia feed   international & "fun" world days (filtered)

The Jalali date itself is always computed locally, so the widget never breaks
without a connection.  Everything is cached in
%APPDATA%\\PersianCalendarWidget\\cache.json.
"""
from __future__ import annotations

import html as _html
import http.client
import json
import math as _math
import os
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from functools import lru_cache

import datetime as _dt

import jalali
import worlddays

APP_DIR = Path(os.getenv("APPDATA", Path.home())) / "PersianCalendarWidget"
CACHE_FILE = APP_DIR / "cache.json"
PRAYER_BACKUP_FILE = APP_DIR / "prayer_times.json"

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

# Wikimedia requires a descriptive agent (a browser string gets a 429)
WIKI_UA = "PersianCalendarWidget/1.1 (Windows desktop widget) python-urllib"

TIME_IR = "https://www.time.ir/"
TIME_IR_YEAR = "https://www.time.ir/fa/eventyear-{y}"
HOLIDAY_API = "https://holidayapi.ir/jalali/{y}/{m}/{d}"
PRAYER_API = "https://api.aladhan.com/v1/timings/{date}?latitude={lat}&longitude={lon}&method=7&midnightMode=1&timezonestring=Asia%2FTehran"
WIKI_DAYS = "https://api.wikimedia.org/feed/v1/wikipedia/en/onthisday/holidays/{m}/{d}"

# city label -> (english name for the API)
CITIES: dict[str, str] = {
    "تهران": "Tehran",
    "مشهد": "Mashhad",
    "اصفهان": "Isfahan",
    "شیراز": "Shiraz",
    "تبریز": "Tabriz",
    "کرج": "Karaj",
    "اهواز": "Ahvaz",
    "قم": "Qom",
    "کرمانشاه": "Kermanshah",
    "ارومیه": "Urmia",
    "رشت": "Rasht",
    "زاهدان": "Zahedan",
    "همدان": "Hamadan",
    "کرمان": "Kerman",
    "یزد": "Yazd",
    "اردبیل": "Ardabil",
    "بندرعباس": "Bandar Abbas",
    "اراک": "Arak",
    "اسلام‌شهر": "Islamshahr",
    "زنجان": "Zanjan",
    "سنندج": "Sanandaj",
    "قزوین": "Qazvin",
    "خرم‌آباد": "Khorramabad",
    "گرگان": "Gorgan",
    "ساری": "Sari",
    "بوشهر": "Bushehr",
    "بجنورد": "Bojnurd",
    "بیرجند": "Birjand",
    "ایلام": "Ilam",
    "شهرکرد": "Shahrekord",
    "یاسوج": "Yasuj",
    "سمنان": "Semnan",
    "بندر بوشهر": "Bushehr",
    "آبادان": "Abadan",
    "خرمشهر": "Khorramshahr",
    "دزفول": "Dezful",
    "اندیمشک": "Andimeshk",
    "شوشتر": "Shushtar",
    "بهبهان": "Behbahan",
    "مسجد سلیمان": "Masjed Soleyman",
    "کاشان": "Kashan",
    "نجف‌آباد": "Najafabad",
    "خمینی‌شهر": "Khomeynishahr",
    "شهرضا": "Shahreza",
    "زرین‌شهر": "Zarrinshahr",
    "فولادشهر": "Fooladshahr",
    "ساوه": "Saveh",
    "خمین": "Khomein",
    "محلات": "Mahallat",
    "دلیجان": "Delijan",
    "تفرش": "Tafresh",
    "آشتیان": "Ashtian",
    "شازند": "Shazand",
    "خنداب": "Khandab",
    "ملایر": "Malayer",
    "نهاوند": "Nahavand",
    "تویسرکان": "Tuyserkan",
    "اسدآباد": "Asadabad",
    "بهار": "Bahar",
    "کبودراهنگ": "Kabudarahang",
    "رزن": "Razan",
    "فامنین": "Famenin",
    "قروه درجزین": "Qorveh-ye Dargazin",
    "بروجرد": "Borujerd",
    "دورود": "Dorud",
    "الیگودرز": "Aligudarz",
    "ازنا": "Azna",
    "پلدختر": "Pol Dokhtar",
    "کوهدشت": "Kuhdasht",
    "نورآباد": "Nurabad",
    "الشتر": "Aleshtar",
    "سراب": "Sarab",
    "مراغه": "Maragheh",
    "مرند": "Marand",
    "میانه": "Mianeh",
    "اهر": "Ahar",
    "بناب": "Bonab",
    "شبستر": "Shabestar",
    "آذرشهر": "Azarshahr",
    "اسکو": "Osku",
    "خوی": "Khoy",
    "سلماس": "Salmas",
    "ماکو": "Maku",
    "پیرانشهر": "Piranshahr",
    "نقده": "Naqadeh",
    "میاندوآب": "Miandoab",
    "بوکان": "Bukan",
    "سردشت": "Sardasht",
    "مهاباد": "Mahabad",
    "تکاب": "Takab",
    "شاهین‌دژ": "Shahin Dezh",
    "قوچان": "Quchan",
    "تربت حیدریه": "Torbat-e Heydarieh",
    "تربت جام": "Torbat-e Jam",
    "کاشمر": "Kashmar",
    "گناباد": "Gonabad",
    "سبزوار": "Sabzevar",
    "نیشابور": "Neyshabur",
    "خواف": "Khaf",
    "تایباد": "Taybad",
    "درگز": "Dargaz",
    "سرخس": "Sarakhs",
    "فریمان": "Fariman",
    "چناران": "Chenaran",
    "طرقبه": "Torqabeh",
    "بابل": "Babol",
    "آمل": "Amol",
    "قائم‌شهر": "Qaem Shahr",
    "بهشهر": "Behshahr",
    "نوشهر": "Nowshahr",
    "چالوس": "Chalus",
    "رامسر": "Ramsar",
    "تنکابن": "Tonekabon",
    "نکا": "Neka",
    "جویبار": "Juybar",
    "فریدون‌کنار": "Fereydunkenar",
    "محمودآباد": "Mahmudabad",
    "نور": "Nur",
    "سوادکوه": "Savadkuh",
    "لاهیجان": "Lahijan",
    "لنگرود": "Langarud",
    "آستارا": "Astara",
    "آستانه اشرفیه": "Astaneh",
    "بندر انزلی": "Bandar Anzali",
    "رودسر": "Rudsar",
    "فومن": "Fuman",
    "صومعه‌سرا": "Sowme'eh Sara",
    "تالش": "Talesh",
    "رودبار": "Rudbar",
    "شفت": "Shaft",
    "ماسال": "Masal",
    "املش": "Amlash",
    "سیاهکل": "Siahkal",
    "گنبد کاووس": "Gonbad-e Kavus",
    "علی‌آباد کتول": "Aliabad-e Katul",
    "آق‌قلا": "Aqqala",
    "بندر ترکمن": "Bandar Torkaman",
    "کردکوی": "Kordkuy",
    "مینودشت": "Minudasht",
    "رامیان": "Ramian",
    "آزادشهر": "Azadshahr",
    "شاهرود": "Shahroud",
    "دامغان": "Damghan",
    "گرمسار": "Garmsar",
    "بم": "Bam",
    "رفسنجان": "Rafsanjan",
    "سیرجان": "Sirjan",
    "جیرفت": "Jiroft",
    "کهنوج": "Kahnooj",
    "بردسیر": "Bardsir",
    "شهربابک": "Shahr-e Babak",
    "زرند": "Zarand",
    "ریگان": "Rigan",
    "بافت": "Baft",
    "عنبرآباد": "Anbarabad",
    "مریوان": "Marivan",
    "سقز": "Saqqez",
    "بانه": "Baneh",
    "قروه": "Qorveh",
    "بیجار": "Bijar",
    "کامیاران": "Kamyaran",
    "دیواندره": "Divandarreh",
    "سنقر": "Sonqor",
    "پاوه": "Paveh",
    "جوانرود": "Javanrud",
    "اسلام‌آباد غرب": "Eslamabad-e Gharb",
    "کنگاور": "Kangavar",
    "صحنه": "Sahneh",
    "هرسین": "Harsin",
    "قصر شیرین": "Qasr-e Shirin",
    "سرپل ذهاب": "Sarpol-e Zahab",
    "گیلانغرب": "Gilan-e Gharb",
    "مرودشت": "Marvdasht",
    "کازرون": "Kazerun",
    "جهرم": "Jahrom",
    "فسا": "Fasa",
    "داراب": "Darab",
    "لار": "Lar",
    "نی‌ریز": "Neyriz",
    "اقلید": "Eqlid",
    "آباده": "Abadeh",
    "صفاشهر": "Safashahr",
    "استهبان": "Estahban",
    "زرین‌دشت": "Zarrin Dasht",
    "قیر": "Qir",
    "لامرد": "Lamerd",
    "مهر": "Mohr",
    "بندر لنگه": "Bandar Lengeh",
    "قشم": "Qeshm",
    "کیش": "Kish",
    "میناب": "Minab",
    "بندر خمیر": "Bandar Khamir",
    "رودان": "Rudan",
    "پارسیان": "Parsian",
    "ابوموسی": "Abu Musa",
    "حاجی‌آباد": "Hajiabad",
    "سیریک": "Sirik",
    "بشاگرد": "Bashagard",
    "جاسک": "Jask",
    "چابهار": "Chabahar",
    "ایرانشهر": "Iranshahr",
    "زابل": "Zabol",
    "خاش": "Khash",
    "سراوان": "Saravan",
    "نیک‌شهر": "Nikshahr",
    "کنارک": "Konarak",
    "سرباز": "Sarbaz",
    "میرجاوه": "Mirjaveh",
    "طبس": "Tabas",
    "فردوس": "Ferdows",
    "نهبندان": "Nehbandan",
    "قائن": "Qaen",
    "سربیشه": "Sarbisheh",
    "درمیان": "Darmian",
    "بشرویه": "Boshruyeh",
    "اردکان": "Ardakan",
    "میبد": "Meybod",
    "بافق": "Bafq",
    "مهریز": "Mehriz",
    "ابرکوه": "Abarkuh",
    "خاتم": "Khatam",
    "تفت": "Taft",
    "گلپایگان": "Golpayegan",
    "خوانسار": "Khansar",
    "فریدن": "Fereydan",
    "چادگان": "Chadegan",
    "فریدون‌شهر": "Fereydunshahr",
    "سمیرم": "Semirom",
    "دهاقان": "Dehaqan",
    "بندر ماهشهر": "Bandar Mahshahr",
    "شوش": "Shush",
    "رامهرمز": "Ramhormoz",
    "ایذه": "Izeh",
    "باغ‌ملک": "Baghmalek",
    "هفتکل": "Haftkel",
    "رامشیر": "Ramshir",
    "امیدیه": "Omidiyeh",
    "آغاجاری": "Aghajari",
    "هندیجان": "Hendijan",
    "لالی": "Lali",
    "حمیدیه": "Hamidiyeh",
}

# time.ir markup patterns (Next.js server output)
_RE_MONTH = re.compile(r"__header[^>]*>\s*مناسبت[^<]*?ماه\s*([\u0600-\u06FF\u200c]+)")
_RE_DAY_CELL = re.compile(r'<div([^>]*class="[^"]*root__mainDate([^"]*)"[^>]*)>(\d{1,2})<')
_RE_EVENT = re.compile(
    r'<div class="EventListItem-module[^"]*__root">'
    r'<span class="[^"]*__date[^"]*">(\d{1,2})(?:<!-- -->)?\s*(?:<!-- -->)?([^<]*)</span>'
    r'<span class="[^"]*__event[^"]*">([^<]*)</span>'
)


# --------------------------------------------------------------------------- #
#  Model
# --------------------------------------------------------------------------- #
@dataclass
class Snapshot:
    jy: int
    jm: int
    jd: int
    is_holiday: bool = False
    events: list[str] = field(default_factory=list)
    month_holidays: list[int] = field(default_factory=list)
    month_events: dict[str, list[str]] = field(default_factory=dict)
    intl: list[str] = field(default_factory=list)
    prayers: dict[str, str] = field(default_factory=dict)
    sources: list[str] = field(default_factory=list)
    city: str = "تهران"
    fetched_at: float = 0.0
    cache_ver: int = 3

    # -- helpers ------------------------------------------------------------
    @property
    def weekday(self) -> int:
        return jalali.weekday_index(self.jy, self.jm, self.jd)

    @property
    def weekday_name(self) -> str:
        return jalali.WEEKDAYS[self.weekday]

    @property
    def month_name(self) -> str:
        return jalali.MONTHS[self.jm - 1]

    @property
    def primary_event(self) -> str:
        return self.events[0] if self.events else ""

    def next_prayer(self, now: float | None = None) -> tuple[str, str]:
        """('مغرب', '17:11') - the next of fajr / dhuhr / maghrib."""
        order = (("fajr", "صبح"), ("dhuhr", "ظهر"), ("maghrib", "مغرب"))
        cur = now if now is not None else time.time()
        lt = time.localtime(cur)
        minutes_now = lt.tm_hour * 60 + lt.tm_min
        for key, label in order:
            value = self.prayers.get(key, "")
            if not value:
                continue
            try:
                h, m = value.split(":")[:2]
                if int(h) * 60 + int(m) >= minutes_now:
                    return label, value
            except ValueError:
                continue
        first = self.prayers.get("fajr", "")
        if first:
            return "صبح", _next_fajr(self.jy, self.jm, self.jd, self.city) or first
        return "", ""

    def same_day(self, other: "Snapshot | None") -> bool:
        return bool(other) and (self.jy, self.jm, self.jd) == (other.jy, other.jm, other.jd)

    # -- (de)serialisation --------------------------------------------------
    def to_json(self) -> dict:
        return asdict(self)

    @classmethod
    def from_json(cls, raw: dict) -> "Snapshot":
        known = set(cls.__dataclass_fields__)  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in raw.items() if k in known})


# --------------------------------------------------------------------------- #
#  HTTP
# --------------------------------------------------------------------------- #
def _http_get(url: str, timeout: float = 10.0, ua: str | None = None) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": ua or UA,
            "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
            "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.7",
            "Cache-Control": "no-cache",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            charset = resp.headers.get_content_charset() or "utf-8"
            return resp.read().decode(charset, errors="replace")
    except ssl.SSLError:
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return resp.read().decode("utf-8", errors="replace")


# --------------------------------------------------------------------------- #
#  Source 1: time.ir
# --------------------------------------------------------------------------- #
def fetch_time_ir(jy: int, jm: int, jd: int) -> Snapshot | None:
    try:
        html = _http_get(TIME_IR)
    except Exception:
        return None
    if not html:
        return None

    m = _RE_MONTH.search(html)
    site_month = m.group(1).strip() if m else ""
    if site_month not in jalali.MONTHS:
        site_month = ""
    month_ok = bool(site_month) and jalali.MONTHS.index(site_month) + 1 == jm

    holidays: set[int] = set()
    max_day = jalali.month_length(jy, jm)
    for attrs, classes, day in _RE_DAY_CELL.findall(html):
        # Ignore disabled overflow days from adjacent months (e.g. next month cells on the last row)
        if "disabled" in classes or 'aria-disabled="true"' in attrs:
            continue
        if "holiday" in classes:
            try:
                d_int = int(day)
                if 1 <= d_int <= max_day:
                    holidays.add(d_int)
            except ValueError:
                pass

    events_by_day: dict[int, list[str]] = {}
    for day, _month_word, title in _RE_EVENT.findall(html):
        title = re.sub(r"\s+", " ", title).strip()
        if title:
            events_by_day.setdefault(int(day), []).append(title)

    if not month_ok:
        holidays = set()
        events_by_day = {}

    today_events = events_by_day.get(jd, [])
    if not month_ok and not today_events:
        return None

    return Snapshot(
        jy=jy, jm=jm, jd=jd,
        is_holiday=jd in holidays or jalali.is_friday(jy, jm, jd),
        events=today_events,
        month_holidays=sorted(holidays),
        month_events={str(k): v for k, v in events_by_day.items()},
        sources=["time.ir"],
        fetched_at=time.time(),
    )


# --------------------------------------------------------------------------- #
#  Source 2: holidayapi.ir
# --------------------------------------------------------------------------- #
def fetch_holiday_api(jy: int, jm: int, jd: int) -> Snapshot | None:
    try:
        data = json.loads(_http_get(HOLIDAY_API.format(y=jy, m=jm, d=jd)))
    except Exception:
        return None
    if not isinstance(data, dict):
        return None

    events = [
        item["description"].strip()
        for item in (data.get("events") or [])
        if isinstance(item, dict) and (item.get("description") or "").strip()
    ]
    return Snapshot(
        jy=jy, jm=jm, jd=jd,
        is_holiday=bool(data.get("is_holiday")) or jalali.is_friday(jy, jm, jd),
        events=events,
        sources=["holidayapi.ir"],
        fetched_at=time.time(),
    )


# --------------------------------------------------------------------------- #
#  Source 3: prayer times (aladhan.com)
# --------------------------------------------------------------------------- #
# Online and offline calculations share the same coordinates and Tehran method.
_CITY_COORDS: dict | None = None


def city_coords() -> dict:
    global _CITY_COORDS
    if _CITY_COORDS is None:
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        try:
            _CITY_COORDS = json.loads(
                (Path(base) / "assets" / "city_coords.json").read_text(encoding="utf-8")
            )
        except Exception:
            _CITY_COORDS = {}
    return _CITY_COORDS


def compute_prayers(jy: int, jm: int, jd: int, city: str) -> tuple[dict[str, str], str | None]:
    """Calculate the displayed prayer times locally; no internet needed."""
    coords = city_coords().get(CITIES.get(city))
    if not coords:
        return {}, None
    lat, lon = float(coords[0]), float(coords[1])
    gy, gm, gd = jalali.jalali_to_gregorian(jy, jm, jd)
    deg = _math.radians

    if gm <= 2:
        gy -= 1
        gm += 12
    a = gy // 100
    b = 2 - a + a // 4
    jday = int(365.25 * (gy + 4716)) + int(30.6001 * (gm + 1)) + gd + b - 1524.5
    # Evaluate solar position at each event's UTC time, including tomorrow's
    # dawn. Using a single declination at 00:00 UTC biases evening times.

    def event(guess: float, angle: float = 0, direction: int = 0, day_offset: int = 0) -> float:
        for _ in range(3):
            n = jday - 2451545.0 + day_offset + (guess - 3.5) / 24
            g = deg((357.529 + 0.98560028 * n) % 360)
            mean_long = (280.459 + 0.98564736 * n) % 360
            sun_long = deg(mean_long + 1.915 * _math.sin(g) + 0.020 * _math.sin(2 * g))
            obliquity = deg(23.439 - 0.00000036 * n)
            right_asc = (
                _math.degrees(_math.atan2(
                    _math.cos(obliquity) * _math.sin(sun_long), _math.cos(sun_long)
                )) / 15.0
            ) % 24
            declination = _math.asin(_math.sin(obliquity) * _math.sin(sun_long))
            eq_time = ((mean_long / 15.0 - right_asc + 12) % 24) - 12
            noon = 12.0 + 3.5 - lon / 15.0 - eq_time
            x = (-_math.sin(deg(angle)) / (_math.cos(deg(lat)) * _math.cos(declination))
                 - _math.tan(deg(lat)) * _math.tan(declination))
            guess = noon + direction * _math.degrees(_math.acos(max(-1.0, min(1.0, x)))) / 15.0
        return guess

    def fmt(hours: float) -> str:
        minutes = int(hours * 60 + 0.5) % 1440
        return f"{minutes // 60:02d}:{minutes % 60:02d}"

    sunset = event(18, 0.833, 1)
    times = {
        "fajr": fmt(event(5, 17.7, -1)),
        "sunrise": fmt(event(6, 0.833, -1)),
        "dhuhr": fmt(event(12)),
        "sunset": fmt(sunset),
        "maghrib": fmt(event(19, 4.5, 1)),
    }
    # Tehran midnight is halfway from sunset to the following dawn.
    times["midnight"] = fmt((sunset + 24 + event(5, 17.7, -1, day_offset=1)) / 2)
    return times, "local"


@lru_cache(maxsize=32)
def _next_fajr(jy, jm, jd, city):
    tomorrow = _dt.date(*jalali.jalali_to_gregorian(jy, jm, jd)) + _dt.timedelta(days=1)
    times, _ = compute_prayers(*jalali.today_jalali(tomorrow), city)
    return times.get("fajr")


def fetch_prayers(jy: int, jm: int, jd: int, city: str) -> tuple[dict[str, str], str | None]:
    local, source = compute_prayers(jy, jm, jd, city)
    if not local:
        return {}, None
    lat, lon = city_coords()[CITIES[city]]
    gy, gm, gd = jalali.jalali_to_gregorian(jy, jm, jd)
    date = f"{gd:02d}-{gm:02d}-{gy}"
    url = PRAYER_API.format(date=date, lat=lat, lon=lon)
    try:
        data = json.loads(_http_get(url, timeout=5.0))["data"]
        meta = data["meta"]
        if (data["date"]["gregorian"]["date"] != date or meta["timezone"] != "Asia/Tehran"
                or meta["method"]["id"] != 7 or meta["midnightMode"] != "JAFARI"
                or abs(float(meta["latitude"]) - lat) > 0.01
                or abs(float(meta["longitude"]) - lon) > 0.01):
            return local, source
        times = {}
        for key in local:
            value = data["timings"][key.capitalize()].split()[0]
            if not re.fullmatch(r"(?:[01]?\d|2[0-3]):[0-5]\d", value):
                return local, source
            times[key] = value.zfill(5)
        # Use tomorrow's actual dawn consistently, even when the API
        # estimates midnight from today's dawn.
        times["midnight"] = local["midnight"]
        return times, "aladhan"
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, http.client.HTTPException):
        return local, source


# --------------------------------------------------------------------------- #
#  Source 4: international / fun world days (Wikipedia feed)
# --------------------------------------------------------------------------- #
# always keep these (clean, family-friendly science / culture / fun days)
_KEEP = (
    "pi day", "day of the programmer", "programmer",
    "star wars day", "earth day", "world animal day",
    "cat day", "coffee", "chocolate", "book day", "music day",
    "yoga", "photography", "friendship", "kindness", "smile",
    "happiness", "hello", "thank", "internet", "wifi", "space",
)

_INTL_HINT = ("world ", "international ", "global ", "universal ")

# small Persian dictionary for the most common ones
_FA = {
    "singles' day": "روز مجردها",
    "pi day": "روز عدد پی",
    "day of the programmer": "روز برنامه‌نویس",
    "programmer's day": "روز برنامه‌نویس",
    "world animal day": "روز جهانی حیوانات",
    "world earth day": "روز زمین",
    "earth day": "روز زمین",
    "international women's day": "روز جهانی زنان",
    "international workers' day": "روز جهانی کارگر",
    "world environment day": "روز جهانی محیط زیست",
    "world health day": "روز جهانی بهداشت",
    "world book day": "روز جهانی کتاب",
    "world teachers' day": "روز جهانی معلم",
    "world photography day": "روز جهانی عکاسی",
    "world music day": "روز جهانی موسیقی",
    "world friendship day": "روز جهانی دوستی",
    "international yoga day": "روز جهانی یوگا",
    "world kindness day": "روز جهانی مهربانی",
    "world smile day": "روز جهانی لبخند",
    "star wars day": "روز جنگ ستارگان",
    "talk like a pirate day": "روز صحبت مثل دزدان دریایی",
    "international cat day": "روز جهانی گربه",
    "international dog day": "روز جهانی سگ",
    "world coffee day": "روز جهانی قهوه",
    "world chocolate day": "روز جهانی شکلات",
    "world pizza day": "روز جهانی پیتزا",
    "international internet day": "روز جهانی اینترنت",
    "world space week": "هفته جهانی فضا",
    "international peace day": "روز جهانی صلح",
    "world water day": "روز جهانی آب",
    "world forest day": "روز جهانی جنگل",
    "world poetry day": "روز جهانی شعر",
    "world philosophy day": "روز جهانی فلسفه",
    "world radio day": "روز جهانی رادیو",
    "world television day": "روز جهانی تلویزیون",
    "international museum day": "روز جهانی موزه",
    "world tourism day": "روز جهانی گردشگری",
    "world food day": "روز جهانی غذا",
    "international children's day": "روز جهانی کودک",
    "world hello day": "روز جهانی سلام",
}


def _clean_intl(text: str) -> str | None:
    """Return a displayable world-day name, or None when it should be dropped."""
    text = re.sub(r"\s+", " ", text).strip()
    if not text or len(text) > 120 or not worlddays.is_appropriate(text):
        return None

    # "Singles' Day (China)" -> "Singles' Day"; drop long trailing clauses
    base = re.sub(r"\s*\([^()]*\)\s*$", "", text).strip()
    short = base.split(",")[0].strip().rstrip(".")
    if not short or len(short) > 60 or not worlddays.is_appropriate(short):
        return None
    short_low = short.lower()

    is_intl = any(short_low.startswith(hint) for hint in _INTL_HINT)
    is_keep = any(k in short_low for k in _KEEP)
    if not (is_intl or is_keep):
        return None

    out = _FA.get(short_low, "")
    if not out:
        out = worlddays.to_persian_or_skip(short)
    if not out or not worlddays.is_appropriate(out):
        return None
    worlddays.register_english(out, short)
    return out


def fetch_intl_days(gy: int, gm: int, gd: int) -> list[str]:
    """Bundled baseline + live Wikipedia list, merged and filtered."""
    import datetime as _dt

    import worlddays

    out: list[str] = list(worlddays.for_date(_dt.date(gy, gm, gd)))
    try:
        data = json.loads(
            _http_get(WIKI_DAYS.format(m=f"{gm:02d}", d=f"{gd:02d}"), ua=WIKI_UA)
        )
    except Exception:
        return out
    for item in data.get("holidays") or []:
        name = _clean_intl(str(item.get("text", "")))
        if name and name not in out:
            out.append(name)
    return out[:4]


# --------------------------------------------------------------------------- #
#  Cache
# --------------------------------------------------------------------------- #
# --------------------------------------------------------------------------- #
#  whole-year occasions (used by the month navigator)
# --------------------------------------------------------------------------- #
_MONTH_CACHE: dict = {}
_MONTH_NAMES_FA = [
    "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
    "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
]


def _fetch_day_events(jy: int, jm: int, jd: int):
    """(titles, is_holiday) for a single day, from holidayapi.ir."""
    try:
        data = json.loads(_http_get(HOLIDAY_API.format(y=jy, m=jm, d=jd), timeout=8.0))
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    titles = []
    for entry in data.get("events", []):
        title = (entry.get("description") or "").strip()
        if title and title not in ("جمعه", "پنجشنبه", "شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه"):
            titles.append(title)
    return titles, bool(data.get("is_holiday"))


def fetch_month_network(jy: int, jm: int) -> dict:
    """Download one month day by day.

    Failed days fall back to the bundled occasions, so a flaky connection can
    never wipe out good data. ``complete`` is False when fallback was used.
    """
    days = jalali.month_length(jy, jm)
    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(lambda d: _fetch_day_events(jy, jm, d), range(1, days + 1)))
    fallback = (_bundle().get(str(jy)) or {}).get(str(jm)) or {"events": {}, "holidays": []}
    events: dict[str, list[str]] = {}
    holidays: list[int] = []
    complete = True
    for index, result in enumerate(results, start=1):
        if result is None:
            complete = False
            titles = (fallback.get("events") or {}).get(str(index)) or []
            is_holiday = index in (fallback.get("holidays") or [])
        else:
            titles, is_holiday = result
        if titles:
            events[str(index)] = list(titles)
        if is_holiday:
            holidays.append(index)
    return {"events": events, "holidays": sorted(holidays), "complete": complete}


_BUNDLE: dict = {}


def _bundle() -> dict:
    global _BUNDLE
    if _BUNDLE:
        return _BUNDLE
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    path = Path(base) / "assets" / "occasions.json"
    if path.exists():
        try:
            _BUNDLE = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            _BUNDLE = {}
    return _BUNDLE


def _month_block(jy: int, jm: int) -> dict:
    """Bundled data first, then the user's refreshed cache - never the network."""
    key = (jy, jm)
    if key in _MONTH_CACHE:
        return _MONTH_CACHE[key]

    path = APP_DIR / f"month-{jy}-{jm:02d}.json"
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            _MONTH_CACHE[key] = data
            return data
        except Exception:
            pass

    bundled = (_bundle().get(str(jy)) or {}).get(str(jm))
    if bundled:
        _MONTH_CACHE[key] = bundled
        return bundled

    empty = {"events": {}, "holidays": []}
    _MONTH_CACHE[key] = empty
    return empty


def refresh_month(jy: int, jm: int) -> dict:
    """Download one month and merge with existing cached/bundled occasions so no data is lost."""
    prev = _month_block(jy, jm)
    data = fetch_month_network(jy, jm)
    if not data.get("events") and not data.get("complete"):
        return prev

    # A complete refetch is authoritative; stale cached occasions must not survive.
    prev_ev = {} if data.get("complete") else (prev.get("events") or {})
    merged_ev: dict[str, list[str]] = {}
    days = jalali.month_length(jy, jm)
    for d in range(1, days + 1):
        dk = str(d)
        cur_list = list((data.get("events") or {}).get(dk) or [])
        old_list = list(prev_ev.get(dk) or [])
        combined: list[str] = []
        seen: set[str] = set()
        for t in cur_list + old_list:
            k = worlddays.normalize_key(t)
            if k and k not in seen:
                seen.add(k)
                combined.append(t)
        if combined:
            merged_ev[dk] = combined
    bundled = (_bundle().get(str(jy)) or {}).get(str(jm)) or {}
    for dk, titles in (bundled.get("events") or {}).items():
        combined = list(merged_ev.get(dk) or [])
        seen = {worlddays.normalize_key(t) for t in combined}
        for t in titles:
            k = worlddays.normalize_key(t)
            if k and k not in seen:
                seen.add(k)
                combined.append(t)
        if combined:
            merged_ev[dk] = combined
    merged_holidays = sorted(
        set(data.get("holidays") or [])
        | (set() if data.get("complete") else set(prev.get("holidays") or []))
        | set(bundled.get("holidays") or [])
    )
    merged = {
        "events": merged_ev,
        "holidays": merged_holidays,
        "complete": bool(data.get("complete")),
    }
    _MONTH_CACHE[(jy, jm)] = merged
    if data.get("complete"):
        try:
            APP_DIR.mkdir(parents=True, exist_ok=True)
            (APP_DIR / f"month-{jy}-{jm:02d}.json").write_text(
                json.dumps(merged, ensure_ascii=False), encoding="utf-8"
            )
        except Exception:
            pass
    return merged


def refresh_year(jy: int, months=None) -> int:
    """Re-download every month of a year (holidays/occasions can change)."""
    done = 0
    for month in (months or range(1, 13)):
        try:
            refresh_month(jy, month)
            done += 1
        except Exception:
            pass
    return done


def _apply_iran_lunar_extras(day_list: list[str], seen: set[str], gy: int, gm: int, gd: int) -> None:
    """Inject recently ratified Iranian occasions (e.g. 10 Rajab = روز پسر)."""
    import hijri
    ht = hijri.from_gregorian(gy, gm, gd)
    if ht is not None and ht[1] == 7 and ht[2] == 10:
        for i, item in enumerate(list(day_list)):
            if "امام محمد تقی" in item and "روز پسر" not in item:
                updated = item.rstrip("، ") + " — روز پسر"
                day_list[i] = updated
                seen.add(worlddays.normalize_key(updated))
                seen.add(worlddays.normalize_key("روز پسر"))
        if worlddays.normalize_key("روز پسر") not in seen and not any("روز پسر" in x for x in day_list):
            label = "ولادت امام محمد تقی (ع) — روز پسر"
            day_list.insert(0, label)
            seen.add(worlddays.normalize_key("روز پسر"))
            seen.add(worlddays.normalize_key(label))


def month_events(jy: int, jm: int) -> dict:
    raw = _month_block(jy, jm).get("events") or {}
    merged: dict[str, list[str]] = {}
    days = jalali.month_length(jy, jm)
    for d in range(1, days + 1):
        day_list: list[str] = []
        seen: set[str] = set()
        for title in raw.get(str(d)) or []:
            clean_title = worlddays.to_persian_or_skip(title)
            if not clean_title:
                continue
            key = worlddays.normalize_key(clean_title)
            if key and key not in seen:
                seen.add(key)
                day_list.append(clean_title)
        gy, gm, gd = jalali.jalali_to_gregorian(jy, jm, d)
        _apply_iran_lunar_extras(day_list, seen, gy, gm, gd)
        for wtitle in worlddays.for_date(_dt.date(gy, gm, gd)):
            key = worlddays.normalize_key(wtitle)
            if key and key not in seen:
                seen.add(key)
                day_list.append(wtitle)
        if day_list:
            merged[str(d)] = day_list
    return merged


def month_holidays(jy: int, jm: int) -> set:
    return set(_month_block(jy, jm).get("holidays") or [])



def load_cache() -> Snapshot | None:
    try:
        raw = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        # Earlier caches can contain times geocoded to another city.
        if int(raw.get("cache_ver", 1) or 1) < 3:
            return None
        return Snapshot.from_json(raw)
    except Exception:
        return None


def save_cache(snap: Snapshot) -> None:
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        CACHE_FILE.write_text(
            json.dumps(snap.to_json(), ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception:
        pass


def save_prayer_backup(prayers: dict, city: str, jy: int, jm: int, jd: int) -> None:
    """Keep the last good prayer times separately so a failed refresh cannot wipe them."""
    if not prayers or not isinstance(prayers, dict):
        return
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        tmp = PRAYER_BACKUP_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({
            "version": 3, "city": city, "jy": jy, "jm": jm, "jd": jd,
            "prayers": prayers, "fetched_at": time.time(),
        }, ensure_ascii=False), encoding="utf-8")
        tmp.replace(PRAYER_BACKUP_FILE)
    except Exception:
        pass


def load_prayer_backup(city: str, jy: int, jm: int, jd: int, max_age_days: int = 2):
    """Return usable cached prayer times for this city and date only."""
    try:
        raw = json.loads(PRAYER_BACKUP_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None
    if raw.get("version") != 3 or raw.get("city") != city or not raw.get("prayers"):
        return None
    age = time.time() - float(raw.get("fetched_at") or 0)
    if age < 0 or age > max_age_days * 86400:
        return None
    try:
        cached_day = (int(raw["jy"]), int(raw["jm"]), int(raw["jd"]))
    except Exception:
        return None
    if cached_day != (jy, jm, jd):
        return None
    return raw


def offline_snapshot(jy: int | None = None, jm: int | None = None, jd: int | None = None) -> Snapshot:
    if jy is None:
        jy, jm, jd = jalali.today_jalali()
    assert jm is not None and jd is not None
    block = _month_block(jy, jm)
    holidays = sorted(int(x) for x in (block.get("holidays") or []))
    events_by_day = month_events(jy, jm)
    gy, gm, gd = jalali.jalali_to_gregorian(jy, jm, jd)
    intl = worlddays.for_date(_dt.date(gy, gm, gd))
    events = _merge_events(list(events_by_day.get(str(jd)) or []), [])
    return Snapshot(
        jy=jy, jm=jm, jd=jd,
        is_holiday=jd in holidays or jalali.is_friday(jy, jm, jd),
        events=events,
        month_holidays=holidays,
        month_events=events_by_day,
        intl=intl,
        sources=["offline"],
        fetched_at=time.time(),
    )


# --------------------------------------------------------------------------- #
#  Aggregation
# --------------------------------------------------------------------------- #
_NOISE_PREFIX = ("زادروز", "درگذشت", "وفات", "سالروز تولد", "سالروز درگذشت")


def _merge_events(primary: list[str], secondary: list[str]) -> list[str]:
    seen: set[str] = set()
    merged: list[str] = []
    for text in list(primary) + list(secondary):
        if any(text.startswith(prefix) for prefix in _NOISE_PREFIX):
            continue  # birth/death anniversaries are noise next to real occasions
        if not worlddays.is_appropriate(text):
            continue
        key = worlddays.normalize_key(text)
        if not key or key in seen:
            continue
        seen.add(key)
        merged.append(text)
    return merged


def refresh(day=None, city: str = "تهران") -> Snapshot:
    """Query every source in parallel and merge with cached data so nothing is lost."""
    jy, jm, jd = jalali.today_jalali(day)
    gy, gm, gd = jalali.jalali_to_gregorian(jy, jm, jd)
    prev_cache = load_cache()

    with ThreadPoolExecutor(max_workers=4) as pool:
        f_time = pool.submit(fetch_time_ir, jy, jm, jd)
        f_alt = pool.submit(fetch_holiday_api, jy, jm, jd)
        f_pray = pool.submit(fetch_prayers, jy, jm, jd, city)
        f_intl = pool.submit(fetch_intl_days, gy, gm, gd)

        try:
            snap = f_time.result()
        except Exception:
            snap = None
        try:
            alt = f_alt.result()
        except Exception:
            alt = None
        try:
            prayers, prayer_src = f_pray.result()
        except Exception:
            prayers, prayer_src = {}, None
        try:
            intl = f_intl.result()
        except Exception:
            intl = []

    if prayer_src and prayer_src != "cache" and prayers:
        save_prayer_backup(prayers, city, jy, jm, jd)
    elif not prayers:
        backup = load_prayer_backup(city, jy, jm, jd)
        if backup:
            prayers = dict(backup.get("prayers") or {})
            prayer_src = "cache"

    off = offline_snapshot(jy, jm, jd)
    if snap is None:
        snap = alt or off
    elif alt is not None:
        snap.events = _merge_events(snap.events, alt.events)
        snap.is_holiday = snap.is_holiday or alt.is_holiday
        if "holidayapi.ir" not in snap.sources:
            snap.sources.append("holidayapi.ir")

    # Preserve existing month events & cached day events on flaky responses
    base_mev = dict(off.month_events or {})
    for d_key, lst in (snap.month_events or {}).items():
        cur = list(base_mev.get(d_key) or [])
        base_mev[d_key] = _merge_events(list(lst), cur)
    snap.month_events = base_mev
    snap.month_holidays = sorted(set(snap.month_holidays or []) | set(off.month_holidays or []))

    same_prev = (
        prev_cache is not None
        and (prev_cache.jy, prev_cache.jm, prev_cache.jd) == (jy, jm, jd)
    )
    prev_ev = list(prev_cache.events or []) if same_prev else []
    snap.events = _merge_events(list(snap.events or []), prev_ev + list(off.events or []))

    ev_seen = {worlddays.normalize_key(x) for x in snap.events}
    _apply_iran_lunar_extras(snap.events, ev_seen, gy, gm, gd)

    snap.city = city
    snap.intl = [
        c for c in (worlddays.to_persian_or_skip(x) for x in (intl or [])) if c
    ]
    snap.events = [
        c for c in (worlddays.to_persian_or_skip(x) for x in (snap.events or [])) if c
    ]
    # The bundled baseline is authoritative: never lose a known day because a
    # live feed or an old cache filtered it out.
    for known in worlddays.for_date(_dt.date(gy, gm, gd)):
        if worlddays.normalize_key(known) not in {worlddays.normalize_key(x) for x in snap.intl}:
            snap.intl.insert(0, known)
    if prayers:
        snap.prayers = prayers
        if prayer_src and prayer_src not in snap.sources:
            snap.sources.append(prayer_src)
    elif (not snap.prayers and prev_cache is not None and same_prev
          and prev_cache.city == city and prev_cache.prayers):
        snap.prayers = dict(prev_cache.prayers)
    if intl:
        snap.sources.append("world-days")
    snap.fetched_at = time.time()

    if snap.sources:
        save_cache(snap)
    return snap
