"""Regression tests for audit fixes. Run: python -m unittest discover -s tests"""
import os
import sys
import time
import unittest
import datetime as dt

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("APPDATA", os.path.join(os.path.dirname(__file__), "_test_appdata"))

import datasource  # noqa: E402
import market_weather as mw  # noqa: E402


class AuditRegressionTests(unittest.TestCase):
    def test_complete_refresh_drops_stale_cached_event(self):
        key = (1405, 9)
        original = datasource.fetch_month_network
        datasource.fetch_month_network = lambda jy, jm: {
            "events": {}, "holidays": [], "complete": True,
        }
        try:
            datasource._MONTH_CACHE[key] = {
                "events": {"1": ["攻打月球"]}, "holidays": [1],
            }
            result = datasource.refresh_month(*key)
            titles = result.get("events", {}).get("1", [])
            self.assertNotIn("攻打月球", titles)
        finally:
            datasource.fetch_month_network = original
            datasource._MONTH_CACHE.pop(key, None)

    def test_tgju_copper_fallback_is_per_tonne(self):
        original_json = mw._http_json
        original_yahoo = mw._fetch_yahoo_commodities
        ts = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        mw._http_json = lambda *a, **k: {"current": {
            "price_dollar_rl": {"p": "42000", "dp": "0", "ts": ts},
            "basemetal-copper": {"p": "5.5016", "dp": "0", "ts": ts},
        }}
        mw._fetch_yahoo_commodities = lambda: {}
        try:
            snap = mw.fetch_market(None, {"global"})
            copper = snap.assets["global_copper"]
            self.assertTrue(11000 < copper.usd < 13000, copper.usd)
            self.assertEqual(copper.unit_fa, "USD/t")
        finally:
            mw._http_json = original_json
            mw._fetch_yahoo_commodities = original_yahoo

    def test_cached_per_pound_copper_not_reinflated(self):
        original = mw.MW_CACHE_FILE
        import json
        import tempfile
        from pathlib import Path
        tmp = Path(tempfile.mkdtemp()) / "cache.json"
        payload = {"weather": None, "market": {
            "assets": {"global_copper": {
                "id": "global_copper", "group": "global", "name_fa": "مس جهانی",
                "symbol": "MCU", "usd": 12345.0, "toman": 51849000.0,
                "change_pct": 0.0, "unit_fa": "USD/t", "source": "Yahoo"}},
            "usd_toman": 4200.0, "sources": ["Yahoo"], "fetched_at": time.time()}}
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        mw.MW_CACHE_FILE = tmp
        try:
            _w, market = mw.load_cache()
            copper = market.assets["global_copper"]
            self.assertAlmostEqual(copper.usd, 12345.0, places=1)
            self.assertAlmostEqual(copper.toman, 12345.0 * 4200.0, places=0)
        finally:
            mw.MW_CACHE_FILE = original


if __name__ == "__main__":
    unittest.main()
