"""Comprehensive offline international days (UN, UNESCO, WHO, science & culture).

All entries follow cultural and moral appropriateness guidelines.
Dates are Gregorian (MM-DD) or computed movable rules because the international
calendar is Gregorian.
"""
from __future__ import annotations

import datetime as _dt
import re

# Keywords strictly filtered out across offline & online occasion sources.
BLOCKED_TERMS_EN: tuple[str, ...] = (
    "lgbt", "pride", "gay", "lesbian", "bisexual", "transgender", "queer",
    "homophob", "transphob", "biphob", "coming out", "same-sex", "intersex",
    "asexual", "pansexual", "non-binary", "genderfluid", "drag queen",
    "drag king", "stonewall", "rainbow flag", "no pants", "naked", "nude",
    "nudist", "topless", "sex", "erotic", "fetish", "porn", "bikini",
    "condom", "blowjob", "masturbat", "penis", "breast", "stripper",
    "polyamor", "prostitut", "alcohol", "wine", "beer", "vodka", "whisky",
    "cocktail", "tequila", "champagne", "hangover", "weed", "marijuana",
    "cannabis", "cigarette", "smoking", "gambl", "casino", "lottery",
    "halloween", "april fools", "valentine", "toilet", "feces", "poop",
    "urine", "vomit", "fart", "snot", "diarrhea", "hemorrhoid", "lice",
    "cockroach", "rat ", "obesity", "suicide", "murder", "assassin",
    "execution", "genocide", "holocaust", "gun", "nuclear", "weapon",
    "bomb", "war ", "battle", "armistice", "christian feast", "feast day",
    "liturgics", "saint", "blessed", "orthodox", "catholic", "martyr",
)

BLOCKED_TERMS_FA: tuple[str, ...] = (
    "همجنس", "هم‌جنس", "دگرباش", "ال‌جی‌بی‌تی", "ال جی بی تی",
    "تراجنسی", "ترنس", "دوجنس", "هالووین", "ولنتاین", "دروغ اول آوریل",
    "دروغ آوریل", "قمار", "شراب", "مشروب", "الکل", "آبجو", "برهنگی",
    "عریانی", "بی‌شلوار", "توالت", "حوله",
)


def is_appropriate(text: str) -> bool:
    """Return True if *text* passes cultural & moral appropriateness rules."""
    low = (text or "").strip().lower()
    if not low:
        return False
    if any(term in low for term in BLOCKED_TERMS_EN):
        return False
    if any(term in low for term in BLOCKED_TERMS_FA):
        return False
    return True


# MM-DD -> tuple of Persian international occasion names (supports multiple per day)
FIXED: dict[str, tuple[str, ...]] = {
    # January
    "01-01": ("سال نو میلادی", "روز جهانی خانواده"),
    "01-04": ("روز جهانی خط بریل",),
    "01-06": ("روز جهانی یتیمان جنگ",),
    "01-24": ("روز جهانی آموزش",),
    "01-26": ("روز جهانی گمرک", "روز جهانی انرژی پاک"),
    "01-30": ("روز جهانی صلح در مدرسه",),

    # February
    "02-02": ("روز جهانی تالاب‌ها",),
    "02-04": ("روز جهانی برادری انسانی", "روز جهانی مبارزه با سرطان"),
    "02-10": ("روز جهانی حبوبات",),
    "02-11": ("روز جهانی زنان و دختران در علم", "روز جهانی علم و فناوری"),
    "02-13": ("روز جهانی رادیو",),
    "02-20": ("روز جهانی عدالت اجتماعی",),
    "02-21": ("روز جهانی زبان مادری",),

    # March
    "03-01": ("روز جهانی حفاظت از علف‌های دریایی",),
    "03-03": ("روز جهانی حیات وحش", "روز جهانی شنوایی"),
    "03-04": ("روز جهانی مهندسی در خدمت توسعه پایدار",),
    "03-08": ("روز جهانی زنان",),
    "03-10": ("روز جهانی قاضیان زن",),
    "03-14": ("روز جهانی ریاضیات و عدد پی (π)",),
    "03-15": ("روز جهانی حقوق مصرف‌کننده", "روز جهانی مبارزه با اسلام‌هراسی"),
    "03-20": ("روز جهانی شادی",),
    "03-21": ("روز جهانی نوروز", "روز جهانی شعر", "روز جهانی جنگل‌ها"),
    "03-22": ("روز جهانی آب",),
    "03-23": ("روز جهانی هواشناسی",),
    "03-24": ("روز جهانی مبارزه با سل",),
    "03-30": ("روز جهانی پسماند صفر",),

    # April
    "04-02": ("روز جهانی کتاب کودک", "روز جهانی آگاهی از اوتیسم"),
    "04-04": ("روز جهانی آگاهی از خطر مین",),
    "04-06": ("روز جهانی ورزش برای توسعه و صلح",),
    "04-07": ("روز جهانی سلامت",),
    "04-12": ("روز جهانی پرواز انسان به فضا",),
    "04-15": ("روز جهانی هنر",),
    "04-21": ("روز جهانی خلاقیت و نوآوری",),
    "04-22": ("روز جهانی زمین پاک",),
    "04-23": ("روز جهانی کتاب و حق نشر",),
    "04-25": ("روز جهانی مالاریا",),
    "04-26": ("روز جهانی مالکیت معنوی",),
    "04-28": ("روز جهانی ایمنی و بهداشت کار",),

    # May
    "05-01": ("روز جهانی کارگر",),
    "05-02": ("روز جهانی تن‌ماهی",),
    "05-03": ("روز جهانی آزادی مطبوعات",),
    "05-05": ("روز جهانی ماما",),
    "05-08": ("روز جهانی صلیب سرخ و هلال احمر",),
    "05-12": ("روز جهانی پرستار", "روز جهانی زن در ریاضیات (گرامیداشت مریم میرزاخانی)"),
    "05-15": ("روز جهانی خانواده",),
    "05-16": ("روز جهانی نور", "روز جهانی همزیستی مسالمت‌آمیز"),
    "05-17": ("روز جهانی ارتباطات و جامعه اطلاعاتی",),
    "05-18": ("روز جهانی موزه و میراث فرهنگی",),
    "05-20": ("روز جهانی زنبور عسل", "روز جهانی مترولوژی (اندازه‌شناسی)"),
    "05-21": ("روز جهانی چای", "روز جهانی تنوع فرهنگی"),
    "05-22": ("روز جهانی تنوع زیستی",),
    "05-29": ("روز جهانی حافظان صلح سازمان ملل",),
    "05-31": ("روز جهانی بدون دخانیات",),

    # June
    "06-01": ("روز جهانی کودک", "روز جهانی والدین"),
    "06-03": ("روز جهانی دوچرخه",),
    "06-04": ("روز جهانی کودکان بی‌گناه قربانی تجاوز",),
    "06-05": ("روز جهانی محیط زیست",),
    "06-07": ("روز جهانی ایمنی غذا",),
    "06-08": ("روز جهانی اقیانوس‌ها",),
    "06-12": ("روز جهانی مبارزه با کار کودک",),
    "06-14": ("روز جهانی اهدای خون",),
    "06-15": ("روز جهانی آگاهی از سوءاستفاده از سالمندان",),
    "06-17": ("روز جهانی مبارزه با بیابان‌زایی و خشکسالی",),
    "06-18": ("روز جهانی خوراک‌شناسی پایدار",),
    "06-20": ("روز جهانی پناهندگان",),
    "06-21": ("روز جهانی موسیقی", "روز جهانی یوگا"),
    "06-23": ("روز جهانی خدمات عمومی", "روز جهانی المپیک"),
    "06-26": ("روز جهانی مبارزه با مواد مخدر",),
    "06-27": ("روز جهانی کسب‌وکارهای خرد و کوچک",),
    "06-30": ("روز جهانی سیارک‌ها",),

    # July
    "07-07": ("روز جهانی شکلات",),
    "07-11": ("روز جهانی جمعیت",),
    "07-15": ("روز جهانی مهارت‌های جوانان",),
    "07-18": ("روز جهانی نلسون ماندلا",),
    "07-20": ("روز جهانی شطرنج", "روز جهانی ماه"),
    "07-28": ("روز جهانی حفاظت از طبیعت", "روز جهانی هپاتیت"),
    "07-30": ("روز جهانی دوستی",),

    # August
    "08-01": ("آغاز هفته جهانی تغذیه با شیر مادر",),
    "08-08": ("روز جهانی گربه",),
    "08-09": ("روز جهانی مردمان بومی",),
    "08-12": ("روز جهانی جوانان",),
    "08-13": ("روز جهانی چپ‌دست‌ها",),
    "08-19": ("روز جهانی بشردوستی", "روز جهانی عکاسی"),
    "08-22": ("روز جهانی گرامیداشت قربانیان خشونت دینی",),
    "08-29": ("روز جهانی مبارزه با آزمایش‌های هسته‌ای",),

    # September
    "09-05": ("روز جهانی خیریه و نیکوکاری",),
    "09-07": ("روز جهانی هوای پاک برای آسمان آبی",),
    "09-08": ("روز جهانی سوادآموزی",),
    "09-15": ("روز جهانی دموکراسی",),
    "09-16": ("روز جهانی حفاظت از لایه اوزون",),
    "09-17": ("روز جهانی ایمنی بیمار",),
    "09-21": ("روز جهانی صلح", "روز جهانی آلزایمر"),
    "09-23": ("روز جهانی زبان‌های اشاره",),
    "09-27": ("روز جهانی گردشگری",),
    "09-28": ("روز جهانی دسترسی همگانی به اطلاعات",),
    "09-29": ("روز جهانی قلب",),
    "09-30": ("روز جهانی ترجمه و مترجم",),

    # October
    "10-01": ("روز جهانی سالمندان", "روز جهانی قهوه"),
    "10-02": ("روز جهانی عدم خشونت",),
    "10-04": ("روز جهانی حیوانات", "آغاز هفته جهانی فضا"),
    "10-05": ("روز جهانی معلم",),
    "10-09": ("روز جهانی پست",),
    "10-10": ("روز جهانی سلامت روان",),
    "10-11": ("روز جهانی دختر",),
    "10-13": ("روز جهانی کاهش خطر بلایای طبیعی",),
    "10-14": ("روز جهانی استاندارد",),
    "10-15": ("روز جهانی عصای سفید (نابینایان)", "روز جهانی زنان روستایی"),
    "10-16": ("روز جهانی غذا",),
    "10-17": ("روز جهانی ریشه‌کنی فقر",),
    "10-20": ("روز جهانی آمار",),
    "10-24": ("روز سازمان ملل متحد", "روز جهانی اطلاعات توسعه"),
    "10-27": ("روز جهانی میراث سمعی و بصری",),
    "10-29": ("روز جهانی اینترنت",),
    "10-31": ("روز جهانی شهرها",),

    # November
    "11-05": ("روز جهانی آگاهی از سونامی",),
    "11-08": ("روز جهانی شهرسازی", "روز جهانی رادیولوژی"),
    "11-10": ("روز جهانی علم در خدمت صلح و توسعه",),
    "11-13": ("روز جهانی مهربانی",),
    "11-14": ("روز جهانی دیابت",),
    "11-16": ("روز جهانی مدارا",),
    "11-17": ("روز جهانی دانشجو",),
    "11-19": ("روز جهانی مردان",),
    "11-20": ("روز جهانی کودک",),
    "11-21": ("روز جهانی تلویزیون", "روز جهانی سلام"),
    "11-25": ("روز جهانی مبارزه با خشونت علیه زنان",),
    "11-26": ("روز جهانی حمل‌ونقل پایدار",),
    "11-29": ("روز جهانی همبستگی با مردم فلسطین",),
    "11-30": ("روز جهانی امنیت سایبری",),

    # December
    "12-01": ("روز جهانی ایدز",),
    "12-03": ("روز جهانی افراد دارای معلولیت",),
    "12-04": ("روز جهانی بانک‌ها", "روز جهانی یوزپلنگ"),
    "12-05": ("روز جهانی داوطلب", "روز جهانی خاک"),
    "12-07": ("روز جهانی هواپیمایی کشوری",),
    "12-09": ("روز جهانی مبارزه با فساد",),
    "12-10": ("روز جهانی حقوق بشر",),
    "12-11": ("روز جهانی کوهستان",),
    "12-12": ("روز جهانی پوشش همگانی سلامت",),
    "12-18": ("روز جهانی مهاجران", "روز جهانی زبان عربی"),
    "12-20": ("روز جهانی همبستگی انسانی",),
    "12-25": ("میلاد حضرت عیسی مسیح (ع)",),
}


# Unofficial fun & cultural international observances (curated from timeanddate.com/holidays/fun/)
FUN_FIXED: dict[str, tuple[str, ...]] = {
    # January
    "01-02": ("روز داستان‌های علمی-تخیلی",),
    "01-05": ("روز پرندگان",),
    "01-08": ("روز چرخش زمین",),
    "01-13": ("روز به حقیقت پیوستن رویاها",),
    "01-14": ("روز مرتب‌سازی خانه",),
    "01-17": ("روز مخترعان نوجوان",),
    "01-19": ("روز ذرت بوداده (پاپ‌کورن)",),
    "01-20": ("روز آگاهی از پنگوئن‌ها",),
    "01-23": ("روز دست‌خط و خوش‌نویسی",),
    "01-24": ("روز قدردانی و تعریف", "روز کامپیوتر مکینتاش"),
    "01-27": ("روز کیک شکلاتی",),
    "01-28": ("روز حریم خصوصی داده‌ها",),
    "01-29": ("روز جدول و معما",),
    "01-30": ("روز کروسانت",),
    # February
    "02-05": ("روز هواشناسان",),
    "02-07": ("روز خوردن بستنی در صبحانه",),
    "02-09": ("روز مرتب‌سازی رایانه",),
    "02-10": ("روز چتر",),
    "02-11": ("روز دوستیابی",),
    "02-14": ("روز دوستداران کتابخانه",),
    "02-17": ("روز مهربانی بی‌چشمداشت",),
    "02-18": ("روز باتری",),
    "02-22": ("روز تک‌وظیفگی", "روز فروتنی"),
    "02-26": ("روز پسته",),
    "02-27": ("روز جهانی خرس قطبی",),
    # March
    "03-01": ("روز جهانی تحسین و قدردانی",),
    "03-06": ("روز دندان‌پزشک",),
    "03-07": ("روز الکساندر گراهام بل",),
    "03-09": ("روز چرت و استراحت کوتاه",),
    "03-10": ("روز ماریو",),
    "03-13": ("روز جواهرات",),
    "03-20": ("روز جهانی قصه‌گویی",),
    "03-25": ("روز مطالعه آثار تالکین", "روز وافل"),
    "03-30": ("روز پیاده‌روی در پارک",),
    # April
    "04-03": ("روز پیاده‌روی تا محل کار",),
    "04-10": ("روز خواهر و برادرها",),
    "04-12": ("شب یوری (نخستین سفر فضایی)",),
    "04-13": ("روز بازی کلمات اسکرابل",),
    "04-14": ("روز خندهٔ جهانی",),
    "04-17": ("روز شعر هایکو",),
    "04-25": ("روز دی‌ان‌ای",),
    "04-26": ("روز مقیاس ریشتر", "روز جهانی عکاسی سوزنی"),
    "04-30": ("روز صداقت",),
    # May
    "05-01": ("روز فضا",),
    "05-04": ("روز جنگ ستارگان",),
    "05-11": ("روز آزادانه غذا خوردن",),
    "05-15": ("روز مهمانی پیتزا",),
    "05-25": ("روز آواز خواندن",),
    "05-28": ("روز همبرگر",),
    # June
    "06-01": ("روز گفتن حرف‌های خوب",),
    "06-08": ("روز بهترین دوستان",),
    "06-12": ("روز گل رز سرخ",),
    "06-15": ("روز عکاسی طبیعت",),
    "06-20": ("روز جهانی ژانگولربازی",),
    "06-28": ("روز عدد تاو (۲π)",),
    "06-29": ("روز دوربین عکاسی",),
    # July
    "07-01": ("روز جهانی شوخی و خنده",),
    "07-03": ("روز جهانی بدون کیسهٔ پلاستیکی",),
    "07-08": ("روز بازی‌های ویدیویی",),
    "07-10": ("روز پیک‌نیک خرس‌های عروسکی",),
    "07-12": ("روز سادگی و ساده‌زیستی",),
    "07-17": ("روز جهانی ایموجی",),
    "07-19": ("روز بستنی",),
    "07-20": ("روز کاوش فضا",),
    "07-22": ("روز تقریب عدد پی",),
    "07-24": ("روز فامیل و خویشاوندان",),
    # August
    "08-03": ("روز هندوانه",),
    "08-07": ("روز فانوس دریایی",),
    "08-09": ("روز دوستداران کتاب",),
    "08-10": ("روز تنبلی و استراحت",),
    "08-11": ("روز فرزندان (پسران و دختران)",),
    "08-15": ("روز آرامش و رهایی از استرس",),
    "08-26": ("روز قدردانی از سگ‌ها",),
    "08-28": ("روز پاپیون",),
    "08-31": ("روز غذا خوردن در فضای باز",),
    # September
    "09-03": ("روز آسمان‌خراش‌ها",),
    "09-06": ("روز مبارزه با اهمال‌کاری", "روز کتاب‌خوانی"),
    "09-09": ("روز خرس عروسکی",),
    "09-10": ("روز تبادل ایده‌ها",),
    "09-13": ("روز تفکر مثبت", "روز رولد دال"),
    "09-19": ("روز جهانی پاک‌سازی زمین", "روز ژیمناستیک"),
    "09-23": ("روز بازی چکرز",),
    "09-25": ("روز کتاب مصور (کمیک)",),
    "09-28": ("روز همسایهٔ خوب",),
    # October
    "10-03": ("روز ساخت کارت‌پستال",),
    "10-13": ("روز ایدا لاولیس (نخستین برنامه‌نویس)",),
    "10-16": ("روز فرهنگ لغت",),
    "10-19": ("روز پاک‌سازی دسکتاپ مجازی",),
    "10-22": ("روز کلید قفل حروف بزرگ",),
    "10-23": ("روز مول در شیمی",),
    "10-28": ("روز جهانی انیمیشن",),
    # November
    "11-01": ("روز نویسندگان",),
    "11-03": ("روز ساندویچ",),
    "11-04": ("روز عقل سلیم",),
    "11-06": ("روز ساکسیفون",),
    "11-11": ("روز اوریگامی (کاغذ و تا)",),
    "11-17": ("روز کوه‌پیمایی و طبیعت‌گردی",),
    "11-23": ("روز اعداد فیبوناچی",),
    "11-24": ("روز جشن استعداد منحصربه‌فرد",),
    "11-26": ("روز کیک",),
    "11-27": ("روز نخریدن",),
    "11-28": ("روز سیاره سرخ (مریخ)",),
    # December
    "12-03": ("روز ساخت هدیهٔ دست‌ساز",),
    "12-04": ("روز پوشیدن کفش قهوه‌ای",),
    "12-06": ("روز اجاق مایکروویو",),
    "12-07": ("روز نامه‌نگاری",),
    "12-10": ("روز رده‌بندی کتابخانه دیویی",),
    "12-12": ("روز خانهٔ شیرینی زنجبیلی",),
    "12-17": ("روز برادران رایت (پرواز)",),
    "12-26": ("روز یادداشت سپاسگزاری",),
}


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> _dt.date:
    """Return the *n*-th *weekday* (0=Mon..6=Sun) of *year*-*month*."""
    first = _dt.date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + _dt.timedelta(days=offset + 7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> _dt.date:
    """Return the last *weekday* (0=Mon..6=Sun) of *year*-*month*."""
    if month == 12:
        last = _dt.date(year, 12, 31)
    else:
        last = _dt.date(year, month + 1, 1) - _dt.timedelta(days=1)
    offset = (last.weekday() - weekday) % 7
    return last - _dt.timedelta(days=offset)


def _programmers_day(year: int) -> _dt.date:
    """256th day of the year (13 Sep in normal years, 12 Sep in leap years)."""
    return _dt.date(year, 1, 1) + _dt.timedelta(days=255)


INTL_HINTS = (
    "روز جهانی", "روز بین‌المللی", "هفتهٔ جهانی", "world ", "international ",
    "سازمان ملل", "یونسکو", "سازمان جهانی",
)

def for_date(day: _dt.date) -> list[str]:
    """Return all culturally appropriate offline international occasions for *day*."""
    out: list[str] = []
    if day == _programmers_day(day.year):
        out.append("روز برنامه‌نویس")
    if day == _last_weekday(day.year, 9, 6):  # Last Sunday of September
        out.append("روز جهانی ناشنوایان")
    if day == _last_weekday(day.year, 9, 3):  # Last Thursday of September
        out.append("روز جهانی دریانوردی")
    if day == _nth_weekday(day.year, 10, 4, 1):  # First Friday of October
        out.append("روز جهانی لبخند")
    if day == _nth_weekday(day.year, 10, 0, 1):  # First Monday of October
        out.append("روز جهانی اسکان بشر و معماری")
    if day == _nth_weekday(day.year, 11, 3, 3):  # Third Thursday of November
        out.append("روز جهانی فلسفه")

    for name in FIXED.get(f"{day.month:02d}-{day.day:02d}", ()):
        if name not in out and is_appropriate(name):
            out.append(name)
    return out


def fun_for_date(day: _dt.date) -> list[str]:
    """Return curated unofficial cultural/fun international days for *day*."""
    out: list[str] = []
    for name in FUN_FIXED.get(f"{day.month:02d}-{day.day:02d}", ()):
        if name not in out and is_appropriate(name):
            out.append(name)
    return out


FUN_DAY_KEYS: set[str] = {
    re.sub(r"[\s،,\u200c()\[\]]+", "", title or "").replace("روزجهانی", "روز جهانی").replace(" ", "").lower()
    for titles in FUN_FIXED.values()
    for title in titles
}


def is_fun_day(text: str) -> bool:
    return normalize_key(text) in FUN_DAY_KEYS


def normalize_key(text: str) -> str:
    """Normalize Persian string for deduplication across offline/online sources."""
    s = re.sub(r"[\s،,\u200c()\[\]]+", "", text or "")
    s = s.replace("روزجهانی", "روز جهانی").replace(" ", "")
    return s.lower()


_HAS_PERSIAN_RE = re.compile(r"[\u0600-\u06FF\uFB50-\uFDFF\uFE70-\uFEFF]")
_EMBEDDED_EN_RE = re.compile(r"\s*[\(\[](?=[^\)\]]*[A-Za-z]{3,})([^\)\]]*)[\)\]]")

# English -> Persian fallback map for live feeds / legacy cache entries
_EN_TO_FA: dict[str, str] = {
    "world aids day": "روز جهانی ایدز",
    "aids day": "روز جهانی ایدز",
    "new year's day": "سال نو میلادی",
    "world braille day": "روز جهانی خط بریل",
    "international day of education": "روز جهانی آموزش",
    "international customs day": "روز جهانی گمرک",
    "world wetlands day": "روز جهانی تالاب‌ها",
    "world cancer day": "روز جهانی مبارزه با سرطان",
    "world radio day": "روز جهانی رادیو",
    "international mother language day": "روز جهانی زبان مادری",
    "world wildlife day": "روز جهانی حیات وحش",
    "international women's day": "روز جهانی زنان",
    "pi day": "روز جهانی ریاضیات و عدد پی (π)",
    "international day of mathematics": "روز جهانی ریاضیات و عدد پی (π)",
    "international day of happiness": "روز جهانی شادی",
    "international day of nowruz": "روز جهانی نوروز",
    "world poetry day": "روز جهانی شعر",
    "world water day": "روز جهانی آب",
    "world health day": "روز جهانی سلامت",
    "earth day": "روز جهانی زمین پاک",
    "world earth day": "روز جهانی زمین پاک",
    "world book and copyright day": "روز جهانی کتاب و حق نشر",
    "world book day": "روز جهانی کتاب",
    "international workers' day": "روز جهانی کارگر",
    "world press freedom day": "روز جهانی آزادی مطبوعات",
    "international nurses day": "روز جهانی پرستار",
    "international day of families": "روز جهانی خانواده",
    "international museum day": "روز جهانی موزه و میراث فرهنگی",
    "world bee day": "روز جهانی زنبور عسل",
    "world no tobacco day": "روز جهانی بدون دخانیات",
    "world environment day": "روز جهانی محیط زیست",
    "world oceans day": "روز جهانی اقیانوس‌ها",
    "world blood donor day": "روز جهانی اهدای خون",
    "world refugee day": "روز جهانی پناهندگان",
    "world music day": "روز جهانی موسیقی",
    "international yoga day": "روز جهانی یوگا",
    "world population day": "روز جهانی جمعیت",
    "international youth day": "روز جهانی جوانان",
    "world humanitarian day": "روز جهانی بشردوستی",
    "world photography day": "روز جهانی عکاسی",
    "international literacy day": "روز جهانی سوادآموزی",
    "international day of peace": "روز جهانی صلح",
    "world tourism day": "روز جهانی گردشگری",
    "world heart day": "روز جهانی قلب",
    "international translation day": "روز جهانی ترجمه و مترجم",
    "international coffee day": "روز جهانی قهوه",
    "world animal day": "روز جهانی حیوانات",
    "world teachers' day": "روز جهانی معلم",
    "world mental health day": "روز جهانی سلامت روان",
    "world food day": "روز جهانی غذا",
    "united nations day": "روز سازمان ملل متحد",
    "world science day for peace and development": "روز جهانی علم در خدمت صلح و توسعه",
    "world diabetes day": "روز جهانی دیابت",
    "world children's day": "روز جهانی کودک",
    "world television day": "روز جهانی تلویزیون",
    "international day of persons with disabilities": "روز جهانی افراد دارای معلولیت",
    "human rights day": "روز جهانی حقوق بشر",
    "international mountain day": "روز جهانی کوهستان",
    "christmas day": "میلاد حضرت عیسی مسیح (ع)",
    "programmers' day": "روز برنامه‌نویس",
    "day of the programmer": "روز برنامه‌نویس",
    "world philosophy day": "روز جهانی فلسفه",
}

# Raw Persian international name -> English title for hover tooltips
_RAW_ENGLISH_NAMES: dict[str, str] = {
    # Movable
    "روز برنامه‌نویس": "Day of the Programmer",
    "روز جهانی ناشنوایان": "International Day of the Deaf",
    "روز جهانی دریانوردی": "World Maritime Day",
    "روز جهانی لبخند": "World Smile Day",
    "روز جهانی اسکان بشر و معماری": "World Habitat & Architecture Day",
    "روز جهانی فلسفه": "World Philosophy Day",
    # January
    "سال نو میلادی": "New Year's Day",
    "روز جهانی خانواده": "International Day of Families",
    "روز جهانی خط بریل": "World Braille Day",
    "روز جهانی یتیمان جنگ": "World Day for War Orphans",
    "روز جهانی آموزش": "International Day of Education",
    "روز جهانی گمرک": "International Customs Day",
    "روز جهانی انرژی پاک": "International Day of Clean Energy",
    "روز جهانی صلح در مدرسه": "School Day of Non-Violence and Peace",
    # February
    "روز جهانی تالاب‌ها": "World Wetlands Day",
    "روز جهانی برادری انسانی": "International Day of Human Fraternity",
    "روز جهانی مبارزه با سرطان": "World Cancer Day",
    "روز جهانی حبوبات": "World Pulses Day",
    "روز جهانی زنان و دختران در علم": "International Day of Women and Girls in Science",
    "روز جهانی علم و فناوری": "World Science and Technology Day",
    "روز جهانی رادیو": "World Radio Day",
    "روز جهانی عدالت اجتماعی": "World Day of Social Justice",
    "روز جهانی زبان مادری": "International Mother Language Day",
    # March
    "روز جهانی حفاظت از علف‌های دریایی": "World Seagrass Day",
    "روز جهانی حیات وحش": "World Wildlife Day",
    "روز جهانی شنوایی": "World Hearing Day",
    "روز جهانی مهندسی در خدمت توسعه پایدار": "World Engineering Day for Sustainable Development",
    "روز جهانی زنان": "International Women's Day",
    "روز جهانی قاضیان زن": "International Day of Women Judges",
    "روز جهانی ریاضیات و عدد پی (π)": "International Day of Mathematics (Pi Day)",
    "روز جهانی حقوق مصرف‌کننده": "World Consumer Rights Day",
    "روز جهانی مبارزه با اسلام‌هراسی": "International Day to Combat Islamophobia",
    "روز جهانی شادی": "International Day of Happiness",
    "روز جهانی نوروز": "International Day of Nowruz",
    "روز جهانی شعر": "World Poetry Day",
    "روز جهانی جنگل‌ها": "International Day of Forests",
    "روز جهانی آب": "World Water Day",
    "روز جهانی هواشناسی": "World Meteorological Day",
    "روز جهانی مبارزه با سل": "World Tuberculosis Day",
    "روز جهانی پسماند صفر": "International Day of Zero Waste",
    # April
    "روز جهانی کتاب کودک": "International Children's Book Day",
    "روز جهانی آگاهی از اوتیسم": "World Autism Awareness Day",
    "روز جهانی آگاهی از خطر مین": "International Day for Mine Awareness",
    "روز جهانی ورزش برای توسعه و صلح": "International Day of Sport for Development and Peace",
    "روز جهانی سلامت": "World Health Day",
    "روز جهانی پرواز انسان به فضا": "International Day of Human Space Flight",
    "روز جهانی هنر": "World Art Day",
    "روز جهانی خلاقیت و نوآوری": "World Creativity and Innovation Day",
    "روز جهانی زمین پاک": "International Mother Earth Day",
    "روز جهانی کتاب و حق نشر": "World Book and Copyright Day",
    "روز جهانی مالاریا": "World Malaria Day",
    "روز جهانی مالکیت معنوی": "World Intellectual Property Day",
    "روز جهانی ایمنی و بهداشت کار": "World Day for Safety and Health at Work",
    # May
    "روز جهانی کارگر": "International Workers' Day",
    "روز جهانی تن‌ماهی": "World Tuna Day",
    "روز جهانی آزادی مطبوعات": "World Press Freedom Day",
    "روز جهانی ماما": "International Day of the Midwife",
    "روز جهانی صلیب سرخ و هلال احمر": "World Red Cross and Red Crescent Day",
    "روز جهانی پرستار": "International Nurses Day",
    "روز جهانی زن در ریاضیات (گرامیداشت مریم میرزاخانی)": "International Women in Mathematics Day",
    "روز جهانی نور": "International Day of Light",
    "روز جهانی همزیستی مسالمت‌آمیز": "International Day of Living Together in Peace",
    "روز جهانی ارتباطات و جامعه اطلاعاتی": "World Telecommunication and Information Society Day",
    "روز جهانی موزه و میراث فرهنگی": "International Museum Day",
    "روز جهانی زنبور عسل": "World Bee Day",
    "روز جهانی مترولوژی (اندازه‌شناسی)": "World Metrology Day",
    "روز جهانی چای": "International Tea Day",
    "روز جهانی تنوع فرهنگی": "World Day for Cultural Diversity",
    "روز جهانی تنوع زیستی": "International Day for Biological Diversity",
    "روز جهانی حافظان صلح سازمان ملل": "International Day of UN Peacekeepers",
    "روز جهانی بدون دخانیات": "World No Tobacco Day",
    # June
    "روز جهانی کودک": "International Children's Day",
    "روز جهانی والدین": "Global Day of Parents",
    "روز جهانی دوچرخه": "World Bicycle Day",
    "روز جهانی کودکان بی‌گناه قربانی تجاوز": "International Day of Innocent Children Victims of Aggression",
    "روز جهانی محیط زیست": "World Environment Day",
    "روز جهانی ایمنی غذا": "World Food Safety Day",
    "روز جهانی اقیانوس‌ها": "World Oceans Day",
    "روز جهانی مبارزه با کار کودک": "World Day Against Child Labour",
    "روز جهانی اهدای خون": "World Blood Donor Day",
    "روز جهانی آگاهی از سوءاستفاده از سالمندان": "World Elder Abuse Awareness Day",
    "روز جهانی مبارزه با بیابان‌زایی و خشکسالی": "World Day to Combat Desertification and Drought",
    "روز جهانی خوراک‌شناسی پایدار": "Sustainable Gastronomy Day",
    "روز جهانی پناهندگان": "World Refugee Day",
    "روز جهانی موسیقی": "World Music Day",
    "روز جهانی یوگا": "International Day of Yoga",
    "روز جهانی خدمات عمومی": "United Nations Public Service Day",
    "روز جهانی المپیک": "International Olympic Day",
    "روز جهانی مبارزه با مواد مخدر": "International Day Against Drug Abuse",
    "روز جهانی کسب‌وکارهای خرد و کوچک": "Micro-, Small and Medium-sized Enterprises Day",
    "روز جهانی سیارک‌ها": "International Asteroid Day",
    # July
    "روز جهانی شکلات": "World Chocolate Day",
    "روز جهانی جمعیت": "World Population Day",
    "روز جهانی مهارت‌های جوانان": "World Youth Skills Day",
    "روز جهانی نلسون ماندلا": "Nelson Mandela International Day",
    "روز جهانی شطرنج": "World Chess Day",
    "روز جهانی ماه": "International Moon Day",
    "روز جهانی حفاظت از طبیعت": "World Nature Conservation Day",
    "روز جهانی هپاتیت": "World Hepatitis Day",
    "روز جهانی دوستی": "International Day of Friendship",
    # August
    "آغاز هفته جهانی تغذیه با شیر مادر": "World Breastfeeding Week",
    "روز جهانی گربه": "International Cat Day",
    "روز جهانی مردمان بومی": "International Day of the World's Indigenous Peoples",
    "روز جهانی جوانان": "International Youth Day",
    "روز جهانی چپ‌دست‌ها": "International Lefthanders Day",
    "روز جهانی بشردوستی": "World Humanitarian Day",
    "روز جهانی عکاسی": "World Photography Day",
    "روز جهانی گرامیداشت قربانیان خشونت دینی": "Day Commemorating Victims of Violence Based on Religion",
    "روز جهانی مبارزه با آزمایش‌های هسته‌ای": "International Day against Nuclear Tests",
    # September
    "روز جهانی خیریه و نیکوکاری": "International Day of Charity",
    "روز جهانی هوای پاک برای آسمان آبی": "International Day of Clean Air for Blue Skies",
    "روز جهانی سوادآموزی": "International Literacy Day",
    "روز جهانی دموکراسی": "International Day of Democracy",
    "روز جهانی حفاظت از لایه اوزون": "International Day for the Preservation of the Ozone Layer",
    "روز جهانی ایمنی بیمار": "World Patient Safety Day",
    "روز جهانی صلح": "International Day of Peace",
    "روز جهانی آلزایمر": "World Alzheimer's Day",
    "روز جهانی زبان‌های اشاره": "International Day of Sign Languages",
    "روز جهانی گردشگری": "World Tourism Day",
    "روز جهانی دسترسی همگانی به اطلاعات": "International Day for Universal Access to Information",
    "روز جهانی قلب": "World Heart Day",
    "روز جهانی ترجمه و مترجم": "International Translation Day",
    # October
    "روز جهانی سالمندان": "International Day of Older Persons",
    "روز جهانی قهوه": "International Coffee Day",
    "روز جهانی عدم خشونت": "International Day of Non-Violence",
    "روز جهانی حیوانات": "World Animal Day",
    "آغاز هفته جهانی فضا": "World Space Week",
    "روز جهانی معلم": "World Teachers' Day",
    "روز جهانی پست": "World Post Day",
    "روز جهانی سلامت روان": "World Mental Health Day",
    "روز جهانی دختر": "International Day of the Girl Child",
    "روز جهانی کاهش خطر بلایای طبیعی": "International Day for Disaster Risk Reduction",
    "روز جهانی استاندارد": "World Standards Day",
    "روز جهانی عصای سفید (نابینایان)": "White Cane Safety Day",
    "روز جهانی زنان روستایی": "International Day of Rural Women",
    "روز جهانی غذا": "World Food Day",
    "روز جهانی ریشه‌کنی فقر": "International Day for the Eradication of Poverty",
    "روز جهانی آمار": "World Statistics Day",
    "روز سازمان ملل متحد": "United Nations Day",
    "روز جهانی اطلاعات توسعه": "World Development Information Day",
    "روز جهانی میراث سمعی و بصری": "World Day for Audiovisual Heritage",
    "روز جهانی اینترنت": "International Internet Day",
    "روز جهانی شهرها": "World Cities Day",
    # November
    "روز جهانی آگاهی از سونامی": "World Tsunami Awareness Day",
    "روز جهانی شهرسازی": "World Town Planning Day",
    "روز جهانی رادیولوژی": "International Day of Radiology",
    "روز جهانی علم در خدمت صلح و توسعه": "World Science Day for Peace and Development",
    "روز جهانی مهربانی": "World Kindness Day",
    "روز جهانی دیابت": "World Diabetes Day",
    "روز جهانی مدارا": "International Day for Tolerance",
    "روز جهانی دانشجو": "International Students' Day",
    "روز جهانی مردان": "International Men's Day",
    "روز جهانی تلویزیون": "World Television Day",
    "روز جهانی سلام": "World Hello Day",
    "روز جهانی مبارزه با خشونت علیه زنان": "Day for the Elimination of Violence against Women",
    "روز جهانی حمل‌ونقل پایدار": "World Sustainable Transport Day",
    "روز جهانی همبستگی با مردم فلسطین": "Day of Solidarity with the Palestinian People",
    "روز جهانی امنیت سایبری": "Computer Security Day",
    # December
    "روز جهانی ایدز": "World AIDS Day",
    "روز جهانی افراد دارای معلولیت": "International Day of Persons with Disabilities",
    "روز جهانی بانک‌ها": "International Day of Banks",
    "روز جهانی یوزپلنگ": "International Cheetah Day",
    "روز جهانی داوطلب": "International Volunteer Day",
    "روز جهانی خاک": "World Soil Day",
    "روز جهانی هواپیمایی کشوری": "International Civil Aviation Day",
    "روز جهانی مبارزه با فساد": "International Anti-Corruption Day",
    "روز جهانی حقوق بشر": "Human Rights Day",
    "روز جهانی کوهستان": "International Mountain Day",
    "روز جهانی پوشش همگانی سلامت": "International Universal Health Coverage Day",
    "روز جهانی مهاجران": "International Migrants Day",
    "روز جهانی زبان عربی": "World Arabic Language Day",
    "روز جهانی همبستگی انسانی": "International Human Solidarity Day",
    "میلاد حضرت عیسی مسیح (ع)": "Christmas Day",
    # Extra common live/offline aliases
    "روز جهانی بهداشت": "World Health Day",
    "روز جهانی کتاب": "World Book Day",
    "روز زمین": "Earth Day",
    "روز عدد پی": "Pi Day",
    "هفته جهانی فضا": "World Space Week",
    "روز جهانی پیتزا": "World Pizza Day",
    "روز جهانی سگ": "International Dog Day",
    "روز جنگ ستارگان": "Star Wars Day",
    "روز مجردها": "Singles' Day",
    "روز جهانی جنگل": "International Day of Forests",
    # Fun & cultural unofficial observances (timeanddate.com/holidays/fun/)
    "روز داستان‌های علمی-تخیلی": "Science Fiction Day",
    "روز پرندگان": "Bird Day",
    "روز چرخش زمین": "Earth's Rotation Day",
    "روز به حقیقت پیوستن رویاها": "Make Your Dreams Come True Day",
    "روز مرتب‌سازی خانه": "Organize Your Home Day",
    "روز مخترعان نوجوان": "Kid Inventors' Day",
    "روز ذرت بوداده (پاپ‌کورن)": "Popcorn Day",
    "روز آگاهی از پنگوئن‌ها": "Penguin Awareness Day",
    "روز دست‌خط و خوش‌نویسی": "Handwriting Day",
    "روز قدردانی و تعریف": "Compliment Day",
    "روز کامپیوتر مکینتاش": "Macintosh Computer Day",
    "روز کیک شکلاتی": "Chocolate Cake Day",
    "روز حریم خصوصی داده‌ها": "Data Privacy Day",
    "روز جدول و معما": "Puzzle Day",
    "روز کروسانت": "Croissant Day",
    "روز هواشناسان": "National Weatherperson's Day",
    "روز خوردن بستنی در صبحانه": "Eat Ice Cream for Breakfast Day",
    "روز مرتب‌سازی رایانه": "Clean Out Your Computer Day",
    "روز چتر": "Umbrella Day",
    "روز دوستیابی": "Make a Friend Day",
    "روز دوستداران کتابخانه": "Library Lovers Day",
    "روز مهربانی بی‌چشمداشت": "Random Act of Kindness Day",
    "روز باتری": "Battery Day",
    "روز تک‌وظیفگی": "Single Tasking Day",
    "روز فروتنی": "Be Humble Day",
    "روز پسته": "Pistachio Day",
    "روز جهانی خرس قطبی": "International Polar Bear Day",
    "روز جهانی تحسین و قدردانی": "World Compliment Day",
    "روز دندان‌پزشک": "Dentist's Day",
    "روز الکساندر گراهام بل": "Alexander Graham Bell Day",
    "روز چرت و استراحت کوتاه": "Napping Day",
    "روز ماریو": "Mario Day",
    "روز جواهرات": "Jewel Day",
    "روز جهانی قصه‌گویی": "World Storytelling Day",
    "روز مطالعه آثار تالکین": "Tolkien Reading Day",
    "روز وافل": "Waffle Day",
    "روز پیاده‌روی در پارک": "Take a Walk in the Park Day",
    "روز پیاده‌روی تا محل کار": "Walk to Work Day",
    "روز خواهر و برادرها": "Siblings Day",
    "روز پیدایش فضا - شب یوری": "Yuri's Night",
    "شب یوری (نخستین سفر فضایی)": "Yuri's Night",
    "روز بازی کلمات اسکرابل": "Scrabble Day",
    "روز خندهٔ جهانی": "International Moment of Laughter Day",
    "روز شعر هایکو": "Haiku Poetry Day",
    "روز دی‌ان‌ای": "DNA Day",
    "روز مقیاس ریشتر": "Richter Scale Day",
    "روز جهانی عکاسی سوزنی": "World Pinhole Photography Day",
    "روز صداقت": "Honesty Day",
    "روز فضا": "Space Day",
    "روز آزادانه غذا خوردن": "Eat What You Want Day",
    "روز مهمانی پیتزا": "Pizza Party Day",
    "روز آواز خواندن": "Sing Out Day",
    "روز همبرگر": "Hamburger Day",
    "روز گفتن حرف‌های خوب": "Say Something Nice Day",
    "روز بهترین دوستان": "Best Friends Day",
    "روز گل رز سرخ": "Red Rose Day",
    "روز عکاسی طبیعت": "Nature Photography Day",
    "روز جهانی ژانگولربازی": "World Juggling Day",
    "روز عدد تاو (۲π)": "Tau Day",
    "روز دوربین عکاسی": "Camera Day",
    "روز جهانی شوخی و خنده": "International Joke Day",
    "روز جهانی بدون کیسهٔ پلاستیکی": "International Plastic Bag Free Day",
    "روز بازی‌های ویدیویی": "Video Games Day",
    "روز پیک‌نیک خرس‌های عروسکی": "Teddy Bears' Picnic Day",
    "روز سادگی و ساده‌زیستی": "Simplicity Day",
    "روز جهانی ایموجی": "Emoji Day",
    "روز بستنی": "Ice Cream Day",
    "روز کاوش فضا": "Space Exploration Day",
    "روز تقریب عدد پی": "Pi Approximation Day",
    "روز فامیل و خویشاوندان": "Cousins Day",
    "روز هندوانه": "Watermelon Day",
    "روز فانوس دریایی": "Lighthouse Day",
    "روز دوستداران کتاب": "Book Lovers Day",
    "روز تنبلی و استراحت": "Lazy Day",
    "روز فرزندان (پسران و دختران)": "Son and Daughter Day",
    "روز آرامش و رهایی از استرس": "Relaxation Day",
    "روز قدردانی از سگ‌ها": "Dog Appreciation Day",
    "روز پاپیون": "Bow Tie Day",
    "روز غذا خوردن در فضای باز": "Eat Outside Day",
    "روز آسمان‌خراش‌ها": "Skyscraper Day",
    "روز مبارزه با اهمال‌کاری": "Fight Procrastination Day",
    "روز کتاب‌خوانی": "Read a Book Day",
    "روز خرس عروسکی": "Teddy Bear Day",
    "روز تبادل ایده‌ها": "Swap Ideas Day",
    "روز تفکر مثبت": "Positive Thinking Day",
    "روز رولد دال": "Roald Dahl Day",
    "روز جهانی پاک‌سازی زمین": "National CleanUp Day",
    "روز ژیمناستیک": "National Gymnastics Day",
    "روز بازی چکرز": "Checkers Day",
    "روز کتاب مصور (کمیک)": "Comic Book Day",
    "روز همسایهٔ خوب": "Good Neighbor Day",
    "روز ساخت کارت‌پستال": "Card Making Day",
    "روز ایدا لاولیس (نخستین برنامه‌نویس)": "Ada Lovelace Day",
    "روز فرهنگ لغت": "Dictionary Day",
    "روز پاک‌سازی دسکتاپ مجازی": "Clean Out Your Virtual Desktop Day",
    "روز کلید قفل حروف بزرگ": "Caps Lock Day",
    "روز مول در شیمی": "Mole Day",
    "روز جهانی انیمیشن": "International Animation Day",
    "روز نویسندگان": "Author's Day",
    "روز ساندویچ": "Sandwich Day",
    "روز عقل سلیم": "Common Sense Day",
    "روز ساکسیفون": "Saxophone Day",
    "روز اوریگامی (کاغذ و تا)": "Origami Day",
    "روز کوه‌پیمایی و طبیعت‌گردی": "Take A Hike Day",
    "روز اعداد فیبوناچی": "Fibonacci Day",
    "روز جشن استعداد منحصربه‌فرد": "Celebrate Your Unique Talent Day",
    "روز کیک": "Cake Day",
    "روز نخریدن": "Buy Nothing Day",
    "روز سیاره سرخ (مریخ)": "Red Planet Day",
    "روز ساخت هدیهٔ دست‌ساز": "Make a Gift Day",
    "روز پوشیدن کفش قهوه‌ای": "Wear Brown Shoes Day",
    "روز اجاق مایکروویو": "Microwave Oven Day",
    "روز نامه‌نگاری": "Letter Writing Day",
    "روز رده‌بندی کتابخانه دیویی": "Dewey Decimal System Day",
    "روز خانهٔ شیرینی زنجبیلی": "Gingerbread House Day",
    "روز برادران رایت (پرواز)": "Wright Brothers Day",
    "روز یادداشت سپاسگزاری": "Thank You Note Day",
}

ENGLISH_NAMES: dict[str, str] = {
    normalize_key(k): v for k, v in _RAW_ENGLISH_NAMES.items()
}
_RUNTIME_EN_MAP: dict[str, str] = {}


def register_english(persian_title: str, english_title_str: str) -> None:
    """Remember the English title associated with a Persian occasion when not already curated."""
    k = normalize_key(persian_title)
    en = re.sub(r"\s+", " ", (english_title_str or "")).strip()
    if k and k not in ENGLISH_NAMES and en and re.search(r"[A-Za-z]{2,}", en):
        _RUNTIME_EN_MAP[k] = en


def to_persian_or_skip(text: str) -> str:
    """Return a pure Persian occasion title, hiding raw English strings.

    - Any embedded English parenthesis/bracket (e.g. ``روز جهانی ایدز [World AIDS Day]``)
      is stripped from the visible Persian string and registered for hover tooltips.
    - Pure English entries (e.g. ``AIDS Day``) are mapped to Persian when known, or
      dropped (returning ``""``) so no English occasion ever appears in the UI.
    """
    raw = re.sub(r"\s+", " ", (text or "")).strip()
    if not raw or not is_appropriate(raw):
        return ""

    if not _HAS_PERSIAN_RE.search(raw):
        low = raw.lower().rstrip(".")
        mapped = _EN_TO_FA.get(low, "")
        if mapped and is_appropriate(mapped):
            register_english(mapped, raw)
            return mapped
        return ""

    extracted_en: list[str] = []

    def _strip_en(match: re.Match) -> str:
        inner = re.sub(r"\s+", " ", match.group(1)).strip()
        if inner and not _HAS_PERSIAN_RE.search(inner):
            extracted_en.append(inner)
            return ""
        return match.group(0)

    cleaned = _EMBEDDED_EN_RE.sub(_strip_en, raw)
    # Also strip trailing " - English Title"
    cleaned = re.sub(r"\s*[-–—]\s*[A-Za-z][A-Za-z0-9\s,'\-&.:]+$", lambda m: (
        extracted_en.append(m.group(0).lstrip(" -–—").strip()) or ""
    ), cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -–—،,")
    if not cleaned or not _HAS_PERSIAN_RE.search(cleaned) or not is_appropriate(cleaned):
        return ""
    if extracted_en:
        register_english(cleaned, extracted_en[0])
    return cleaned


def english_title(text: str) -> str | None:
    """Return the English occasion title for hover tooltips, or None."""
    cleaned = re.sub(r"\s*\[[^\]]*\]\s*$", "", text or "").strip()
    k = normalize_key(cleaned)
    if not k:
        return None
    if k in ENGLISH_NAMES:
        return ENGLISH_NAMES[k]
    if k in _RUNTIME_EN_MAP:
        return _RUNTIME_EN_MAP[k]
    # Also match if time.ir wrote e.g. "روز جهانی مبارزه با ایدز" vs "روز جهانی ایدز"
    if "ایدز" in cleaned:
        return "World AIDS Day"
    return None
