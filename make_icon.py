"""Generates assets/app.ico (multi-size, PNG compressed) for the app."""
from __future__ import annotations

import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QApplication

SIZES = (16, 24, 32, 48, 64, 128, 256)


def render(size: int, family: str) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    s = float(size)
    radius = s * 0.24
    body = QRectF(s * 0.04, s * 0.04, s * 0.92, s * 0.92)

    glow = QRadialGradient(body.center(), s * 0.55)
    glow.setColorAt(0.0, QColor(31, 169, 122, 120))
    glow.setColorAt(1.0, QColor(31, 169, 122, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(glow)
    p.drawEllipse(body.center(), s * 0.55, s * 0.55)

    grad = QLinearGradient(body.topLeft(), body.bottomRight())
    grad.setColorAt(0.0, QColor("#1FA97A"))
    grad.setColorAt(0.55, QColor("#12855B"))
    grad.setColorAt(1.0, QColor("#0B5F45"))
    p.setBrush(grad)
    p.setPen(QPen(QColor(255, 255, 255, 38), max(1.0, s * 0.012)))
    p.drawRoundedRect(body, radius, radius)

    page = QRectF(s * 0.20, s * 0.26, s * 0.60, s * 0.54)
    p.setBrush(QColor(255, 255, 255, 236))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(page, s * 0.08, s * 0.08)

    strip = QRectF(page.x(), page.y(), page.width(), page.height() * 0.26)
    p.setBrush(QColor("#0B5F45"))
    p.drawRoundedRect(strip, s * 0.08, s * 0.08)
    p.drawRect(QRectF(strip.x(), strip.bottom() - s * 0.04, strip.width(), s * 0.04))

    for dx in (0.32, 0.50, 0.68):
        p.setBrush(QColor("#E8FFF5"))
        p.drawRoundedRect(
            QRectF(s * dx - s * 0.018, s * 0.205, s * 0.036, s * 0.11), s * 0.018, s * 0.018
        )

    if size >= 32:
        font = QFont(family)
        font.setPixelSize(int(s * 0.34))
        font.setWeight(QFont.Weight.Black)
        p.setFont(font)
        p.setPen(QColor("#0B5F45"))
        p.drawText(
            QRectF(page.x(), page.y() + page.height() * 0.20, page.width(), page.height() * 0.80),
            Qt.AlignmentFlag.AlignCenter,
            "۹",
        )
    else:
        p.setBrush(QColor("#0B5F45"))
        p.drawRoundedRect(QRectF(s * 0.36, s * 0.50, s * 0.28, s * 0.16), s * 0.05, s * 0.05)

    p.setBrush(QColor(255, 255, 255, 60))
    p.drawEllipse(QPointF(s * 0.74, s * 0.18), s * 0.05, s * 0.05)
    p.end()
    return pm


def png_bytes(pm: QPixmap) -> bytes:
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    pm.save(buffer, "PNG")
    buffer.close()
    return bytes(data)


def write_ico(path: Path, family: str) -> None:
    images = [(size, png_bytes(render(size, family))) for size in SIZES]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = b""
    payload = b""
    for size, data in images:
        dim = 0 if size >= 256 else size
        entries += struct.pack(
            "<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset
        )
        offset += len(data)
        payload += data
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + entries + payload)


if __name__ == "__main__":
    app = QApplication([])
    from main import load_font_family

    write_ico(Path("assets/app.ico"), load_font_family())
    render(256, load_font_family()).save("icon_preview.png")
    print("icon written")
