import unittest
from datetime import date, datetime, timezone
from unittest.mock import patch

import numpy as np

from boosting_backtest import OUT, PLATFORMS, boosted, features, predict
from cushing_images import records
from fusion_backtest import OUT as LINEAR, TARGETS, WEEK, calendar, forecast, inputs


class BoostingTests(unittest.TestCase):
    def test_zero_and_missing_are_distinct(self):
        x = features([dict(local=3, radar=None, optical=0.),
                      dict(local=4, radar=0., optical=None)])
        np.testing.assert_equal(x, [[3, np.nan, 0, 0, 1], [4, 0, np.nan, 1, 0]])
        self.assertIsNone(predict(np.ones((9, 1)), np.ones(9), np.ones((1, 1)), "next"))

    def test_only_mature_labels_and_contemporaneous_features(self):
        t = date(2022, 1, 7)
        days = [dict(origin=t+i*WEEK, period="2022-24", scenario="test",
                     local=i*i, radar=i, optical=i%3, current=i**3, next=i+7,
                     wti=i-1, us=.5, available="both") for i in range(-23, 2)]
        before = list(boosted(days))[:3]
        for d in days:
            if d["origin"] > t-2*WEEK:
                d["current"] = d["wti"] = 10000
            if d["origin"] > t-3*WEEK:
                d["next"] = -10000
            if d["origin"] > t:
                d["local"] = d["radar"] = d["optical"] = 10000
        after = list(boosted(days))[:3]
        for a, b in zip(before, after, strict=True):
            self.assertNotEqual(a["actual"], b["actual"])
            self.assertEqual(a["n_both"], 21 if a["target"] == "next" else 22)
            for key in a:
                if key.startswith(("all_", "paired_")):
                    self.assertIsNotNone(a[key])
                    self.assertEqual(a[key], b[key])

    def test_wti_adds_back_the_national_forecast(self):
        t = date(2022, 1, 7)
        days = [dict(origin=t+i*WEEK, period="2022-24", scenario="test",
                     local=i, radar=None, optical=None, current=i, next=i+1,
                     wti=i*.5, us=i*.5, available="neither") for i in range(-15, 1)]
        days[-1]["us"] = 2.75
        wti = list(boosted(days))[-1]
        self.assertEqual(wti["target"], "wti")
        self.assertIsNone(wti["paired_both"])
        self.assertEqual(wti["all_both"], 2.75)
        self.assertEqual(wti["all_flags"], 2.75)


class ExtensionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = inputs(OUT)
        cls.saved = records(OUT / "forecasts.csv")

    def test_prior_linear_forecasts_and_dates(self):
        previous = records(LINEAR / "forecasts.csv")
        replay = [r for r in self.saved if r["period"] != "2026"]
        self.assertEqual(len(previous), len(replay))
        for old, new in zip(previous, replay, strict=True):
            self.assertEqual(old, {k: new[k] for k in old})
        for strict in (False, True):
            days = calendar(*self.sources, strict, platforms=PLATFORMS)
            scenario = "archive" if strict else "primary"
            saved = [r for r in self.saved if r["scenario"] == scenario]
            for r, s in zip(forecast(days), saved, strict=True):
                self.assertEqual(str(r["origin"]), s["origin"])
                self.assertEqual(r["target"], s["target"])
                for key in ("actual", "joint", "combined_policy", "inventory", "us"):
                    if r[key] is None:
                        self.assertEqual(s[key], "")
                    else:
                        self.assertAlmostEqual(r[key], float(s[key]))

    def test_no_cross_platform_pairs_or_late_observations(self):
        pairs = records(OUT / "s1/pairs.csv")
        self.assertEqual(set(PLATFORMS), {r["platform"] for r in pairs})
        for r in pairs:
            self.assertEqual(r["earlier"][:3], r["later"][:3])
            self.assertEqual(r["orbit"], "34")
        for strict in (False, True):
            days = list(calendar(*self.sources, strict, platforms=PLATFORMS))
            later = [r for r in days if r["period"] == "2026"]
            self.assertEqual(len(later), 44)
            self.assertEqual(later[-1]["origin"], date(2026, 12, 11))
            for d in later:
                t = d["origin"]
                cutoff = datetime.combine(t, datetime.min.time(), tzinfo=timezone.utc)
                self.assertLess(d["last_price_outcome"], t)
                self.assertEqual(d["local_end"], t-2*WEEK)
                for sensor in ("radar", "optical"):
                    if d[sensor] is not None:
                        ready = datetime.fromisoformat(d[sensor+"_ready"])
                        self.assertTrue(cutoff-WEEK <= ready < cutoff)
                        if strict:
                            self.assertLess(datetime.fromisoformat(d[sensor+"_archive"]), cutoff)

    def test_recompute_tree_forecasts_at_new_year(self):
        days = list(calendar(*self.sources, False, platforms=PLATFORMS))
        i = next(i for i, d in enumerate(days) if d["period"] == "2026" and d["available"] == "both")
        # Retain all the training dates but emit forecasts only for this Friday.
        with patch("fusion_backtest.TEST", days[i]["origin"]):
            replay = list(boosted(days[:i+1]))
        saved = [r for r in self.saved if r["origin"] == str(days[i]["origin"])
                 and r["scenario"] == "primary"]
        self.assertEqual(len(replay), len(TARGETS))
        for a, b in zip(replay, saved, strict=True):
            for key in a:
                if key.startswith(("paired_", "all_")):
                    self.assertAlmostEqual(a[key], float(b[key]), places=4)

    def test_scores_are_paired(self):
        for r in self.saved:
            self.assertEqual(bool(r["paired_both"]), bool(r["joint"]))
            self.assertTrue(r["all_both"])
        for row in records(OUT / "scores.csv"):
            if row["reference"] not in ("joint", "combined_policy"):
                continue
            group = [r for r in self.saved if all(r[k] == row[k] for k in
                     ("scenario", "period", "target")) and r[row["reference"]]]
            errors = [abs(float(r["actual"])-float(r[row["model"]])) -
                      abs(float(r["actual"])-float(r[row["reference"]])) for r in group]
            self.assertEqual(len(errors), int(row["weeks"]))
            self.assertAlmostEqual(np.mean(errors), float(row["delta_mae"]), places=5)
            self.assertEqual(sum(e < 0 for e in errors), int(row["wins"]))
            if len(group) <= 4:
                self.assertEqual(row["lower"], "")
