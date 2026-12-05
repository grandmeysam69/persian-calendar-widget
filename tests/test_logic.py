"""Pure-logic regression tests (no Qt required): python -m unittest discover -s tests"""
import datetime as dt
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("APPDATA", tempfile.mkdtemp())

import datasource  # noqa: E402
import jalali  # noqa: E402


class JalaliTests(unittest.TestCase):
    def test_known_leap_years(self):
        leaps = [y for y in range(1370, 1440) if jalali.is_leap_jalali(y)]
        self.assertEqual(leaps, [1370, 1375, 1379, 1383, 1387, 1391, 1395,
                                 1399, 1403, 1408, 1412, 1416, 1420, 1424,
                                 1428, 1432, 1436])

    def test_esfand_length(self):
        self.assertEqual(jalali.month_length(1403, 12), 30)
        self.assertEqual(jalali.month_length(1404, 12), 29)
        self.assertEqual(jalali.month_length(1405, 12), 29)

    def test_round_trip_and_year_length_agree(self):
        day = dt.date(1990, 1, 1)
        for i in range(0, 366 * 60):
            g = day + dt.timedelta(days=i)
            jy, jm, jd = jalali.gregorian_to_jalali(g.year, g.month, g.day)
            self.assertLessEqual(jd, jalali.month_length(jy, jm))
            self.assertEqual(dt.date(*jalali.jalali_to_gregorian(jy, jm, jd)), g)

    def test_today_example(self):
        self.assertEqual(jalali.today_jalali(dt.date(2026, 12, 1)), (1405, 9, 10))
        self.assertEqual(jalali.today_jalali(dt.date(2025, 3, 20)), (1403, 12, 30))

    def test_digits(self):
        self.assertEqual(jalali.fa_digits("12:05 abc"), "۱۲:۰۵ abc")

    def test_month_grid_shape(self):
        for jm in range(1, 13):
            grid = jalali.month_grid(1405, jm)
            flat = [d for week in grid for d in week if d]
            self.assertEqual(flat, list(range(1, jalali.month_length(1405, jm) + 1)))
            self.assertTrue(all(len(w) == 7 for w in grid))


class DatasourceTests(unittest.TestCase):
    def test_next_prayer_order(self):
        snap = datasource.Snapshot(1405, 9, 10, prayers={
            "fajr": "05:30", "dhuhr": "12:05", "maghrib": "17:11"})
        def at(h, m):
            return time.mktime((2026, 12, 1, h, m, 0, 0, 0, -1))
        self.assertEqual(snap.next_prayer(at(4, 0))[0], "صبح")
        self.assertEqual(snap.next_prayer(at(6, 0))[0], "ظهر")
        self.assertEqual(snap.next_prayer(at(13, 0))[0], "مغرب")
        self.assertEqual(snap.next_prayer(at(18, 0))[0], "صبح")

    def test_offline_snapshot_uses_bundled_occasions(self):
        snap = datasource.offline_snapshot(1405, 1, 1)
        self.assertTrue(snap.is_holiday)
        self.assertTrue(snap.events)

    def test_world_day_filter(self):
        self.assertEqual(datasource._clean_intl("World Television Day"),
                         "روز جهانی تلویزیون")
        self.assertIsNone(datasource._clean_intl("Essex Day"))

    def test_compute_prayers_matches_online_tehran(self):
        times, source = datasource.compute_prayers(1405, 9, 11, "تهران")
        self.assertEqual(source, "local")
        self.assertEqual(times, {
            "fajr": "05:27", "sunrise": "06:56", "dhuhr": "11:54",
            "sunset": "16:51", "maghrib": "17:11", "midnight": "23:54",
        })

    def test_fetch_prayers_falls_back_to_local_formula(self):
        from unittest.mock import patch
        with patch.object(datasource, "_http_get", side_effect=OSError("offline")):
            times, source = datasource.fetch_prayers(1405, 9, 11, "تهران")
        self.assertEqual(source, "local")
        self.assertEqual(times["fajr"], "05:27")
        self.assertEqual(times["maghrib"], "17:11")
        self.assertIsNone(datasource._clean_intl("Some Unknown World Day"))

    def test_noise_events_are_not_headline(self):
        self.assertEqual(datasource._merge_events(
            ["زادروز فلانی", "عید نوروز"], []), ["عید نوروز"])

    def test_failed_downloads_never_erase_bundled_data(self):
        original = datasource._http_get
        datasource._http_get = lambda *a, **k: (_ for _ in ()).throw(OSError("offline"))
        try:
            data = datasource.fetch_month_network(1405, 1)
        finally:
            datasource._http_get = original
        self.assertFalse(data["complete"])
        self.assertTrue(data["events"])


if __name__ == "__main__":
    unittest.main()
