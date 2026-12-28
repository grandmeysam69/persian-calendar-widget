"""Persian calendar desktop widget for Windows 11.

A frameless, per-pixel-transparent overlay that can be locked into the desktop
(click-through) and is controlled entirely from the system tray.
"""
from __future__ import annotations

import json
import os
import platform
import sys
import threading
import time
import urllib.request
import uuid
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QCursor,
    QFont,
    QFontDatabase,
    QGuiApplication,
    QIcon,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

import datasource
import jalali
import layout as layout_mod
import market_weather
import reminders as rem_mod
import sound_fx
import styles
import theme
import worlddays
from layout import Layout
from monthview import MonthPopup
from widget import DateWidget

APP_NAME = "PersianCalendarWidget"
APP_VERSION = "1.1"
INSTALL_PING_URL = (
    "https://script.google.com/macros/s/"
    "AKfycbwZ3rCoBmwZBrtg7qhf0PZe7AjX_OPd5-t2as-AZtiqCFY35Hw_nKHp9odPdOjfrPLZ7A/exec"
)
CONFIG_FILE = datasource.APP_DIR / "config.json"
ASSETS = Path(__file__).resolve().parent / "assets"

DEFAULTS: dict = {
    "style": "day_month_year",
    "theme": "silver",
    "bg_style": "aura",
    "bg_scale": 1.0,
    "bg_spread": 0.55,
    "bg_alpha": 0.60,
    "font_size": 56,
    "opacity": 1.0,
    "locked": True,
    "z_mode": "desktop",
    "shadow": True,
    "ui_theme": "nordic_slate",
    "ui_theme_v2": False,
    "city": "تهران",
    "custom_color": "#7DE3FF",
    "layout": None,
    "refresh_hours": 0,
    "x": None,
    "y": None,
    "widgets": None,
    "board_loose": [],
    "world_clocks": [
        "Asia/Tehran",
        "Europe/London",
        "America/New_York",
        "Asia/Tokyo",
        "Asia/Dubai",
        "Asia/Ankara",
        "Asia/Shanghai",
        "America/Brasilia",
    ],
    "world_clocks_v3": False,
    "win_w": 1080,
    "win_h": 820,
    "weather_anim": True,
    "market_currency": "both",
    "weather_refresh_min": 30,
    "crypto_refresh_min": 0.5,
    "global_refresh_min": 1.0,
    "drawer_cal_rem_open": True,
    "drawer_cal_occ_open": True,
    "drawer_inspector_open": True,
    "prayer_reminders": {
        "fajr": False, "sunrise": False, "dhuhr": False,
        "sunset": False, "maghrib": False, "midnight": False,
    },
    "prayer_alert_minutes": 0,
    "prayer_alerts_fired": {},
    "onboarded": False,
    "autostart": True,
    "install_id": "",
    "install_reported": False,
}


# --------------------------------------------------------------------------- #
#  config
# --------------------------------------------------------------------------- #
def load_config() -> dict:
    cfg = dict(DEFAULTS)
    try:
        raw = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            cfg.update({k: v for k, v in raw.items() if k in DEFAULTS})
    except Exception:
        pass
    if cfg["style"] not in styles.STYLES_BY_ID:
        cfg["style"] = DEFAULTS["style"]
    if cfg["theme"] not in styles.THEMES_BY_ID:
        cfg["theme"] = DEFAULTS["theme"]
    if cfg.get("ui_theme") not in theme.UI_THEME_IDS:
        cfg["ui_theme"] = "auto"
    if cfg.get("city") not in datasource.CITIES:
        cfg["city"] = DEFAULTS["city"]
    if cfg.get("z_mode") not in ("desktop", "top", "normal", "bottom"):
        cfg["z_mode"] = DEFAULTS["z_mode"]
    cfg["refresh_hours"] = max(0, min(24, int(cfg.get("refresh_hours", 3))))
    for key, default, low, high in (
        ("weather_refresh_min", 30, 1, 1440),
        ("crypto_refresh_min", 0.5, 0.5, 1440),
        ("global_refresh_min", 1.0, 0.5, 1440),
    ):
        cfg[key] = max(low, min(high, float(cfg.get(key, default))))
    if not cfg.get("refresh_intervals_v2"):
        cfg["crypto_refresh_min"] = 0.5
        cfg["global_refresh_min"] = 1.0
        cfg["refresh_intervals_v2"] = True
    if not cfg.get("ui_theme_v2"):
        cfg["ui_theme"] = "nordic_slate"
        cfg["ui_theme_v2"] = True
        save_config(cfg)
    cfg["font_size"] = max(22, min(160, int(cfg["font_size"])))
    cfg["opacity"] = max(0.25, min(1.0, float(cfg["opacity"])))
    pr_raw = cfg.get("prayer_reminders") if isinstance(cfg.get("prayer_reminders"), dict) else {}
    cfg["prayer_reminders"] = {k: bool(pr_raw.get(k, False)) for k in DEFAULTS["prayer_reminders"]}
    try:
        cfg["prayer_alert_minutes"] = max(0, min(60, int(cfg.get("prayer_alert_minutes", 0) or 0)))
    except Exception:
        cfg["prayer_alert_minutes"] = 0
    if not isinstance(cfg.get("prayer_alerts_fired"), dict):
        cfg["prayer_alerts_fired"] = {}
    if not cfg.get("world_clocks_v3"):
        cur = list(cfg.get("world_clocks") or [])
        for cid in DEFAULTS["world_clocks"]:
            if cid not in cur:
                cur.append(cid)
        cfg["world_clocks"] = cur
        cfg["world_clocks_v3"] = True
        save_config(cfg)
    if not str(cfg.get("install_id") or "").strip():
        cfg["install_id"] = uuid.uuid4().hex
        cfg["install_reported"] = False
        save_config(cfg)
    if not cfg["onboarded"]:
        cfg["locked"] = False  # first run: let the user drag it into place
    return cfg


def send_install_ping(install_id: str, url: str = INSTALL_PING_URL, timeout: int = 12) -> bool:
    """Report a single anonymous first-run install ID; returns True only on server 'ok'."""
    if not url or not str(install_id or "").strip():
        return False
    payload = json.dumps({
        "install_id": str(install_id).strip(),
        "version": APP_VERSION,
        "os": f"Windows {platform.release()} ({platform.machine() or 'x64'})",
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": f"PersianCalendar/{APP_VERSION}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        status = getattr(resp, "status", None) or resp.getcode()
        body = resp.read().decode("utf-8", errors="replace").strip().lower()
        return status == 200 and body == "ok"


def save_config(cfg: dict) -> None:
    try:
        datasource.APP_DIR.mkdir(parents=True, exist_ok=True)
        tmp = CONFIG_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(CONFIG_FILE)
    except Exception:
        pass


# --------------------------------------------------------------------------- #
#  fonts / icon
# --------------------------------------------------------------------------- #
def resource_path(relative: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative)


def load_font_family() -> str:
    loaded: list[str] = []
    for name in ("Vazirmatn-Regular.ttf", "Vazirmatn-Medium.ttf", "Vazirmatn-Bold.ttf"):
        path = ASSETS / name
        if not path.exists():
            continue
        font_id = QFontDatabase.addApplicationFont(str(path))
        if font_id >= 0:
            loaded.extend(QFontDatabase.applicationFontFamilies(font_id))
    for candidate in ("Vazirmatn", "Vazir", "IRANSans", "Segoe UI", "Tahoma"):
        if candidate in loaded:
            return candidate
    if loaded:
        return loaded[0]
    return "Segoe UI"


def application_icon() -> QIcon:
    """One icon for the window, the tray and the executable."""
    icon_file = resource_path(os.path.join("assets", "app.ico"))
    if os.path.exists(icon_file):
        return QIcon(icon_file)
    return QIcon()


def make_tray_icon(day_text: str, family: str) -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    p.setPen(QPen(QColor("#3B82F6"), 3))
    p.setBrush(QColor("#12151C"))
    p.drawRoundedRect(QRectF(5, 5, 54, 54), 14, 14)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#3B82F6"))
    p.drawRoundedRect(QRectF(13, 13, 38, 5), 2.5, 2.5)

    f = QFont(family)
    f.setPixelSize(30 if len(day_text) < 2 else 26)
    f.setWeight(QFont.Weight.Bold)
    p.setFont(f)
    p.setPen(QColor("#EAF2FF"))
    p.drawText(QRectF(0, 16, 64, 46), Qt.AlignmentFlag.AlignCenter, day_text)
    p.end()
    return QIcon(pm)


# --------------------------------------------------------------------------- #
#  autostart
# --------------------------------------------------------------------------- #
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _launch_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    if pyw.exists():
        exe = pyw
    return f'"{exe}" "{Path(__file__).resolve()}"'


def autostart_enabled() -> bool:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, APP_NAME)
            return True
    except Exception:
        return False


def set_autostart(enabled: bool) -> bool:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, _launch_command())
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


# --------------------------------------------------------------------------- #
#  background refresh bridge
# --------------------------------------------------------------------------- #
class _Bridge(QObject):
    refreshed = Signal(object)
    month_ready = Signal(int, int, object)
    mw_refreshed = Signal(object, object)
    prayers_refreshed = Signal(object, object, int)
    prayer_failed = Signal(int)
    install_reported = Signal(str)


# --------------------------------------------------------------------------- #
#  application
# --------------------------------------------------------------------------- #
def ensure_widgets(cfg: dict) -> list:
    """One or more widget instances, migrated from the old single-widget config.

    Respects an explicit empty list ``[]`` so users can run in System Tray
    with zero desktop widgets if they remove all widgets.
    """
    specs = cfg.get("widgets")
    if not isinstance(specs, list):
        specs = [{
            "id": "w1",
            "x": cfg.get("x"),
            "y": cfg.get("y"),
            "layout": cfg.get("layout"),
            "style": cfg.get("style", "day_month_year"),
            "theme": cfg.get("theme", "silver"),
            "font_size": cfg.get("font_size", 56),
        }]
        cfg["widgets"] = specs
    for index, spec in enumerate(specs):
        spec.setdefault("id", f"w{index + 1}")
    return specs



class CalendarApp(QObject):
    def __init__(self, app: QApplication, show_widgets: bool = True):
        super().__init__()
        self.app = app
        self.cfg = load_config()
        self.family = load_font_family()
        self.bridge = _Bridge()
        self.bridge.refreshed.connect(self._on_refreshed)
        self.bridge.month_ready.connect(self._on_month_ready)
        self.bridge.mw_refreshed.connect(self._on_mw_refreshed)
        self.bridge.prayers_refreshed.connect(self._on_prayers_refreshed)
        self.bridge.prayer_failed.connect(self._on_prayer_failed)
        self.bridge.install_reported.connect(self._on_install_reported)
        self._month_cache: dict = {}
        self._month_waiters: dict = {}
        self._busy = False
        self._mw_busy = False
        self._mw_pending: set[str] = set()
        self._prayer_busy = False
        self._prayer_gen = 0
        self._install_ping_busy = False
        self._manual = False
        self._popup: MonthPopup | None = None
        self._settings = None

        self.pal = theme.resolve(self.cfg.get("ui_theme", "auto"))
        self.app.setStyleSheet(theme.stylesheet(self.pal))

        cached = datasource.load_cache()
        today = jalali.today_jalali()
        self.snap = datasource.offline_snapshot() if not (cached and (cached.jy, cached.jm, cached.jd) == today) else cached
        self.weather, self.market = market_weather.load_cache()
        self.reminders = rem_mod.load_reminders()
        self._active_alert_popups: list = []
        self.snap._weather = self.weather
        self.snap._market = self.market
        self.snap._market_currency = str(self.cfg.get("market_currency", "both") or "both")
        self.snap._world_clocks = list(self.cfg.get("world_clocks") or [])
        self.snap._reminders = list(self.reminders)
        self._prayer_local = "local" in self.snap.sources
        city = str(self.cfg.get("city", "تهران"))
        if self.snap.city != city or not self.snap.prayers:
            self._set_local_prayers(city)
            QTimer.singleShot(250, self.refresh_prayers_async)

        # Autostart often beats Wi-Fi/login: keep trying until the network is up.
        self._boot_retry_step = 0
        self._boot_retry_timer = QTimer(self)
        self._boot_retry_timer.setSingleShot(True)
        self._boot_retry_timer.timeout.connect(self._boot_retry)
        self._net_info = None
        try:
            from PySide6.QtNetwork import QNetworkInformation
            if QNetworkInformation.loadDefaultBackend():
                self._net_info = QNetworkInformation.instance()
                if self._net_info is not None:
                    self._net_info.reachabilityChanged.connect(self._on_reachability)
        except Exception:
            pass
        if self._needs_boot_data():
            self._schedule_boot_retry()

        # First run must be draggable; later runs start click-through.
        self.cfg["locked"] = bool(self.cfg.get("onboarded", True))

        if not self.cfg.get("layout") or not (self.cfg["layout"] or {}).get("items"):
            self.cfg["layout"] = layout_mod.build_from_style(
                self.cfg["style"], self.cfg["font_size"], self.snap, self.family
            ).to_json()

        self.specs = ensure_widgets(self.cfg)
        self.active = 0
        self.widgets = []
        for spec in self.specs:
            self.widgets.append(self._make_widget(spec))
        self._restore_position()
        self._save_position()
        if show_widgets:
            for widget in self.widgets:
                widget.show()

        self._build_tray()
        self._update_tray()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(20_000)

        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.refresh_async)
        hours = int(self.cfg.get("refresh_hours", 0))
        if hours > 0:
            self.refresh_timer.start(hours * 3600 * 1000)

        self._mw_last = {group: 0.0 for group in ("weather", "iran", "crypto", "global")}
        self.mw_timer = QTimer(self)
        self.mw_timer.timeout.connect(self._on_mw_tick)
        self.mw_timer.start(30_000)

        self.reminder_timer = QTimer(self)
        self.reminder_timer.timeout.connect(self._check_reminders)
        self.reminder_timer.start(15_000)

        QTimer.singleShot(400, self.refresh_async)
        QTimer.singleShot(900, self.refresh_mw_async)
        QTimer.singleShot(1400, self._check_reminders)
        QTimer.singleShot(2500, self.report_install_async)

    # -- first-run install count ------------------------------------------
    def report_install_async(self) -> None:
        if self.cfg.get("install_reported") or self._install_ping_busy:
            return
        if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
            return
        install_id = str(self.cfg.get("install_id") or "").strip()
        if not install_id or not INSTALL_PING_URL:
            return
        self._install_ping_busy = True

        def _worker() -> None:
            ok = False
            try:
                ok = send_install_ping(install_id)
            except Exception:
                ok = False
            finally:
                self.bridge.install_reported.emit(install_id if ok else "")

        threading.Thread(target=_worker, daemon=True).start()

    def _on_install_reported(self, reported_id: str) -> None:
        self._install_ping_busy = False
        if reported_id and reported_id == str(self.cfg.get("install_id") or "").strip():
            self.cfg["install_reported"] = True
            save_config(self.cfg)

    # -- startup recovery --------------------------------------------------
    def _needs_boot_data(self) -> bool:
        return (not getattr(self.snap, "prayers", None)
                or getattr(self, "_prayer_local", False)
                or self.weather is None)

    def _schedule_boot_retry(self, delay: float | None = None) -> None:
        delays = (6, 12, 20, 35, 60, 120, 180, 300)
        if not self._needs_boot_data() or self._boot_retry_step >= len(delays):
            self._boot_retry_timer.stop()
            return
        if delay is None:
            delay = delays[self._boot_retry_step]
        self._boot_retry_timer.start(int(delay * 1000))

    def _boot_retry(self) -> None:
        if not self._needs_boot_data():
            return
        self._boot_retry_step += 1
        self.refresh_prayers_async()
        if self.weather is None:
            self.refresh_mw_async({"weather"})
        if self._boot_retry_step in (1, 3, 5):
            self.refresh_async()
        self._schedule_boot_retry()

    def _on_reachability(self, state) -> None:
        try:
            from PySide6.QtNetwork import QNetworkInformation
            online = state == QNetworkInformation.Reachability.Online
        except Exception:
            online = True
        if online and self._needs_boot_data():
            self._boot_retry_step = 0
            self._boot_retry_timer.stop()
            QTimer.singleShot(300, self._boot_retry)
        if online and not self.cfg.get("install_reported"):
            QTimer.singleShot(600, self.report_install_async)

    # -- widgets -----------------------------------------------------------
    def _make_widget(self, spec: dict):
        cfg = dict(self.cfg)
        for key in ("layout", "style", "theme", "bg_style", "bg_scale", "bg_spread", "bg_alpha",
                    "custom_color", "font_size", "rotation", "widget_color", "opacity", "shadow"):
            if spec.get(key) is not None:
                cfg[key] = spec[key]
        if spec.get("color") and not cfg.get("widget_color"):
            cfg["widget_color"] = spec["color"]
        if cfg.get("layout") is None:
            cfg["layout"] = layout_mod.build_from_style(
                cfg.get("style", "day_month_year"), cfg.get("font_size", 56), self.snap, self.family
            ).to_json()
            # keep the saved spec in step with the widget we actually display
            spec["layout"] = cfg["layout"]
        widget = DateWidget(cfg, self.snap, self.family)
        widget.spec_id = spec.get("id", "w1")
        widget.set_market_weather(
            getattr(self, "weather", None),
            getattr(self, "market", None),
            bool(cfg.get("weather_anim", True)),
            str(cfg.get("market_currency", "both") or "both"),
        )
        widget.set_reminders(getattr(self, "reminders", []))
        widget.set_world_clocks(list(self.cfg.get("world_clocks") or []))
        widget.position_changed.connect(self._save_position)
        widget.context_requested.connect(lambda _pos: self.open_settings())
        return widget

    def _for_each(self, method: str, *args) -> None:
        for widget in self.widgets:
            try:
                getattr(widget, method)(*args)
            except Exception:
                pass

    @property
    def widget(self):
        if not self.widgets:
            return None
        return self.widgets[min(self.active, len(self.widgets) - 1)]

    def select_widget(self, index: int) -> None:
        if 0 <= index < len(self.widgets):
            self.active = index

    def add_widget(self, empty: bool = False) -> int:
        source = self.widget
        base = self.specs[self.active] if self.specs else {}
        if empty:
            lay = Layout(220.0, 100.0, []).to_json()
        else:
            lay = dict(base.get("layout") or {})
            if not lay.get("items"):
                lay = layout_mod.build_from_style(
                    base.get("style", "day_month_year"), base.get("font_size", 56),
                    self.snap, self.family,
                ).to_json()
        spec = {
            "id": f"w{len(self.specs) + 1}",
            "x": (source.x() - 90) if source else 120,
            "y": (source.y() + 70) if source else 120,
            "layout": lay,
            "style": base.get("style", "day_month_year"),
            "theme": base.get("theme", "silver"),
            "font_size": base.get("font_size", 56),
            "rotation": 0 if empty else base.get("rotation", 0),
        }
        self.specs.append(spec)
        widget = self._make_widget(spec)
        self.widgets.append(widget)
        widget.show()
        self.active = len(self.widgets) - 1
        self._save_position()
        return self.active

    def clear_widgets(self) -> None:
        for widget in self.widgets:
            widget.hide()
            widget.deleteLater()
        self.widgets.clear()
        self.specs.clear()
        self.active = 0
        self.cfg["widgets"] = []
        save_config(self.cfg)

    def remove_widget(self, index: int) -> None:
        if not (0 <= index < len(self.widgets)):
            return
        widget = self.widgets.pop(index)
        self.specs.pop(index)
        widget.hide()
        widget.deleteLater()
        self.active = min(self.active, len(self.widgets) - 1)
        self._save_position()

    # -- geometry ----------------------------------------------------------
    def _restore_position(self) -> None:
        fallback = self.app.primaryScreen()
        if fallback is None:
            return
        for index, (spec, widget) in enumerate(zip(self.specs, self.widgets)):
            x, y = spec.get("x"), spec.get("y")
            screen = None
            if x is not None and y is not None:
                screen = self.app.screenAt(QPoint(int(x) + 10, int(y) + 10))
            if screen is None:
                screen = fallback
            avail = screen.availableGeometry()
            if x is None or y is None:
                x = avail.left() + 64 + index * 44
                y = avail.bottom() - widget.height() - 56 - index * 40
            x = int(max(avail.left(), min(int(x), avail.right() - widget.width() + 1)))
            y = int(max(avail.top(), min(int(y), avail.bottom() - widget.height() + 1)))
            widget.move(x, y)

    def _save_position(self) -> None:
        for spec, widget in zip(self.specs, self.widgets):
            spec["x"] = widget.x()
            spec["y"] = widget.y()
        if self.widgets:
            self.cfg["x"] = self.widgets[0].x()
            self.cfg["y"] = self.widgets[0].y()
        save_config(self.cfg)

    def reset_position(self) -> None:
        self.cfg["x"] = None
        self.cfg["y"] = None
        for spec in self.specs:
            spec["x"] = None
            spec["y"] = None
        self._restore_position()
        self._save_position()

    # -- data --------------------------------------------------------------
    def _tick(self) -> None:
        today = jalali.today_jalali()
        if today != (self.snap.jy, self.snap.jm, self.snap.jd):
            self.snap = datasource.offline_snapshot()
            self._set_local_prayers(self.cfg["city"])
            if self._settings is not None:
                self._settings.on_prayers_updated()
            self.snap._weather = self.weather
            self.snap._market = self.market
            self.snap._market_currency = str(self.cfg.get("market_currency", "both") or "both")
            self.snap._world_clocks = list(self.cfg.get("world_clocks") or [])
            self.snap._reminders = list(getattr(self, "reminders", []))
            self._for_each('set_snapshot', self.snap)
            self._update_tray()
            self.refresh_async()
            self.refresh_mw_async()
            self.refresh_prayers_async(force=True)
        else:
            self._for_each("update")

    # -- reminders ---------------------------------------------------------
    def save_and_sync_reminders(self) -> None:
        rem_mod.save_reminders(self.reminders)
        if self.snap is not None:
            self.snap._reminders = list(self.reminders)
        self._for_each("set_reminders", self.reminders)
        if self._settings is not None and hasattr(self._settings, "on_reminders_updated"):
            self._settings.on_reminders_updated()

    def upsert_reminder(self, rem: rem_mod.Reminder) -> None:
        rem.deleted = False
        idx = next((i for i, r in enumerate(self.reminders) if r.id == rem.id), -1)
        if idx >= 0:
            self.reminders[idx] = rem
        else:
            self.reminders.append(rem)
        self.save_and_sync_reminders()

    def delete_reminder(self, rem_id: str, permanent: bool = False) -> None:
        kept: list[rem_mod.Reminder] = []
        now_ts = time.time()
        for r in self.reminders:
            if r.id != rem_id:
                kept.append(r)
                continue
            if permanent or getattr(r, "deleted", False):
                continue
            r.deleted = True
            r.snooze_until = 0.0
            r.archived_at = now_ts
            kept.append(r)
        self.reminders = kept
        self.save_and_sync_reminders()

    def complete_reminder(self, rem_id: str) -> None:
        now_ts = time.time()
        for r in self.reminders:
            if r.id == rem_id:
                r.completed = True
                r.deleted = False
                r.snooze_until = 0.0
                r.archived_at = now_ts
                break
        self.save_and_sync_reminders()

    def restore_reminder(self, rem_id: str) -> None:
        for r in self.reminders:
            if r.id == rem_id:
                r.completed = False
                r.deleted = False
                r.snooze_until = 0.0
                r.archived_at = 0.0
                break
        self.save_and_sync_reminders()

    def purge_archived_reminders(self) -> None:
        self.reminders = [
            r for r in self.reminders
            if not getattr(r, "completed", False) and not getattr(r, "deleted", False)
        ]
        self.save_and_sync_reminders()

    def snooze_reminder(self, rem_id: str, minutes: int = 5) -> None:
        for r in self.reminders:
            if r.id == rem_id:
                r.snooze_until = time.time() + max(1, int(minutes)) * 60
                r.completed = False
                r.deleted = False
                break
        self.save_and_sync_reminders()

    def set_prayer_reminder(self, prayer_key: str, enabled: bool) -> None:
        if prayer_key not in DEFAULTS["prayer_reminders"]:
            return
        cur = dict(self.cfg.get("prayer_reminders") or DEFAULTS["prayer_reminders"])
        cur[prayer_key] = bool(enabled)
        self.cfg["prayer_reminders"] = cur
        if not enabled and isinstance(self.cfg.get("prayer_alerts_fired"), dict):
            self.cfg["prayer_alerts_fired"].pop(prayer_key, None)
        save_config(self.cfg)
        self._check_reminders()

    def set_prayer_alert_minutes(self, minutes: int) -> None:
        self.cfg["prayer_alert_minutes"] = max(0, min(60, int(minutes or 0)))
        self.cfg["prayer_alerts_fired"] = {}
        save_config(self.cfg)
        self._check_reminders()

    def _check_reminders(self) -> None:
        due = rem_mod.due_alerts(getattr(self, "reminders", []))
        pr_due = rem_mod.due_prayer_alerts(
            self.snap,
            self.cfg.get("prayer_reminders"),
            int(self.cfg.get("prayer_alert_minutes", 0) or 0),
            self.cfg.get("prayer_alerts_fired"),
        )
        if not due and not pr_due:
            return
        from reminder_ui import ReminderAlertPopup

        changed = False
        pr_changed = False
        played_kinds: set[str] = set()
        for rem, occ, fire_key, alert_kind in due:
            rem_mod.mark_fired(rem, fire_key)
            changed = True
            pop = ReminderAlertPopup(
                rem, occ, self.pal, self.family,
                stack_index=len(self._active_alert_popups),
                alert_kind=alert_kind,
            )
            pop.completed_clicked.connect(self.complete_reminder)
            pop.snoozed_clicked.connect(self.snooze_reminder)
            pop.dismissed.connect(
                lambda p_obj: self._active_alert_popups.remove(p_obj)
                if p_obj in self._active_alert_popups else None
            )
            self._active_alert_popups.append(pop)
            pop.show()
            played_kinds.add(alert_kind)

        city = str(self.cfg.get("city", "تهران"))
        lead_min = int(self.cfg.get("prayer_alert_minutes", 0) or 0)
        fired_map = self.cfg.setdefault("prayer_alerts_fired", {})
        played_azan = False
        for pkey, plabel, occ_dt, fire_token, akind in pr_due:
            fired_map[pkey] = fire_token
            pr_changed = True
            p_rem = rem_mod.Reminder(
                id=f"prayer:{pkey}",
                title=f"{plabel} · افق {city}",
                category="other",
                hour=occ_dt.hour,
                minute=occ_dt.minute,
                alert_minutes=lead_min if akind == "pre" else 0,
                recurrence="daily",
                color=self.pal.accent,
                extras=[{"type": "note", "label": "اوقات شرعی", "value": "یادآور خودکار روزانه"}],
            )
            pop = ReminderAlertPopup(
                p_rem, occ_dt, self.pal, self.family,
                stack_index=len(self._active_alert_popups),
                alert_kind=akind,
            )
            pop.dismissed.connect(
                lambda p_obj: self._active_alert_popups.remove(p_obj)
                if p_obj in self._active_alert_popups else None
            )
            self._active_alert_popups.append(pop)
            pop.show()
            played_azan = True

        if played_azan:
            sound_fx.play_azan_chime_sound()
        elif "due" in played_kinds:
            sound_fx.play_due_reminder_sound()
        elif "pre" in played_kinds:
            sound_fx.play_pre_alert_sound()
        if changed:
            self.save_and_sync_reminders()
        if pr_changed:
            save_config(self.cfg)

    def _on_mw_tick(self) -> None:
        now = time.time()
        weather_min = float(self.cfg.get("weather_refresh_min", 30))
        intervals = {
            "weather": weather_min,
            "iran": weather_min,
            "crypto": float(self.cfg.get("crypto_refresh_min", 0.5)),
            "global": float(self.cfg.get("global_refresh_min", 1.0)),
        }
        due = set()
        for group, minutes in intervals.items():
            if minutes > 0 and now - getattr(self, "_mw_last", {}).get(group, 0.0) >= minutes * 60:
                due.add(group)
                self._mw_last[group] = now
        if due:
            self.refresh_mw_async(due)

    def refresh_mw_async(self, groups: set[str] | None = None) -> None:
        groups = set(groups) if groups else {"weather", "iran", "crypto", "global"}
        if getattr(self, "_mw_busy", False):
            self._mw_pending |= groups
            return
        now = time.time()
        for group in groups:
            self._mw_last[group] = now
        self._mw_busy = True
        city = str(self.cfg.get("city", "تهران"))

        def work() -> None:
            try:
                w, m = market_weather.refresh_all(city, groups)
            except Exception:
                return
            finally:
                self._mw_busy = False
            try:
                self.bridge.mw_refreshed.emit(w, m)
            except RuntimeError:
                pass

        threading.Thread(target=work, daemon=True).start()

    def _on_mw_refreshed(self, weather, market) -> None:
        self._mw_busy = False
        pending = getattr(self, "_mw_pending", set())
        if pending:
            self._mw_pending = set()
            self.refresh_mw_async(pending)
        if weather is not None:
            self.weather = weather
            self.snap._weather = weather
        if market is not None:
            self.market = market
        self.snap._market = self.market
        self.snap._market_currency = str(self.cfg.get("market_currency", "both") or "both")
        self.snap._world_clocks = list(self.cfg.get("world_clocks") or [])
        anim = bool(self.cfg.get("weather_anim", True))
        curr = str(self.cfg.get("market_currency", "both") or "both")
        self._for_each("set_market_weather", self.weather, self.market, anim, curr)
        if self._settings is not None and hasattr(self._settings, "on_mw_updated"):
            self._settings.on_mw_updated()
        self._schedule_boot_retry()

    def set_weather_anim(self, enabled: bool) -> None:
        self.cfg["weather_anim"] = bool(enabled)
        curr = str(self.cfg.get("market_currency", "both") or "both")
        self._for_each("set_market_weather", self.weather, self.market, bool(enabled), curr)
        save_config(self.cfg)
        if self._settings is not None and hasattr(self._settings, "on_mw_updated"):
            self._settings.on_mw_updated()

    def set_market_currency(self, mode: str) -> None:
        if mode not in ("both", "toman", "usd"):
            mode = "both"
        self.cfg["market_currency"] = mode
        self.snap._market_currency = mode
        anim = bool(self.cfg.get("weather_anim", True))
        self._for_each("set_market_weather", self.weather, self.market, anim, mode)
        save_config(self.cfg)
        if self._settings is not None and hasattr(self._settings, "on_mw_updated"):
            self._settings.on_mw_updated()

    def refresh_async(self) -> None:
        if self._busy:
            return
        self._busy = True

        def work() -> None:
            snap = None
            try:
                snap = datasource.refresh(city=self.cfg.get("city", "تهران"))
            except Exception:
                pass
            if self._manual:
                try:
                    datasource.refresh_year(self.snap.jy)
                    self._month_cache.clear()
                except Exception:
                    pass
            try:
                self.bridge.refreshed.emit(snap)
            except RuntimeError:
                pass

        threading.Thread(target=work, daemon=True).start()

    def request_month(self, year: int, month: int, callback) -> None:
        """Occasions come from the bundled dataset - no network, no delay."""
        key = (year, month)
        data = self._month_cache.get(key)
        if data is None:
            data = (datasource.month_events(year, month),
                    datasource.month_holidays(year, month))
            self._month_cache[key] = data
        callback(data)

    def _on_month_ready(self, year: int, month: int, data) -> None:
        for callback in self._month_waiters.pop((year, month), []):
            try:
                callback(data)
            except Exception:
                pass

    def _on_refreshed(self, snap) -> None:
        self._busy = False
        manual, self._manual = self._manual, False
        if snap is None:
            if self._settings is not None:
                self._settings._finish_refresh()
            self._schedule_boot_retry()
            if manual:
                self.tray.showMessage(
                    "تقویم فارسی",
                    "به‌روزرسانی انجام نشد؛ اطلاعات قبلی حفظ شد.",
                    QSystemTrayIcon.MessageIcon.Warning,
                    5000,
                )
            return
        # A calendar request may finish after a city switch or midnight.
        if not self.snap.same_day(snap):
            self.refresh_async()
            return
        if snap.city != self.cfg["city"]:
            snap.city = self.cfg["city"]
            snap.prayers = dict(self.snap.prayers)
            markers = ("aladhan", "local", "cache")
            snap.sources = [src for src in snap.sources if src not in markers]
            snap.sources.extend(src for src in self.snap.sources if src in markers)
            datasource.save_cache(snap)
        self.snap = snap
        self._prayer_local = "local" in snap.sources
        self.snap._weather = getattr(self, "weather", None)
        self.snap._market = getattr(self, "market", None)
        self.snap._market_currency = str(self.cfg.get("market_currency", "both") or "both")
        self.snap._world_clocks = list(self.cfg.get("world_clocks") or [])
        self.snap._reminders = list(getattr(self, "reminders", []))
        self._for_each('set_snapshot', snap)
        self._update_tray()
        if self._popup is not None and self._popup.isVisible():
            self._popup.close()
        if self._settings is not None:
            self._settings.on_data_updated()
        self._schedule_boot_retry()
        if manual:
            label, when = snap.next_prayer()
            lines = [f"منابع: {' + '.join(snap.sources) or '—'}"]
            lines.append(f"{jalali.fa_num(len(snap.events))} مناسبت")
            if label and when:
                lines.append(f"اذان بعدی: {label} {jalali.fa_digits(when)}")
            ev_keys = {worlddays.normalize_key(e) for e in (snap.events or [])}
            if snap.intl:
                i0 = worlddays.to_persian_or_skip(snap.intl[0])
                if i0 and worlddays.normalize_key(i0) not in ev_keys:
                    lines.append(i0)
            self.tray.showMessage(
                "تقویم به‌روز شد",
                "\n".join(lines),
                QSystemTrayIcon.MessageIcon.Information,
                6000,
            )

    def refresh_occasions(self) -> None:
        try:
            datasource.refresh_month(self.snap.jy, self.snap.jm)
            self._month_cache.pop((self.snap.jy, self.snap.jm), None)
        except Exception:
            pass

    def refresh_manual(self) -> None:
        if self._busy:
            self.tray.showMessage(
                "تقویم فارسی",
                "به‌روزرسانی در حال انجام است…",
                QSystemTrayIcon.MessageIcon.Information,
                3000,
            )
            return
        self._manual = True
        self.refresh_async()
        self.refresh_mw_async()

    # -- tray --------------------------------------------------------------
    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(self.app)
        self.tray.setContextMenu(self._make_menu())
        self.tray.activated.connect(self._on_tray_activated)
        self._tray_single = QTimer(self.app)
        self._tray_single.setSingleShot(True)
        self._tray_single.setInterval(260)
        self._tray_single.timeout.connect(self.show_month)
        self._tray_guard_until = 0.0
        self.tray.show()

    def _make_menu(self) -> QMenu:
        menu = QMenu()
        menu.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        menu.setFont(QFont(self.family, 10))

        act_settings = QAction("تنظیمات", menu)
        act_settings.triggered.connect(self.open_settings)
        menu.addAction(act_settings)

        act_quit = QAction("خروج", menu)
        act_quit.triggered.connect(self.quit)
        menu.addAction(act_quit)

        return menu

    def _status_text(self) -> str:
        snap = self.snap
        sources = getattr(snap, "sources", None) or []
        if not sources:
            return "بدون اتصال — از داده‌های ذخیره‌شده استفاده می‌شود"
        stamp = getattr(snap, "fetched_at", 0) or 0
        clock = ""
        if stamp:
            import datetime as _dt

            clock = jalali.fa_digits(_dt.datetime.fromtimestamp(stamp).strftime("%H:%M"))
        return f"آخرین به‌روزرسانی {clock} — {' + '.join(sources)}"

    def _set_local_prayers(self, city: str) -> None:
        snap = self.snap
        snap.city = city
        snap.prayers, src = datasource.compute_prayers(snap.jy, snap.jm, snap.jd, city)
        snap.sources = [s for s in snap.sources if s not in ("cache", "local", "aladhan")]
        self._prayer_local = src == "local"
        if src:
            snap.sources.append(src)

    def refresh_prayers_async(self, force: bool = False) -> None:
        """Fill a missing prayer slot quickly without waiting for a full refresh."""
        if self._prayer_busy and not force:
            return
        self._prayer_busy = True
        self._prayer_gen += 1
        gen = self._prayer_gen
        jy, jm, jd = self.snap.jy, self.snap.jm, self.snap.jd
        city = str(self.cfg.get("city", "تهران"))

        def work() -> None:
            try:
                prayers, src = datasource.fetch_prayers(jy, jm, jd, city)
            except Exception:
                prayers, src = {}, None
            try:
                if prayers:
                    self.bridge.prayers_refreshed.emit(prayers, src, gen)
                else:
                    self.bridge.prayer_failed.emit(gen)
            except RuntimeError:
                pass

        threading.Thread(target=work, daemon=True).start()

    def _on_prayer_failed(self, gen: int) -> None:
        if gen != self._prayer_gen:
            return
        self._prayer_busy = False
        self._schedule_boot_retry()

    def _on_prayers_refreshed(self, prayers, source, gen: int) -> None:
        if gen != self._prayer_gen:
            return
        self._prayer_busy = False
        if not prayers:
            self._schedule_boot_retry()
            return
        self.snap.prayers = dict(prayers)
        self._prayer_local = source == "local"
        for marker in ("cache", "local", "aladhan"):
            if source and source != marker and marker in self.snap.sources:
                self.snap.sources.remove(marker)
        if source and source not in self.snap.sources:
            self.snap.sources.append(source)
        datasource.save_prayer_backup(
            prayers, str(self.cfg.get("city", "تهران")),
            self.snap.jy, self.snap.jm, self.snap.jd,
        )
        self._for_each("set_snapshot", self.snap)
        self._update_tray()
        datasource.save_cache(self.snap)
        if self._settings is not None and hasattr(self._settings, "on_prayers_updated"):
            self._settings.on_prayers_updated()
        self._schedule_boot_retry()

    def _update_tray(self) -> None:
        day_text = jalali.fa_num(self.snap.jd)
        self.tray.setIcon(application_icon())
        tip = jalali.persian_date_text(self.snap.jy, self.snap.jm, self.snap.jd)
        if self.snap.is_holiday:
            tip += " — تعطیل"
        label, when = self.snap.next_prayer()
        if label and when:
            tip += f"\nاذان {label}: {jalali.fa_digits(when)}"
        seen_tip: set[str] = set()
        if self.snap.primary_event:
            pe = worlddays.to_persian_or_skip(self.snap.primary_event)
            if pe:
                tip += f"\n{pe}"
                seen_tip.add(worlddays.normalize_key(pe))
        if self.snap.intl:
            ie = worlddays.to_persian_or_skip(self.snap.intl[0])
            if ie and worlddays.normalize_key(ie) not in seen_tip:
                tip += f"\n{ie}"
        self.tray.setToolTip(tip[:127])

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            # Wait briefly: Windows sends Trigger before DoubleClick.
            if time.monotonic() < getattr(self, "_tray_guard_until", 0.0):
                return
            self._tray_single.start()
        elif reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._tray_single.stop()
            self._tray_guard_until = time.monotonic() + 0.45
            self._toggle_settings_window()
        elif reason == QSystemTrayIcon.ActivationReason.MiddleClick:
            self.set_locked(not self.cfg["locked"])

    def _toggle_settings_window(self) -> None:
        if self._settings is not None:
            try:
                if self._settings.isVisible():
                    if self._settings.isMinimized():
                        self._settings.showNormal()
                        self._settings.raise_()
                        self._settings.activateWindow()
                    else:
                        self._settings.hide()
                    return
            except RuntimeError:
                self._settings = None
        self.open_settings()

    def open_settings(self) -> None:
        if self._settings is None:
            from settings import SettingsWindow

            self._settings = SettingsWindow(self)
        self._settings.show_centered()

    def save_position(self) -> None:
        self._save_position()

    def refresh_hours(self) -> int:
        return int(self.cfg.get("refresh_hours", 3))

    def set_refresh_hours(self, hours: int) -> None:
        hours = max(0, int(hours))
        self.cfg["refresh_hours"] = hours
        if hours == 0:
            self.refresh_timer.stop()
        else:
            self.refresh_timer.start(hours * 3600 * 1000)
        save_config(self.cfg)

    def refresh_interval(self, group: str) -> float:
        keys = {"weather": "weather_refresh_min", "iran": "weather_refresh_min",
                "crypto": "crypto_refresh_min", "global": "global_refresh_min"}
        return float(self.cfg.get(keys.get(group, "weather_refresh_min"), 5))

    def set_refresh_interval(self, group: str, minutes: float) -> None:
        keys = {"weather": "weather_refresh_min", "iran": "weather_refresh_min",
                "crypto": "crypto_refresh_min", "global": "global_refresh_min"}
        key = keys.get(group)
        if key is None:
            return
        self.cfg[key] = max(0.5, min(1440, float(minutes)))
        if group in getattr(self, "_mw_last", {}):
            self._mw_last[group] = 0.0  # make the new interval take effect at once
        save_config(self.cfg)

    def set_custom_color(self, value: str) -> None:
        self.cfg["custom_color"] = value
        self.cfg["theme"] = "custom"
        self._for_each('update')
        save_config(self.cfg)

    def autostart_enabled(self) -> bool:
        return autostart_enabled()

    # -- actions -----------------------------------------------------------
    def set_style(self, style_id: str) -> None:
        self.apply_preset(style_id)

    def apply_preset(self, style_id: str) -> None:
        self.cfg["style"] = style_id
        if self.specs:
            self.specs[self.active]["style"] = style_id
        lay = layout_mod.build_from_style(
            style_id, self.cfg["font_size"], self.snap, self.family
        )
        self.set_layout(lay.to_json())

    def set_layout(self, data: dict) -> None:
        self.cfg["layout"] = data
        if self.specs:
            self.specs[self.active]["layout"] = data
        if self.widget is not None:
            self.widget.set_layout(Layout.from_json(data))
        save_config(self.cfg)

    def set_rotation(self, angle: int) -> None:
        widget = self.widget
        if widget is None:
            return
        angle = int(angle) % 360
        before = widget.geometry()
        widget.cfg["rotation"] = angle
        self.specs[self.active]["rotation"] = angle
        widget.relayout()
        size = widget.size()
        widget.move(before.center().x() - size.width() // 2,
                    before.center().y() - size.height() // 2)
        widget.update()
        self._save_position()

    def reset_widget(self) -> None:
        widget = self.widget
        if widget is None:
            return
        before = widget.geometry()
        widget.cfg["rotation"] = 0
        self.specs[self.active]["rotation"] = 0
        widget.relayout()
        size = widget.size()
        widget.move(
            before.center().x() - size.width() // 2,
            before.center().y() - size.height() // 2,
        )
        self._save_position()
        self._for_each("update")

    def move_widget(self, x: int, y: int) -> None:
        widget = self.widget
        if widget is None:
            return
        screen = self.app.primaryScreen()
        if screen is not None:
            area = screen.availableGeometry()
            x = max(area.left(), min(int(x), area.right() - widget.width() + 1))
            y = max(area.top(), min(int(y), area.bottom() - widget.height() + 1))
        widget.move(int(x), int(y))

    def replay_glitch(self) -> None:
        if self.widget is not None:
            self.widget.replay_glitch()

    def preview_board(self, objects) -> None:
        """Live drag preview: update the desktop widgets without touching config."""
        for index, obj in enumerate(objects):
            if index >= len(self.widgets):
                break
            widget = self.widgets[index]
            angle = int(obj.get("rotation", 0) or 0)
            if int(widget.cfg.get("rotation", 0) or 0) != angle:
                widget.cfg["rotation"] = angle
            wcolor = obj.get("color")
            if wcolor and widget.cfg.get("widget_color") != wcolor:
                widget.cfg["widget_color"] = wcolor
            if "opacity" in obj:
                widget.set_opacity(float(obj["opacity"]))
            if "shadow" in obj:
                widget.cfg["shadow"] = bool(obj["shadow"])
            if "theme" in obj:
                widget.cfg["theme"] = obj["theme"]
            if "bg_style" in obj:
                widget.cfg["bg_style"] = str(obj["bg_style"])
            if "bg_scale" in obj:
                widget.cfg["bg_scale"] = float(obj["bg_scale"])
            if "bg_spread" in obj:
                widget.cfg["bg_spread"] = float(obj["bg_spread"])
            if "bg_alpha" in obj:
                widget.cfg["bg_alpha"] = float(obj["bg_alpha"])
            widget.set_layout(obj["layout"])
            rect = obj["rect"]
            widget.move(int(rect.x()), int(rect.y()))

    def place_preset(self, key: str) -> None:
        screen = self.app.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        widget = self.widget
        if widget is None:
            return
        margin = 18
        x = {
            "bl": area.left() + margin,
            "bc": area.center().x() - widget.width() // 2,
            "br": area.right() - widget.width() - margin,
            "tl": area.left() + margin,
            "tc": area.center().x() - widget.width() // 2,
            "tr": area.right() - widget.width() - margin,
            "ml": area.left() + margin,
            "mc": area.center().x() - widget.width() // 2,
            "mr": area.right() - widget.width() - margin,
        }.get(key, area.left() + margin)
        y = {
            "bl": area.bottom() - widget.height() - margin,
            "bc": area.bottom() - widget.height() - margin,
            "br": area.bottom() - widget.height() - margin,
            "tl": area.top() + margin,
            "tc": area.top() + margin,
            "tr": area.top() + margin,
            "ml": area.center().y() - widget.height() // 2,
            "mc": area.center().y() - widget.height() // 2,
            "mr": area.center().y() - widget.height() // 2,
        }.get(key, area.top() + margin)
        self.move_widget(x, y)
        self.save_position()

    def set_theme(self, theme_id: str) -> None:
        self.cfg["theme"] = theme_id
        self._for_each('update')
        save_config(self.cfg)

    def bump_size(self, delta: int) -> None:
        self.set_size(self.cfg["font_size"] + delta)

    def set_size(self, value: int) -> None:
        self.cfg["font_size"] = max(22, min(160, int(value)))
        self._for_each('relayout')
        save_config(self.cfg)

    def set_opacity(self, pct: int) -> None:
        self.cfg["opacity"] = pct / 100.0
        self._for_each("set_opacity", self.cfg["opacity"])
        save_config(self.cfg)

    def set_move_mode(self, on: bool) -> None:
        w = self.widget
        if on:
            self.cfg["locked"] = False
            self._for_each("set_locked", False)
            if w is not None:
                w.raise_for_move()
                w.raise_()
                w.activateWindow()
        elif w is not None:
            w.restore_layer()
        save_config(self.cfg)

    def set_locked(self, checked: bool) -> None:
        self.cfg["locked"] = bool(checked)
        self.cfg["onboarded"] = True
        self._for_each("set_locked", bool(checked))
        self._for_each('update')
        save_config(self.cfg)

    def set_z_mode(self, mode: str) -> None:
        self.cfg["z_mode"] = mode
        self._for_each('set_z_mode', mode)
        save_config(self.cfg)

    def set_shadow(self, checked: bool) -> None:
        self.cfg["shadow"] = bool(checked)
        self._for_each('update')
        save_config(self.cfg)

    def set_ui_theme(self, mode: str) -> None:
        self.cfg["ui_theme"] = mode
        self.pal = theme.resolve(mode)
        self.app.setStyleSheet(theme.stylesheet(self.pal))
        save_config(self.cfg)
        if self._settings is not None:
            self._settings.apply_palette()
        if self._popup is not None and self._popup.isVisible():
            self._popup.close()

    def set_city(self, city: str) -> None:
        self.cfg["city"] = city
        save_config(self.cfg)
        self._set_local_prayers(city)
        self._for_each("set_snapshot", self.snap)
        self._update_tray()
        if self._settings is not None:
            self._settings.on_prayers_updated()
        # Prayer times and weather depend on the city: refresh them first and
        # let the full calendar refresh run in parallel.
        self.refresh_prayers_async(force=True)
        self.refresh_mw_async({"weather"})
        self.refresh_manual()

    def toggle_autostart(self, checked: bool) -> None:
        self.cfg["autostart"] = bool(checked)
        save_config(self.cfg)
        if not set_autostart(bool(checked)):
            QMessageBox.warning(None, "تقویم فارسی", "ثبت اجرای خودکار در ویندوز انجام نشد.")

    def show_month(self) -> None:
        if self._popup is not None:
            try:
                if self._popup.isVisible():
                    self._popup.close()
                    return
                self._popup = None
            except RuntimeError:
                self._popup = None
        self._popup = MonthPopup(self.snap, self.family, self.pal)
        self._popup.destroyed.connect(lambda: setattr(self, "_popup", None))
        self._popup.view.set_compact(True)
        screen = self.app.screenAt(QCursor.pos()) or self.app.primaryScreen()
        avail = screen.availableGeometry()
        w = self.widget
        if w is not None and w.isVisible():
            x = min(max(w.x() - 8, avail.left() + 8), avail.right() - self._popup.width() - 8)
            y = min(max(w.y() + w.height() + 10, avail.top() + 8),
                    avail.bottom() - self._popup.height() - 8)
        else:
            x = avail.right() - self._popup.width() - 16
            y = avail.bottom() - self._popup.height() - 16
        self._popup.move(x, y)
        self._popup.show()

    def show_help(self) -> None:
        QMessageBox.information(
            None,
            "تقویم فارسی — راهنما",
            "• برای جابه‌جایی، وقتی قفل نیست ویجت را با ماوس بکشید.\n"
            "• با «قفل و ادغام با پس‌زمینه» ویجت کاملاً به پس‌زمینه می‌چسبد و "
            "کلیک‌ها از روی آن رد می‌شوند.\n"
            "• همه تنظیمات از همین منوی System Tray انجام می‌شود.\n"
            "• کلیک چپ روی آیکن Tray تقویم ماه را باز می‌کند.\n"
            "• دابل‌کلیک روی آیکن Tray پنجره تنظیمات را نمایش/مخفی می‌کند.\n"
            "• کلیک وسط روی آیکن Tray قفل/بازکردن را عوض می‌کند.",
        )

    def quit(self) -> None:
        self._save_position()
        save_config(self.cfg)
        self.tray.hide()
        self.app.quit()


# --------------------------------------------------------------------------- #
#  main
# --------------------------------------------------------------------------- #
def _install_crash_log() -> None:
    import traceback
    from pathlib import Path

    log = Path(os.getenv("APPDATA", ".")) / "PersianCalendarWidget" / "error.log"

    def hook(exc_type, exc, tb) -> None:
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            with log.open("a", encoding="utf-8") as fh:
                fh.write("".join(traceback.format_exception(exc_type, exc, tb)))
                fh.write("\n---\n")
        except Exception:
            pass

    sys.excepthook = hook


def main() -> int:
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    _install_crash_log()
    app = QApplication(sys.argv)
    app.setApplicationName("Persian Calendar Widget")
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(application_icon())
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(None, "تقویم فارسی", "System Tray در دسترس نیست.")
        return 1

    # one widget per session
    from PySide6.QtNetwork import QLocalServer, QLocalSocket

    probe = QLocalSocket()
    probe.connectToServer(APP_NAME)
    if probe.waitForConnected(250):
        probe.write(b"show-settings")
        probe.flush()
        probe.waitForBytesWritten(200)
        probe.disconnectFromServer()
        return 0
    QLocalServer.removeServer(APP_NAME)
    server = QLocalServer()
    server.listen(APP_NAME)

    app._single_instance = server  # type: ignore[attr-defined]

    from splash import DURATION as SPLASH_MS, Splash

    splash = Splash(load_font_family())
    splash.show()
    app.processEvents()

    cal = CalendarApp(app, show_widgets=False)
    # Autostart is on by default; only an explicit user opt-out disables it.
    if cal.cfg.get("autostart", True) and not autostart_enabled():
        set_autostart(True)

    def _peer() -> None:
        conn = server.nextPendingConnection()
        if conn is not None:
            conn.disconnectFromServer()
        QTimer.singleShot(150, cal.open_settings)

    server.newConnection.connect(_peer)

    # Every widget waits cleanly behind the splash before its first show().
    if not cal.cfg.get("onboarded"):
        cal.tray.showMessage(
            "تقویم فارسی",
            "ویجت روی دسکتاپ نمایش داده شد.\n"
            "با ماوس جابه‌جایش کنید، سپس از منوی Tray «قفل و ادغام با پس‌زمینه» را بزنید.",
            QSystemTrayIcon.MessageIcon.Information,
            8000,
        )
        cal.cfg["onboarded"] = True
        save_config(cal.cfg)
    def _show_all_widgets() -> None:
        for widget in cal.widgets:
            widget.show()

    QTimer.singleShot(SPLASH_MS + 80, _show_all_widgets)
    if "--settings" in sys.argv:
        QTimer.singleShot(SPLASH_MS + 280, cal.open_settings)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
