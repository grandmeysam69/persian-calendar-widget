"""Interactive canvas used by the settings window to design the widget.

Features: 8-way canvas resize, item drag / resize / rotate, snapping, undo-redo,
a floating toolbar above the selection and Delete-key removal.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget

import layout as layout_mod
import theme
from layout import Item, Layout

HANDLE = 8.0
MIN_W, MIN_H = 50.0, 26.0
GRID = 4.0


class DesignerCanvas(QWidget):
    layout_changed = Signal()
    selection_changed = Signal(object)
    widget_moved = Signal(int, int)
    widget_rotated = Signal(int)
    widget_action = Signal(str)
    widget_released = Signal()
    widget_selected = Signal(int)

    def __init__(self, family: str, pal: theme.Palette, parent=None):
        super().__init__(parent)
        self.family = family
        self.pal = pal
        self.snap = None
        self.layout = Layout(220, 90)
        self.selected: Item | None = None
        self.snap_to_grid = True
        self._mode: str | None = None
        self._handle: str | None = None
        self._last = QPoint()
        self._scale = 1.0
        self._origin = QPointF(0, 0)
        self._undo: list[dict] = []
        self._redo: list[dict] = []
        self._baseline: dict | None = None
        self.overview_screen = None
        self.overview_rect = None
        self.scene_screen = None
        self.scene_rect = None
        self.scene_others: list = []
        self._scene_map = None
        self.scene_map: list = []
        self.active_index = 0
        self._view_center = None
        self._view_index = -1
        self.zoom = 1.0
        self.move_mode = False
        self._wdrag = None
        self._rotating = False
        self.rotation = 0
        self.setMinimumHeight(220)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    # ------------------------------------------------------------------ #
    def set_palette(self, pal: theme.Palette) -> None:
        self.pal = pal
        self.update()

    def set_snapshot(self, snap) -> None:
        self.snap = snap
        self.update()

    def set_layout(self, layout: Layout, keep_history: bool = False) -> None:
        self.layout = layout
        if not keep_history:
            self._baseline = layout.to_json()
            self._undo.clear()
            self._redo.clear()
        if self.selected is not None and self.selected not in layout.items:
            self.selected = None
            self.selection_changed.emit(None)
        self.update()

    def set_selected(self, item: Item | None) -> None:
        self.selected = item
        self.selection_changed.emit(item)
        self.update()

    # -- history -------------------------------------------------------
    def _push(self) -> None:
        self._undo.append(self.layout.to_json())
        self._undo = self._undo[-60:]
        self._redo.clear()

    def can_undo(self) -> bool:
        return bool(self._undo)

    def can_redo(self) -> bool:
        return bool(self._redo)

    def undo(self) -> None:
        if not self._undo:
            return
        self._redo.append(self.layout.to_json())
        self.layout = Layout.from_json(self._undo.pop())
        self.selected = None
        self.selection_changed.emit(None)
        self.update()
        self.layout_changed.emit()

    def redo(self) -> None:
        if not self._redo:
            return
        self._undo.append(self.layout.to_json())
        self.layout = Layout.from_json(self._redo.pop())
        self.selected = None
        self.selection_changed.emit(None)
        self.update()
        self.layout_changed.emit()

    def reset(self) -> None:
        if not self._baseline:
            return
        self._push()
        self.layout = Layout.from_json(self._baseline)
        self.selected = None
        self.selection_changed.emit(None)
        self.update()
        self.layout_changed.emit()

    # ------------------------------------------------------------------ #
    def _frame(self) -> QRectF:
        if self.scene_screen is not None and self.scene_rect is None:
            return QRectF(0, 0, 0, 0)
        if self.scene_screen is not None and self.scene_rect is not None:
            sx, sy, scale = self._scene_frame()
            rect = self.scene_rect
            ww = rect.width() * scale
            wh = rect.height() * scale
            self._scale = min(1.0, ww / max(1.0, self.layout.w), wh / max(1.0, self.layout.h))
            lw = self.layout.w * self._scale
            lh = self.layout.h * self._scale
            self._origin = QPointF(
                sx + (rect.x() - self.scene_screen.x()) * scale + (ww - lw) / 2,
                sy + (rect.y() - self.scene_screen.y()) * scale + (wh - lh) / 2,
            )
            return QRectF(
                sx + (rect.x() - self.scene_screen.x()) * scale,
                sy + (rect.y() - self.scene_screen.y()) * scale,
                ww,
                wh,
            )

        margin = 14.0
        avail_w = max(20.0, self.width() - margin * 2)
        avail_h = max(20.0, self.height() - margin * 2)
        self._scale = min(1.0, avail_w / max(1.0, self.layout.w), avail_h / max(1.0, self.layout.h))
        w = self.layout.w * self._scale
        h = self.layout.h * self._scale
        self._origin = QPointF((self.width() - w) / 2, (self.height() - h) / 2)
        return QRectF(self._origin.x(), self._origin.y(), w, h)

    def _to_canvas(self, rect) -> QRectF:
        return QRectF(
            self._origin.x() + rect.x() * self._scale,
            self._origin.y() + rect.y() * self._scale,
            rect.width() * self._scale,
            rect.height() * self._scale,
        )

    def _item_box(self, item: Item) -> QRectF:
        rect, _ = layout_mod.item_rect(item, self.snap, self.family)
        return self._to_canvas(rect)

    def _canvas_handles(self, frame: QRectF) -> dict[str, QRectF]:
        h = HANDLE
        return {
            "nw": QRectF(frame.left() - h, frame.top() - h, h * 2, h * 2),
            "n": QRectF(frame.center().x() - h, frame.top() - h, h * 2, h * 2),
            "ne": QRectF(frame.right() - h, frame.top() - h, h * 2, h * 2),
            "e": QRectF(frame.right() - h, frame.center().y() - h, h * 2, h * 2),
            "se": QRectF(frame.right() - h, frame.bottom() - h, h * 2, h * 2),
            "s": QRectF(frame.center().x() - h, frame.bottom() - h, h * 2, h * 2),
            "sw": QRectF(frame.left() - h, frame.bottom() - h, h * 2, h * 2),
            "w": QRectF(frame.left() - h, frame.center().y() - h, h * 2, h * 2),
        }

    def _item_handles(self, box: QRectF) -> dict[str, QPointF]:
        angle = math.radians(self.selected.angle if self.selected else 0)
        centre = box.center()

        def rot(px: float, py: float) -> QPointF:
            return QPointF(
                centre.x() + px * math.cos(angle) - py * math.sin(angle),
                centre.y() + px * math.sin(angle) + py * math.cos(angle),
            )

        return {
            "tl": rot(-box.width() / 2, -box.height() / 2),
            "tr": rot(box.width() / 2, -box.height() / 2),
            "bl": rot(-box.width() / 2, box.height() / 2),
            "br": rot(box.width() / 2, box.height() / 2),
            "rotate": rot(0, -box.height() / 2 - 22),
        }

    def _toolbar_rects(self, box: QRectF) -> dict[str, QRectF]:
        width, height = 30.0, 24.0
        total = width * 3 + 8
        x = box.center().x() - total / 2
        y = box.top() - height - 12

        # never let the item toolbar escape the widget plate / the canvas
        frame = self._frame()
        if y < frame.top() + 2 or y < 2:
            y = box.bottom() + 12
        if y + height > frame.bottom() - 2:
            y = max(frame.top() + 2, box.top() - height - 12)
        if y + height > self.height() - 2:
            y = max(2.0, self.height() - height - 2)
        x = max(2.0, min(x, self.width() - total - 2))
        return {
            "bold": QRectF(x, y, width, height),
            "color": QRectF(x + width + 4, y, width, height),
            "delete": QRectF(x + (width + 4) * 2, y, width, height),
        }

    def _hit_item(self, pos) -> Item | None:
        if self.snap is None:
            return None
        for item in reversed(self.layout.items):
            box = self._item_box(item)
            centre = box.center()
            angle = math.radians(-item.angle)
            dx = pos.x() - centre.x()
            dy = pos.y() - centre.y()
            local = QPointF(
                centre.x() + dx * math.cos(angle) - dy * math.sin(angle),
                centre.y() + dx * math.sin(angle) + dy * math.cos(angle),
            )
            if box.adjusted(-3, -3, 3, 3).contains(local):
                return item
        return None

    # ------------------------------------------------------------------ #
    def set_rotation(self, angle: int) -> None:
        self.rotation = int(angle) % 360
        self.update()

    def _title_bar(self, frame: QRectF) -> QRectF:
        height = 20.0
        top = frame.top() - height - 6
        if top < 2:  # keep it inside the canvas when the widget touches the top edge
            top = frame.top() + 3
        return QRectF(frame.left(), top, frame.width(), height)

    def _move_bar(self, frame: QRectF) -> QRectF:
        return self._title_bar(frame)

    def _widget_toolbar(self, frame: QRectF) -> dict:
        size = 22.0
        gap = 6.0
        count = 3
        total = count * size + (count - 1) * gap
        top = frame.top() - 88
        if top < 4:
            top = frame.bottom() + 16
        left = frame.center().x() - total / 2
        rects = {}
        for index, key in enumerate(("duplicate", "reset", "delete")):
            rects[key] = QRectF(left + index * (size + gap), top, size, size)
        return rects

    def _paint_widget_toolbar(self, p: QPainter, frame: QRectF) -> None:
        pal = self.pal
        for key, rect in self._widget_toolbar(frame).items():
            p.setPen(QPen(theme.qc(pal.border), 1.0))
            p.setBrush(theme.qc(pal.bg_top, 235))
            p.drawRoundedRect(rect, 6, 6)

            p.setPen(QPen(theme.qc(pal.text, 220), 1.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            if key == "duplicate":
                p.drawRoundedRect(QRectF(rect.x() + 6, rect.y() + 5, 8, 9), 2, 2)
                p.drawRoundedRect(QRectF(rect.x() + 9, rect.y() + 8, 8, 9), 2, 2)
            elif key == "reset":
                p.drawArc(QRectF(rect.x() + 5, rect.y() + 5, 12, 12), 40 * 16, 280 * 16)
                p.drawLine(QPointF(rect.x() + 16, rect.y() + 4), QPointF(rect.x() + 16, rect.y() + 9))
            else:
                p.drawLine(QPointF(rect.x() + 6, rect.y() + 6), QPointF(rect.x() + 16, rect.y() + 16))
                p.drawLine(QPointF(rect.x() + 16, rect.y() + 6), QPointF(rect.x() + 6, rect.y() + 16))

    def _rotate_handle(self) -> QRectF:
        frame = self._frame()
        cx = frame.center().x()
        return QRectF(cx - 9, frame.top() - 58, 18, 18)

    def set_scene(self, screen, rect, others=None, index_map=None, active_index=0) -> None:
        """The canvas becomes the desktop: screen coords are the drawing coords."""
        self.scene_screen = screen
        self.scene_rect = rect
        self.scene_others = list(others or [])
        self.scene_map = list(index_map or [])
        if active_index != self._view_index or self._view_center is None:
            self._view_index = active_index
            self._view_center = rect.center()
        self.active_index = active_index
        self.update()

    def _tile_at(self, pos) -> int:
        if self.scene_screen is None or not self._scene_map:
            return -1
        sx, sy, scale = self._scene_map[0], self._scene_map[1], self._scene_map[2]
        for index, rect in self.scene_map:
            r = QRectF(
                sx + (rect.x() - self.scene_screen.x()) * scale,
                sy + (rect.y() - self.scene_screen.y()) * scale,
                max(8.0, rect.width() * scale),
                max(6.0, rect.height() * scale),
            )
            if r.contains(pos):
                return index
        return -1

    def _scene_frame(self):
        screen, rect = self.scene_screen, self.scene_rect
        margin = 0.0
        avail_w = max(40.0, self.width() - margin * 2)
        avail_h = max(40.0, self.height() - margin * 2)
        # cover: the desktop always fills the canvas completely
        base = max(avail_w / max(1, screen.width()), avail_h / max(1, screen.height()))

        scale = base * max(1.0, float(getattr(self, "zoom", 2.0)))

        sw, sh = screen.width() * scale, screen.height() * scale
        # the view is anchored once per selection, so dragging never fights the view
        center = self._view_center or rect.center()
        cx = (center.x() - screen.x()) * scale
        cy = (center.y() - screen.y()) * scale
        sx = self.width() / 2 - cx
        sy = self.height() / 2 - cy

        # the desktop always fills the whole canvas - no empty margins
        if sw >= self.width():
            sx = min(0.0, max(self.width() - sw, sx))
        else:
            sx = (self.width() - sw) / 2
        if sh >= self.height():
            sy = min(0.0, max(self.height() - sh, sy))
        else:
            sy = (self.height() - sh) / 2
        self._scene_map = (sx, sy, scale, sw, sh)
        return sx, sy, scale

    def set_overview(self, screen, rect) -> None:
        self.overview_screen = screen
        self.overview_rect = rect
        self.update()

    def _paint_overview(self, p: QPainter) -> None:
        return
        if self.overview_screen is None or self.overview_rect is None:
            return
        screen = self.overview_screen
        if screen.width() <= 0 or screen.height() <= 0:
            return

        box_w, box_h = 132.0, 70.0
        ox, oy = 14.0, self.height() - box_h - 14.0
        scale = min(box_w / screen.width(), box_h / screen.height())
        sw, sh = screen.width() * scale, screen.height() * scale
        sx = ox + (box_w - sw) / 2
        sy = oy + (box_h - sh) / 2

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 90))
        p.drawRoundedRect(QRectF(ox - 4, oy - 4, box_w + 8, box_h + 8), 8, 8)
        p.setBrush(QColor(theme._mix(self.pal.bg_top, self.pal.text, 0.10)))
        p.setPen(QPen(theme.qc(self.pal.border), 1.0))
        p.drawRoundedRect(QRectF(sx, sy, sw, sh), 5, 5)

        rect = self.overview_rect
        rx = sx + (rect.x() - screen.x()) * scale
        ry = sy + (rect.y() - screen.y()) * scale
        rw = max(6.0, rect.width() * scale)
        rh = max(5.0, rect.height() * scale)
        p.setBrush(theme.qc(self.pal.accent, 235))
        p.setPen(QPen(QColor("#FFFFFF"), 1.2))
        p.drawRoundedRect(QRectF(rx, ry, rw, rh), 2.5, 2.5)

    def paintEvent(self, event):  # noqa: N802
        pal = self.pal
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        frame = self._frame()

        if self.scene_screen is not None and self._scene_map is not None:
            sx, sy, scale, sw, sh = self._scene_map

            # the monitor, exactly like the position map
            grad = QLinearGradient(sx, sy, sx, sy + sh)
            grad.setColorAt(0, QColor(theme._mix(pal.bg_top, pal.text, 0.10)))
            grad.setColorAt(1, QColor(theme._mix(pal.bg_top, pal.text, 0.04)))
            p.setBrush(grad)
            p.setPen(QPen(theme.qc(pal.accent, 190), 1.6))
            p.drawRoundedRect(QRectF(sx + 0.8, sy + 0.8, sw - 1.6, sh - 1.6), 9, 9)

            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(theme.qc(pal.accent, 90), 3.2))
            p.drawRoundedRect(QRectF(sx + 2.4, sy + 2.4, sw - 4.8, sh - 4.8), 10, 10)


            colors = ("#22C58B", "#5B9CFF", "#E0A85C", "#E5679B", "#9C86F0")
            for index, other in enumerate(self.scene_others):
                ox = sx + (other.x() - self.scene_screen.x()) * scale
                oy = sy + (other.y() - self.scene_screen.y()) * scale
                ow = max(10.0, other.width() * scale)
                oh = max(8.0, other.height() * scale)
                base = QColor(colors[index % len(colors)])
                base.setAlpha(150)
                p.setBrush(base)
                p.setPen(QPen(base.darker(120), 0.9))
                p.drawRoundedRect(QRectF(ox, oy, ow, oh), 3, 3)
                if ow > 18 and oh > 14:
                    f = QFont(self.font())
                    f.setPixelSize(10)
                    f.setWeight(QFont.Weight.Bold)
                    p.setFont(f)
                    p.setPen(QColor("#10241C"))
                    p.drawText(QRectF(ox, oy, ow, oh), Qt.AlignmentFlag.AlignCenter, str(index + 2))

            # the active widget: solid tile under its editable content
            active = self._frame()
            if active.width() <= 0:
                p.end()
                return
            tile = QColor(theme.qc(pal.accent))
            tile.setAlpha(230)
            p.setBrush(tile)
            p.setPen(QPen(QColor("#FFFFFF"), 1.4))
            p.drawRoundedRect(active, 4, 4)
        else:
            p.setPen(Qt.PenStyle.NoPen)
            step = 10.0
            for row in range(int(frame.height() / step) + 1):
                for col in range(int(frame.width() / step) + 1):
                    if (row + col) % 2:
                        continue
                    p.setBrush(QColor(255, 255, 255, 10))
                    p.drawRect(QRectF(frame.x() + col * step, frame.y() + row * step,
                                      min(step, frame.right() - (frame.x() + col * step)),
                                      min(step, frame.bottom() - (frame.y() + row * step))))

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(theme.qc(pal.border), 1.0, Qt.PenStyle.DashLine))
        p.drawRect(frame)

        if self.snap is not None:
            default = theme.qc(pal.text)
            for item in self.layout.items:
                text = layout_mod.item_text(item, self.snap)
                if not text:
                    continue
                font = layout_mod.item_font(item, self.family)
                font.setPixelSize(max(6, int(round(item.size * self._scale))))
                fm = QFontMetricsF(font)
                p.setFont(font)
                p.setPen(theme.qc(item.color) if item.color else default)
                p.save()
                centre = self._item_box(item).center()
                p.translate(centre)
                p.rotate(item.angle)
                p.drawText(
                    QPointF(-fm.horizontalAdvance(text) / 2,
                            -fm.height() / 2 + fm.ascent()),
                    text,
                )
                p.restore()

        if self.selected is not None and self.snap is not None:
            box = self._item_box(self.selected)
            p.save()
            p.translate(box.center())
            p.rotate(self.selected.angle)
            local = QRectF(-box.width() / 2, -box.height() / 2, box.width(), box.height())
            p.setBrush(theme.qc(pal.accent, 22))
            p.setPen(QPen(theme.qc(pal.accent), 1.2))
            p.drawRect(local.adjusted(-3, -3, 3, 3))
            p.setBrush(theme.qc(pal.accent))
            p.setPen(Qt.PenStyle.NoPen)
            for corner in (local.topLeft(), local.topRight(), local.bottomLeft(), local.bottomRight()):
                p.drawEllipse(corner, 3.6, 3.6)
            p.restore()

            rotate = self._item_handles(box)["rotate"]
            p.setPen(QPen(theme.qc(pal.accent), 1.2))
            p.drawLine(QPointF(box.center().x(), box.top()), rotate)
            p.setBrush(theme.qc(pal.bg_bottom))
            p.setPen(QPen(theme.qc(pal.accent), 1.6))
            p.drawEllipse(rotate, 5, 5)

            for key, rect in self._toolbar_rects(box).items():
                p.setBrush(theme.qc(pal.bg_top))
                p.setPen(QPen(theme.qc(pal.border), 1.0))
                p.drawRoundedRect(rect, 7, 7)
                if key == "bold":
                    f = p.font()
                    f.setBold(True)
                    f.setPixelSize(12)
                    p.setFont(f)
                    p.setPen(theme.qc(pal.text))
                    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, "B")
                elif key == "color":
                    p.setBrush(theme.qc(self.selected.color or pal.accent))
                    p.setPen(QPen(theme.qc(pal.border), 1.0))
                    p.drawEllipse(rect.center(), 6, 6)
                else:
                    p.setPen(QPen(theme.qc(pal.holiday), 1.8))
                    c = rect.center()
                    p.drawLine(QPointF(c.x() - 4, c.y() - 4), QPointF(c.x() + 4, c.y() + 4))
                    p.drawLine(QPointF(c.x() + 4, c.y() - 4), QPointF(c.x() - 4, c.y() + 4))

        bar = self._title_bar(frame)
        p.setPen(QPen(theme.qc(pal.accent, 200), 1.0))
        p.setBrush(QColor(255, 255, 255, 235))
        p.drawRoundedRect(bar, 6, 6)

        # hamburger icon, centred
        p.setPen(QPen(theme.qc(pal.accent), 1.8))
        gx = bar.center().x() + 6
        for offset in (-4, 0, 4):
            p.drawLine(QPointF(gx - 10, bar.center().y() + offset),
                       QPointF(gx, bar.center().y() + offset))

        # only the number, aligned to the right edge
        p.setPen(QPen(theme.qc(pal.text, 230), 1.2))
        f = QFont(self.font())
        f.setPixelSize(11)
        f.setWeight(QFont.Weight.Bold)
        p.setFont(f)
        p.drawText(QRectF(bar.left(), bar.top(), bar.width() - 9, bar.height()),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                   str(self.active_index + 1))

        # the body is a separate plate, with a gap from the title bar
        p.setPen(QPen(theme.qc(pal.accent, 210), 1.2))
        p.setBrush(QColor(0, 0, 0, 0))
        p.drawRoundedRect(frame.adjusted(-3, -3, 3, 3), 6, 6)

        self._paint_widget_toolbar(p, frame)

        handle = self._rotate_handle()
        p.setPen(QPen(theme.qc(pal.accent), 1.4))
        p.setBrush(theme.qc(pal.bg_top))
        p.drawEllipse(handle)
        p.setPen(QPen(theme.qc(pal.accent), 1.4))
        p.drawLine(QPointF(handle.center().x(), handle.bottom()),
                   QPointF(frame.center().x(), frame.top()))

        for rect in self._canvas_handles(frame).values():
            p.setBrush(theme.qc(pal.bg_top))
            p.setPen(QPen(theme.qc(pal.accent), 1.3))
            p.drawRoundedRect(rect.adjusted(4, 4, -4, -4), 2, 2)
        p.end()

    # ------------------------------------------------------------------ #
    def mousePressEvent(self, event):  # noqa: N802
        picked = self._tile_at(event.position())
        if picked >= 0 and picked != self.active_index:
            self.widget_selected.emit(picked)
            return
        for key, rect in self._widget_toolbar(self._frame()).items():
            if rect.contains(event.position()):
                self.widget_action.emit(key)
                return
        if self._rotate_handle().adjusted(-6, -6, 6, 6).contains(event.position()):
            self._rotating = True
            self.setCursor(Qt.CursorShape.CrossCursor)
            return
        if self.move_mode or self._move_bar(self._frame()).adjusted(-2, -2, 2, 2).contains(event.position()):
            self._wdrag = event.position().toPoint()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self.setFocus()
        pos = event.position()
        self._last = event.globalPosition().toPoint()

        if self.selected is not None:
            box = self._item_box(self.selected)
            for key, rect in self._toolbar_rects(box).items():
                if rect.contains(pos):
                    self._toolbar_action(key)
                    return
            for key, point in self._item_handles(box).items():
                if (point - pos).manhattanLength() < 11:
                    self._push()
                    self._mode = "rotate" if key == "rotate" else "resize"
                    self._handle = key
                    return

        for key, rect in self._canvas_handles(self._frame()).items():
            if rect.contains(pos):
                self._push()
                self._mode = "canvas"
                self._handle = key
                return

        item = self._hit_item(pos)
        if item is not None:
            self._push()
            self._mode = "move"
            self.set_selected(item)
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif self._frame().contains(pos):
            self._mode = None
            self._wdrag = pos.toPoint()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        else:
            self._mode = None
            self.set_selected(None)

    def _toolbar_action(self, key: str) -> None:
        if self.selected is None:
            return
        if key == "bold":
            self._push()
            self.selected.weight = 400 if self.selected.weight >= 700 else 700
        elif key == "color":
            from PySide6.QtWidgets import QColorDialog

            current = QColor(self.selected.color or self.pal.text)
            color = QColorDialog.getColor(current, self, "رنگ این بخش")
            if not color.isValid():
                return
            self._push()
            self.selected.color = color.name()
        elif key == "delete":
            self._push()
            self.layout.items = [i for i in self.layout.items if i is not self.selected]
            self.selected = None
            self.selection_changed.emit(None)
        self.update()
        self.layout_changed.emit()

    def keyPressEvent(self, event):  # noqa: N802
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and self.selected is not None:
            self._push()
            self.layout.items = [i for i in self.layout.items if i is not self.selected]
            self.selected = None
            self.selection_changed.emit(None)
            self.update()
            self.layout_changed.emit()
        elif event.key() == Qt.Key.Key_Z and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.undo()
        elif event.key() == Qt.Key.Key_Y and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.redo()
        else:
            super().keyPressEvent(event)

    # ------------------------------------------------------------------ #
    def _snap(self, value: float) -> float:
        return round(value / GRID) * GRID if self.snap_to_grid else value

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._rotating:
            center = self._frame().center()
            pos = event.position()
            angle = math.degrees(math.atan2(pos.y() - center.y(), pos.x() - center.x())) + 90.0
            angle = int(round(angle)) % 360
            if angle != self.rotation:
                self.set_rotation(angle)
                self.widget_rotated.emit(angle)
            return
        if self._wdrag is not None:
            pos = event.position().toPoint()
            delta = pos - self._wdrag
            self._wdrag = pos
            scale = self._scene_map[2] if self._scene_map else 1.0
            if scale > 0:
                self.widget_moved.emit(int(round(delta.x() / scale)), int(round(delta.y() / scale)))
            return
        pos = event.position()
        if self._mode is None:
            self._update_cursor(pos)
            return

        delta = event.globalPosition().toPoint() - self._last
        self._last = event.globalPosition().toPoint()
        if self._scale <= 0:
            return
        dx = delta.x() / self._scale
        dy = delta.y() / self._scale

        if self._mode == "move" and self.selected is not None:
            self.selected.x = self._snap(max(-40.0, self.selected.x + dx))
            self.selected.y = self._snap(max(-40.0, self.selected.y + dy))
            self.layout_changed.emit()
        elif self._mode == "resize" and self.selected is not None:
            grow = (dx + dy) / 2.0
            self.selected.size = max(8.0, min(220.0, self.selected.size + grow))
            self.layout_changed.emit()
        elif self._mode == "rotate" and self.selected is not None:
            box = self._item_box(self.selected)
            c = box.center()
            angle = math.degrees(math.atan2(pos.y() - c.y(), pos.x() - c.x())) + 90
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                angle = round(angle / 15) * 15
            self.selected.angle = round(angle, 1)
            self.layout_changed.emit()
        elif self._mode == "canvas":
            self._resize_canvas(dx, dy)
            self.layout_changed.emit()
        self.update()

    def _resize_canvas(self, dx: float, dy: float) -> None:
        key = self._handle or "se"
        lay = self.layout
        if "e" in key:
            lay.w = self._snap(max(MIN_W, lay.w + dx))
        if "s" in key:
            lay.h = self._snap(max(MIN_H, lay.h + dy))
        if "w" in key:
            new_w = max(MIN_W, lay.w - dx)
            shift = new_w - lay.w
            lay.w = self._snap(new_w)
            for item in lay.items:
                item.x = round(item.x + shift, 1)
        if "n" in key:
            new_h = max(MIN_H, lay.h - dy)
            shift = new_h - lay.h
            lay.h = self._snap(new_h)
            for item in lay.items:
                item.y = round(item.y + shift, 1)

    def _update_cursor(self, pos) -> None:
        if self.selected is not None:
            box = self._item_box(self.selected)
            for rect in self._toolbar_rects(box).values():
                if rect.contains(pos):
                    self.setCursor(Qt.CursorShape.PointingHandCursor)
                    return
            for key, point in self._item_handles(box).items():
                if (point - pos).manhattanLength() < 11:
                    self.setCursor(
                        Qt.CursorShape.CrossCursor if key == "rotate"
                        else Qt.CursorShape.SizeFDiagCursor
                    )
                    return
        for key, rect in self._canvas_handles(self._frame()).items():
            if rect.contains(pos):
                self.setCursor(
                    Qt.CursorShape.SizeHorCursor if key in ("e", "w")
                    else Qt.CursorShape.SizeVerCursor if key in ("n", "s")
                    else Qt.CursorShape.SizeFDiagCursor
                )
                return
        self.setCursor(
            Qt.CursorShape.OpenHandCursor if self._hit_item(pos) else Qt.CursorShape.ArrowCursor
        )

    def mouseReleaseEvent(self, event):  # noqa: N802
        if self._rotating:
            self._rotating = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            return
        if self._wdrag is not None:
            self._wdrag = None
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.widget_released.emit()
            return
        if self._mode is not None:
            self._mode = None
            self._handle = None
            self.layout_changed.emit()
        self.setCursor(Qt.CursorShape.ArrowCursor)

    def wheelEvent(self, event):  # noqa: N802
        if self.selected is None:
            return
        step = 2 if event.angleDelta().y() > 0 else -2
        self._push()
        self.selected.size = max(8.0, min(200.0, self.selected.size + step))
        self.layout_changed.emit()
        self.update()
