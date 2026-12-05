"""World Clock studio tab: circular horological dials + live day/night world map.

Default cities: Tehran, London, New York, Tokyo.
Uses Qt's QTimeZone (Windows native ICU/TZ database) so DST and half-hour
offsets (like +03:30) work accurately offline without extra packages.
"""
from __future__ import annotations

import math
import time

from PySide6.QtCore import (
    Property,
    QDateTime,
    QEvent,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimeZone,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QConicalGradient,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

import jalali
import theme
from uikit import GButton, StudioIconButton, svg_qicon

GREG_MONTHS_FA = (
    "ژانویه", "فوریه", "مارس", "آوریل", "مه", "ژوئن",
    "ژوئیه", "اوت", "سپتامبر", "اکتبر", "نوامبر", "دسامبر",
)

# Cities that share an IANA zone ID with their country's canonical entry
_TZ_ALIAS: dict[str, str] = {
    "Asia/Ankara": "Europe/Istanbul",
    "America/Brasilia": "America/Sao_Paulo",
    "Asia/Doha": "Asia/Qatar",
}


def _zone(city_id: str) -> QTimeZone:
    return QTimeZone(_TZ_ALIAS.get(city_id, city_id).encode())


# (city_id, persian_name, english_name, country_fa, lon, lat)
CITY_CATALOG: tuple[tuple[str, str, str, str, float, float], ...] = (
    ("Asia/Tehran", "تهران", "Tehran", "ایران", 51.39, 35.69),
    ("Europe/London", "لندن", "London", "بریتانیا", -0.13, 51.51),
    ("America/New_York", "نیویورک", "New York", "آمریکا", -74.01, 40.71),
    ("Asia/Tokyo", "توکیو", "Tokyo", "ژاپن", 139.69, 35.69),
    ("Asia/Dubai", "دبی", "Dubai", "امارات", 55.27, 25.20),
    ("Asia/Ankara", "آنکارا", "Ankara", "ترکیه", 32.86, 39.93),
    ("Asia/Shanghai", "پکن", "Beijing", "چین", 116.40, 39.90),
    ("America/Brasilia", "برازیلیا", "Brasília", "برزیل", -47.88, -15.79),
    ("Europe/Istanbul", "استانبول", "Istanbul", "ترکیه", 28.98, 41.01),
    ("Europe/Paris", "پاریس", "Paris", "فرانسه", 2.35, 48.86),
    ("Europe/Berlin", "برلین", "Berlin", "آلمان", 13.40, 52.52),
    ("Europe/Rome", "رم", "Rome", "ایتالیا", 12.50, 41.90),
    ("Europe/Madrid", "مادرید", "Madrid", "اسپانیا", -3.70, 40.42),
    ("Europe/Amsterdam", "آمستردام", "Amsterdam", "هلند", 4.90, 52.37),
    ("Europe/Vienna", "وین", "Vienna", "اتریش", 16.37, 48.21),
    ("Europe/Stockholm", "استکهلم", "Stockholm", "سوئد", 18.07, 59.33),
    ("Europe/Athens", "آتن", "Athens", "یونان", 23.73, 37.98),
    ("Europe/Zurich", "زوریخ", "Zurich", "سوئیس", 8.54, 47.37),
    ("Europe/Moscow", "مسکو", "Moscow", "روسیه", 37.62, 55.76),
    ("Asia/Riyadh", "ریاض", "Riyadh", "عربستان", 46.68, 24.71),
    ("Asia/Doha", "دوحه", "Doha", "قطر", 51.53, 25.29),
    ("Asia/Baghdad", "بغداد", "Baghdad", "عراق", 44.36, 33.31),
    ("Asia/Kuwait", "کویت", "Kuwait City", "کویت", 47.98, 29.38),
    ("Asia/Muscat", "مسقط", "Muscat", "عمان", 58.38, 23.59),
    ("Asia/Kabul", "کابل", "Kabul", "افغانستان", 69.17, 34.53),
    ("Asia/Baku", "باکو", "Baku", "آذربایجان", 49.87, 40.41),
    ("Asia/Yerevan", "ایروان", "Yerevan", "ارمنستان", 44.51, 40.18),
    ("Asia/Karachi", "کراچی", "Karachi", "پاکستان", 67.01, 24.86),
    ("Asia/Kolkata", "دهلی نو", "New Delhi", "هند", 77.21, 28.61),
    ("Asia/Bangkok", "بانکوک", "Bangkok", "تایلند", 100.50, 13.76),
    ("Asia/Kuala_Lumpur", "کوالالامپور", "Kuala Lumpur", "مالزی", 101.69, 3.14),
    ("Asia/Singapore", "سنگاپور", "Singapore", "سنگاپور", 103.82, 1.35),
    ("Asia/Jakarta", "جاکارتا", "Jakarta", "اندونزی", 106.85, -6.21),
    ("Asia/Hong_Kong", "هنگ‌کنگ", "Hong Kong", "چین", 114.17, 22.32),
    ("Asia/Taipei", "تایپه", "Taipei", "تایوان", 121.56, 25.03),
    ("Asia/Seoul", "سئول", "Seoul", "کره جنوبی", 126.98, 37.57),
    ("Australia/Sydney", "سیدنی", "Sydney", "استرالیا", 151.21, -33.87),
    ("Pacific/Auckland", "اوکلند", "Auckland", "نیوزیلند", 174.76, -36.85),
    ("America/Toronto", "تورنتو", "Toronto", "کانادا", -79.38, 43.65),
    ("America/Chicago", "شیکاگو", "Chicago", "آمریکا", -87.63, 41.88),
    ("America/Los_Angeles", "لس‌آنجلس", "Los Angeles", "آمریکا", -118.24, 34.05),
    ("America/Mexico_City", "مکزیکوسیتی", "Mexico City", "مکزیک", -99.13, 19.43),
    ("America/Sao_Paulo", "سائوپائولو", "São Paulo", "برزیل", -46.63, -23.55),
    ("America/Argentina/Buenos_Aires", "بوئنوس آیرس", "Buenos Aires", "آرژانتین", -58.38, -34.60),
    ("Africa/Cairo", "قاهره", "Cairo", "مصر", 31.24, 30.04),
    ("Africa/Johannesburg", "ژوهانسبورگ", "Johannesburg", "آفریقای جنوبی", 28.05, -26.20),
)

CITIES_BY_ID = {c[0]: c for c in CITY_CATALOG}
DEFAULT_CLOCK_IDS: list[str] = [
    "Asia/Tehran",
    "Europe/London",
    "America/New_York",
    "Asia/Tokyo",
    "Asia/Dubai",
    "Asia/Ankara",
    "Asia/Shanghai",
    "America/Brasilia",
]


def _heartbeat_pulse() -> float:
    """Physiological lub-dub heartbeat waveform in [0.0, ~1.1] at ~68 BPM."""
    phase = (time.monotonic() * 1.13) % 1.0
    lub = math.exp(-((phase - 0.14) / 0.055) ** 2)
    dub = 0.68 * math.exp(-((phase - 0.30) / 0.065) ** 2)
    return min(1.15, lub + dub)


def _draw_heart(p: QPainter, center: QPointF, base_size: float, pulse: float) -> None:
    """Draw a smooth rose-crimson vector heart scaled by *pulse*."""
    s = base_size * (1.0 + 0.28 * pulse)
    p.save()
    p.translate(center)

    # Soft crimson aura on systolic peak
    if pulse > 0.05:
        glow = QRadialGradient(QPointF(0, 0), s * 1.45)
        glow.setColorAt(0.0, QColor(244, 63, 94, int(135 * pulse)))
        glow.setColorAt(1.0, QColor(244, 63, 94, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QPointF(0, 0), s * 1.45, s * 1.45)

    path = QPainterPath()
    path.moveTo(0.0, s * 0.42)
    path.cubicTo(-s * 0.68, s * 0.02, -s * 0.62, -s * 0.46, 0.0, -s * 0.14)
    path.cubicTo(s * 0.62, -s * 0.46, s * 0.68, s * 0.02, 0.0, s * 0.42)
    p.setPen(QPen(QColor(255, 255, 255, 160), 0.7))
    p.setBrush(QColor("#F43F5E") if pulse < 0.4 else QColor("#FB7185"))
    p.drawPath(path)
    p.restore()

# Simplified world continent outlines (lon, lat) for the observatory horizon map
_CONTINENTS: tuple[tuple[tuple[float, float], ...], ...] = (
    # North & Central America
    ((-168, 66), (-162, 55), (-148, 60), (-135, 57), (-125, 49), (-123, 38),
     (-117, 32), (-105, 20), (-92, 15), (-84, 9), (-78, 9), (-83, 15),
     (-90, 21), (-97, 26), (-90, 29), (-82, 25), (-80, 32), (-75, 36),
     (-70, 42), (-61, 46), (-55, 52), (-64, 60), (-80, 62), (-95, 69),
     (-128, 70), (-156, 71), (-168, 66)),
    # South America
    ((-78, 9), (-72, 12), (-62, 10), (-50, 1), (-35, -6), (-38, -14),
     (-42, -23), (-53, -33), (-62, -40), (-67, -54), (-74, -52), (-73, -38),
     (-70, -18), (-81, -5), (-78, 9)),
    # Greenland
    ((-52, 60), (-44, 60), (-22, 70), (-18, 81), (-48, 82), (-68, 76), (-52, 60)),
    # Europe
    ((-9, 37), (-9, 43), (-2, 43), (-5, 48), (2, 51), (8, 54), (6, 61),
     (18, 69), (28, 71), (44, 67), (58, 69), (58, 52), (42, 44), (29, 41),
     (23, 37), (16, 38), (12, 44), (5, 43), (-2, 36), (-9, 37)),
    # UK / Ireland
    ((-6, 50), (1, 51), (-2, 58), (-6, 57), (-6, 50)),
    # Africa
    ((-17, 15), (-13, 28), (-6, 36), (10, 37), (12, 33), (32, 31), (35, 27),
     (43, 12), (51, 12), (41, -2), (40, -15), (34, -26), (20, -35),
     (15, -26), (12, -12), (9, 4), (2, 6), (-8, 5), (-17, 15)),
    # Madagascar
    ((44, -25), (49, -12), (50, -18), (47, -25), (44, -25)),
    # Asia + Middle East
    ((28, 41), (36, 36), (35, 30), (43, 13), (59, 22), (56, 26), (50, 29),
     (61, 25), (68, 24), (73, 15), (78, 8), (85, 19), (92, 21), (98, 16),
     (103, 2), (104, 10), (109, 13), (108, 21), (121, 24), (122, 32),
     (120, 39), (128, 35), (130, 41), (141, 52), (142, 61), (162, 60),
     (178, 66), (170, 70), (135, 72), (104, 77), (73, 73), (58, 69),
     (58, 52), (48, 46), (40, 43), (28, 41)),
    # Japan
    ((130, 32), (136, 34), (141, 38), (145, 44), (140, 42), (135, 36), (130, 32)),
    # Indonesia / Borneo / Sumatra
    ((96, 5), (105, -6), (114, -8), (105, -2), (96, 5)),
    ((110, 1), (118, 5), (117, -3), (111, -3), (110, 1)),
    # Australia & NZ
    ((114, -22), (129, -14), (136, -12), (142, -11), (153, -27), (150, -37),
     (138, -35), (129, -32), (115, -34), (114, -22)),
    ((167, -46), (178, -37), (174, -41), (167, -46)),
)


def _solar_subpoint(utc_dt: QDateTime) -> tuple[float, float]:
    """Return (subsolar_lon_deg, declination_deg) for *utc_dt*."""
    doy = utc_dt.date().dayOfYear()
    t = utc_dt.time()
    hours = t.hour() + t.minute() / 60.0 + t.second() / 3600.0
    decl = -23.44 * math.cos(math.radians(360.0 * (doy + 10) / 365.24))
    lon = 180.0 - 15.0 * hours
    while lon > 180.0:
        lon -= 360.0
    while lon < -180.0:
        lon += 360.0
    return lon, decl


def _format_offset(seconds: int) -> str:
    sign = "+" if seconds >= 0 else "-"
    mins = abs(seconds) // 60
    h, m = divmod(mins, 60)
    if m:
        return f"UTC{sign}{jalali.fa_num(h)}:{jalali.fa_num(m, 2)}"
    return f"UTC{sign}{jalali.fa_num(h)}"


def _format_rel_diff(diff_sec: int) -> str:
    if abs(diff_sec) < 60:
        return "هم‌زمان"
    mins = abs(diff_sec) // 60
    h, m = divmod(mins, 60)
    dir_txt = "جلوتر" if diff_sec > 0 else "عقب‌تر"
    if h and m:
        return f"{jalali.fa_num(h)}:{jalali.fa_num(m, 2)} {dir_txt}"
    if h:
        return f"{jalali.fa_num(h)} ساعت {dir_txt}"
    return f"{jalali.fa_num(m)} دقیقه {dir_txt}"


def _solar_phase(hour_float: float) -> str:
    """Classify local solar phase: 'dawn' | 'day' | 'dusk' | 'night'."""
    if 5.25 <= hour_float < 7.25:
        return "dawn"
    if 7.25 <= hour_float < 17.25:
        return "day"
    if 17.25 <= hour_float < 19.5:
        return "dusk"
    return "night"


class WorldMapBanner(QWidget):
    """Observatory world map with live day/night terminator & city pins."""

    city_hovered = Signal(str)
    city_clicked = Signal(str)

    def __init__(self, family: str, pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.family = family
        self.pal = pal
        self.city_ids: list[str] = list(DEFAULT_CLOCK_IDS)
        self.active_city: str = ""
        self.offset_minutes: int = 0
        self.setMinimumHeight(188)
        self.setMaximumHeight(248)
        self.setMouseTracking(True)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(820, 228)

    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def set_cities(self, city_ids: list[str]) -> None:
        self.city_ids = list(city_ids)
        self.update()

    def set_active_city(self, city_id: str) -> None:
        if city_id != self.active_city:
            self.active_city = city_id
            self.update()

    def set_offset_minutes(self, minutes: int) -> None:
        self.offset_minutes = int(minutes)
        self.update()

    def _map_rect(self) -> QRectF:
        return QRectF(8, 8, max(80.0, self.width() - 16), max(60.0, self.height() - 16))

    def _project(self, lon: float, lat: float, mr: QRectF) -> QPointF:
        x = mr.left() + ((lon + 180.0) / 360.0) * mr.width()
        # Clamp polar extremes (-62..82) so inhabited continents fill cleanly
        lat_c = max(-60.0, min(82.0, lat))
        y = mr.top() + ((82.0 - lat_c) / 142.0) * mr.height()
        return QPointF(x, y)

    def mouseMoveEvent(self, event):  # noqa: N802
        mr = self._map_rect()
        pos = event.position()
        hit = ""
        for cid in self.city_ids:
            info = CITIES_BY_ID.get(cid)
            if not info:
                continue
            pt = self._project(info[4], info[5], mr)
            if (pt - pos).manhattanLength() <= 14.0:
                hit = cid
                break
        if hit != self.active_city:
            self.active_city = hit
            self.city_hovered.emit(hit)
            self.update()
        self.setCursor(Qt.CursorShape.PointingHandCursor if hit else Qt.CursorShape.ArrowCursor)

    def mousePressEvent(self, event):  # noqa: N802
        QToolTip.hideText()
        if event.button() == Qt.MouseButton.LeftButton and self.active_city:
            self.city_clicked.emit(self.active_city)

    def event(self, ev):  # noqa: N802
        if ev.type() == QEvent.Type.ToolTip:
            if self.active_city and self.active_city in CITIES_BY_ID:
                _cid, fa_name, _en, country_fa, _lon, _lat = CITIES_BY_ID[self.active_city]
                tz = QTimeZone(self.active_city.encode())
                utc_now = QDateTime.currentDateTimeUtc().addSecs(self.offset_minutes * 60)
                local_dt = utc_now.toTimeZone(tz) if tz.isValid() else utc_now
                lt = local_dt.time()
                h_float = lt.hour() + lt.minute() / 60.0
                phase = _solar_phase(h_float)
                phase_fa = {"day": "روز", "dawn": "طلوع", "dusk": "غروب", "night": "شب"}.get(phase, "")
                t_str = f"{jalali.fa_num(lt.hour(), 2)}:{jalali.fa_num(lt.minute(), 2)}"
                tag = " · پایتخت ایران ♥" if self.active_city == "Asia/Tehran" else f" · {country_fa}"
                QToolTip.showText(ev.globalPos(), f"{fa_name}{tag}\nساعت {t_str} ({phase_fa})", self)
            else:
                QToolTip.hideText()
            return True
        return super().event(ev)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        dark = self.pal.bg_top.startswith("#1") or self.pal.bg_top.startswith("#0")
        mr = self._map_rect()

        # Clip to rounded observatory panel
        clip = QPainterPath()
        clip.addRoundedRect(mr, 14, 14)
        p.save()
        p.setClipPath(clip)

        # Space / ocean gradient
        bg = QLinearGradient(mr.topLeft(), mr.bottomRight())
        if dark:
            bg.setColorAt(0.0, QColor("#09131F"))
            bg.setColorAt(0.5, QColor("#0D1C2B"))
            bg.setColorAt(1.0, QColor("#09181D"))
        else:
            bg.setColorAt(0.0, QColor("#E4EEF6"))
            bg.setColorAt(0.5, QColor("#DCEAF4"))
            bg.setColorAt(1.0, QColor("#D6EAE4"))
        p.fillRect(mr, bg)

        # Subtle latitude / longitude graticule
        p.setPen(QPen(QColor(255, 255, 255, 16 if dark else 45), 0.8))
        for lon in range(-150, 180, 30):
            p.drawLine(self._project(lon, 82, mr), self._project(lon, -60, mr))
        for lat in (-30, 0, 30, 60):
            p.drawLine(self._project(-180, lat, mr), self._project(180, lat, mr))

        # Continents
        land_col = QColor("#1D3849" if dark else "#B5CCD9")
        land_edge = QColor("#2D5668" if dark else "#93B2C4")
        p.setBrush(land_col)
        p.setPen(QPen(land_edge, 0.9))
        for poly in _CONTINENTS:
            qpoly = QPolygonF([self._project(lon, lat, mr) for lon, lat in poly])
            p.drawPolygon(qpoly)

        # Live solar day/night terminator overlay
        utc_now = QDateTime.currentDateTimeUtc().addSecs(self.offset_minutes * 60)
        sub_lon, decl = _solar_subpoint(utc_now)
        tan_d = math.tan(math.radians(decl if abs(decl) > 0.25 else (0.25 if decl >= 0 else -0.25)))
        dark_north = decl < 0

        night_pts: list[QPointF] = []
        steps = 72
        for i in range(steps + 1):
            lon = -180.0 + (360.0 * i / steps)
            val = -math.cos(math.radians(lon - sub_lon)) / tan_d
            lat = math.degrees(math.atan(val))
            night_pts.append(self._project(lon, lat, mr))

        edge_lat = 82.0 if dark_north else -60.0
        night_poly = QPolygonF(
            night_pts + [self._project(180.0, edge_lat, mr), self._project(-180.0, edge_lat, mr)]
        )
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(4, 10, 22, 128 if dark else 68))
        p.drawPolygon(night_poly)

        # Soft golden twilight terminator line
        p.setPen(QPen(QColor(245, 190, 90, 110 if dark else 140), 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPolyline(QPolygonF(night_pts))

        # Subsolar sun marker
        sun_pt = self._project(sub_lon, decl, mr)
        sun_glow = QRadialGradient(sun_pt, 24.0)
        sun_glow.setColorAt(0.0, QColor(255, 220, 110, 170))
        sun_glow.setColorAt(0.4, QColor(255, 195, 70, 55))
        sun_glow.setColorAt(1.0, QColor(255, 195, 70, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(sun_glow)
        p.drawEllipse(sun_pt, 24.0, 24.0)
        p.setBrush(QColor("#FFD66B"))
        p.drawEllipse(sun_pt, 4.2, 4.2)

        # City pins
        f = QFont(self.family)
        f.setPixelSize(10)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        fm = QFontMetricsF(f)

        placed_pills: list[QRectF] = []
        pin_rects: dict[str, QRectF] = {}
        for cid in self.city_ids:
            info = CITIES_BY_ID.get(cid)
            if info:
                pt0 = self._project(info[4], info[5], mr)
                pin_rects[cid] = QRectF(pt0.x() - 7, pt0.y() - 7, 14, 14)

        beat = _heartbeat_pulse()
        # Draw Tehran last so its pin & label stay on top
        ordered_cids = [c for c in self.city_ids if c != "Asia/Tehran"] + (
            ["Asia/Tehran"] if "Asia/Tehran" in self.city_ids else []
        )
        for cid in ordered_cids:
            info = CITIES_BY_ID.get(cid)
            if not info:
                continue
            _id, fa_name, _en, _co, lon, lat = info
            pt = self._project(lon, lat, mr)
            is_act = cid == self.active_city
            is_tehran = cid == "Asia/Tehran"

            tz = _zone(cid)
            loc = utc_now.toTimeZone(tz) if tz.isValid() else utc_now
            hr = loc.time().hour() + loc.time().minute() / 60.0
            phase = _solar_phase(hr)
            pin_col = (
                QColor("#10B981")
                if is_tehran
                else QColor("#F59E0B") if phase == "day" else QColor("#FB7185") if phase in ("dawn", "dusk") else QColor("#34D399")
            )

            # Halo
            halo_r = (14.0 + 3.0 * beat) if is_tehran else (14.0 if is_act else 9.0)
            halo = QRadialGradient(pt, halo_r)
            if is_tehran:
                halo.setColorAt(0.0, QColor(244, 63, 94, int(140 + 75 * beat)))
            else:
                halo.setColorAt(0.0, QColor(pin_col.red(), pin_col.green(), pin_col.blue(), 170 if is_act else 110))
            halo.setColorAt(1.0, QColor(pin_col.red(), pin_col.green(), pin_col.blue(), 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(halo)
            p.drawEllipse(pt, halo_r, halo_r)

            if is_tehran:
                _draw_heart(p, QPointF(pt.x(), pt.y() - 0.5), 7.5, beat)
            else:
                p.setBrush(pin_col)
                p.setPen(QPen(QColor("#FFFFFF"), 1.3))
                p.drawEllipse(pt, 4.3 if is_act else 3.2, 4.3 if is_act else 3.2)

            # Label pill with anti-overlap nudge against both earlier pills AND other city pins
            tw = fm.horizontalAdvance(fa_name) + 10.0
            cand_lx = max(mr.left() + 4, min(pt.x() - tw / 2.0, mr.right() - tw - 4))
            other_pins = [pr for ocid, pr in pin_rects.items() if ocid != cid]
            candidates = (
                (cand_lx, pt.y() - 21.0),
                (cand_lx, pt.y() + 8.0),
                (min(mr.right() - tw - 4, pt.x() + 9.0), pt.y() - 7.5),
                (max(mr.left() + 4, pt.x() - tw - 9.0), pt.y() - 7.5),
                (min(mr.right() - tw - 4, pt.x() + 9.0), pt.y() + 7.0),
            )
            pill = QRectF(cand_lx, pt.y() - 21.0, tw, 15.0)
            for cx_p, cy_p in candidates:
                if cy_p < mr.top() + 2 or cy_p + 15.0 > mr.bottom() - 2:
                    continue
                test = QRectF(cx_p, cy_p, tw, 15.0)
                if any(test.intersects(prev.adjusted(-2, -1, 2, 1)) for prev in placed_pills):
                    continue
                if any(test.intersects(op) for op in other_pins):
                    continue
                pill = test
                break
            placed_pills.append(pill)
            p.setPen(QPen(QColor("#10B981"), 0.9) if is_tehran else Qt.PenStyle.NoPen)
            p.setBrush(QColor(12, 20, 32, 215) if dark else QColor(255, 255, 255, 228))
            p.drawRoundedRect(pill, 5, 5)
            p.setPen(QColor("#FFFFFF") if dark else QColor("#111827"))
            p.drawText(pill, Qt.AlignmentFlag.AlignCenter, fa_name)

        p.restore()
        # Outer glass frame border
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(theme.qc(self.pal.border), 1.1))
        p.drawRoundedRect(mr, 14, 14)
        p.end()


def _paint_horological_dial(
    p: QPainter,
    center: QPointF,
    r: float,
    hour24: int,
    minute: int,
    sec: float,
    phase: str,
    phase_accent: QColor,
    en_name: str,
    family: str,
    dark: bool,
    is_tehran: bool = False,
    show_seconds: bool = True,
) -> None:
    """Paint the metallic bezel, solar-tinted watch dial, and animated hands."""
    cx, cy = center.x(), center.y()
    hour_float = hour24 + minute / 60.0 + sec / 3600.0

    # Outer bezel ambient glow
    aura = QRadialGradient(center, r * 1.18)
    aura.setColorAt(0.75, QColor(phase_accent.red(), phase_accent.green(), phase_accent.blue(), 34 if dark else 22))
    aura.setColorAt(1.0, QColor(phase_accent.red(), phase_accent.green(), phase_accent.blue(), 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(aura)
    p.drawEllipse(center, r * 1.18, r * 1.18)

    # Brushed metallic / glass bezel ring
    bezel = QConicalGradient(center, 135)
    if dark:
        bezel.setColorAt(0.0, QColor("#3A4B61"))
        bezel.setColorAt(0.25, QColor("#182230"))
        bezel.setColorAt(0.5, QColor("#4A5D76"))
        bezel.setColorAt(0.75, QColor("#161F2C"))
        bezel.setColorAt(1.0, QColor("#3A4B61"))
    else:
        bezel.setColorAt(0.0, QColor("#FFFFFF"))
        bezel.setColorAt(0.25, QColor("#C6D1DE"))
        bezel.setColorAt(0.5, QColor("#F1F5F9"))
        bezel.setColorAt(0.75, QColor("#BCC8D6"))
        bezel.setColorAt(1.0, QColor("#FFFFFF"))
    p.setBrush(bezel)
    p.setPen(QPen(QColor("#F59E0B") if is_tehran else QColor(0, 0, 0, 45 if dark else 28), max(0.8, 1.5 if is_tehran else 1.0)))
    p.drawEllipse(center, r, r)

    # Inner watch face dial (color reflects local solar phase!)
    face_r = r * 0.90
    face = QRadialGradient(QPointF(cx - face_r * 0.25, cy - face_r * 0.25), face_r * 1.35)
    if phase == "day":
        face.setColorAt(0.0, QColor("#FFFDF8") if not dark else QColor("#213245"))
        face.setColorAt(1.0, QColor("#EAEFF5") if not dark else QColor("#121D2B"))
        num_col = QColor("#1A2332") if not dark else QColor("#F3F7FC")
        tick_col = QColor(30, 41, 59, 95) if not dark else QColor(240, 248, 255, 85)
    elif phase in ("dawn", "dusk"):
        face.setColorAt(0.0, QColor("#38233C") if dark else QColor("#FFF5F0"))
        face.setColorAt(1.0, QColor("#17192D") if dark else QColor("#F5E4EB"))
        num_col = QColor("#FFF3EB") if dark else QColor("#2D1C2B")
        tick_col = QColor(255, 220, 210, 90) if dark else QColor(80, 40, 60, 85)
    else:
        face.setColorAt(0.0, QColor("#111B2E"))
        face.setColorAt(1.0, QColor("#080D18"))
        num_col = QColor("#E2F5EE")
        tick_col = QColor(180, 220, 210, 75)

    p.setBrush(face)
    p.setPen(QPen(QColor(255, 255, 255, 28 if dark else 150), max(0.6, r * 0.016)))
    p.drawEllipse(center, face_r, face_r)

    if phase == "night" and r >= 18.0:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(220, 245, 255, 95))
        s_sc = max(0.45, r / 58.0)
        for sx, sy, sr in ((-0.42, -0.35, 1.1), (0.38, -0.44, 0.9), (-0.25, 0.45, 0.8), (0.45, 0.30, 1.0)):
            p.drawEllipse(QPointF(cx + sx * face_r, cy + sy * face_r), sr * s_sc, sr * s_sc)

    arc_r = face_r * 0.94
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(phase_accent.red(), phase_accent.green(), phase_accent.blue(), 110), max(1.1, r * 0.032),
                  Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    span_deg = int(round((hour_float / 24.0) * 360.0))
    p.drawArc(QRectF(cx - arc_r, cy - arc_r, arc_r * 2, arc_r * 2), 90 * 16, -span_deg * 16)

    step_ticks = 1 if r >= 30.0 else 5
    for i in range(0, 60, step_ticks):
        ang = math.radians(i * 6.0 - 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        if i % 5 == 0:
            r1 = face_r * 0.76
            r2 = face_r * 0.88
            w_t = max(1.0, (2.4 if i % 15 == 0 else 1.7) * min(1.2, r / 56.0))
            p.setPen(QPen(phase_accent if i == 0 else num_col, w_t,
                          Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        else:
            r1 = face_r * 0.83
            r2 = face_r * 0.88
            p.setPen(QPen(tick_col, max(0.6, 0.9 * (r / 56.0)), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(cx + ca * r1, cy + sa * r1), QPointF(cx + ca * r2, cy + sa * r2))

    if r >= 30.0 and en_name:
        wf = QFont(family)
        wf.setPixelSize(max(6, int(face_r * 0.14)))
        wf.setWeight(QFont.Weight.DemiBold)
        p.setFont(wf)
        p.setPen(QColor(num_col.red(), num_col.green(), num_col.blue(), 90))
        p.drawText(QRectF(cx - face_r * 0.7, cy + face_r * 0.24, face_r * 1.4, face_r * 0.28),
                   Qt.AlignmentFlag.AlignCenter, en_name.upper())

    h_ang = ((hour24 % 12) + minute / 60.0 + sec / 3600.0) * 30.0
    m_ang = (minute + sec / 60.0) * 6.0
    s_ang = sec * 6.0
    h_sc = max(0.45, r / 56.0)

    def draw_hand(deg: float, length: float, tail: float, width: float, color: QColor, shadow: bool = True):
        p.save()
        p.translate(center)
        p.rotate(deg)
        if shadow:
            p.setPen(QPen(QColor(0, 0, 0, 75), width + 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(0.8, tail + 1.2), QPointF(0.8, -length + 1.2))
        p.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(0.0, tail), QPointF(0.0, -length))
        p.restore()

    draw_hand(h_ang, face_r * 0.50, face_r * 0.10, max(1.5, 3.6 * h_sc), num_col)
    draw_hand(m_ang, face_r * 0.72, face_r * 0.12, max(1.1, 2.4 * h_sc), num_col)
    if show_seconds:
        draw_hand(s_ang, face_r * 0.80, face_r * 0.20, max(0.8, 1.25 * h_sc), phase_accent, shadow=False)

    cap_r = max(1.6, 4.0 * h_sc)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(phase_accent)
    p.drawEllipse(center, cap_r, cap_r)
    p.setBrush(QColor("#FFFFFF"))
    p.drawEllipse(center, cap_r * 0.38, cap_r * 0.38)


def _solar_phase_style(hour_float: float) -> tuple[str, QColor, str]:
    phase = _solar_phase(hour_float)
    if phase == "day":
        return phase, QColor("#F59E0B"), "روز"
    if phase == "dawn":
        return phase, QColor("#FB923C"), "طلوع"
    if phase == "dusk":
        return phase, QColor("#EC4899"), "غروب"
    return phase, QColor("#22C58B"), "شب"


def paint_analog_clock_card(
    p: QPainter,
    rect: QRectF,
    city_id: str,
    family: str,
    pal: theme.Palette | None = None,
    offset_minutes: int = 0,
    hover: float = 0.0,
    removable: bool = False,
    close_hover: bool = False,
    close_rect: QRectF | None = None,
    draw_card_chrome: bool = True,
    text_col: QColor | None = None,
    muted_col: QColor | None = None,
) -> None:
    """Shared scalable horological clock card painter for Tab 3 AND Desktop Widgets."""
    p.save()
    p.setRenderHints(
        QPainter.RenderHint.Antialiasing
        | QPainter.RenderHint.TextAntialiasing
        | QPainter.RenderHint.SmoothPixmapTransform
    )
    p.setClipRect(rect)

    if pal is None:
        pal = theme.DARK
    dark = theme.qc(pal.bg_top).lightness() < 128 if text_col is None else (text_col.lightness() > 128)
    fg = text_col if text_col is not None else theme.qc(pal.text)
    muted = muted_col if muted_col is not None else theme.qc(pal.muted)

    info = CITIES_BY_ID.get(city_id, (city_id, city_id, city_id, "", 0, 0))
    _cid, fa_name, en_name, country_fa, _lon, _lat = info
    tz = _zone(city_id)
    ref_tz = QTimeZone(b"Asia/Tehran")

    utc_now = QDateTime.currentDateTimeUtc().addSecs(offset_minutes * 60)
    local_dt = utc_now.toTimeZone(tz) if tz.isValid() else utc_now
    ref_dt = utc_now.toTimeZone(ref_tz) if ref_tz.isValid() else utc_now

    lt = local_dt.time()
    hour24 = lt.hour()
    minute = lt.minute()
    sec = lt.second() + lt.msec() / 1000.0
    hour_float = hour24 + minute / 60.0 + sec / 3600.0
    phase, phase_accent, phase_label = _solar_phase_style(hour_float)
    is_tehran = city_id == "Asia/Tehran"

    base_w, base_h = (rect.width(), rect.height()) if draw_card_chrome else (176.0, 210.0)
    s = 1.0 if draw_card_chrome else min(rect.width() / 176.0, rect.height() / 210.0)
    card_rect = rect

    if draw_card_chrome:
        beat = _heartbeat_pulse() if is_tehran else 0.0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 50 if dark else 18))
        p.drawRoundedRect(card_rect.translated(0, 3), 18, 18)

        card_bg = QLinearGradient(card_rect.topLeft(), card_rect.bottomRight())
        if is_tehran:
            if dark:
                card_bg.setColorAt(0.0, QColor(theme._mix(pal.bg_top, "#10B981", 0.14 + 0.05 * hover)))
                card_bg.setColorAt(0.55, QColor(theme._mix(pal.bg_bottom, "#0B5F45", 0.10)))
                card_bg.setColorAt(1.0, QColor(pal.bg_bottom))
            else:
                card_bg.setColorAt(0.0, QColor("#F3FDF9"))
                card_bg.setColorAt(1.0, QColor(theme._mix("#ECF8F3", "#F59E0B", 0.05 + 0.04 * hover)))
        else:
            if dark:
                card_bg.setColorAt(0.0, QColor(theme._mix(pal.bg_top, phase_accent.name(), 0.06 + 0.05 * hover)))
                card_bg.setColorAt(1.0, QColor(pal.bg_bottom))
            else:
                card_bg.setColorAt(0.0, QColor("#FFFFFF"))
                card_bg.setColorAt(1.0, QColor(theme._mix("#F4F7FA", phase_accent.name(), 0.05 + 0.05 * hover)))
        p.setBrush(card_bg)
        if is_tehran:
            p.setPen(QPen(QColor(16, 185, 129, int(155 + 75 * hover)), 1.65))
        else:
            border_col = QColor(phase_accent.red(), phase_accent.green(), phase_accent.blue(), int(70 + 130 * hover))
            p.setPen(QPen(border_col if hover > 0.1 else theme.qc(pal.border), 1.25))
        p.drawRoundedRect(card_rect, 18, 18)

    # Solar phase badge top-right
    pf = QFont(family)
    pf.setPixelSize(max(7, int(round(10.0 * s))))
    pf.setWeight(QFont.Weight.Bold)
    p.setFont(pf)
    pill_w = 40.0 * s
    pill_h = 18.0 * s
    phase_pill = QRectF(card_rect.right() - pill_w - 10.0 * s, card_rect.top() + 8.0 * s, pill_w, pill_h)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(phase_accent.red(), phase_accent.green(), phase_accent.blue(), 42))
    p.drawRoundedRect(phase_pill, 9.0 * s, 9.0 * s)
    p.setPen(phase_accent)
    p.drawText(phase_pill, Qt.AlignmentFlag.AlignCenter, phase_label)

    if is_tehran and draw_card_chrome:
        beat = _heartbeat_pulse()
        base_pill = QRectF(card_rect.right() - 102, card_rect.top() + 9, 42, 20)
        p.setPen(QPen(QColor(16, 185, 129, 120), 0.9))
        p.setBrush(QColor(16, 185, 129, 34))
        p.drawRoundedRect(base_pill, 10, 10)
        p.setPen(QColor("#10B981") if not dark else QColor("#6EE7B7"))
        p.drawText(base_pill, Qt.AlignmentFlag.AlignCenter, "پایتخت")
        _draw_heart(p, QPointF(card_rect.right() - 115, card_rect.top() + 19), 7.8, beat)

    if removable and hover > 0.05 and close_rect is not None:
        p.setOpacity(hover)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#EF4444" if close_hover else theme._mix(pal.bg_top, pal.text, 0.15)))
        p.drawEllipse(close_rect)
        p.setPen(QPen(QColor("#FFFFFF") if close_hover else theme.qc(pal.text), 1.6))
        c = close_rect.center()
        p.drawLine(QPointF(c.x() - 4, c.y() - 4), QPointF(c.x() + 4, c.y() + 4))
        p.drawLine(QPointF(c.x() + 4, c.y() - 4), QPointF(c.x() - 4, c.y() + 4))
        p.setOpacity(1.0)

    # Dial size + vertical anchor
    if draw_card_chrome:
        dial_d = min(card_rect.width() - 42.0, 126.0)
        r = dial_d / 2.0
        cx = card_rect.center().x()
        cy = card_rect.top() + 33.0 + r
    else:
        dial_d = min(card_rect.width() * 0.56, card_rect.height() * 0.48)
        r = max(14.0, dial_d / 2.0)
        cx = card_rect.center().x()
        cy = card_rect.top() + 26.0 * s + r
    center = QPointF(cx, cy)

    _paint_horological_dial(
        p, center, r, hour24, minute, sec, phase, phase_accent,
        en_name, family, dark, is_tehran=is_tehran, show_seconds=True,
    )

    y_base = cy + r + (8.0 if draw_card_chrome else 6.0 * s)
    nf = QFont(family)
    nf.setPixelSize(max(9, int(round((14 if draw_card_chrome else 12.5) * s))))
    nf.setWeight(QFont.Weight.Bold)
    p.setFont(nf)
    p.setPen(fg)
    city_lbl = f"{fa_name}  ·  {country_fa}" if (country_fa and card_rect.width() >= 150) else fa_name
    p.drawText(QRectF(card_rect.left() + 8.0 * s, y_base, card_rect.width() - 16.0 * s, 19.0 * s),
               Qt.AlignmentFlag.AlignCenter, city_lbl)

    df = QFont(family)
    df.setPixelSize(max(10, int(round((18 if draw_card_chrome else 16.0) * s))))
    df.setWeight(QFont.Weight.Black)
    p.setFont(df)
    p.setPen(phase_accent)
    clock_str = "\u200e" + f"{jalali.fa_num(hour24, 2)}:{jalali.fa_num(minute, 2)}:{jalali.fa_num(lt.second(), 2)}"
    p.drawText(QRectF(card_rect.left() + 8.0 * s, y_base + 19.0 * s, card_rect.width() - 16.0 * s, 22.0 * s),
               Qt.AlignmentFlag.AlignCenter, clock_str)

    utc_off = tz.offsetFromUtc(utc_now) if tz.isValid() else 0
    ref_off = ref_tz.offsetFromUtc(utc_now) if ref_tz.isValid() else 12600
    rel_txt = _format_rel_diff(utc_off - ref_off)
    day_diff = ref_dt.date().daysTo(local_dt.date())
    day_txt = "امروز" if day_diff == 0 else ("فردا" if day_diff > 0 else "دیروز")

    ldate = local_dt.date()
    gy, gm, gd = ldate.year(), ldate.month(), ldate.day()
    _jy, jm, jd = jalali.gregorian_to_jalali(gy, gm, gd)
    wday = jalali.WEEKDAYS[(ldate.dayOfWeek() + 1) % 7]
    full_date = f"{wday} {jalali.fa_num(jd)} {jalali.MONTHS[jm - 1]}  •  {jalali.fa_num(gd)} {GREG_MONTHS_FA[gm - 1]}"
    short_date = f"{jalali.fa_num(jd)} {jalali.MONTHS[jm - 1]}  •  {jalali.fa_num(gd)} {jalali.GREG_MONTHS_SHORT[gm - 1]}"

    dtf = QFont(family)
    dtf.setPixelSize(max(7, int(round((10 if draw_card_chrome else 9.0) * s))))
    dtf.setWeight(QFont.Weight.DemiBold)
    p.setFont(dtf)
    dt_fm = QFontMetricsF(dtf)
    max_date_w = card_rect.width() - 14.0 * s
    date_shown = full_date if dt_fm.horizontalAdvance(full_date) <= max_date_w else short_date
    if day_diff != 0:
        p.setPen(QColor("#FBBF24") if dark else QColor("#D97706"))
    else:
        p.setPen(QColor(fg.red(), fg.green(), fg.blue(), 205))
    p.drawText(QRectF(card_rect.left() + 7.0 * s, y_base + 41.0 * s, max_date_w, 16.0 * s),
               Qt.AlignmentFlag.AlignCenter, date_shown)

    sf = QFont(family)
    sf.setPixelSize(max(7, int(round((10 if draw_card_chrome else 8.8) * s))))
    p.setFont(sf)
    p.setPen(muted)
    p.drawText(
        QRectF(card_rect.left() + 7.0 * s, y_base + 57.0 * s, max_date_w, 16.0 * s),
        Qt.AlignmentFlag.AlignCenter,
        f"{day_txt}  •  {rel_txt}  •  {_format_offset(utc_off)}",
    )
    p.restore()


def paint_world_clocks_strip(
    p: QPainter,
    rect: QRectF,
    city_ids: list[str] | None,
    family: str,
    text_col: QColor,
    accent_col: QColor,
    shadow: bool = True,
) -> None:
    """Paint a multi-city live World Clocks strip matching Tab 3's horological dials."""
    p.save()
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    p.setClipRect(rect)

    chosen = [c for c in (city_ids or []) if c in CITIES_BY_ID][:4]
    if not chosen:
        chosen = list(DEFAULT_CLOCK_IDS[:4])
    n = len(chosen)
    s = min(rect.width() / 324.0, rect.height() / 128.0)
    dark = text_col.lightness() > 128
    muted = QColor(text_col)
    muted.setAlpha(182)

    utc_now = QDateTime.currentDateTimeUtc()
    ref_tz = QTimeZone(b"Asia/Tehran")
    ref_dt = utc_now.toTimeZone(ref_tz) if ref_tz.isValid() else utc_now

    pad_x = 6.0 * s
    gap = 6.0 * s
    cell_w = max(44.0, (rect.width() - pad_x * 2 - gap * (n - 1)) / n)
    dial_r = max(12.0, min(cell_w * 0.34, rect.height() * 0.25))

    for i, cid in enumerate(chosen):
        x0 = rect.right() - pad_x - (i + 1) * cell_w - i * gap
        cell = QRectF(x0, rect.top() + 4.0 * s, cell_w, rect.height() - 8.0 * s)

        p.setPen(QPen(QColor(255, 255, 255, 28) if dark else QColor(15, 23, 42, 24), 0.9))
        p.setBrush(QColor(255, 255, 255, 16) if dark else QColor(15, 23, 42, 10))
        p.drawRoundedRect(cell, 10.0 * s, 10.0 * s)

        info = CITIES_BY_ID.get(cid, (cid, cid, cid, "", 0, 0))
        _c, fa_name, en_name, _country, _lon, _lat = info
        tz = _zone(cid)
        local_dt = utc_now.toTimeZone(tz) if tz.isValid() else utc_now
        lt = local_dt.time()
        hour24, minute = lt.hour(), lt.minute()
        sec = lt.second() + lt.msec() / 1000.0
        phase, phase_accent, _lbl = _solar_phase_style(hour24 + minute / 60.0 + sec / 3600.0)

        dc = QPointF(cell.center().x(), cell.top() + 8.0 * s + dial_r)
        _paint_horological_dial(
            p, dc, dial_r, hour24, minute, sec, phase, phase_accent,
            "", family, dark, is_tehran=(cid == "Asia/Tehran"), show_seconds=True,
        )

        # City name
        y_tx = dc.y() + dial_r + 4.0 * s
        fn = QFont(family)
        fn.setPixelSize(max(8, int(round(10.5 * s))))
        fn.setWeight(QFont.Weight.Bold)
        p.setFont(fn)
        p.setPen(text_col)
        p.drawText(QRectF(cell.left() + 3, y_tx, cell.width() - 6, 15.0 * s), Qt.AlignmentFlag.AlignCenter, fa_name)

        # Digital time
        ft = QFont(family)
        ft.setPixelSize(max(9, int(round(12.5 * s))))
        ft.setWeight(QFont.Weight.Black)
        p.setFont(ft)
        p.setPen(phase_accent)
        t_str = "\u200e" + f"{jalali.fa_num(hour24, 2)}:{jalali.fa_num(minute, 2)}"
        p.drawText(QRectF(cell.left() + 3, y_tx + 15.0 * s, cell.width() - 6, 16.0 * s), Qt.AlignmentFlag.AlignCenter, t_str)

        # Day diff / offset
        day_diff = ref_dt.date().daysTo(local_dt.date())
        day_txt = "امروز" if day_diff == 0 else ("فردا" if day_diff > 0 else "دیروز")
        fs = QFont(family)
        fs.setPixelSize(max(7, int(round(8.5 * s))))
        p.setFont(fs)
        p.setPen(QColor("#FBBF24") if day_diff != 0 else muted)
        p.drawText(QRectF(cell.left() + 3, y_tx + 31.0 * s, cell.width() - 6, 13.0 * s), Qt.AlignmentFlag.AlignCenter, day_txt)

    p.restore()


class AnalogClockCard(QWidget):
    """Luxury circular analog + digital clock card for a single city."""

    remove_requested = Signal(str)
    hovered = Signal(str)
    pin_city_widget = Signal(str)
    pin_strip_widget = Signal()

    def __init__(self, city_id: str, family: str, pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.city_id = city_id
        self.family = family
        self.pal = pal
        self.tz = _zone(city_id)
        self.ref_tz = QTimeZone(b"Asia/Tehran")
        self.offset_minutes = 0
        self.removable = True
        self._hover = 0.0
        self._close_hover = False
        self.setMouseTracking(True)
        self.setMinimumSize(196, 268)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(268)

        self._anim = QPropertyAnimation(self, b"hover_val", self)
        self._anim.setDuration(160)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(228, 268)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(196, 268)

    def _get_hover(self) -> float:
        return self._hover

    def _set_hover(self, v: float) -> None:
        self._hover = v
        self.update()

    hover_val = Property(float, _get_hover, _set_hover)

    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def set_offset_minutes(self, minutes: int) -> None:
        self.offset_minutes = int(minutes)
        self.update()

    def set_removable(self, value: bool) -> None:
        self.removable = bool(value)
        self.update()

    def _close_rect(self) -> QRectF:
        return QRectF(12, 12, 22, 22)

    def enterEvent(self, event):  # noqa: N802
        self._anim.stop()
        self._anim.setEndValue(1.0)
        self._anim.start()
        self.hovered.emit(self.city_id)

    def leaveEvent(self, event):  # noqa: N802
        self._close_hover = False
        self._anim.stop()
        self._anim.setEndValue(0.0)
        self._anim.start()
        self.hovered.emit("")

    def mouseMoveEvent(self, event):  # noqa: N802
        if self.removable:
            ch = self._close_rect().contains(event.position())
            if ch != self._close_hover:
                self._close_hover = ch
                self.setCursor(Qt.CursorShape.PointingHandCursor if ch else Qt.CursorShape.ArrowCursor)
                self.update()

    def mousePressEvent(self, event):  # noqa: N802
        if (
            self.removable
            and event.button() == Qt.MouseButton.LeftButton
            and self._close_rect().contains(event.position())
        ):
            QToolTip.hideText()
            self.remove_requested.emit(self.city_id)
            return
        super().mousePressEvent(event)

    def contextMenuEvent(self, event):  # noqa: N802
        info = CITIES_BY_ID.get(self.city_id, (self.city_id, self.city_id, self.city_id, "", 0, 0))
        fa_name = info[1]
        is_dark = theme.qc(self.pal.bg_top).lightness() < 128
        accent = theme.qc(self.pal.accent).name()
        menu = QMenu(self)
        menu.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        menu.setFont(QFont(self.family, 10))
        act_city = menu.addAction(svg_qicon("world_clock", accent, 18), f"ویجت دسکتاپ: {fa_name}")
        act_city.triggered.connect(lambda: self.pin_city_widget.emit(self.city_id))
        act_strip = menu.addAction(svg_qicon("globe", accent, 18), "ویجت نوار ساعت‌های جهانی")
        act_strip.triggered.connect(self.pin_strip_widget.emit)
        if self.removable:
            menu.addSeparator()
            ic_del = svg_qicon("trash", "#F87171" if is_dark else "#DC2626", 18)
            act_del = menu.addAction(ic_del, "حذف شهر از لیست")
            act_del.triggered.connect(lambda: self.remove_requested.emit(self.city_id))
        menu.exec(event.globalPos())

    def event(self, ev):  # noqa: N802
        if ev.type() == QEvent.Type.ToolTip and self.removable:
            pos = QPointF(ev.pos())
            if self._close_rect().contains(pos):
                QToolTip.showText(ev.globalPos(), "حذف شهر از لیست", self)
                return True
            QToolTip.hideText()
        return super().event(ev)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        card_rect = QRectF(2, 2, self.width() - 4, self.height() - 4)
        paint_analog_clock_card(
            p,
            card_rect,
            self.city_id,
            self.family,
            pal=self.pal,
            offset_minutes=self.offset_minutes,
            hover=self._hover,
            removable=self.removable,
            close_hover=self._close_hover,
            close_rect=self._close_rect(),
            draw_card_chrome=True,
        )
        p.end()


class WorldClockTab(QWidget):
    """Complete World Clock tab with live map, circular clocks & time-shift scrubber."""

    clocks_changed = Signal(list)
    pin_city_widget = Signal(str)
    pin_strip_widget = Signal()
    widget_requested = Signal()

    def __init__(self, family: str, pal: theme.Palette, city_ids: list[str] | None = None, parent=None):
        super().__init__(parent)
        self.family = family
        self.pal = pal
        self.city_ids: list[str] = [c for c in (city_ids or DEFAULT_CLOCK_IDS) if c in CITIES_BY_ID]
        if not self.city_ids:
            self.city_ids = list(DEFAULT_CLOCK_IDS)
        self.cards: list[AnalogClockCard] = []
        self._cols = 0
        self._offset_minutes = 0
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        self._build()

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(40)  # smooth 25fps sweeping second hand when visible
        self._tick_timer.timeout.connect(self._tick)

    def _build(self) -> None:
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 8, 10, 10)
        v.setSpacing(10)

        # 1. Top Control Strip
        bar = QFrame()
        bar.setObjectName("Card")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 7, 12, 7)
        bl.setSpacing(8)

        self.lb_master_clock = QLabel("")
        mf = QFont(self.family)
        mf.setPixelSize(13)
        mf.setWeight(QFont.Weight.Bold)
        self.lb_master_clock.setFont(mf)
        bl.addWidget(self.lb_master_clock)

        bl.addStretch(1)

        self.cb_city_add = QComboBox()
        self.cb_city_add.setFixedWidth(185)
        self.cb_city_add.setFixedHeight(30)
        self.cb_city_add.setMaxVisibleItems(14)
        for cid, fa_name, _en, country, _lon, _lat in CITY_CATALOG:
            self.cb_city_add.addItem(f"{fa_name} ({country})", cid)
        bl.addWidget(self.cb_city_add)

        self.btn_add_city = GButton("افزودن شهر", "plus", accent=True)
        self.btn_add_city.setFixedHeight(30)
        self.btn_add_city.clicked.connect(self._on_add_city)
        bl.addWidget(self.btn_add_city)

        self.btn_reset_cities = StudioIconButton("reset", "پیش‌فرض")
        self.btn_reset_cities.setFixedHeight(30)
        self.btn_reset_cities.setToolTip(
            "بازگرداندن ۸ شهر پیش‌فرض: تهران، لندن، نیویورک، توکیو، دبی، آنکارا، پکن، برازیلیا"
        )
        self.btn_reset_cities.clicked.connect(self._on_reset_cities)
        bl.addWidget(self.btn_reset_cities)

        v.addWidget(bar)

        # 2. Live Solar Terminator World Map
        self.world_map = WorldMapBanner(self.family, self.pal)
        self.world_map.set_cities(self.city_ids)
        v.addWidget(self.world_map)

        # 3. Scrollable Circular Clocks Grid
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.viewport().setAutoFillBackground(False)

        self.grid_host = QWidget()
        self.grid_host.setObjectName("Page")
        self.grid_lay = QGridLayout(self.grid_host)
        self.grid_lay.setContentsMargins(2, 2, 2, 2)
        self.grid_lay.setSpacing(12)
        self.grid_lay.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(self.grid_host)
        v.addWidget(scroll, 1)

        # 4. Time-Comparison Scrubber Bar
        scrub = QFrame()
        scrub.setObjectName("Card")
        sl = QHBoxLayout(scrub)
        sl.setContentsMargins(12, 6, 12, 6)
        sl.setSpacing(10)

        tag = QLabel("مقایسه ساعت")
        tag.setObjectName("SectionTitle")
        sl.addWidget(tag)

        self.sl_offset = QSlider(Qt.Orientation.Horizontal)
        self.sl_offset.setInvertedAppearance(True)
        self.sl_offset.setRange(-720, 720)
        self.sl_offset.setSingleStep(30)
        self.sl_offset.setPageStep(60)
        self.sl_offset.setValue(0)
        self.sl_offset.valueChanged.connect(self._on_offset_changed)
        sl.addWidget(self.sl_offset, 1)

        self.lb_offset = QLabel("زمان زنده")
        self.lb_offset.setObjectName("Hint")
        self.lb_offset.setFixedWidth(100)
        self.lb_offset.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sl.addWidget(self.lb_offset)

        self.btn_live = StudioIconButton("today", "اکنون")
        self.btn_live.setFixedHeight(26)
        self.btn_live.clicked.connect(lambda: self.sl_offset.setValue(0))
        sl.addWidget(self.btn_live)

        v.addWidget(scrub)

        self._rebuild_cards()
        self._tick()

    def _target_cols(self) -> int:
        w = self.width()
        if w >= 940:
            return 4
        if w >= 680:
            return 3
        return 2

    def _rebuild_cards(self) -> None:
        while self.grid_lay.count():
            item = self.grid_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        for c in range(6):
            self.grid_lay.setColumnStretch(c, 0)
        self.cards.clear()

        cols = self._target_cols()
        self._cols = cols
        removable = len(self.city_ids) > 1
        for idx, cid in enumerate(self.city_ids):
            card = AnalogClockCard(cid, self.family, self.pal, self.grid_host)
            card.set_offset_minutes(self._offset_minutes)
            card.set_removable(removable)
            card.remove_requested.connect(self._on_remove_city)
            card.hovered.connect(self.world_map.set_active_city)
            card.pin_city_widget.connect(self.pin_city_widget.emit)
            card.pin_strip_widget.connect(self.pin_strip_widget.emit)
            self.grid_lay.addWidget(card, idx // cols, idx % cols)
            self.cards.append(card)
        for c in range(cols):
            self.grid_lay.setColumnStretch(c, 1)
        rows = (len(self.city_ids) + cols - 1) // cols
        total_h = rows * 268 + max(0, rows - 1) * 12 + 6
        self.grid_host.setMinimumHeight(total_h)
        self.grid_lay.activate()
        self.grid_host.updateGeometry()
        self.grid_host.adjustSize()
        self.world_map.set_cities(self.city_ids)

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        cols = self._target_cols()
        if self.cards and self._cols != cols:
            self._rebuild_cards()

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        self._tick_timer.start()
        self._tick()

    def hideEvent(self, event):  # noqa: N802
        self._tick_timer.stop()
        super().hideEvent(event)

    def _tick(self) -> None:
        utc_now = QDateTime.currentDateTimeUtc().addSecs(self._offset_minutes * 60)
        tehran_tz = QTimeZone(b"Asia/Tehran")
        t_dt = utc_now.toTimeZone(tehran_tz)
        tt = t_dt.time()
        ut = utc_now.time()
        mode_tag = "زنده" if self._offset_minutes == 0 else "پیش‌نمایش"
        self.lb_master_clock.setText(
            f"ساعت جهانی ({mode_tag})  •  تهران "
            f"{jalali.fa_num(tt.hour(), 2)}:{jalali.fa_num(tt.minute(), 2)}:{jalali.fa_num(tt.second(), 2)}"
            f"  |  UTC {jalali.fa_num(ut.hour(), 2)}:{jalali.fa_num(ut.minute(), 2)}"
        )
        for card in self.cards:
            card.update()
        self.world_map.update()

    def _on_offset_changed(self, minutes: int) -> None:
        self._offset_minutes = int(minutes)
        if minutes == 0:
            self.lb_offset.setText("زمان زنده")
        else:
            sign = "+" if minutes > 0 else "-"
            h, m = divmod(abs(minutes), 60)
            self.lb_offset.setText(f"{sign}{jalali.fa_num(h)}:{jalali.fa_num(m, 2)} ساعت")
        self.world_map.set_offset_minutes(minutes)
        for card in self.cards:
            card.set_offset_minutes(minutes)
        self._tick()

    def _on_add_city(self) -> None:
        cid = str(self.cb_city_add.currentData() or "")
        if not cid or cid in self.city_ids:
            return
        self.city_ids.append(cid)
        self._rebuild_cards()
        self.clocks_changed.emit(list(self.city_ids))

    def _on_remove_city(self, cid: str) -> None:
        if len(self.city_ids) <= 1 or cid not in self.city_ids:
            return
        self.city_ids.remove(cid)
        self._rebuild_cards()
        self.clocks_changed.emit(list(self.city_ids))

    def _on_reset_cities(self) -> None:
        self.city_ids = list(DEFAULT_CLOCK_IDS)
        self._rebuild_cards()
        self.clocks_changed.emit(list(self.city_ids))

    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.world_map.set_palette(pal)
        self.btn_add_city.set_palette_theme(pal)
        self.btn_reset_cities.set_palette_theme(pal)
        self.btn_live.set_palette_theme(pal)
        for card in self.cards:
            card.set_palette(pal)
        self.update()
