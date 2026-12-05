"""Render a showcase image of every widget style (used for previews / QA).

Usage:
    python preview.py [out.png]
    python preview.py --month month.png
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QColor,
    QFont,
    QFontDatabase,
    QLinearGradient,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import QApplication  # noqa: E402

import datasource  # noqa: E402
import jalali  # noqa: E402
import styles  # noqa: E402
from widget import DateWidget  # noqa: E402

THEME_FOR_STYLE = {
    "line": "gold",
    "card": "neon",
    "card_intl": "mint",
    "card_line": "rose",
    "day_prayer": "mint",
    "sun_times": "gold",
}


def load_family() -> str:
    base = os.path.join(os.path.dirname(__file__), "assets")
    for name in ("Vazirmatn-Regular.ttf", "Vazirmatn-Medium.ttf", "Vazirmatn-Bold.ttf"):
        path = os.path.join(base, name)
        if os.path.exists(path):
            QFontDatabase.addApplicationFont(path)
    return "Vazirmatn"


def wallpaper(w: int, h: int) -> QPixmap:
    pm = QPixmap(w, h)
    g = QLinearGradient(0, 0, w, h)
    g.setColorAt(0.0, QColor("#0E1522"))
    g.setColorAt(0.45, QColor("#1A2336"))
    g.setColorAt(1.0, QColor("#2A1E38"))
    p = QPainter(pm)
    p.fillRect(0, 0, w, h, g)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(90, 140, 255, 24))
    p.drawEllipse(QRectF(w * 0.55, -h * 0.25, w * 0.7, h * 0.7))
    p.setBrush(QColor(255, 110, 180, 16))
    p.drawEllipse(QRectF(-w * 0.2, h * 0.45, w * 0.6, h * 0.7))
    p.end()
    return pm


def base_cfg() -> dict:
    return {
        "style": "day_month_year",
        "theme": "silver",
        "font_size": 56,
        "opacity": 1.0,
        "locked": True,
        "shadow": True,
    }


def _sample_menu(family: str, dark: bool):
    from PySide6.QtWidgets import QMenu

    import theme

    pal = theme.DARK if dark else theme.LIGHT
    QApplication.instance().setStyleSheet(theme.stylesheet(pal))
    menu = QMenu()
    menu.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    menu.setFont(QFont(family, 10))
    head = menu.addAction("دوشنبه ۹ آذر ۱۴۰۵")
    head.setEnabled(False)
    menu.addSeparator()
    for name, checked in (("فقط روز", False), ("روز + ماه + سال", True)):
        act = menu.addAction(name)
        act.setCheckable(True)
        act.setChecked(checked)
    menu.addMenu("طرح نمایش")
    menu.addMenu("رنگ و طرح")
    menu.addSeparator()
    lock = menu.addAction("قفل و ادغام با پس‌زمینه")
    lock.setCheckable(True)
    lock.setChecked(True)
    menu.addMenu("لایه پنجره")
    menu.addMenu("تم برنامه")
    menu.addSeparator()
    menu.addAction("خروج")
    menu.ensurePolished()
    menu.adjustSize()
    return menu.grab()


def render_ui(app, family: str, snap) -> int:
    from monthview import MonthPopup

    import theme

    dark_menu = _sample_menu(family, True)
    dark_pop = MonthPopup(snap, family, theme.DARK).grab()
    light_menu = _sample_menu(family, False)
    light_pop = MonthPopup(snap, family, theme.LIGHT).grab()
    app.setStyleSheet("")

    col_w = max(dark_menu.width(), dark_pop.width(), light_menu.width(), light_pop.width()) + 60
    col_h = max(dark_menu.height() + dark_pop.height(), light_menu.height() + light_pop.height()) + 120
    W, H = col_w * 2 + 40, col_h + 90

    canvas = wallpaper(W, H)
    p = QPainter(canvas)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    f = QFont(family)
    f.setPixelSize(22)
    f.setWeight(QFont.Weight.Bold)
    p.setFont(f)
    p.setPen(QColor(235, 241, 250))
    p.drawText(QRectF(0, 18, W - 30, 34), Qt.AlignmentFlag.AlignRight, "تم برنامه — تیره و روشن")

    for i, (menu_pm, pop_pm) in enumerate(((dark_menu, dark_pop), (light_menu, light_pop))):
        cx = 20 + i * (col_w + 0)
        x = cx + (col_w - menu_pm.width()) // 2
        p.drawPixmap(x, 70, menu_pm)
        x2 = cx + (col_w - pop_pm.width()) // 2
        p.drawPixmap(x2, 90 + menu_pm.height(), pop_pm)

    p.end()
    out = next((a for a in sys.argv[1:] if a.endswith(".png")), "ui_theme.png")
    canvas.save(out)
    print("saved", out, canvas.width(), "x", canvas.height())
    return 0


def main() -> int:
    app = QApplication(sys.argv)
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    family = load_family()
    snap = datasource.load_cache() or datasource.offline_snapshot()

    if "--ui" in sys.argv:
        return render_ui(app, family, snap)

    if "--month" in sys.argv:
        from monthview import MonthPopup

        out = sys.argv[sys.argv.index("--month") + 1]
        popup = MonthPopup(snap, family)
        pm = popup.grab()
        canvas = wallpaper(pm.width() + 80, pm.height() + 80)
        p = QPainter(canvas)
        p.drawPixmap(40, 40, pm)
        p.end()
        canvas.save(out)
        print("saved", out)
        return 0

    cfg = base_cfg()
    items = []
    for st in styles.STYLES:
        cfg["style"] = st.id
        cfg["theme"] = THEME_FOR_STYLE.get(st.id, "silver")
        w = DateWidget(cfg, snap, family)
        items.append((st, w.grab()))

    cols, cell_w, pad, label_h = 2, 470, 24, 34
    rows = [items[i:i + cols] for i in range(0, len(items), cols)]
    heights = [max(pm.height() for _, pm in row) + label_h + 34 for row in rows]
    W = cols * cell_w + pad * 2
    H = sum(heights) + pad * 2 + 74

    canvas = wallpaper(W, H)
    p = QPainter(canvas)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    f = QFont(family)
    f.setPixelSize(26)
    f.setWeight(QFont.Weight.Bold)
    p.setFont(f)
    p.setPen(QColor(235, 241, 250))
    p.drawText(QRectF(0, 20, W - pad, 38), Qt.AlignmentFlag.AlignRight,
               "تقویم فارسی — طرح‌های نمایش")

    f2 = QFont(family)
    f2.setPixelSize(15)
    p.setFont(f2)
    p.setPen(QColor(150, 168, 195))
    p.drawText(QRectF(0, 50, W - pad, 22), Qt.AlignmentFlag.AlignRight,
               jalali.persian_date_text(snap.jy, snap.jm, snap.jd))

    y = 74 + pad
    for row, row_h in zip(rows, heights):
        for c, (st, pm) in enumerate(row):
            cx = pad + c * cell_w
            x = cx + (cell_w - pm.width()) // 2
            yy = y + (row_h - label_h - pm.height()) // 2
            p.drawPixmap(int(x), int(yy), pm)
            p.setPen(QColor(126, 143, 170))
            f3 = QFont(family)
            f3.setPixelSize(13)
            p.setFont(f3)
            p.drawText(QRectF(cx, y + row_h - label_h + 8, cell_w, 20),
                       Qt.AlignmentFlag.AlignHCenter, st.name)
        y += row_h

    p.end()
    out = next((a for a in sys.argv[1:] if a.endswith(".png")), "preview.png")
    canvas.save(out)
    print("saved", out, canvas.width(), "x", canvas.height())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
