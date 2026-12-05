"""Live weather (Open-Meteo + wttr.in fallback) and financial markets
(TGJU + Nobitex + Wallex + CoinGecko + Yahoo Finance) with persistent caching.

All network requests run safely with short timeouts, freshness checks, and
multi-source fallbacks so the desktop widgets never go blank.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import ssl
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path

import jalali

APP_DIR = Path(os.getenv("APPDATA", Path.home())) / "PersianCalendarWidget"
MW_CACHE_FILE = APP_DIR / "market_weather_cache.json"

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)

# Exact (lat, lon) coordinates for Iranian cities supported in datasource.CITIES
CITY_COORDS: dict[str, tuple[float, float]] = {
    "تهران": (35.6892, 51.3890),
    "مشهد": (36.2605, 59.6168),
    "اصفهان": (32.6539, 51.6660),
    "شیراز": (29.5918, 52.5837),
    "تبریز": (38.0962, 46.2738),
    "کرج": (35.8400, 50.9391),
    "اهواز": (31.3183, 48.6706),
    "قم": (34.6416, 50.8746),
    "کرمانشاه": (34.3142, 47.0650),
    "ارومیه": (37.5527, 45.0761),
    "رشت": (37.2808, 49.5832),
    "زاهدان": (29.4963, 60.8629),
    "همدان": (34.7983, 48.5148),
    "کرمان": (30.2839, 57.0834),
    "یزد": (31.8974, 54.3569),
    "اردبیل": (38.2498, 48.2933),
    "بندرعباس": (27.1832, 56.2666),
    "اراک": (34.0954, 49.6909),
    "اسلام‌شهر": (35.5522, 51.2350),
    "زنجان": (36.6736, 48.4787),
    "سنندج": (35.3219, 46.9862),
    "قزوین": (36.2797, 50.0049),
    "خرم‌آباد": (33.4878, 48.3558),
    "گرگان": (36.8427, 54.4439),
    "ساری": (36.5633, 53.0601),
    "بوشهر": (28.9234, 50.8203),
    "بندر بوشهر": (28.9234, 50.8203),
    "بجنورد": (37.4747, 57.3290),
    "بیرجند": (32.8663, 59.2211),
    "ایلام": (33.6374, 46.4227),
    "شهرکرد": (32.3256, 50.8644),
    "یاسوج": (30.6682, 51.5880),
    "سمنان": (35.5769, 53.3921),
    "آبادان": (30.3392, 48.3043),
    "خرمشهر": (30.4396, 48.1843),
    "دزفول": (32.3811, 48.4058),
    "اندیمشک": (32.4535, 48.3526),
    "شوشتر": (32.0455, 48.8567),
    "بهبهان": (30.5959, 50.2417),
    "مسجد سلیمان": (31.9364, 49.3039),
    "کاشان": (33.9850, 51.4100),
    "نجف‌آباد": (32.6344, 51.3668),
    "خمینی‌شهر": (32.6856, 51.5361),
    "شهرضا": (32.0089, 51.8668),
    "زرین‌شهر": (32.3894, 51.3769),
    "فولادشهر": (32.4914, 51.1586),
    "ساوه": (35.0213, 50.3566),
    "خمین": (33.6423, 50.0789),
    "محلات": (33.9052, 50.4573),
    "دلیجان": (33.9905, 50.6838),
    "تفرش": (34.6920, 50.0130),
    "آشتیان": (34.5219, 50.0061),
}

_SSL_FALLBACK = False


def _http_get(url: str, timeout: float = 8.0) -> str:
    global _SSL_FALLBACK
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="ignore")
    except ssl.SSLError:
        _SSL_FALLBACK = True
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return resp.read().decode("utf-8", errors="ignore")


def _http_json(url: str, timeout: float = 8.0):
    return json.loads(_http_get(url, timeout=timeout))


def _wmo_to_kind(code: int) -> tuple[str, str]:
    """Map WMO weather code to (icon_kind, Persian description)."""
    if code == 0:
        return "clear", "صاف"
    if code in (1, 2):
        return "partly", "کمی تا قسمتی ابری"
    if code == 3:
        return "cloudy", "ابری"
    if code in (45, 48):
        return "fog", "مه‌آلود"
    if code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82):
        return "rain", "بارانی"
    if code in (71, 73, 75, 77, 85, 86):
        return "snow", "برفی"
    if code in (95, 96, 99):
        return "storm", "رعد و برق"
    return "partly", "ملایم"


def _wttr_code_to_kind(code: int) -> tuple[str, str]:
    """Map WorldWeatherOnline/wttr code to (icon_kind, Persian description)."""
    if code == 113:
        return "clear", "صاف"
    if code == 116:
        return "partly", "قسمتی ابری"
    if code in (119, 122):
        return "cloudy", "ابری"
    if code in (143, 248, 260):
        return "fog", "مه‌آلود"
    if code in (200, 386, 389, 392, 395):
        return "storm", "رعد و برق"
    if code in (179, 182, 185, 227, 230, 323, 326, 329, 332, 335, 338, 368, 371, 374, 377):
        return "snow", "برفی"
    if code in (176, 263, 266, 281, 284, 293, 296, 299, 302, 305, 308, 311, 314, 317, 320, 353, 356, 359, 362, 365):
        return "rain", "بارانی"
    return "partly", "معتدل"


@dataclass
class ForecastDay:
    day_fa: str
    icon_kind: str
    cond_fa: str
    high_c: int
    low_c: int

    def to_json(self) -> dict:
        return asdict(self)

    @classmethod
    def from_json(cls, d: dict) -> "ForecastDay":
        return cls(
            str(d.get("day_fa", "")),
            str(d.get("icon_kind", "partly")),
            str(d.get("cond_fa", "")),
            int(round(float(d.get("high_c", 0)))),
            int(round(float(d.get("low_c", 0)))),
        )


@dataclass
class WeatherData:
    city: str
    temp_c: int
    feels_c: int
    humidity: int
    wind_kmh: int
    icon_kind: str
    cond_fa: str
    is_day: bool = True
    high_c: int = 0
    low_c: int = 0
    forecast: list[ForecastDay] = field(default_factory=list)
    source: str = ""
    fetched_at: float = 0.0

    def to_json(self) -> dict:
        d = asdict(self)
        d["forecast"] = [f.to_json() for f in self.forecast]
        return d

    @classmethod
    def from_json(cls, raw: dict) -> "WeatherData":
        fc = [ForecastDay.from_json(x) for x in (raw.get("forecast") or []) if isinstance(x, dict)]
        return cls(
            city=str(raw.get("city", "تهران")),
            temp_c=int(round(float(raw.get("temp_c", 0)))),
            feels_c=int(round(float(raw.get("feels_c", 0)))),
            humidity=int(round(float(raw.get("humidity", 0)))),
            wind_kmh=int(round(float(raw.get("wind_kmh", 0)))),
            icon_kind=str(raw.get("icon_kind", "partly")),
            cond_fa=str(raw.get("cond_fa", "نامشخص")),
            is_day=bool(raw.get("is_day", True)),
            high_c=int(round(float(raw.get("high_c", 0)))),
            low_c=int(round(float(raw.get("low_c", 0)))),
            forecast=fc,
            source=str(raw.get("source", "")),
            fetched_at=float(raw.get("fetched_at", 0.0)),
        )


@dataclass
class MarketAsset:
    id: str
    group: str          # "iran" | "crypto" | "global"
    name_fa: str
    symbol: str
    usd: float | None
    toman: float | None
    change_pct: float | None = None
    unit_fa: str = ""
    source: str = ""

    def to_json(self) -> dict:
        return asdict(self)

    @classmethod
    def from_json(cls, d: dict) -> "MarketAsset":
        return cls(
            id=str(d.get("id", "")),
            group=str(d.get("group", "iran")),
            name_fa=str(d.get("name_fa", "")),
            symbol=str(d.get("symbol", "")),
            usd=float(d["usd"]) if d.get("usd") is not None else None,
            toman=float(d["toman"]) if d.get("toman") is not None else None,
            change_pct=float(d["change_pct"]) if d.get("change_pct") is not None else None,
            unit_fa=str(d.get("unit_fa", "")),
            source=str(d.get("source", "")),
        )


@dataclass
class MarketSnapshot:
    assets: dict[str, MarketAsset] = field(default_factory=dict)
    usd_toman: float = 0.0
    sources: list[str] = field(default_factory=list)
    fetched_at: float = 0.0

    def to_json(self) -> dict:
        return {
            "assets": {k: v.to_json() for k, v in self.assets.items()},
            "usd_toman": self.usd_toman,
            "sources": list(self.sources),
            "fetched_at": self.fetched_at,
        }

    @classmethod
    def from_json(cls, raw: dict) -> "MarketSnapshot":
        assets = {
            k: MarketAsset.from_json(v)
            for k, v in (raw.get("assets") or {}).items()
            if isinstance(v, dict)
        }
        return cls(
            assets=assets,
            usd_toman=float(raw.get("usd_toman", 0.0) or 0.0),
            sources=list(raw.get("sources") or []),
            fetched_at=float(raw.get("fetched_at", 0.0) or 0.0),
        )


def _coords_for_city(city: str) -> tuple[float, float] | None:
    if city in CITY_COORDS:
        return CITY_COORDS[city]
    import datasource
    en = datasource.CITIES.get(city, city)
    try:
        url = (
            "https://geocoding-api.open-meteo.com/v1/search?name="
            + urllib.parse.quote(en)
            + "&count=1&language=en&format=json"
        )
        res = (_http_json(url, timeout=6.0).get("results") or [])
        if res:
            return float(res[0]["latitude"]), float(res[0]["longitude"])
    except Exception:
        pass
    return CITY_COORDS["تهران"]


def _fetch_weather_open_meteo(city: str) -> WeatherData | None:
    coords = _coords_for_city(city)
    if coords is None:
        return None
    lat, lon = coords
    url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={lat:.4f}&longitude={lon:.4f}"
        "&current=temperature_2m,relative_humidity_2m,apparent_temperature,is_day,weather_code,wind_speed_10m"
        "&daily=weather_code,temperature_2m_max,temperature_2m_min"
        "&timezone=auto&forecast_days=4"
    )
    data = _http_json(url, timeout=8.0)
    cur = data.get("current") or {}
    if "temperature_2m" not in cur:
        return None
    code = int(cur.get("weather_code", 1))
    icon_kind, cond_fa = _wmo_to_kind(code)
    daily = data.get("daily") or {}
    d_dates = daily.get("time") or []
    d_codes = daily.get("weather_code") or []
    d_max = daily.get("temperature_2m_max") or []
    d_min = daily.get("temperature_2m_min") or []

    forecast: list[ForecastDay] = []
    for idx in range(min(len(d_dates), len(d_codes), len(d_max), len(d_min))):
        try:
            g = _dt.date.fromisoformat(d_dates[idx])
            jy, jm, jd = jalali.gregorian_to_jalali(g.year, g.month, g.day)
            wd_name = jalali.WEEKDAYS[jalali.weekday_index(jy, jm, jd)]
        except Exception:
            wd_name = "—"
        if idx == 0:
            wd_name = "امروز"
        elif idx == 1:
            wd_name = "فردا"
        dkind, dcond = _wmo_to_kind(int(d_codes[idx]))
        forecast.append(
            ForecastDay(
                day_fa=wd_name,
                icon_kind=dkind,
                cond_fa=dcond,
                high_c=int(round(float(d_max[idx]))),
                low_c=int(round(float(d_min[idx]))),
            )
        )

    hi0 = forecast[0].high_c if forecast else int(round(float(cur["temperature_2m"])))
    lo0 = forecast[0].low_c if forecast else int(round(float(cur["temperature_2m"])))
    return WeatherData(
        city=city,
        temp_c=int(round(float(cur["temperature_2m"]))),
        feels_c=int(round(float(cur.get("apparent_temperature", cur["temperature_2m"])))),
        humidity=int(round(float(cur.get("relative_humidity_2m", 0)))),
        wind_kmh=int(round(float(cur.get("wind_speed_10m", 0)))),
        icon_kind=icon_kind,
        cond_fa=cond_fa,
        is_day=bool(int(cur.get("is_day", 1))),
        high_c=hi0,
        low_c=lo0,
        forecast=forecast[:4],
        source="Open-Meteo",
        fetched_at=time.time(),
    )


def _fetch_weather_wttr(city: str) -> WeatherData | None:
    import datasource
    city_en = datasource.CITIES.get(city, "Tehran")
    data = _http_json(f"https://wttr.in/{urllib.parse.quote(city_en)}?format=j1", timeout=8.0)
    cc_list = data.get("current_condition") or []
    if not cc_list:
        return None
    cc = cc_list[0]
    code = int(cc.get("weatherCode", 116))
    icon_kind, cond_fa = _wttr_code_to_kind(code)
    hr = _dt.datetime.now().hour
    is_day = 6 <= hr < 18

    forecast: list[ForecastDay] = []
    for idx, day_obj in enumerate((data.get("weather") or [])[:3]):
        try:
            g = _dt.date.fromisoformat(day_obj["date"])
            jy, jm, jd = jalali.gregorian_to_jalali(g.year, g.month, g.day)
            wd_name = jalali.WEEKDAYS[jalali.weekday_index(jy, jm, jd)]
        except Exception:
            wd_name = "—"
        if idx == 0:
            wd_name = "امروز"
        elif idx == 1:
            wd_name = "فردا"
        hourly = day_obj.get("hourly") or []
        mid_code = int(hourly[len(hourly) // 2].get("weatherCode", code)) if hourly else code
        dkind, dcond = _wttr_code_to_kind(mid_code)
        forecast.append(
            ForecastDay(
                day_fa=wd_name,
                icon_kind=dkind,
                cond_fa=dcond,
                high_c=int(round(float(day_obj.get("maxtempC", cc["temp_C"])))),
                low_c=int(round(float(day_obj.get("mintempC", cc["temp_C"])))),
            )
        )
    hi0 = forecast[0].high_c if forecast else int(round(float(cc["temp_C"])))
    lo0 = forecast[0].low_c if forecast else int(round(float(cc["temp_C"])))
    return WeatherData(
        city=city,
        temp_c=int(round(float(cc["temp_C"]))),
        feels_c=int(round(float(cc.get("FeelsLikeC", cc["temp_C"])))),
        humidity=int(round(float(cc.get("humidity", 0)))),
        wind_kmh=int(round(float(cc.get("windspeedKmph", 0)))),
        icon_kind=icon_kind,
        cond_fa=cond_fa,
        is_day=is_day,
        high_c=hi0,
        low_c=lo0,
        forecast=forecast,
        source="wttr.in",
        fetched_at=time.time(),
    )


def fetch_weather(city: str = "تهران") -> WeatherData | None:
    """Fetch live weather for *city* using Open-Meteo primary + wttr.in fallback."""
    for fn in (_fetch_weather_open_meteo, _fetch_weather_wttr):
        try:
            res = fn(city)
            if res is not None:
                return res
        except Exception:
            continue
    return None


# --------------------------------------------------------------------------- #
#  Financial Market Feeds with Multi-Source Fallback
# --------------------------------------------------------------------------- #
def _parse_num(raw) -> float | None:
    if raw is None:
        return None
    s = str(raw).replace(",", "").replace("٬", "").strip()
    trans = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
    s = s.translate(trans)
    try:
        val = float(s)
        return val if val > 0 else None
    except ValueError:
        return None


def _is_recent_ts(ts_str: str | None, max_age_days: int = 10) -> bool:
    if not ts_str:
        return True
    try:
        dt = _dt.datetime.strptime(ts_str.strip()[:19], "%Y-%m-%d %H:%M:%S")
        return abs((_dt.datetime.now() - dt).days) <= max_age_days
    except Exception:
        return True


def _fetch_tgju() -> dict[str, tuple[float, float | None, bool]]:
    """Fetch (value, change_pct, is_rial) from TGJU call1/call2/call3 mirrors."""
    data = None
    for host in ("call1.tgju.org", "call2.tgju.org", "call3.tgju.org"):
        try:
            payload = _http_json(f"https://{host}/ajax.json", timeout=8.0)
            cur = payload.get("current")
            if isinstance(cur, dict) and "price_dollar_rl" in cur:
                data = cur
                break
        except Exception:
            continue
    if not data:
        return {}

    out: dict[str, tuple[float, float | None, bool]] = {}
    spec = (
        ("usd_free", "price_dollar_rl", True),
        ("coin_emami", "sekee", True),
        ("gold_18k", "geram18", True),
        ("global_gold", "ons", False),
        ("global_oil", "oil_brent", False),
        ("global_copper", "basemetal-copper", False),
    )
    for aid, key, is_rial in spec:
        entry = data.get(key)
        if not isinstance(entry, dict) or not _is_recent_ts(entry.get("ts")):
            continue
        val = _parse_num(entry.get("p"))
        if val is None:
            continue
        dp = entry.get("dp")
        try:
            chg = float(dp) if dp is not None else None
            if entry.get("dt") == "low" and chg is not None and chg > 0:
                chg = -chg
        except (ValueError, TypeError):
            chg = None
        out[aid] = (val / 10.0 if is_rial else val, chg, not is_rial)
    return out


def _fetch_nobitex() -> dict[str, tuple[float | None, float | None, float | None]]:
    """Return {id: (toman, usd, change_pct)} from Nobitex stats API."""
    url = "https://apiv2.nobitex.ir/market/stats?srcCurrency=btc,eth,usdt&dstCurrency=rls,usdt"
    payload = _http_json(url, timeout=8.0)
    stats = payload.get("stats") or {}
    if not isinstance(stats, dict) or not stats:
        return {}

    def _pair(k: str) -> tuple[float | None, float | None]:
        row = stats.get(k) or {}
        if not isinstance(row, dict):
            return None, None
        p = _parse_num(row.get("latest") or row.get("bestSell"))
        try:
            chg = float(row.get("dayChange")) if row.get("dayChange") is not None else None
        except (ValueError, TypeError):
            chg = None
        return p, chg

    usdt_rls, usdt_chg = _pair("usdt-rls")
    btc_rls, btc_rchg = _pair("btc-rls")
    btc_usd, btc_uchg = _pair("btc-usdt")
    eth_rls, eth_rchg = _pair("eth-rls")
    eth_usd, eth_uchg = _pair("eth-usdt")

    out: dict[str, tuple[float | None, float | None, float | None]] = {}
    if usdt_rls:
        out["usdt"] = (usdt_rls / 10.0, 1.0, usdt_chg)
    if btc_rls or btc_usd:
        out["btc"] = (btc_rls / 10.0 if btc_rls else None, btc_usd, btc_uchg if btc_uchg is not None else btc_rchg)
    if eth_rls or eth_usd:
        out["eth"] = (eth_rls / 10.0 if eth_rls else None, eth_usd, eth_uchg if eth_uchg is not None else eth_rchg)
    return out


def _fetch_wallex() -> dict[str, tuple[float | None, float | None, float | None]]:
    """Fallback Iranian exchange API (Wallex) returning {id: (toman, usd, change_pct)}."""
    payload = _http_json("https://api.wallex.ir/v1/markets", timeout=8.0)
    syms = ((payload.get("result") or {}).get("symbols")) or {}
    if not isinstance(syms, dict):
        return {}

    def _stats(sym: str) -> tuple[float | None, float | None]:
        st = (syms.get(sym) or {}).get("stats") or {}
        p = _parse_num(st.get("lastPrice"))
        try:
            chg = float(st.get("24h_ch")) if st.get("24h_ch") is not None else None
        except (ValueError, TypeError):
            chg = None
        return p, chg

    usdt_tmn, usdt_chg = _stats("USDTTMN")
    btc_tmn, btc_chg = _stats("BTCTMN")
    btc_usd, _ = _stats("BTCUSDT")
    eth_tmn, eth_chg = _stats("ETHTMN")
    eth_usd, _ = _stats("ETHUSDT")

    out: dict[str, tuple[float | None, float | None, float | None]] = {}
    if usdt_tmn:
        out["usdt"] = (usdt_tmn, 1.0, usdt_chg)
    if btc_tmn or btc_usd:
        out["btc"] = (btc_tmn, btc_usd, btc_chg)
    if eth_tmn or eth_usd:
        out["eth"] = (eth_tmn, eth_usd, eth_chg)
    return out


def _fetch_coingecko() -> dict[str, tuple[float | None, float | None]]:
    """Global USD crypto fallback via CoinGecko."""
    url = (
        "https://api.coingecko.com/api/v3/simple/price?"
        "ids=bitcoin,ethereum,tether&vs_currencies=usd&include_24hr_change=true"
    )
    data = _http_json(url, timeout=8.0)
    out: dict[str, tuple[float | None, float | None]] = {}
    for cid, key in (("bitcoin", "btc"), ("ethereum", "eth"), ("tether", "usdt")):
        row = data.get(cid)
        if isinstance(row, dict) and row.get("usd"):
            chg = row.get("usd_24h_change")
            out[key] = (float(row["usd"]), float(chg) if chg is not None else None)
    return out


def _fetch_yahoo_commodities() -> dict[str, tuple[float, float | None]]:
    """Fetch global Gold $/oz, Silver $/oz, Copper $/tonne and Brent $/bbl."""
    out: dict[str, tuple[float, float | None]] = {}
    for aid, sym in (("global_gold", "GC=F"), ("global_silver", "SI=F"), ("global_copper", "HG=F"), ("global_oil", "BZ=F")):
        try:
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1d&range=2d"
            meta = _http_json(url, timeout=6.0)["chart"]["result"][0]["meta"]
            price = _parse_num(meta.get("regularMarketPrice"))
            prev = _parse_num(meta.get("chartPreviousClose") or meta.get("previousClose"))
            if price is None:
                continue
            chg = ((price - prev) / prev) * 100.0 if (prev and prev > 0) else None
            if aid == "global_copper":
                # Yahoo quotes HG=F per pound; display LME-style USD per tonne.
                price = price * 2204.62
            out[aid] = (price, chg)
        except Exception:
            continue
    return out


def _fetch_bitpin() -> dict[str, tuple[float | None, float | None, float | None]]:
    """Secondary Iranian exchange fallback via Bitpin public markets."""
    payload = _http_json("https://api.bitpin.ir/v1/mkt/markets/", timeout=8.0)
    results = payload.get("results") or []
    out: dict[str, tuple[float | None, float | None, float | None]] = {}
    by_code: dict[str, dict] = {
        str(m.get("code", "")).upper(): m for m in results if isinstance(m, dict)
    }
    for code, key, is_usd_quote in (
        ("USDT_IRT", "usdt", False),
        ("BTC_IRT", "btc", False),
        ("BTC_USDT", "btc", True),
        ("ETH_IRT", "eth", False),
        ("ETH_USDT", "eth", True),
    ):
        m = by_code.get(code)
        if not isinstance(m, dict):
            continue
        p = _parse_num(m.get("price"))
        if p is None:
            continue
        pi = m.get("price_info") or {}
        try:
            chg = float(pi.get("change")) if pi.get("change") is not None else None
        except (ValueError, TypeError):
            chg = None
        cur_tmn, cur_usd, cur_chg = out.get(key, (None, None, None))
        if is_usd_quote:
            out[key] = (cur_tmn, p, chg if chg is not None else cur_chg)
        else:
            out[key] = (p, cur_usd or (1.0 if key == "usdt" else None), chg if chg is not None else cur_chg)
    return out


def _safe(fn):
    try:
        return fn()
    except Exception:
        return {}


_ASSET_META: dict[str, tuple[str, str, str, str]] = {
    "usd_free": ("iran", "دلار آزاد", "USD", "واحد"),
    "coin_emami": ("iran", "سکه امامی", "SEKE", "عدد"),
    "gold_18k": ("iran", "طلای ۱۸ عیار", "GOLD18", "گرم"),
    "btc": ("crypto", "بیت‌کوین", "BTC", ""),
    "eth": ("crypto", "اتریوم", "ETH", ""),
    "usdt": ("crypto", "تتر", "USDT", ""),
    "global_gold": ("global", "انس طلا", "XAU", "USD"),
    "global_silver": ("global", "نقره جهانی", "XAG", "USD"),
    "global_copper": ("global", "مس جهانی", "MCU", "USD/t"),
    "global_oil": ("global", "نفت برنت", "BRENT", "USD"),
}


def fetch_market(prev: MarketSnapshot | None = None,
                 groups: set[str] | None = None) -> MarketSnapshot:
    """Query only the requested market groups; untouched groups keep cached data."""
    wanted = set(groups) if groups else {"iran", "crypto", "global"}
    prev_assets = prev.assets if prev else {}
    assets: dict[str, MarketAsset] = {}

    def keep(aid: str) -> None:
        if aid in prev_assets:
            assets[aid] = prev_assets[aid]

    with ThreadPoolExecutor(max_workers=4) as pool:
        f_tgju = pool.submit(_safe, _fetch_tgju) if wanted & {"iran", "global"} else None
        f_nb = pool.submit(_safe, _fetch_nobitex) if "crypto" in wanted else None
        f_yahoo = pool.submit(_safe, _fetch_yahoo_commodities) if "global" in wanted else None
        tgju = f_tgju.result() if f_tgju else None
        nb = f_nb.result() if f_nb else None
        yahoo = f_yahoo.result() if f_yahoo else None

    sources: list[str] = []
    if tgju:
        sources.append("TGJU")
    if nb:
        sources.append("Nobitex")
    if yahoo:
        sources.append("Yahoo")

    # Crypto Fallbacks if Nobitex missed anything
    crypto_data = dict(nb or {})
    if "crypto" in wanted:
        if not all(k in crypto_data for k in ("btc", "eth", "usdt")):
            wal = _safe(_fetch_wallex)
            if wal:
                sources.append("Wallex")
                for k, v in wal.items():
                    crypto_data.setdefault(k, v)
        if not all(k in crypto_data for k in ("btc", "eth", "usdt")):
            bp = _safe(_fetch_bitpin)
            if bp:
                sources.append("Bitpin")
                for k, v in bp.items():
                    crypto_data.setdefault(k, v)
        if not all(k in crypto_data and crypto_data[k][1] for k in ("btc", "eth", "usdt")):
            cg = _safe(_fetch_coingecko)
            if cg:
                sources.append("CoinGecko")
                for k, (usd_v, chg_v) in cg.items():
                    cur_tmn, cur_usd, cur_chg = crypto_data.get(k, (None, None, None))
                    crypto_data[k] = (cur_tmn, cur_usd or usd_v, cur_chg if cur_chg is not None else chg_v)

    # Determine reliable USD -> Toman conversion reference rate
    usd_toman = 0.0
    if "usd_free" in (tgju or {}):
        usd_toman = tgju["usd_free"][0]
    elif "usdt" in crypto_data and crypto_data["usdt"][0]:
        usd_toman = float(crypto_data["usdt"][0])
    elif prev and prev.usd_toman > 0:
        usd_toman = prev.usd_toman

    # 1. Iran FX, Coin, Gold
    for aid in ("usd_free", "coin_emami", "gold_18k"):
        if "iran" not in wanted:
            keep(aid)
            continue
        grp, nfa, sym, unit = _ASSET_META[aid]
        tmn: float | None = None
        usd: float | None = None
        chg: float | None = None
        src = ""
        if aid in (tgju or {}):
            tmn, chg, _ = tgju[aid]
            src = "TGJU"
        elif aid == "usd_free" and usd_toman > 0:
            tmn = usd_toman
            chg = crypto_data.get("usdt", (None, None, None))[2]
            src = "USDT-Ref"
        elif aid in prev_assets:
            pa = prev_assets[aid]
            tmn, usd, chg, src = pa.toman, pa.usd, pa.change_pct, pa.source
        if tmn and usd_toman > 0:
            usd = 1.0 if aid == "usd_free" else (tmn / usd_toman)
        if tmn or usd:
            assets[aid] = MarketAsset(aid, grp, nfa, sym, usd, tmn, chg, unit, src)

    # 2. Crypto (BTC, ETH, USDT)
    for aid in ("btc", "eth", "usdt"):
        if "crypto" not in wanted:
            keep(aid)
            continue
        grp, nfa, sym, unit = _ASSET_META[aid]
        tmn, usd, chg = crypto_data.get(aid, (None, None, None))
        src = "Nobitex" if aid in (nb or {}) else (sources[-1] if sources else "")
        if usd is None and tmn and usd_toman > 0:
            usd = tmn / usd_toman
        if tmn is None and usd and usd_toman > 0:
            tmn = usd * usd_toman
        if (tmn is None and usd is None) and aid in prev_assets:
            pa = prev_assets[aid]
            tmn, usd, chg, src = pa.toman, pa.usd, pa.change_pct, pa.source
        if tmn or usd:
            assets[aid] = MarketAsset(aid, grp, nfa, sym, usd, tmn, chg, unit, src)

    # 3. Global Commodities (Gold oz, Copper lb, Brent Oil bbl) — Yahoo primary, TGJU fallback
    for aid in ("global_gold", "global_silver", "global_copper", "global_oil"):
        if "global" not in wanted:
            keep(aid)
            continue
        grp, nfa, sym, unit = _ASSET_META[aid]
        usd = None
        chg = None
        src = ""
        if aid in (yahoo or {}):
            usd, chg = yahoo[aid]
            src = "Yahoo"
        elif aid in (tgju or {}):
            usd, chg, _ = tgju[aid]
            if aid == "global_copper":
                usd = usd * 2204.62  # TGJU per lb feed -> USD per tonne
            src = "TGJU"
        elif aid in prev_assets:
            pa = prev_assets[aid]
            usd, chg, src = pa.usd, pa.change_pct, pa.source
        tmn = (usd * usd_toman) if (usd is not None and usd_toman > 0) else (
            prev_assets[aid].toman if aid in prev_assets else None
        )
        if usd or tmn:
            assets[aid] = MarketAsset(aid, grp, nfa, sym, usd, tmn, chg, unit, src)

    return MarketSnapshot(
        assets=assets,
        usd_toman=usd_toman,
        sources=list(dict.fromkeys(sources)),
        fetched_at=time.time(),
    )


# --------------------------------------------------------------------------- #
#  Combined Cache & Formatting Helpers
# --------------------------------------------------------------------------- #
def load_cache() -> tuple[WeatherData | None, MarketSnapshot | None]:
    try:
        raw = json.loads(MW_CACHE_FILE.read_text(encoding="utf-8"))
        w = WeatherData.from_json(raw["weather"]) if raw.get("weather") else None
        m = MarketSnapshot.from_json(raw["market"]) if raw.get("market") else None
        if m is not None:
            copper = m.assets.get("global_copper")
            if copper is not None:
                # Older cache stored per-pound copper; convert once, then derive toman.
                if copper.usd and 0 < copper.usd < 1000:
                    copper.usd = copper.usd * 2204.62
                if copper.usd and m.usd_toman and m.usd_toman > 0:
                    copper.toman = copper.usd * m.usd_toman
                elif copper.toman and 0 < copper.toman < 50_000_000 and m.usd_toman:
                    copper.usd = copper.toman / m.usd_toman
        return w, m
    except Exception:
        return None, None


def save_cache(weather: WeatherData | None, market: MarketSnapshot | None) -> None:
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        prev_w, prev_m = load_cache()
        payload = {
            "weather": (weather or prev_w).to_json() if (weather or prev_w) else None,
            "market": (market or prev_m).to_json() if (market or prev_m) else None,
        }
        MW_CACHE_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def refresh_all(city: str = "تهران",
                groups: set[str] | None = None) -> tuple[WeatherData | None, MarketSnapshot | None]:
    """Refresh only the given groups: weather | iran | crypto | global."""
    prev_w, prev_m = load_cache()
    wanted = set(groups) if groups else {"weather", "iran", "crypto", "global"}
    market_groups = wanted & {"iran", "crypto", "global"}
    with ThreadPoolExecutor(max_workers=2) as pool:
        fw = pool.submit(fetch_weather, city) if "weather" in wanted else None
        fm = pool.submit(fetch_market, prev_m, market_groups) if market_groups else None
        try:
            weather = fw.result() if fw else prev_w
        except Exception:
            weather = prev_w
        try:
            market = fm.result() if fm else prev_m
        except Exception:
            market = prev_m
    if weather is None and prev_w is not None and prev_w.city == city:
        weather = prev_w
    if market is None:
        market = prev_m
    if weather is not None or (market is not None and market.assets):
        save_cache(weather, market)
    return weather, market


def fmt_toman(val: float | None) -> str:
    if val is None or val <= 0:
        return "—"
    if val >= 1_000_000_000:
        # Millions / billions cleanly with commas
        return jalali.fa_digits(f"{int(round(val)):,}")
    if val >= 100:
        return jalali.fa_digits(f"{int(round(val)):,}")
    return jalali.fa_digits(f"{val:,.1f}")


def fmt_usd(val: float | None) -> str:
    if val is None or val <= 0:
        return "—"
    if val >= 1000:
        return jalali.fa_digits(f"${val:,.0f}")
    if val >= 10:
        return jalali.fa_digits(f"${val:,.2f}")
    return jalali.fa_digits(f"${val:,.2f}")


def fmt_change(chg: float | None) -> str:
    if chg is None:
        return ""
    sign = "+" if chg > 0 else ""
    return jalali.fa_digits(f"{sign}{chg:.1f}٪")
