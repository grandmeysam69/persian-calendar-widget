"""Application UI theme: tray menu, month popup and dialogs.

The widget itself has its own colour themes (styles.THEMES); this module themes
the *program chrome* so the whole app can be light, dark, or follow Windows.
"""
from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap

ICON_DIR = Path(os.getenv("APPDATA", tempfile.gettempdir())) / "PersianCalendarWidget" / "uiicons"


@dataclass(frozen=True)
class Palette:
    id: str
    bg_top: str
    bg_bottom: str
    border: str
    text: str
    muted: str
    accent: str
    holiday: str
    hover: str
    today_text: str
    shadow: str = "#000000"
    name: str = ""
    header_a: str = "#04291E"
    header_b: str = "#0A4E37"
    header_c: str = "#12795A"
    orb: str = "#22C58B"


DARK = Palette(
    id="dark",
    bg_top="#161C24",
    bg_bottom="#0C1017",
    border="rgba(255,255,255,28)",
    text="#ECF2FA",
    muted="#8B96AB",
    accent="#10B981",
    holiday="#FB7185",
    hover="rgba(255,255,255,22)",
    today_text="#FFFFFF",
    name="تیره زمردی",
    header_a="#04291E",
    header_b="#0A4E37",
    header_c="#12795A",
    orb="#34D399",
)

LIGHT = Palette(
    id="light",
    bg_top="#FAFCFF",
    bg_bottom="#EDF1F7",
    border="rgba(15,23,42,26)",
    text="#17202E",
    muted="#64748B",
    accent="#0D9466",
    holiday="#DC2626",
    hover="rgba(15,23,42,14)",
    today_text="#FFFFFF",
    name="روشن زمردی",
    header_a="#053827",
    header_b="#0D5C42",
    header_c="#188C67",
    orb="#34D399",
)

AURORA = Palette(
    id="aurora",
    bg_top="#131A34",
    bg_bottom="#090D1D",
    border="rgba(148,197,255,34)",
    text="#EDF4FF",
    muted="#8EA4CA",
    accent="#38BDF8",
    holiday="#F472B6",
    hover="rgba(140,190,255,22)",
    today_text="#071324",
    name="شفق کیهانی",
    header_a="#0B1330",
    header_b="#1D3B6C",
    header_c="#0E7490",
    orb="#A78BFA",
)

LAPIS_GOLD = Palette(
    id="lapis_gold",
    bg_top="#101C30",
    bg_bottom="#070E1A",
    border="rgba(245,190,80,40)",
    text="#F7F3EA",
    muted="#9BA9BF",
    accent="#EAB308",
    holiday="#FB7185",
    hover="rgba(234,179,8,24)",
    today_text="#111827",
    name="لاجورد و طلا",
    header_a="#071A2F",
    header_b="#103A5C",
    header_c="#8A6112",
    orb="#F5B73B",
)

ROSE_PEARL = Palette(
    id="rose_pearl",
    bg_top="#FFF8FA",
    bg_bottom="#F3E5EC",
    border="rgba(190,24,93,30)",
    text="#2A121D",
    muted="#8B6474",
    accent="#E11D48",
    holiday="#9F1239",
    hover="rgba(225,29,72,16)",
    today_text="#FFFFFF",
    name="رز کوارتز",
    header_a="#3B0A1F",
    header_b="#7A163B",
    header_c="#BE185D",
    orb="#FB7185",
)

SUNSET_AMBER = Palette(
    id="sunset_amber",
    bg_top="#1E131B",
    bg_bottom="#10090E",
    border="rgba(251,146,60,34)",
    text="#FDF3EC",
    muted="#B4959C",
    accent="#F97316",
    holiday="#F43F5E",
    hover="rgba(249,115,22,22)",
    today_text="#FFFFFF",
    name="غروب کویری",
    header_a="#2B0E1A",
    header_b="#7C2D12",
    header_c="#C2640A",
    orb="#FB7185",
)

NORDIC_SLATE = Palette(
    id="nordic_slate",
    bg_top="#F6F9FE",
    bg_bottom="#E5ECF6",
    border="rgba(37,99,235,28)",
    text="#0F172A",
    muted="#64748B",
    accent="#2563EB",
    holiday="#E11D48",
    hover="rgba(37,99,235,16)",
    today_text="#FFFFFF",
    name="یاقوت اسکاندیناوی",
    header_a="#0F172A",
    header_b="#1E3A8A",
    header_c="#2563EB",
    orb="#60A5FA",
)

OBSIDIAN_COPPER = Palette(
    id="obsidian_copper",
    bg_top="#181211",
    bg_bottom="#0B0807",
    border="rgba(232,146,102,42)",
    text="#F9EFEA",
    muted="#B09890",
    accent="#E58958",
    holiday="#FB7185",
    hover="rgba(229,137,88,24)",
    today_text="#160C08",
    name="ابسیدین و مس",
    header_a="#1D0E0A",
    header_b="#522316",
    header_c="#9C4D27",
    orb="#FDBA74",
)

RUBY_GOLD = Palette(
    id="ruby_gold",
    bg_top="#1B0F16",
    bg_bottom="#0B0609",
    border="rgba(244,63,94,40)",
    text="#FAF1F4",
    muted="#AF929D",
    accent="#F43F5E",
    holiday="#F59E0B",
    hover="rgba(244,63,94,22)",
    today_text="#FFFFFF",
    name="عقیق و زرشک",
    header_a="#240812",
    header_b="#68122D",
    header_c="#A82A43",
    orb="#FBBF24",
)

TURQUOISE_NIGHT = Palette(
    id="turquoise_night",
    bg_top="#0E1C22",
    bg_bottom="#060F13",
    border="rgba(45,212,191,40)",
    text="#ECF9F8",
    muted="#88A9AC",
    accent="#14B8A6",
    holiday="#FB7185",
    hover="rgba(20,184,166,24)",
    today_text="#042220",
    name="فیروزه نیشابور",
    header_a="#061E26",
    header_b="#0D4A58",
    header_c="#11828A",
    orb="#5EEAD4",
)

AMETHYST_SILVER = Palette(
    id="amethyst_silver",
    bg_top="#161224",
    bg_bottom="#090712",
    border="rgba(168,85,247,40)",
    text="#F4F0FA",
    muted="#A298BA",
    accent="#A855F7",
    holiday="#F472B6",
    hover="rgba(168,85,247,22)",
    today_text="#FFFFFF",
    name="آمیتیست و نقره",
    header_a="#180D32",
    header_b="#3B1B6E",
    header_c="#6D28D9",
    orb="#E9D5FF",
)

PALETTES = {
    "dark": DARK,
    "light": LIGHT,
    "aurora": AURORA,
    "lapis_gold": LAPIS_GOLD,
    "obsidian_copper": OBSIDIAN_COPPER,
    "ruby_gold": RUBY_GOLD,
    "turquoise_night": TURQUOISE_NIGHT,
    "amethyst_silver": AMETHYST_SILVER,
    "rose_pearl": ROSE_PEARL,
    "sunset_amber": SUNSET_AMBER,
    "nordic_slate": NORDIC_SLATE,
}
UI_THEMES: tuple[tuple[str, str], ...] = (
    ("auto", "خودکار (ویندوز)"),
    ("light", "روشن زمردی"),
    ("dark", "تیره زمردی"),
    ("aurora", "شفق کیهانی"),
    ("lapis_gold", "لاجورد و طلا"),
    ("obsidian_copper", "ابسیدین و مس"),
    ("ruby_gold", "عقیق و زرشک"),
    ("turquoise_night", "فیروزه نیشابور"),
    ("amethyst_silver", "آمیتیست و نقره"),
    ("rose_pearl", "رز کوارتز"),
    ("sunset_amber", "غروب کویری"),
    ("nordic_slate", "یاقوت سرد"),
)
UI_THEME_IDS = {k for k, _ in UI_THEMES}


def qc(value: str, alpha: int | None = None) -> QColor:
    """QColor from '#RRGGBB', 'rgb(...)' or 'rgba(r,g,b,a)' (Qt does not parse CSS)."""
    text = str(value).strip()
    if text.startswith("rgb"):
        try:
            nums = text[text.index("(") + 1: text.index(")")].split(",")
            r, g, b = (int(round(float(n))) for n in nums[:3])
            a = 255
            if len(nums) > 3:
                raw = nums[3].strip()
                if raw.endswith("%"):
                    a = int(round(float(raw.rstrip("%")) * 2.55))
                elif "." in raw:
                    a = int(round(float(raw) * 255))
                else:
                    a = int(raw)
            color = QColor(r, g, b, max(0, min(255, a)))
        except Exception:
            color = QColor("#808080")
    else:
        color = QColor(text)
    if alpha is not None:
        color.setAlpha(max(0, min(255, alpha)))
    return color


# --------------------------------------------------------------------------- #
#  Windows light/dark detection
# --------------------------------------------------------------------------- #
def windows_prefers_light() -> bool:
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        )
        value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return bool(value)
    except Exception:
        return False


def resolve(mode: str) -> Palette:
    """Resolve UI theme mode ('auto' | palette id)."""
    if mode in PALETTES:
        return PALETTES[mode]
    return LIGHT if windows_prefers_light() else DARK


# --------------------------------------------------------------------------- #
#  small vector icons for the menu (check marks / submenu arrows)
# --------------------------------------------------------------------------- #
def _ensure_icon_dir() -> Path:
    try:
        ICON_DIR.mkdir(parents=True, exist_ok=True)
        return ICON_DIR
    except Exception:
        fallback = Path(tempfile.gettempdir()) / "PersianCalendarWidget" / "uiicons"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def _chevron(path: Path, color: str) -> None:
    """Left-pointing chevron (submenu arrow for an RTL layout)."""
    pm = QPixmap(24, 24)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(QColor(color), 2.4)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.drawPolyline([QPointF(15, 5), QPointF(9, 12), QPointF(15, 19)])
    p.end()
    pm.save(str(path))


def _check(path: Path, color: str) -> None:
    pm = QPixmap(24, 24)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(QColor(color), 2.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.drawPolyline([QPointF(5, 12.5), QPointF(10, 17.5), QPointF(19, 6.5)])
    p.end()
    pm.save(str(path))


def icon_paths(pal: Palette) -> dict[str, str]:
    folder = _ensure_icon_dir()
    files = {
        "chevron": folder / f"chevron_{pal.id}_v2.png",
        "check": folder / f"check_{pal.id}_v2.png",
        "check_tick": folder / f"check_tick_{pal.id}_v2.png",
    }
    if not files["chevron"].exists():
        _chevron(files["chevron"], pal.muted)
    if not files["check"].exists():
        _check(files["check"], pal.accent)
    if not files["check_tick"].exists():
        _check(files["check_tick"], pal.today_text)
    return {k: v.as_posix() for k, v in files.items()}


# --------------------------------------------------------------------------- #
#  stylesheet
# --------------------------------------------------------------------------- #
def stylesheet(pal: Palette) -> str:
    icons = icon_paths(pal)
    return f"""
QMenu {{
    background-color: {pal.bg_top};
    color: {pal.text};
    border: 1px solid {pal.border};
    border-radius: 10px;
    padding: 6px 4px;
}}
QMenu::item {{
    padding: 7px 30px;
    border-radius: 7px;
    margin: 1px 4px;
}}
QMenu::item:selected {{
    background-color: {pal.hover};
    color: {pal.text};
}}
QMenu::item:disabled {{
    color: {pal.muted};
}}
QMenu::separator {{
    height: 1px;
    background: {pal.border};
    margin: 6px 12px;
}}
QMenu::indicator {{
    width: 16px;
    height: 16px;
    right: 9px;
}}
QMenu::indicator:checked {{
    image: url({icons['check']});
}}
QMenu::right-arrow, QMenu::left-arrow {{
    image: url({icons['chevron']});
    width: 14px;
    height: 14px;
}}
QToolTip {{
    background-color: {_mix(pal.bg_top, pal.accent, 0.08)};
    color: {pal.text};
    border: 1px solid {_mix(pal.accent, pal.border, 0.50)};
    border-radius: 8px;
    padding: 6px 11px;
    font-size: 11px;
    font-weight: 500;
}}
QMessageBox {{
    background-color: {pal.bg_bottom};
}}
QMessageBox QLabel {{
    color: {pal.text};
    font-size: 13px;
}}
QMessageBox QPushButton {{
    background-color: {pal.accent};
    color: {pal.today_text};
    border: none;
    border-radius: 7px;
    padding: 6px 20px;
    min-width: 64px;
}}
QMessageBox QPushButton:hover {{
    background-color: {pal.accent};
}}
"""


def _mix(hex_color: str, other: str, amount: float) -> str:
    """Blend two #rrggbb colours (amount=0 -> first, 1 -> second)."""
    try:
        a = QColor(hex_color)
        b = QColor(other)
        return QColor(
            int(a.red() + (b.red() - a.red()) * amount),
            int(a.green() + (b.green() - a.green()) * amount),
            int(a.blue() + (b.blue() - a.blue()) * amount),
        ).name()
    except Exception:
        return hex_color


def window_qss(pal: Palette) -> str:
    """Stylesheet for the settings window (scoped, so menus stay untouched)."""
    icons = icon_paths(pal)
    accent_hi = _mix(pal.accent, "#FFFFFF", 0.28)
    accent_lo = _mix(pal.accent, "#000000", 0.22)
    hover_solid = _mix(pal.bg_top, pal.text, 0.09)
    border_solid = _mix(pal.bg_top, pal.text, 0.16)
    card_top = _mix(pal.bg_top, pal.text, 0.035)
    card_bottom = _mix(pal.bg_top, pal.bg_bottom, 0.55)
    accent_edge = _mix(pal.bg_top, pal.accent, 0.45)
    qss = f"""
QWidget#SettingsRoot {{
    background: qlineargradient(x1:0, y1:0, x2:0.35, y2:1,
        stop:0 {pal.bg_top}, stop:0.6 {pal.bg_bottom}, stop:1 {_mix(pal.bg_bottom, pal.accent, 0.05)});
    border: 1px solid {pal.border};
    border-radius: 16px;
}}
QWidget#Page {{
    background: transparent;
}}
QWidget#SettingsRoot QLabel {{
    color: {pal.text};
    background: transparent;
}}
QLabel#SectionTitle {{
    color: {pal.accent};
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.3px;
}}
QLabel#Hint {{
    color: {pal.muted};
    font-size: 11px;
}}
QLabel#Title {{
    font-size: 16px;
    font-weight: 700;
}}
QTabWidget::pane {{
    border: none;
    background: transparent;
}}
QTabBar {{
    background: transparent;
}}
QTabBar::tab {{
    background: transparent;
    color: {pal.muted};
    padding: 6px 10px;
    margin: 2px 2px;
    border-radius: 9px;
    border: 1px solid transparent;
    font-size: 12px;
}}
QTabBar::tab:selected {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {accent_hi}, stop:1 {pal.accent});
    color: {pal.today_text};
    border: 1px solid {accent_hi};
    font-weight: 700;
}}
QTabBar::tab:hover:!selected {{
    background: {pal.hover};
    color: {pal.text};
}}
QPushButton {{
    background: {pal.hover};
    color: {pal.text};
    border: none;
    border-radius: 8px;
    padding: 7px 14px;
    font-size: 12px;
}}
QPushButton:hover {{
    background: {pal.accent};
    color: {pal.today_text};
}}
QPushButton:pressed {{
    background: {pal.accent};
    color: {pal.today_text};
}}
QPushButton#Primary {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {accent_hi}, stop:1 {accent_lo});
    color: {pal.today_text};
    font-weight: 700;
    border-radius: 9px;
    padding: 8px 16px;
}}
QPushButton#Primary:hover {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {_mix(pal.accent, "#FFFFFF", 0.36)}, stop:1 {pal.accent});
}}
QPushButton#Chip {{
    background: {pal.hover};
    color: {pal.text};
    border: 1px solid {pal.border};
    border-radius: 9px;
    padding: 3px 12px;
}}
QPushButton#Chip[current="true"] {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {accent_hi}, stop:1 {accent_lo});
    color: {pal.today_text};
    border-color: transparent;
}}
QPushButton#Chip:hover {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {accent_hi}, stop:1 {accent_lo});
    color: {pal.today_text};
    border-color: transparent;
}}
QPushButton#Ghost {{
    background: transparent;
    border: 1px solid {accent_edge};
    padding: 3px 10px;
}}
QPushButton#Ghost:hover {{
    background: {pal.hover};
    color: {pal.accent};
}}
QPushButton#Close {{
    background: transparent;
    color: {pal.muted};
    font-size: 16px;
    border-radius: 9px;
    padding: 0px;
}}
QPushButton#Close:hover {{
    background: #E5484D;
    color: #FFFFFF;
}}
QComboBox, QSpinBox {{
    background: {pal.hover};
    color: {pal.text};
    border: 1px solid {pal.border};
    border-radius: 8px;
    padding: 3px 8px;
    font-size: 12px;
    min-height: 20px;
}}
QWidget#InspectorPanel QLabel {{
    font-size: 11px;
}}
QWidget#InspectorPanel QComboBox, QWidget#InspectorPanel QSpinBox {{
    border-radius: 7px;
    padding: 1px 8px;
    font-size: 11px;
    min-height: 22px;
}}
QWidget#InspectorPanel QCheckBox {{
    font-size: 11px;
    spacing: 6px;
}}
QWidget#InspectorPanel QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 4px;
}}
QWidget#InspectorSubBox {{
    background: rgba(128, 128, 128, 16);
    border: 1px solid {pal.border};
    border-radius: 8px;
}}
QFrame#PosMonitorFrame {{
    background: {pal.hover};
    border: 1.5px solid {accent_edge};
    border-radius: 8px;
}}
QComboBox::drop-down {{
    border: none;
    width: 18px;
}}
QComboBox QAbstractItemView {{
    background: {pal.bg_top};
    color: {pal.text};
    border: 1px solid {pal.border};
    selection-background-color: {pal.accent};
    selection-color: {pal.today_text};
    outline: none;
}}
QSpinBox::up-button, QSpinBox::down-button {{
    width: 14px;
    border: none;
    background: transparent;
}}
QSlider::groove:horizontal {{
    height: 4px;
    background: {pal.border};
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {pal.accent};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: {pal.accent};
    width: 14px;
    margin: -6px 0;
    border-radius: 7px;
}}
QCheckBox {{
    color: {pal.text};
    spacing: 8px;
    font-size: 12px;
}}
QCheckBox::indicator {{
    width: 17px;
    height: 17px;
    border-radius: 5px;
    border: 1.5px solid {pal.muted};
    background: transparent;
}}
QCheckBox::indicator:checked {{
    background: {pal.accent};
    border-color: {pal.accent};
    image: url({icons['check_tick']});
}}
QRadioButton {{
    color: {pal.text};
    spacing: 8px;
    font-size: 12px;
}}
QRadioButton::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 8px;
    border: 1.5px solid {pal.muted};
    background: transparent;
}}
QRadioButton::indicator:checked {{
    border: 1.5px solid {pal.accent};
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
        stop:0 {pal.today_text}, stop:0.38 {pal.today_text}, stop:0.45 {pal.accent}, stop:1 {pal.accent});
}}
QScrollArea {{
    background: transparent;
    border: none;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {pal.border};
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QFrame#Card {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {card_top}, stop:1 {card_bottom});
    border: 1px solid {pal.border};
    border-radius: 12px;
}}
QListWidget, QTreeWidget {{
    background: {pal.hover};
    color: {pal.text};
    border: 1px solid {pal.border};
    border-radius: 8px;
    padding: 3px;
    outline: none;
}}
QListWidget::item, QTreeWidget::item {{
    padding: 4px 8px;
    border-radius: 6px;
}}
QListWidget::item:selected, QTreeWidget::item:selected {{
    background: {pal.accent};
    color: {pal.today_text};
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 7px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {pal.border};
    border-radius: 3px;
    min-width: 24px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}
QToolTip {{
    background-color: {_mix(pal.bg_top, pal.accent, 0.11)};
    color: {pal.text};
    border: 1px solid {accent_edge};
    border-radius: 8px;
    padding: 6px 11px;
    font-size: 11px;
    font-weight: 500;
}}
"""
    return qss.replace(pal.hover, hover_solid).replace(pal.border, border_solid)
