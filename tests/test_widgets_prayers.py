"""Regression coverage for calendar widgets, loose items and city-specific times."""
import datetime as dt
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

import board
import datasource as ds
import jalali
import layout
import styles
import theme
import widget
import worlddays


class PrayerTests(unittest.TestCase):
    def test_city_reference_times(self):
        # AlAdhan method 7, city centre, 2026-12-02 and 2026-06-21.
        cases = [
            ("تبریز", (2026, 12, 2), "05:51 07:23 12:14 17:05 17:26"),
            ("ارومیه", (2026, 12, 2), "05:55 07:26 12:19 17:11 17:32"),
            ("تبریز", (2026, 6, 21), "03:08 05:02 12:27 19:51 20:13"),
            ("ارومیه", (2026, 6, 21), "03:17 05:09 12:31 19:54 20:16"),
        ]
        for city, date, expected in cases:
            with self.subTest(city=city, date=date):
                times, _ = ds.compute_prayers(*jalali.gregorian_to_jalali(*date), city)
                keys = ("fajr", "sunrise", "dhuhr", "sunset", "maghrib")
                self.assertEqual([times[k] for k in keys], expected.split())

    def test_city_coverage(self):
        for city in ds.CITIES:
            times, _ = ds.compute_prayers(1405, 1, 1, city)
            self.assertEqual(len(times), 6, city)
            self.assertLess(times["sunrise"], times["dhuhr"])
            self.assertLess(times["dhuhr"], times["sunset"])
        self.assertNotEqual(ds.CITIES["قروه درجزین"], ds.CITIES["قروه"])
        self.assertEqual(ds.compute_prayers(1405, 1, 1, "ناشناخته"), ({}, None))

    def test_coordinates_and_invalid_responses(self):
        args = (1405, 9, 11, "تبریز")
        local, _ = ds.compute_prayers(*args)
        data = {
            "meta": {"latitude": 38.08, "longitude": 46.2919, "timezone": "Asia/Tehran",
                     "method": {"id": 7}, "midnightMode": "JAFARI"},
            "date": {"gregorian": {"date": "02-12-2026"}},
            "timings": {k.capitalize(): v for k, v in local.items()},
        }
        with patch.object(ds, "_http_get") as get:
            get.return_value = json.dumps({"data": data})
            self.assertEqual(ds.fetch_prayers(*args), (local, "aladhan"))
            self.assertIn("latitude=38.08&longitude=46.2919", get.call_args.args[0])
            for change in ({"latitude": 35.6}, {"timezone": "UTC"}):
                wrong = dict(data, meta={**data["meta"], **change})
                get.return_value = json.dumps({"data": wrong})
                self.assertEqual(ds.fetch_prayers(*args), (local, "local"))
            for value in ("29:01", "06:60", ""):
                data["timings"]["Sunrise"] = value
                get.return_value = json.dumps({"data": data})
                self.assertEqual(ds.fetch_prayers(*args), (local, "local"))

    @unittest.skipUnless(os.name == "nt", "Windows application controller")
    def test_late_calendar_response_cannot_restore_previous_city(self):
        import main
        app = Mock(reminders=[])
        app._manual = False
        app._settings = app._popup = None
        app.cfg = {"city": "ارومیه"}
        app.snap = ds.Snapshot(1405, 9, 11)
        main.CalendarApp._set_local_prayers(app, "ارومیه")
        previous = ds.Snapshot(1405, 9, 11)
        previous.prayers, _ = ds.compute_prayers(1405, 9, 11, "تبریز")
        previous.city = "تبریز"
        with patch.object(ds, "save_cache"):
            main.CalendarApp._on_refreshed(app, previous)
        self.assertEqual(app.snap.city, "ارومیه")
        self.assertEqual(app.snap.prayers["sunrise"], "07:26")

    def test_backup_cannot_cross_city_or_day(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(ds, "APP_DIR", Path(folder)), \
                patch.object(ds, "PRAYER_BACKUP_FILE", Path(folder) / "times.json"):
            ds.save_prayer_backup({"fajr": "05:51"}, "تبریز", 1405, 9, 11)
            self.assertTrue(ds.load_prayer_backup("تبریز", 1405, 9, 11))
            self.assertIsNone(ds.load_prayer_backup("تبریز", 1405, 9, 12))
            self.assertIsNone(ds.load_prayer_backup("ارومیه", 1405, 9, 11))


class WidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.family = cls.app.font().family()

    def setUp(self):
        self.snap = ds.Snapshot(1405, 1, 1)
        self.board = board.Board(self.family, theme.resolve("dark"))
        self.board.resize(950, 680)
        self.board.set_snapshot(self.snap)
        self.addCleanup(self.board.deleteLater)

    def test_all_events_include_month_and_offline_fun_days(self):
        day = dt.date(2026, 1, 24)
        events = ["جشن الف", "جشن ب", "جشن پ", "جشن ت"]
        snap = ds.Snapshot(*jalali.today_jalali(day), events=events + ["روز جهانی شعر"])
        snap.month_events = {str(snap.jd): ["جشن ت", "وفات حضرت نمونه"]}
        item = layout.Item("event", 0, 0, 20)
        text = layout.item_text(item, snap)
        self.assertEqual(text.count("جشن"), 4)
        self.assertIn("وفات حضرت نمونه", text)
        self.assertNotIn("روز جهانی شعر", text)
        item.target_id = "first"
        self.assertEqual(layout.item_text(item, snap), events[0])
        item.kind, item.target_id = "intl", "all"
        text = layout.item_text(item, snap)
        self.assertIn("روز جهانی شعر", text)
        for title in worlddays.fun_for_date(day):
            self.assertIn(title, text)

    def test_no_event_has_visible_message(self):
        with patch.object(worlddays, "for_date", return_value=[]), \
                patch.object(worlddays, "fun_for_date", return_value=[]):
            snap = ds.Snapshot(1406, 2, 1)
            self.assertTrue(all(layout.occasion_texts(snap)))

    def test_long_text_fits_without_changing_design(self):
        self.snap.events = ["مناسبت رسمی تقویم " * 18]
        item = layout.Item("event", 65, 20, 19, angle=12)
        lay = layout.Layout(220, 90, [item])
        saved = lay.to_json()
        rect, _ = layout.item_rect(item, self.snap, self.family)
        self.assertGreater(rect.height(), 40)
        fit = layout.fitted_text_rect(item, rect, lay)
        self.assertTrue(QRectF(-1, -1, 222, 92).contains(layout.rotated_rect_bounds(fit, 12)))
        self.assertEqual(lay.to_json(), saved)

    def test_convert_only_selected_loose_item_and_keep_rotation(self):
        first = layout.Item("day", 350, 240, 32, angle=35)
        second = layout.Item("day", 350, 240, 32, angle=35)
        self.board.set_loose([first, second])
        self.assertFalse(self.board.convert_loose_to_widget())
        self.board.select_item(second)
        self.assertIn("آواره ۲", self.board.wrap_label(second))
        self.assertTrue(self.board.convert_loose_to_widget())
        self.assertIs(self.board.loose[0], first)
        lay = self.board.active_layout()
        self.assertIs(lay.items[0], second)
        self.assertEqual(second.angle, 35)
        self.assertTrue(QRectF(0, 0, lay.w, lay.h).contains(
            layout.item_bounds(second, self.snap, self.family)))

    def test_loose_conversion_is_first_menu_action(self):
        from PySide6.QtWidgets import QMenu
        from PySide6.QtCore import QPoint

        class Menu(QMenu):
            def exec(self, pos):
                pass

        item = layout.Item("day", 350, 240, 32)
        self.board.set_loose([item])
        with patch.object(board, "QMenu", Menu):
            self.board._show_context_menu(self.board._loose_box(item).center(), QPoint())
        action = self.board.findChild(Menu).actions()[0]
        self.assertEqual(action.text(), self.board.wrap_label(item))
        self.assertTrue(action.font().bold())
        self.assertFalse(action.icon().isNull())
        action.trigger()
        self.assertIs(self.board.active_layout().items[0], item)

    def test_catalog_and_presets_render_on_board_and_desktop(self):
        desktop = widget.DateWidget({"locked": True}, self.snap, self.family)
        self.addCleanup(desktop.deleteLater)
        for kind, _ in layout.KINDS:
            with self.subTest(kind=kind):
                self.board.clear_all()
                self.board.add_widget()
                self.board.add_item(kind)
                self.assertFalse(self.board.grab().isNull())
                lay = self.board.active_layout()
                self.assertTrue(lay.items)
                desktop.set_layout(lay)
                image = QImage(desktop.size(), QImage.Format_ARGB32)
                image.fill(Qt.transparent)
                with QPainter(image) as painter:
                    desktop._paint_content(painter)
                for item in lay.items:
                    if item.kind not in layout.RICH_KINDS | layout.ICON_SIZED_KINDS:
                        self.assertTrue(layout.item_text(item, self.snap))
        for style in styles.STYLES:
            with self.subTest(style=style.id):
                lay = layout.build_from_style(style.id, 38, self.snap, self.family)
                self.assertTrue(lay.items)
                for item in lay.items:
                    rect = layout.item_bounds(item, self.snap, self.family)
                    self.assertTrue(QRectF(-1, -1, lay.w + 2, lay.h + 2).contains(rect), rect)
