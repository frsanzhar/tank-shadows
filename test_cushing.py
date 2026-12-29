import unittest
from datetime import date, timedelta

from cushing_images import ROOT, records
from cushing_backtest import forecast, select, metrics, MODELS


class Timing(unittest.TestCase):
    def test_cutoff_and_zero(self):
        t = date(2023, 1, 13)
        p = dict(ready="2023-01-12T23:59:00+00:00", later="S2A_14SPE_20230110_0_L2A",
                 catalogued="2026-01-12T00:00:00+00:00", adaptive=0.0)
        self.assertIs(select([p], t, "adaptive"), p)
        self.assertIsNone(select([p], t, "adaptive", strict=True))
        self.assertIsNone(select([p], t+timedelta(days=7), "adaptive"))
        self.assertIsNone(select([dict(p, ready="2023-01-13T00:00:00+00:00")], t, "adaptive"))
        self.assertIsNone(select([dict(p, adaptive="")], t, "adaptive"))

    def test_no_target_leakage(self):
        weeks, pairs = [], []
        for i in range(15):
            d = date(2022, 1, 7) + timedelta(weeks=i)
            weeks.append(dict(origin=str(d), actual_change=i, inventory=1, mean=0, no_change=0))
            pairs.append(dict(earlier="a", later="b", ready=str(d-timedelta(days=1))
                              + "T10:00:00+00:00", adaptive=i))
        first = forecast(weeks, pairs, "adaptive")
        weeks[-2]["actual_change"] = 999
        weeks[-1]["actual_change"] = -999
        revised = forecast(weeks, pairs, "adaptive")
        self.assertEqual(first[-1]["prior_weeks"], 13)
        self.assertIsNotNone(first[-1]["signal_only"])
        for key in ["inventory_plus_signal", "signal_only"]:
            self.assertEqual(first[-1][key], revised[-1][key])

    def test_original_forecasts_on_identical_dates(self):
        weeks = records(ROOT.parent / "forecasts.csv")
        pairs = records(ROOT / "pairs.csv")
        baseline = {w["origin"]: w for w in weeks if w["origin"] >= "2022-01-01"}
        for strict in (False, True):
            for key in ["adaptive", "contrast"]:
                rows = forecast(weeks, pairs, key, strict)
                self.assertEqual([r["origin"].isoformat() for r in rows], list(baseline))
                for r in rows:
                    ref = baseline[r["origin"].isoformat()]
                    for k in ("actual_change", "inventory", "mean", "no_change"):
                        self.assertEqual(r[k], float(ref[k]))
                    if r["signal_only"] is None:
                        self.assertEqual(r["fallback"], r["inventory"])
                matched = [r for r in rows if r["signal_only"] is not None]
                for stat in metrics(matched, "paired", MODELS):
                    self.assertEqual(stat["weeks"], len(matched))

    def test_scene_pair_overlap(self):
        for row in records(ROOT / "pairs.csv"):
            self.assertEqual(bool(row["adaptive"]), int(row["matched"]) >= 5)
            self.assertTrue(0 < int(row["days"]) <= 30)
