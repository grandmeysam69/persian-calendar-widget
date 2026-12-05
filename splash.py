"""Short animated splash screen."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

import theme

DURATION = 1300
W, H = 460, 300


class Splash(QWidget):
    def __init__(self, family: str):
        super().__init__(None)
        self.family = family
        self.t = 0
        self.setWindowFlags(
            Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedSize(W, H)

        screen = self.screen()
        if screen is not None:
            area = screen.availableGeometry()
            self.move(area.center().x() - W // 2, area.center().y() - H // 2)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    def _tick(self) -> None:
        self.t += 16
        if self.t >= DURATION:
            self._timer.stop()
            self.close()
            return
        self.update()

    # ------------------------------------------------------------------ #
    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        progress = min(1.0, self.t / DURATION)

        card = QRectF(10, 10, W - 20, H - 20)

        # soft outer glow
        glow = QRadialGradient(card.center(), card.width() * 0.62)
        glow.setColorAt(0.0, QColor(31, 169, 122, 120))
        glow.setColorAt(1.0, QColor(31, 169, 122, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(card.center(), card.width() * 0.62, card.height() * 0.72)

        grad = QLinearGradient(card.topLeft(), card.bottomRight())
        grad.setColorAt(0.0, QColor("#0B5F45"))
        grad.setColorAt(0.55, QColor("#12855B"))
        grad.setColorAt(1.0, QColor("#1FA97A"))
        p.setBrush(grad)
        p.setPen(QPen(QColor(255, 255, 255, 40), 1.2))
        p.drawRoundedRect(card, 24, 24)

        # decorative rings
        p.setBrush(Qt.BrushStyle.NoBrush)
        for radius, alpha in ((150, 18), (118, 26), (86, 34)):
            p.setPen(QPen(QColor(255, 255, 255, alpha), 1.2))
            p.drawEllipse(card.center(), radius, radius * 0.72)

        # orbiting dots
        for index in range(6):
            angle = math.radians(self.t / 6.0 + index * 60)
            r = 118 + (index % 3) * 16
            x = card.center().x() + math.cos(angle) * r
            y = card.center().y() + math.sin(angle) * r * 0.72
            dot = QColor(255, 255, 255, 90 + index * 20)
            p.setBrush(dot)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(x, y), 3.2, 3.2)

        # calendar page
        page = QRectF(card.center().x() - 74, card.center().y() - 84, 148, 132)
        p.setBrush(QColor(255, 255, 255, 26))
        p.setPen(QPen(QColor(255, 255, 255, 90), 1.4))
        p.drawRoundedRect(page, 16, 16)
        p.setBrush(QColor(255, 255, 255, 210))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(page.x(), page.y(), page.width(), 26), 16, 16)
        p.drawRect(QRectF(page.x(), page.y() + 16, page.width(), 10))

        # rings
        for dx in (-38, 0, 38):
            p.setBrush(QColor("#0B5F45"))
            p.drawRoundedRect(QRectF(page.center().x() + dx - 3.5, page.y() - 9, 7, 20), 3, 3)

        # growing grid cells
        cols, rows = 4, 3
        cw, ch = 24, 20
        ox = page.center().x() - (cols * cw + (cols - 1) * 6) / 2
        oy = page.y() + 42
        for row in range(rows):
            for col in range(cols):
                delay = (row * cols + col) / (cols * rows)
                local = max(0.0, min(1.0, (progress - delay * 0.55) / 0.45))
                if local <= 0:
                    continue
                rect = QRectF(ox + col * (cw + 6), oy + row * (ch + 6), cw * local, ch * local)
                alpha = int(60 + 120 * local)
                p.setBrush(QColor(255, 255, 255, alpha))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRoundedRect(rect, 5, 5)

        # title
        f = QFont(self.family)
        f.setPixelSize(24)
        f.setWeight(QFont.Weight.Bold)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255))
        p.drawText(QRectF(card.x(), card.bottom() - 74, card.width(), 34),
                   Qt.AlignmentFlag.AlignCenter, "تقویم فارسی")
        f.setPixelSize(12)
        f.setWeight(QFont.Weight.Normal)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255, 190))
        p.drawText(QRectF(card.x(), card.bottom() - 46, card.width(), 24),
                   Qt.AlignmentFlag.AlignCenter, "ویجت دسکتاپ • تاریخ شمسی")

        # progress bar
        bar = QRectF(card.x() + 70, card.bottom() - 20, card.width() - 140, 4)
        p.setBrush(QColor(255, 255, 255, 60))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(bar, 2, 2)
        p.setBrush(QColor(255, 255, 255, 230))
        p.drawRoundedRect(QRectF(bar.x(), bar.y(), bar.width() * progress, bar.height()), 2, 2)
        p.end()
