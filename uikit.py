"""Small graphical UI kit: crisp vector icons, gradient buttons, flow layout and spinner."""
from __future__ import annotations

from PySide6.QtCore import (
    Property,
    QByteArray,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
)
from PySide6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QLayout, QPushButton, QSizePolicy, QWidget

import theme

GREEN_TOP = "#1FA97A"
GREEN_BOTTOM = "#0B5F45"
GREEN_HOVER_TOP = "#2FC48C"

# Crisp 24x24 Lucide-style vector icon paths (parameterized with {c}).
ICONS: dict[str, str] = {
    "plus": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 5v14M5 12h14"/></svg>'
    ),
    "plus_box": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="3" width="18" height="18" rx="4"/>'
        '<path d="M12 8v8M8 12h8"/></svg>'
    ),
    "copy": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="9" y="9" width="12" height="12" rx="2.5"/>'
        '<path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>'
    ),
    "trash": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M3 6h18M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2"/>'
        '<path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>'
        '<path d="M10 11v6M14 11v6"/></svg>'
    ),
    "clear_all": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M3 6h12M3 12h9M3 18h6"/>'
        '<path d="M16 14l5 5M21 14l-5 5"/></svg>'
    ),
    "undo": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M9 14L4 9l5-5"/>'
        '<path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/></svg>'
    ),
    "redo": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M15 14l5-5-5-5"/>'
        '<path d="M20 9H9.5a5.5 5.5 0 0 0 0 11H13"/></svg>'
    ),
    "grid": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="3" width="18" height="18" rx="2"/>'
        '<path d="M3 9h18M3 15h18M9 3v18M15 3v18"/></svg>'
    ),
    "link": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/>'
        '<path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></svg>'
    ),
    "unlink": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M18.84 12.25l1.72-1.71a5 5 0 0 0-7.07-7.07l-1.72 1.71"/>'
        '<path d="M5.17 11.75l-1.71 1.71a5 5 0 0 0 7.07 7.07l1.71-1.71"/>'
        '<path d="M8 2v3M2 8h3M16 19v3M19 16h3"/></svg>'
    ),
    "palette": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="13.5" cy="6.5" r=".8" fill="{c}"/>'
        '<circle cx="17.5" cy="10.5" r=".8" fill="{c}"/>'
        '<circle cx="8.5" cy="7.5" r=".8" fill="{c}"/>'
        '<circle cx="6.5" cy="12.5" r=".8" fill="{c}"/>'
        '<path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.93 0 1.65-.75 1.65-1.69 0-.44-.18-.84-.44-1.13-.26-.29-.44-.68-.44-1.13a1.64 1.64 0 0 1 1.67-1.67h2c3.05 0 5.56-2.5 5.56-5.55C22 6.02 17.5 2 12 2z"/></svg>'
    ),
    "bold": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M6 4h8a4 4 0 0 1 4 4 4 4 0 0 1-4 4H6z"/>'
        '<path d="M6 12h9a4 4 0 0 1 4 4 4 4 0 0 1-4 4H6z"/></svg>'
    ),
    "zoom_in": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.35-4.35"/>'
        '<path d="M11 8v6M8 11h6"/></svg>'
    ),
    "zoom_out": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.35-4.35"/>'
        '<path d="M8 11h6"/></svg>'
    ),
    "fit": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/></svg>'
    ),
    "sparkles": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 3l1.9 4.7L18.5 9.5l-4.6 1.8L12 16l-1.9-4.7L5.5 9.5l4.6-1.8L12 3z"/>'
        '<path d="M19 16l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8.8-2z"/></svg>'
    ),
    "card": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="5" width="18" height="14" rx="3"/>'
        '<path d="M7 9h10"/></svg>'
    ),
    "accent_bar": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M5 4v16" stroke-width="3"/><path d="M10 8h9M10 12h7M10 16h5"/></svg>'
    ),
    "check": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M20 6L9 17l-5-5"/></svg>'
    ),
    "done_circle": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="9.2" fill="{c}" fill-opacity="0.18"/>'
        '<path d="M8.4 12.4l2.4 2.5 5.0-5.2" stroke-width="2.2"/></svg>'
    ),
    "reset": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/></svg>'
    ),
    "refresh": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>'
        '<path d="M3 3v5h5M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/>'
        '<path d="M16 16h5v5"/></svg>'
    ),
    "cursor": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 4l7 16 2.5-6.5L20 11 4 4z"/></svg>'
    ),
    "today": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="8"/>'
        '<circle cx="12" cy="12" r="3" fill="{c}"/></svg>'
    ),
    "bell": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/>'
        '<path d="M13.7 21a2 2 0 0 1-3.4 0"/></svg>'
    ),
    "reminder_card": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/>'
        '<path d="M13.7 21a2 2 0 0 1-3.4 0"/>'
        '<circle cx="18.5" cy="5.5" r="2.2" fill="{c}" stroke="none"/></svg>'
    ),
    "left": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M15 18l-6-6 6-6"/></svg>'
    ),
    "right": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M9 18l6-6-6-6"/></svg>'
    ),
    "align_left": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round">'
        '<path d="M4 4v16M8 8h10M8 14h6"/></svg>'
    ),
    "align_hcenter": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round">'
        '<path d="M12 4v16M6 8h12M8 14h8"/></svg>'
    ),
    "align_right": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round">'
        '<path d="M20 4v16M6 8h10M10 14h6"/></svg>'
    ),
    "align_top": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round">'
        '<path d="M4 4h16M8 8v10M14 8v6"/></svg>'
    ),
    "align_vcenter": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round">'
        '<path d="M4 12h16M8 6v12M14 8v8"/></svg>'
    ),
    "align_bottom": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round">'
        '<path d="M4 20h16M8 6v10M14 10v6"/></svg>'
    ),
    "code": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M16 18l6-6-6-6M8 6l-6 6 6 6"/></svg>'
    ),
    "lock": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="5" y="11" width="14" height="10" rx="2"/>'
        '<path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>'
    ),
    "unlock": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="5" y="11" width="14" height="10" rx="2"/>'
        '<path d="M8 11V7a4 4 0 0 1 7.5-2"/></svg>'
    ),
    "eye": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7z"/>'
        '<circle cx="12" cy="12" r="3"/></svg>'
    ),
    "eye_off": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M17.94 17.94A10.9 10.9 0 0 1 12 19c-6.5 0-10-7-10-7a18.5 18.5 0 0 1 5.06-5.94"/>'
        '<path d="M9.9 4.24A10.6 10.6 0 0 1 12 4c6.5 0 10 7 10 7a18.5 18.5 0 0 1-2.16 3.19"/>'
        '<path d="M2 2l20 20"/></svg>'
    ),
    "hand": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M18 11V6a2 2 0 0 0-4 0v4M14 10V4a2 2 0 0 0-4 0v6M10 10.5V6a2 2 0 0 0-4 0v8"/>'
        '<path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.9-5.9-2.5L3.3 16.3a2 2 0 0 1 2.8-2.8L8 15"/></svg>'
    ),
    "focus": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M3 8V5a2 2 0 0 1 2-2h3M16 3h3a2 2 0 0 1 2 2v3M21 16v3a2 2 0 0 1-2 2h-3M8 21H5a2 2 0 0 1-2-2v-3"/>'
        '<circle cx="12" cy="12" r="3"/></svg>'
    ),
    "checker": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="3" width="18" height="18" rx="3"/>'
        '<rect x="5" y="5" width="7" height="7" fill="{c}" stroke="none"/>'
        '<rect x="12" y="12" width="7" height="7" fill="{c}" stroke="none"/></svg>'
    ),
    "layer_up": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 19V5M5 12l7-7 7 7"/></svg>'
    ),
    "layer_down": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 5v14M5 12l7 7 7-7"/></svg>'
    ),
    "fit_content": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 14h6v6M20 10h-6V4M14 10l7-7M3 21l7-7"/></svg>'
    ),
    "layers": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<polygon points="12 2 2 7 12 12 22 7 12 2"/>'
        '<polyline points="2 12 12 17 22 12"/>'
        '<polyline points="2 17 12 22 22 17"/></svg>'
    ),
    "day_badge": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3.5" y="4" width="17" height="17" rx="4" fill="{c}" fill-opacity="0.16"/>'
        '<path d="M3.5 9.2h17"/><path d="M8 2.5v3M16 2.5v3"/>'
        '<circle cx="12" cy="14.6" r="3.1" fill="{c}" stroke="none"/></svg>'
    ),
    "week_strip": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.7">'
        '<rect x="2.5" y="7.5" width="19" height="9" rx="3" fill="{c}" fill-opacity="0.14"/>'
        '<circle cx="6.2" cy="12" r="1.4" fill="{c}" stroke="none"/>'
        '<rect x="9.6" y="9.5" width="4.8" height="5" rx="1.6" fill="{c}" stroke="none"/>'
        '<circle cx="17.8" cy="12" r="1.4" fill="{c}" stroke="none"/></svg>'
    ),
    "cal_grid": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.7">'
        '<rect x="3.5" y="4" width="17" height="16.5" rx="3" fill="{c}" fill-opacity="0.14"/>'
        '<path d="M3.5 9h17" stroke-width="2"/><path d="M9 9v11.5M15 9v11.5M3.5 14.5h17"/>'
        '<rect x="10.2" y="10.4" width="3.6" height="2.8" rx="0.8" fill="{c}" stroke="none"/></svg>'
    ),
    "year_page": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.8" stroke-linejoin="round">'
        '<path d="M5.5 3.5h8.5l4.5 4.5v12.5a1.5 1.5 0 0 1-1.5 1.5h-11.5a1.5 1.5 0 0 1-1.5-1.5v-15.5a1.5 1.5 0 0 1 1.5-1.5z" fill="{c}" fill-opacity="0.15"/>'
        '<path d="M14 3.5v4.5h4.5"/>'
        '<path d="M8.5 13h7M8.5 16.8h4.5" stroke-linecap="round"/></svg>'
    ),
    "hash": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.9" stroke-linecap="round">'
        '<rect x="3" y="4.5" width="18" height="15" rx="3.5" fill="{c}" fill-opacity="0.15"/>'
        '<path d="M9.5 8l-1.5 8M15.5 8l-1.5 8M6.5 10.6h11M6 13.8h11"/></svg>'
    ),
    "hash_small": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.8" stroke-linecap="round">'
        '<rect x="4.5" y="6" width="15" height="12" rx="6" fill="{c}" fill-opacity="0.16"/>'
        '<path d="M10.2 9.2l-1.2 5.6M14.8 9.2l-1.2 5.6M8 12h8"/></svg>'
    ),
    "cal_latin": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.75">'
        '<rect x="3" y="5" width="18" height="15" rx="3.2" fill="{c}" fill-opacity="0.14"/>'
        '<path d="M3 10h18M8 3.2v3M16 3.2v3" stroke-linecap="round"/>'
        '<path d="M14.2 13.5a2.6 2.6 0 1 0 .2 3h-1.8" stroke-linecap="round"/></svg>'
    ),
    "hijri": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.75">'
        '<circle cx="12" cy="12" r="9.2" fill="{c}" fill-opacity="0.12" stroke="none"/>'
        '<path d="M16.2 5a7.5 7.5 0 1 0 3.2 9.4A6.4 6.4 0 0 1 16.2 5z" fill="{c}" stroke="none"/>'
        '<path d="M7.5 5.8l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z" fill="{c}" stroke="none"/></svg>'
    ),
    "clock": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.85" stroke-linecap="round">'
        '<circle cx="12" cy="12" r="9" fill="{c}" fill-opacity="0.16"/>'
        '<path d="M12 7v5l3.8 2.2"/><circle cx="12" cy="12" r="1.4" fill="{c}" stroke="none"/></svg>'
    ),
    "clock_tick": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.75" stroke-linecap="round">'
        '<circle cx="12" cy="13" r="8" fill="{c}" fill-opacity="0.16"/>'
        '<path d="M9.5 2.5h5M12 2.5v2.5M12 9v4l2.8 1.8"/><path d="M17.8 6.5l1.4-1.4"/></svg>'
    ),
    "world_clock": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.65" stroke-linecap="round">'
        '<circle cx="10.5" cy="11.5" r="7.5" fill="{c}" fill-opacity="0.14"/>'
        '<path d="M3 11.5h15M10.5 4c2.4 2.4 2.4 12.6 0 15M10.5 4c-2.4 2.4-2.4 12.6 0 15"/>'
        '<circle cx="17.2" cy="17.2" r="4.6" fill="{c}" stroke-width="1.4"/>'
        '<path d="M17.2 14.8v2.4l1.6 1" stroke="#FFFFFF" stroke-width="1.4"/></svg>'
    ),
    "sunrise": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.8" stroke-linecap="round">'
        '<path d="M7.5 17a4.5 4.5 0 0 1 9 0" fill="{c}" fill-opacity="0.28"/>'
        '<path d="M3 17h18M5.5 20.5h13"/>'
        '<path d="M12 3.5v4.5M9.5 6l2.5-2.5L14.5 6M5 10.5l2 1.8M19 10.5l-2 1.8"/></svg>'
    ),
    "sunset": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.8" stroke-linecap="round">'
        '<path d="M7.5 17a4.5 4.5 0 0 1 9 0" fill="{c}" fill-opacity="0.22"/>'
        '<path d="M3 17h18M5.5 20.5h13"/>'
        '<path d="M12 3.5v4.5M9.5 6.5L12 9l2.5-2.5M5 10.5l2 1.8M19 10.5l-2 1.8"/></svg>'
    ),
    "mosque": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.7" stroke-linejoin="round">'
        '<path d="M12 3.5c3.2 2.8 5 5.2 5 7.5H7c0-2.3 1.8-4.7 5-7.5z" fill="{c}" fill-opacity="0.35"/>'
        '<rect x="5" y="11" width="14" height="9.5" rx="2" fill="{c}" fill-opacity="0.14"/>'
        '<path d="M9.8 20.5v-4.8a2.2 2.2 0 0 1 4.4 0v4.8" fill="{c}" stroke="none"/></svg>'
    ),
    "event_star": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.6">'
        '<path d="M12 3l2.6 5.4 6 .8-4.4 4.2 1.1 5.9-5.3-2.9-5.3 2.9 1.1-5.9-4.4-4.2 6-.8z" fill="{c}" fill-opacity="0.28"/>'
        '<circle cx="12" cy="12" r="2.2" fill="{c}" stroke="none"/></svg>'
    ),
    "globe": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.7">'
        '<circle cx="12" cy="12" r="9" fill="{c}" fill-opacity="0.15"/>'
        '<ellipse cx="12" cy="12" rx="4.2" ry="9"/><path d="M3 12h18M4.8 7.5h14.4M4.8 16.5h14.4"/></svg>'
    ),
    "progress_ring": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2.4" stroke-linecap="round">'
        '<circle cx="12" cy="12" r="8.5" stroke-opacity="0.22"/>'
        '<path d="M12 3.5a8.5 8.5 0 1 1-6.5 14"/><circle cx="12" cy="12" r="2.6" fill="{c}" stroke="none"/></svg>'
    ),
    "season_leaf": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.75" stroke-linecap="round">'
        '<path d="M19.5 4.5c-8.5 0-14 4-14 10.5 0 3 2 5 4.8 5 6.8 0 9.2-7.5 9.2-15.5z" fill="{c}" fill-opacity="0.26"/>'
        '<path d="M5.5 20.5c3.2-5 7-8.2 11.8-10.8"/></svg>'
    ),
    "weather_card": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.6" stroke-linecap="round">'
        '<circle cx="8.5" cy="8.5" r="3.4" fill="{c}" stroke="none"/>'
        '<path d="M8.5 2.6v1.6M2.6 8.5h1.6M4.4 4.4l1.2 1.2M12.6 4.4l-1.2 1.2"/>'
        '<path d="M7.5 19h10a3.8 3.8 0 0 0 .4-7.6 5.5 5.5 0 0 0-10.6 1.4A3.2 3.2 0 0 0 7.5 19z" fill="{c}" fill-opacity="0.28"/></svg>'
    ),
    "thermo": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.75" stroke-linecap="round">'
        '<path d="M9.5 14V4.8a2.5 2.5 0 0 1 5 0V14a4.4 4.4 0 1 1-5 0z" fill="{c}" fill-opacity="0.16"/>'
        '<circle cx="12" cy="17.2" r="2.2" fill="{c}" stroke="none"/>'
        '<path d="M12 8.5v7M17.5 7h2M17.5 10.5h1.4"/></svg>'
    ),
    "cloud": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.75" stroke-linecap="round">'
        '<path d="M6.5 18h11a3.8 3.8 0 0 0 .4-7.6 5.6 5.6 0 0 0-10.7 1.3A3.3 3.3 0 0 0 6.5 18z" fill="{c}" fill-opacity="0.24"/></svg>'
    ),
    "chart": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.8" stroke-linecap="round">'
        '<rect x="3" y="3.5" width="18" height="17" rx="3" fill="{c}" fill-opacity="0.12"/>'
        '<rect x="6" y="12.5" width="2.8" height="5" rx="1" fill="{c}" stroke="none"/>'
        '<rect x="10.6" y="9" width="2.8" height="8.5" rx="1" fill="{c}" stroke="none"/>'
        '<rect x="15.2" y="6.2" width="2.8" height="11.3" rx="1" fill="{c}" stroke="none"/></svg>'
    ),
    "coin": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.7">'
        '<circle cx="10.5" cy="11" r="7" fill="{c}" fill-opacity="0.20"/>'
        '<circle cx="14.5" cy="14" r="6" fill="{c}" fill-opacity="0.28"/>'
        '<path d="M14.5 10.8v6.4M12.6 12.6h3.8" stroke-linecap="round"/></svg>'
    ),
    "bitcoin": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.8" stroke-linecap="round">'
        '<circle cx="12" cy="12" r="9" fill="{c}" fill-opacity="0.22"/>'
        '<path d="M9.4 7.5h3.8a2.5 2.5 0 0 1 0 5H9.4zM9.4 12.5h4.2a2.5 2.5 0 0 1 0 5H9.4zM9.4 7.5v10M11.4 5.5v2M11.4 17.5v2"/></svg>'
    ),
    "globe_usd": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.6">'
        '<circle cx="12" cy="12" r="9" fill="{c}" fill-opacity="0.16"/>'
        '<path d="M3.5 12h17M12 3c2.8 3 2.8 15 0 18"/>'
        '<path d="M14.3 9c-.7-.8-3-.9-3 .4 0 1.4 3 1 3 2.7 0 1.4-2.5 1.4-3.3.5M12.6 7.4v9.2" stroke-width="1.75" stroke-linecap="round"/></svg>'
    ),
    "sliders": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/>'
        '<line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/>'
        '<line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/>'
        '<line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/>'
        '<line x1="17" y1="16" x2="23" y2="16"/></svg>'
    ),
    "sun_noon": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.9" stroke-linecap="round">'
        '<circle cx="12" cy="12" r="4.5" fill="{c}" fill-opacity="0.32"/>'
        '<path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M18.7 5.3l-1.8 1.8M7.1 16.9l-1.8 1.8"/></svg>'
    ),
    "moon_star": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.8" stroke-linejoin="round">'
        '<path d="M16.8 4.8a7.8 7.8 0 1 0 3 10.6A6.6 6.6 0 0 1 16.8 4.8z" fill="{c}" fill-opacity="0.28"/>'
        '<path d="M17.5 4.2l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7z" fill="{c}" stroke="none"/></svg>'
    ),
    "gold_bar": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.8" stroke-linejoin="round">'
        '<path d="M5 18l2-5h10l2 5H5z" fill="{c}" fill-opacity="0.30"/>'
        '<path d="M7.5 12l1.6-4.5h5.8L16.5 12h-9z" fill="{c}" fill-opacity="0.18"/>'
        '<path d="M14.5 5l1.5 1.5M17.5 7l1.8-.6" stroke-linecap="round"/></svg>'
    ),
    "copper": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.85" stroke-linejoin="round">'
        '<polygon points="12 3 20 7.5 20 16.5 12 21 4 16.5 4 7.5" fill="{c}" fill-opacity="0.18"/>'
        '<path d="M12 3v9m0 0l8-4.5M12 12L4 7.5M12 12v9"/></svg>'
    ),
    "oil_drop": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 3s6 6.4 6 11a6 6 0 0 1-12 0c0-4.6 6-11 6-11z" fill="{c}" fill-opacity="0.26"/>'
        '<path d="M9.6 15.2a2.6 2.6 0 0 0 2.6 2.2"/></svg>'
    ),
    "droplet": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 3.2c3.5 4.4 5.5 7.7 5.5 10.6a5.5 5.5 0 1 1-11 0c0-2.9 2-6.2 5.5-10.6z" fill="{c}" fill-opacity="0.18"/>'
        '<path d="M9.5 14.2c0 1.4 1 2.4 2.4 2.4"/></svg>'
    ),
    "wind": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M3 8.5h11.5a2.5 2.5 0 1 0-2.4-3.1"/>'
        '<path d="M3 12.5h15.5a2.5 2.5 0 1 1-2.4 3.1"/>'
        '<path d="M3 16.5h7.5a2 2 0 1 1-1.9 2.5"/></svg>'
    ),
    "briefcase": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="7.5" width="18" height="12" rx="2.5" fill="{c}" fill-opacity="0.16"/>'
        '<path d="M9 7.5V5.5A1.5 1.5 0 0 1 10.5 4h3A1.5 1.5 0 0 1 15 5.5v2"/>'
        '<path d="M3 12.5h18"/></svg>'
    ),
    "coffee": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 9.5h12v5.5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5V9.5z" fill="{c}" fill-opacity="0.18"/>'
        '<path d="M16 10.5h2a2.5 2.5 0 0 1 0 5h-2"/>'
        '<path d="M7.5 4.5v2M11 4v2.5"/></svg>'
    ),
    "pill": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M10.5 20.5l-7-7a4.95 4.95 0 0 1 7-7l7 7a4.95 4.95 0 0 1-7 7z" fill="{c}" fill-opacity="0.16"/>'
        '<path d="M7.5 10.5l6 6"/></svg>'
    ),
    "heart": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.85" stroke-linejoin="round">'
        '<path d="M12 20.5s-7.5-4.8-7.5-10.2A4.5 4.5 0 0 1 12 6.8a4.5 4.5 0 0 1 7.5 3.5c0 5.4-7.5 10.2-7.5 10.2z" fill="{c}" fill-opacity="0.28"/></svg>'
    ),
    "star": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.8" stroke-linejoin="round">'
        '<path d="M12 3.2l2.7 5.5 6.1.9-4.4 4.3 1 6.1-5.4-2.9-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z" fill="{c}" fill-opacity="0.26"/></svg>'
    ),
    "plane": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M21 15.5l-8.5-5V4.5a1.5 1.5 0 0 0-3 0v6L1 15.5v2l8.5-2.5V19l-2 1.5V22l3.5-1 3.5 1v-1.5l-2-1.5v-4l8.5 2.5v-2z" fill="{c}" fill-opacity="0.20"/></svg>'
    ),
}

DECOR_ICON_CATALOG: tuple[tuple[str, str], ...] = (
    ("sparkles", "درخشش / ویژه"),
    ("sun_noon", "خورشید / ظهر"),
    ("sunrise", "طلوع آفتاب"),
    ("sunset", "غروب آفتاب"),
    ("moon_star", "ماه و ستاره"),
    ("mosque", "مسجد / اذان"),
    ("hijri", "هلال قمری"),
    ("clock", "ساعت"),
    ("world_clock", "ساعت جهانی"),
    ("globe", "کره زمین"),
    ("gold_bar", "شمش طلا"),
    ("coin", "سکه و ارز"),
    ("copper", "مس و فلزات"),
    ("oil_drop", "نفت / انرژی"),
    ("bitcoin", "بیت‌کوین"),
    ("chart", "نمودار بازار"),
    ("reminder_card", "یادآور / زنگ"),
    ("weather_card", "آب‌وهوا"),
    ("droplet", "رطوبت / آب"),
    ("wind", "باد و هوا"),
    ("briefcase", "شرکت / کار"),
    ("coffee", "استراحت / کافه"),
    ("pill", "دارو / سلامت"),
    ("heart", "قلب"),
    ("star", "ستاره"),
    ("plane", "سفر / پرواز"),
)


def _tile(g1: str, g2: str, edge: str, glyph: str) -> str:
    """Unified 3D glossy extruded squircle tile with specular sheen & drop shadow."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        '<defs>'
        '<linearGradient id="tg" x1="0.15" y1="0" x2="0.85" y2="1">'
        f'<stop offset="0" stop-color="{g1}"/><stop offset="1" stop-color="{g2}"/>'
        '</linearGradient>'
        '<linearGradient id="ts" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#FFFFFF" stop-opacity="0.56"/>'
        '<stop offset="0.55" stop-color="#FFFFFF" stop-opacity="0.12"/>'
        '<stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>'
        '</linearGradient>'
        '<linearGradient id="rim" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#FFFFFF" stop-opacity="0.78"/>'
        '<stop offset="1" stop-color="#FFFFFF" stop-opacity="0.10"/>'
        '</linearGradient>'
        '</defs>'
        # 3D extruded lower base / bevel depth
        f'<rect x="1.2" y="3.2" width="21.6" height="20" rx="6.6" fill="{edge}"/>'
        # Main lifted face
        '<rect x="1.2" y="1.0" width="21.6" height="20.4" rx="6.6" fill="url(#tg)"/>'
        # Inner top dome sheen
        '<path d="M2.2 6.8a5.4 5.4 0 0 1 5.4-5.2h8.8a5.4 5.4 0 0 1 5.4 5.2v2.4c-3.2 2.2-16.4 2.2-19.6 0z" fill="url(#ts)"/>'
        # Top inner rim highlight
        '<rect x="1.8" y="1.6" width="20.4" height="19.2" rx="6.0" fill="none" stroke="url(#rim)" stroke-width="0.95"/>'
        # Subtle shadow pass behind glyph for 3D elevation
        f'<g transform="translate(0.5, 0.9)" opacity="0.24" color="#081224">{glyph.replace("#FFFFFF", "#081224").replace("#FFFDF7", "#081224")}</g>'
        f'{glyph}</svg>'
    )


TAB_ICONS = {
    "tab_calendar": _tile(
        "#60D7FF", "#2563EB", "#133B8F",
        '<rect x="5.8" y="6.2" width="12.4" height="10.8" rx="2.4" fill="#FFFFFF" fill-opacity="0.96"/>'
        '<rect x="5.8" y="6.2" width="12.4" height="3.3" rx="2.0" fill="#FB7185"/>'
        '<path d="M8.8 4.6v2.4M15.2 4.6v2.4" stroke="#FFFFFF" stroke-width="1.6" stroke-linecap="round"/>'
        '<circle cx="9.2" cy="12.2" r="0.95" fill="#2563EB"/>'
        '<circle cx="12.0" cy="12.2" r="0.95" fill="#2563EB"/>'
        '<circle cx="14.8" cy="12.2" r="0.95" fill="#2563EB"/>'
        '<circle cx="12.0" cy="14.7" r="1.05" fill="#FB7185"/>'),
    "tab_details": _tile(
        "#FDE047", "#EA580C", "#9A3412",
        '<path d="M12 4.8c2.9 2.3 4.5 4.3 4.5 6.3H7.5c0-2 1.6-4 4.5-6.3z" fill="#FFFFFF"/>'
        '<rect x="6.2" y="11.0" width="11.6" height="5.8" rx="1.5" fill="#FFFFFF" fill-opacity="0.95"/>'
        '<path d="M10.4 16.8v-2.7a1.6 1.6 0 0 1 3.2 0v2.7" fill="#EA580C"/>'
        '<path d="M17.4 5.2a2.2 2.2 0 1 0 1.2 3.4 1.8 1.8 0 0 1-1.2-3.4z" fill="#FFFDF7"/>'),
    "tab_design": _tile(
        "#C084FC", "#7C3AED", "#4C1D95",
        '<rect x="5.2" y="5.6" width="7.2" height="5.4" rx="1.6" fill="#FFFFFF" fill-opacity="0.95"/>'
        '<rect x="13.4" y="5.6" width="5.4" height="11.2" rx="1.6" fill="#DDD6FE" fill-opacity="0.92"/>'
        '<rect x="5.2" y="12.2" width="7.2" height="4.6" rx="1.6" fill="#FDE047"/>'
        '<path d="M8.8 13.1l.4 1.0 1.0.4-1.0.4-.4 1.0-.4-1.0-1.0-.4 1.0-.4z" fill="#7C3AED"/>'),
    "tab_worldclock": _tile(
        "#5EEAD4", "#0D9488", "#0F514E",
        '<circle cx="12" cy="11.2" r="6.1" fill="#0F4C5C" fill-opacity="0.45" stroke="#FFFFFF" stroke-width="1.5"/>'
        '<path d="M6.4 11.2h11.2M12 5.4c2.1 2.2 2.1 9.4 0 11.6" stroke="#A7F3D0" stroke-opacity="0.65" stroke-width="1.0" fill="none"/>'
        '<path d="M12 7.6v3.6l2.8 1.7" stroke="#FDE047" stroke-width="1.9" stroke-linecap="round" fill="none"/>'
        '<circle cx="12" cy="11.2" r="1.2" fill="#FFFFFF"/>'),
    "tab_weather": _tile(
        "#38BDF8", "#6366F1", "#312E81",
        '<circle cx="8.4" cy="8.0" r="2.3" fill="#FDE047"/>'
        '<path d="M6.2 12.6h5.6a2 2 0 0 0 .2-4 2.8 2.8 0 0 0-5.4.7 1.8 1.8 0 0 0-.4 3.3z" fill="#FFFFFF"/>'
        '<rect x="12.8" y="13.2" width="1.8" height="3.8" rx="0.6" fill="#34D399"/>'
        '<rect x="15.3" y="10.8" width="1.8" height="6.2" rx="0.6" fill="#FBBF24"/>'
        '<rect x="17.8" y="8.2" width="1.8" height="8.8" rx="0.6" fill="#34D399"/>'),
    "tab_program": _tile(
        "#6EE7B7", "#059669", "#065F46",
        '<path d="M12 5.4l1.1 1.8 2-.4.3 2.1 2 .5-.7 2 1.5 1.4-1.5 1.4.7 2-2 .5-.3 2.1-2-.4-1.1 1.8-1.1-1.8-2 .4-.3-2.1-2-.5.7-2L6.8 11l1.5-1.4-.7-2 2-.5.3-2.1 2 .4z" fill="#FFFFFF"/>'
        '<circle cx="12" cy="11.2" r="2.3" fill="#059669"/>'),
    "tab_about": _tile(
        "#A5B4FC", "#4F46E5", "#2E2894",
        '<circle cx="12" cy="11.2" r="6.2" fill="#FFFFFF" fill-opacity="0.22" stroke="#FFFFFF" stroke-width="1.6"/>'
        '<circle cx="12" cy="8.4" r="1.25" fill="#FFFFFF"/>'
        '<path d="M12 10.6v4.0" stroke="#FFFFFF" stroke-width="2.1" stroke-linecap="round"/>'),
}

ICONS.update(TAB_ICONS)

_RENDERER_CACHE: dict[tuple[str, str], QSvgRenderer] = {}


def svg_renderer(kind: str, color: str) -> QSvgRenderer | None:
    tpl = ICONS.get(kind)
    if not tpl:
        return None
    key = (kind, color)
    ren = _RENDERER_CACHE.get(key)
    if ren is None:
        markup = tpl.replace("{c}", color)
        ren = QSvgRenderer(QByteArray(markup.encode("utf-8")))
        _RENDERER_CACHE[key] = ren
    return ren


def draw_icon(p: QPainter, kind: str, rect: QRectF, color: QColor) -> None:
    ren = svg_renderer(kind, color.name())
    if ren is not None:
        ren.render(p, rect)
        return
    p.setBrush(Qt.BrushStyle.NoBrush)
    pen = QPen(color, max(1.4, rect.width() * 0.10))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    cx, cy = rect.center().x(), rect.center().y()
    r = rect.width() * 0.30
    p.drawEllipse(QPointF(cx, cy), r, r)


def svg_qicon(kind: str, color: str, size: int = 20) -> QIcon:
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    draw_icon(p, kind, QRectF(2, 2, size * 2 - 4, size * 2 - 4), QColor(color))
    p.end()
    # Mark the pixmap as 2x so QIcon reports the logical size and never
    # stretches the artwork when a widget paints it into a tight rect.
    pm.setDevicePixelRatio(2.0)
    return QIcon(pm)


def _accent_grad_colors(pal: theme.Palette, hover: float = 0.0) -> tuple[QColor, QColor, QColor]:
    top = QColor(theme._mix(pal.accent, "#FFFFFF", 0.24 if hover > 0.5 else 0.10))
    bot = QColor(theme._mix(pal.accent, "#000000", 0.26))
    fg = QColor(pal.today_text)
    return top, bot, fg


class StudioIconButton(QPushButton):
    """Crisp, self-painted vector icon button (with optional short label)."""

    def __init__(self, icon: str, text: str = "", parent=None,
                 accent: bool = False, danger: bool = False, checkable: bool = False):
        super().__init__(text, parent)
        self.icon_kind = icon
        self.accent = accent
        self.danger = danger
        self.pal = theme.DARK
        self._hover = 0.0
        self.setCheckable(checkable)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(30)
        self._anim = QPropertyAnimation(self, b"hover", self)
        self._anim.setDuration(130)
        font = QFont(self.font())
        font.setPixelSize(11)
        font.setWeight(QFont.Weight.DemiBold)
        self.setFont(font)

    def _get_hover(self) -> float:
        return self._hover

    def _set_hover(self, value: float) -> None:
        self._hover = value
        self.update()

    hover = Property(float, _get_hover, _set_hover)

    def enterEvent(self, event):  # noqa: N802
        self._anim.stop()
        self._anim.setEndValue(1.0)
        self._anim.start()

    def leaveEvent(self, event):  # noqa: N802
        self._anim.stop()
        self._anim.setEndValue(0.0)
        self._anim.start()

    def set_palette_theme(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if not self.isEnabled():
            p.setOpacity(0.42)
        rect = QRectF(0.75, 0.75, self.width() - 1.5, self.height() - 1.5)
        radius = 8.0

        checked = self.isCheckable() and self.isChecked()
        if self.accent or checked:
            c_top, c_bot, fg = _accent_grad_colors(self.pal, self._hover)
            grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            grad.setColorAt(0.0, c_top)
            grad.setColorAt(1.0, c_bot)
            p.setBrush(grad)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(rect, radius, radius)
        elif self.danger and self._hover > 0.2:
            bg = QColor("#E5484D")
            bg.setAlpha(int(36 + 110 * self._hover))
            p.setBrush(bg)
            p.setPen(QPen(QColor("#E5484D"), 1.0))
            p.drawRoundedRect(rect, radius, radius)
            fg = QColor("#FFFFFF") if self._hover > 0.6 else QColor("#FF7A8A")
        else:
            mix = 0.07 + 0.11 * self._hover
            p.setBrush(QColor(theme._mix(self.pal.bg_top, self.pal.text, mix)))
            border_mix = 0.14 + 0.16 * self._hover
            p.setPen(QPen(QColor(theme._mix(self.pal.bg_top, self.pal.text, border_mix)), 1.0))
            p.drawRoundedRect(rect, radius, radius)
            fg = theme.qc(self.pal.holiday if self.danger else self.pal.text)

        text = self.text()
        icon_sz = 15.0
        if text:
            p.setFont(self.font())
            metrics = p.fontMetrics()
            tw = metrics.horizontalAdvance(text)
            gap = 5.0
            total = icon_sz + gap + tw
            start = rect.center().x() - total / 2.0
            # RTL: icon on right of text, or left-to-right visual balance
            if self.layoutDirection() == Qt.LayoutDirection.RightToLeft:
                text_x = start
                icon_x = start + tw + gap
            else:
                icon_x = start
                text_x = start + icon_sz + gap
            draw_icon(p, self.icon_kind, QRectF(icon_x, rect.center().y() - icon_sz / 2, icon_sz, icon_sz), fg)
            p.setPen(fg)
            p.drawText(QRectF(text_x, rect.y(), tw + 2, rect.height()), Qt.AlignmentFlag.AlignCenter, text)
        else:
            draw_icon(
                p,
                self.icon_kind,
                QRectF(rect.center().x() - icon_sz / 2, rect.center().y() - icon_sz / 2, icon_sz, icon_sz),
                fg,
            )
        p.end()


class FlowLayout(QLayout):
    """Responsive RTL-aware wrapping layout for part chips and tags."""

    def __init__(self, parent=None, margin: int = 0, h_spacing: int = 6, v_spacing: int = 6):
        super().__init__(parent)
        self._items: list = []
        self._h_space = h_spacing
        self._v_space = v_spacing
        self.setContentsMargins(margin, margin, margin, margin)

    def addItem(self, item):  # noqa: N802
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):  # noqa: N802
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):  # noqa: N802
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):  # noqa: N802
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect: QRect):  # noqa: N802
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        m = self.contentsMargins()
        eff = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        rtl = self.parentWidget() is not None and self.parentWidget().layoutDirection() == Qt.LayoutDirection.RightToLeft

        rows: list[list] = []
        current_row: list = []
        row_w = 0
        for item in self._items:
            w = item.widget()
            if w is not None and w.isHidden():
                continue
            sz = item.sizeHint()
            next_w = row_w + (self._h_space if current_row else 0) + sz.width()
            if current_row and next_w > eff.width():
                rows.append(current_row)
                current_row = [item]
                row_w = sz.width()
            else:
                current_row.append(item)
                row_w = next_w
        if current_row:
            rows.append(current_row)

        y = eff.y()
        for row in rows:
            row_h = max((it.sizeHint().height() for it in row), default=0)
            if not test_only:
                if rtl:
                    x = eff.right() + 1
                    for it in row:
                        sz = it.sizeHint()
                        x -= sz.width()
                        it.setGeometry(QRect(QPoint(x, y), sz))
                        x -= self._h_space
                else:
                    x = eff.x()
                    for it in row:
                        sz = it.sizeHint()
                        it.setGeometry(QRect(QPoint(x, y), sz))
                        x += sz.width() + self._h_space
            y += row_h + self._v_space
        if rows:
            y -= self._v_space
        return y - eff.y() + m.top() + m.bottom()


class GButton(QPushButton):
    """Gradient button with a vector icon and an animated hover glow."""

    def __init__(self, text: str = "", icon: str = "", parent=None,
                 accent: bool = False, filled: bool = True):
        super().__init__(text, parent)
        self.icon_kind = icon
        self.accent = accent
        self.filled = filled
        self._hover = 0.0
        self.pal = theme.DARK
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(30)
        self._anim = QPropertyAnimation(self, b"hover", self)
        self._anim.setDuration(150)
        font = QFont(self.font())
        font.setPixelSize(12)
        font.setWeight(QFont.Weight.DemiBold)
        self.setFont(font)

    def _get_hover(self) -> float:
        return self._hover

    def _set_hover(self, value: float) -> None:
        self._hover = value
        self.update()

    hover = Property(float, _get_hover, _set_hover)

    def enterEvent(self, event):  # noqa: N802
        self._anim.stop()
        self._anim.setEndValue(1.0)
        self._anim.start()

    def leaveEvent(self, event):  # noqa: N802
        self._anim.stop()
        self._anim.setEndValue(0.0)
        self._anim.start()

    def set_palette_theme(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if not self.isEnabled():
            p.setOpacity(0.42)
        rect = QRectF(0.8, 0.8, self.width() - 1.6, self.height() - 1.6)
        radius = min(rect.height() / 2, 11)

        if self.accent:
            c_top, c_bot, text_color = _accent_grad_colors(self.pal, self._hover)
            grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            grad.setColorAt(0.0, c_top)
            grad.setColorAt(1.0, c_bot)
            p.setBrush(grad)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(rect, radius, radius)
            p.setPen(QPen(QColor(255, 255, 255, 40), 1.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect.adjusted(0.6, 0.6, -0.6, -0.6), radius, radius)
        else:
            top_col = QColor(theme._mix(self.pal.bg_top, self.pal.accent, 0.16 if self._hover > 0.2 else 0.10))
            bot_col = QColor(theme._mix(self.pal.bg_bottom, self.pal.accent, 0.10 if self._hover > 0.2 else 0.04))
            grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            grad.setColorAt(0.0, top_col)
            grad.setColorAt(1.0, bot_col)
            p.setBrush(grad)
            bd_col = QColor(theme._mix(self.pal.accent, self.pal.bg_top, 0.35 if self._hover > 0.2 else 0.62))
            p.setPen(QPen(bd_col, 1.1))
            p.drawRoundedRect(rect, radius, radius)
            # Subtle top specular highlight
            p.setPen(QPen(QColor(255, 255, 255, 38 if self.pal.bg_top.startswith(("#1", "#0")) else 140), 0.9))
            p.drawLine(QPointF(rect.left() + radius, rect.top() + 1.0), QPointF(rect.right() - radius, rect.top() + 1.0))
            text_color = theme.qc(self.pal.text)

        p.setFont(self.font())
        has_icon = bool(self.icon_kind)
        text = self.text()
        metrics = p.fontMetrics()
        text_w = metrics.horizontalAdvance(text) if text else 0
        icon_w = 15.0 if has_icon else 0.0
        gap = 6.0 if (has_icon and text) else 0.0
        total = icon_w + gap + text_w
        start = rect.center().x() - total / 2
        if has_icon:
            draw_icon(p, self.icon_kind,
                      QRectF(start, rect.center().y() - 7.5, 15, 15), text_color)
        if text:
            p.setPen(text_color)
            p.drawText(QRectF(start + icon_w + gap, rect.y(), text_w + 2, rect.height()),
                       Qt.AlignmentFlag.AlignCenter, text)
        p.end()


class ChipButton(QPushButton):
    """Self-painted pill button (immune to stylesheet quirks)."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.pal = theme.DARK
        self.active = False
        self.hover = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        font = QFont(self.font())
        font.setPixelSize(13)
        font.setWeight(QFont.Weight.Bold)
        self.setFont(font)
        self.setMinimumHeight(28)

    def set_palette_theme(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def set_active(self, value: bool) -> None:
        if value != self.active:
            self.active = value
            self.update()

    def enterEvent(self, event):  # noqa: N802
        self.hover = True
        self.update()

    def leaveEvent(self, event):  # noqa: N802
        self.hover = False
        self.update()

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.7, 0.7, self.width() - 1.4, self.height() - 1.4)
        radius = rect.height() / 2

        if self.active:
            c_top, c_bot, fg = _accent_grad_colors(self.pal, 1.0 if self.hover else 0.0)
            grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            grad.setColorAt(0.0, c_top)
            grad.setColorAt(1.0, c_bot)
            p.setBrush(grad)
            p.setPen(Qt.PenStyle.NoPen)
            text_color = fg
        elif self.hover:
            top_c = QColor(theme._mix(self.pal.bg_top, self.pal.accent, 0.22))
            bot_c = QColor(theme._mix(self.pal.bg_bottom, self.pal.accent, 0.12))
            grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            grad.setColorAt(0.0, top_c)
            grad.setColorAt(1.0, bot_c)
            p.setBrush(grad)
            p.setPen(QPen(QColor(theme._mix(self.pal.accent, self.pal.text, 0.2)), 1.1))
            text_color = QColor(self.pal.text)
        else:
            top_c = QColor(theme._mix(self.pal.bg_top, self.pal.accent, 0.12))
            bot_c = QColor(theme._mix(self.pal.bg_bottom, self.pal.accent, 0.05))
            grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            grad.setColorAt(0.0, top_c)
            grad.setColorAt(1.0, bot_c)
            p.setBrush(grad)
            p.setPen(QPen(QColor(theme._mix(self.pal.accent, self.pal.bg_top, 0.60)), 1.0))
            text_color = QColor(self.pal.text)
        p.drawRoundedRect(rect, radius, radius)

        p.setPen(text_color)
        p.setFont(self.font())
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.text())
        p.end()


class Spinner(QWidget):
    """Tiny indeterminate spinner for the refresh button."""

    def __init__(self, parent=None, size: int = 18):
        super().__init__(parent)
        self.pal = getattr(parent, "pal", theme.DARK)
        self._angle = 0
        self._active = False
        self.setFixedSize(size, size)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def set_palette_theme(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def start(self) -> None:
        self._active = True
        self.show()
        self._timer.start(40)

    def stop(self) -> None:
        self._active = False
        self._timer.stop()
        self.update()

    def _tick(self) -> None:
        self._angle = (self._angle + 24) % 360
        self.update()

    def paintEvent(self, event):  # noqa: N802
        if not self._active:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(2, 2, self.width() - 4, self.height() - 4)
        pal = getattr(self, "pal", None) or theme.DARK
        track = QColor(pal.accent)
        track.setAlpha(60)
        p.setPen(QPen(track, 2.2))
        p.drawArc(rect, 0, 360 * 16)
        pen = QPen(QColor(pal.accent), 2.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(rect, int(-self._angle * 16), int(110 * 16))
        p.end()
