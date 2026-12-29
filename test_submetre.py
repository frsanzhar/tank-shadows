import unittest
from datetime import date, timedelta

import numpy as np
from PIL import Image

from cushing_images import records
from cushing_source import ROOT
from submetre_eval import calendar, changes, nearest, score, weekly
from submetre_images import SPACE, exterior, index, measure, registration, satellite, stretch
from submetre_source import OUT


class ImageChecks(unittest.TestCase):
    def test_source_and_geometry(self):
        self.assertEqual(len(satellite()), 17)
        count, scale, rms = registration()
        self.assertEqual(count, 7)
        self.assertAlmostEqual(scale, .613, places=3)
        self.assertLess(rms, 2.0)
        self.assertEqual(len(list(measure(SPACE, satellite(), "raw"))), 17)

    def test_exterior_and_censoring(self):
        # Sun east. A 12-pixel westward translation of the circle creates the band.
        y, x = np.ogrid[:201, :201]
        shadow = ((x-88)**2+(y-100)**2 <= 40**2) & ((x-100)**2+(y-100)**2 > 40**2)
        image = Image.fromarray(np.where(shadow, 30, 180).astype("uint8"))
        self.assertEqual(exterior(image, 100, 100, 40, 90), 12)
        self.assertIsNone(exterior(image, 100, 100, 40, 270))
        self.assertIsNone(index(4, None))
        self.assertIsNone(index(None, 6))
        self.assertIsNone(index(10, 9))
        self.assertEqual(index(9, 9), 0.)
        self.assertEqual(index(3, 12), .75)
        blank = Image.new("L", (64, 64), 80)
        self.assertEqual(stretch(blank, 32, 32, 20).getextrema(), (80, 80))

    def test_distinct_dates(self):
        rows = records(OUT / "observations.csv")
        self.assertEqual(len(rows), 2*(4*53 + 17))
        panels = calendar(rows)
        self.assertEqual([p["dates"] for p in panels], [1, 4, 5])
        self.assertEqual([p["within_30_days"] for p in panels], [0, 0, 0])
        self.assertEqual(panels[-1]["minimum_gap_days"], 370)
        self.assertEqual(nearest(date(2026, 4, 20)), date(2026, 4, 17))
        self.assertEqual(nearest(date(2025, 4, 15)), date(2025, 4, 18))


class BacktestChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stocks = {date.fromisoformat(r["date"]): int(r["thousand_bbl"])
                      for r in records(OUT / "stocks.csv")}
        cls.weeks = records(ROOT.parent / "forecasts.csv")
        cls.pairs = records(ROOT / "pairs.csv")
        cls.rows = list(weekly(cls.weeks, cls.pairs, cls.stocks))

    def test_changes_use_only_common_tanks(self):
        rows = records(OUT / "observations.csv")
        for check in changes(rows, self.stocks):
            ids = set(check["tanks"].split())
            self.assertEqual(len(ids), check["matched"])
            for day in ("earlier", "later"):
                observed = {r["tank"] for r in rows if r["mode"] == check["mode"]
                            and r["date"] == check[day].isoformat() and r[check["index"]]}
                self.assertTrue(ids <= observed)
            if not ids:
                self.assertIsNone(check["index_change_pp"])
            if check["later"].isoformat() == SPACE:
                self.assertEqual(check["change_kbbl"], 5549)
                self.assertFalse(check["five_matches"])

    def test_replay_baseline(self):
        original = [r for r in records(ROOT / "forecasts.csv") if r["feature"] == "adaptive"
                    and r["strict_catalog"] == "False" and r["inventory_plus_signal"]]
        self.assertEqual(len(self.rows), 64)
        self.assertEqual(len(original), len(self.rows))
        for r, ref in zip(self.rows, original):
            self.assertEqual(r["origin"].isoformat(), ref["origin"])
            self.assertEqual(r["prior_weeks"], int(ref["prior_weeks"]))
            self.assertEqual(r["lag_end"], r["origin"] - timedelta(days=14))
            self.assertEqual(r["us"], float(ref["inventory"]))
            self.assertAlmostEqual(r["us_image"], float(ref["inventory_plus_signal"]))
        self.assertEqual(list(score(self.rows))[1]["delta_mae"], .04811)

    def test_unknown_targets_do_not_affect_predictions(self):
        last = self.rows[-1]
        origin = last["origin"]
        cutoff = origin - timedelta(days=7)
        stocks = {t: v if t < cutoff else 10**6 for t, v in self.stocks.items()}
        weeks = [dict(r, actual_change=99) if r["origin"] >= cutoff.isoformat() else r
                 for r in self.weeks]
        revised = list(weekly(weeks, self.pairs, stocks))[-1]
        self.assertNotEqual(revised["stocks_actual"], last["stocks_actual"])
        self.assertNotEqual(revised["wti_actual"], last["wti_actual"])
        for model in ("us_image", "us_local", "us_local_image", "local", "local_image"):
            self.assertEqual(revised[model], last[model])
