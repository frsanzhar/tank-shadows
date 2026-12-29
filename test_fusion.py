import unittest
from datetime import date, datetime, timedelta, timezone

import numpy as np

from cushing_images import records
from fusion_backtest import OUT, RADAR, TARGETS, WEEK, calendar, forecast, inputs, scores


class TimeChecks(unittest.TestCase):
    def test_midnight_archive_and_staleness(self):
        t = date(2024, 5, 17)
        cutoff = datetime.combine(t, datetime.min.time(), tzinfo=timezone.utc)
        older = (cutoff-WEEK).isoformat()
        stocks = {t+i*WEEK: i for i in range(-3, 2)}
        weeks = [dict(origin=str(t), last_price_outcome=t-WEEK, inventory=1, actual_change=0)]
        radar = dict(platform="SENTINEL-1A", earlier="a", later="b", offset=0,
                     end=(cutoff-timedelta(hours=48)).isoformat(), archive=older)
        optical = dict(earlier="c", later="d", adaptive=0, ready=older, catalogued=older)

        def select(strict=False):
            return next(calendar(weeks, stocks, [radar], [optical], strict))

        self.assertEqual(select()["available"], "optical")
        radar["end"] = (cutoff-timedelta(hours=49)).isoformat()
        self.assertEqual(select()["available"], "both")
        self.assertEqual(select()["radar"], 0.)
        radar["archive"] = cutoff.isoformat()
        self.assertEqual(select(True)["available"], "optical")
        optical["ready"] = (cutoff-WEEK-timedelta(seconds=1)).isoformat()
        self.assertEqual(select(True)["available"], "neither")
        self.assertEqual(select()["available"], "radar")
        weeks[0]["last_price_outcome"] = t
        with self.assertRaises(ValueError):
            select()

    def test_no_immature_target_or_future_feature(self):
        t = date(2022, 1, 7)
        days = [dict(origin=t+i*WEEK, period="2022-24", scenario="test", local=i**2,
                     radar=i, optical=i%3, current=i**3, next=i+7, wti=i-1, us=1,
                     available="both") for i in range(22)]
        earlier = list(forecast(days))
        self.assertIsNone(earlier[3*10]["joint"])
        self.assertIsNotNone(earlier[3*11]["joint"])
        self.assertIsNone(earlier[3*11+1]["joint"])
        for r in days[19:]:
            r["wti"] = r["current"] = 999
        for r in days[18:]:
            r["next"] = 999
        days[-1]["optical"] = -999
        after = list(forecast(days))
        for a, b in zip(earlier[-6:-3], after[-6:-3], strict=True):
            self.assertNotEqual(a["actual"], b["actual"])
            for model in ("joint", "matched_inventory", "radar", "optical", "average"):
                self.assertAlmostEqual(a[model], b[model])


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.args = inputs()
        cls.days = list(calendar(*cls.args, strict=False))
        cls.predictions = list(forecast(cls.days))

    def test_previous_forecasts(self):
        radar = {r["origin"]: r for r in records(RADAR / "forecasts.csv")
                 if r["scenario"] == "primary"}
        optical = {r["origin"]: r for r in records(RADAR / "optical.csv")}
        for target in TARGETS:
            data = {str(r["origin"]): r for r in self.predictions
                    if r["target"] == target and r["period"] == "2022-24"}
            self.assertEqual(len(data), 147)
            self.assertEqual({k for k, r in data.items() if r["joint"] is not None},
                             radar.keys() & optical.keys())
            for k, r in radar.items():
                field = "us_local_radar" if target == "wti" else target+"_local_radar"
                self.assertAlmostEqual(data[k]["radar"], float(r[field]))
                self.assertEqual(data[k]["actual"], float(r[target]))
            if target != "next":
                for k, r in optical.items():
                    field = "us_local_image" if target == "wti" else "local_image"
                    self.assertAlmostEqual(data[k]["optical"], float(r[field]))

    def test_all_fridays_and_no_forward_fill(self):
        for r in self.predictions:
            expected = "inventory" if r["available"] == "neither" else r["available"]
            if expected == "both":
                expected = "joint"
                self.assertEqual(r["average"], (r["radar"]+r["optical"])/2)
                self.assertGreaterEqual(r["n_both"], 10)
            else:
                self.assertIsNone(r["joint"])
            self.assertEqual(r["used"], expected)
            self.assertEqual(r["combined_policy"], r[expected])
        self.assertTrue(all(d["last_price_outcome"] < d["origin"] for d in self.days))

    def test_reported_differences_and_sample_sizes(self):
        for strict in (False, True):
            run = list(forecast(calendar(*self.args, strict=strict)))
            for s in scores(run):
                if s["model"] != "joint":
                    continue
                group = [r for r in run if r["target"] == s["target"] and
                         r["period"] == s["period"] and r["joint"] is not None]
                self.assertEqual(len(group), s["weeks"])
                diff = [abs(r["actual"]-r["joint"])-abs(r["actual"]-r[s["reference"]])
                        for r in group]
                self.assertAlmostEqual(np.mean(diff), s["delta_mae"], places=5)
                self.assertEqual(sum(x < 0 for x in diff), s["wins"])
                if len(group) <= 4:
                    self.assertIsNone(s["lower"])

    def test_fresh_signals_and_recorded_archive(self):
        for strict in (False, True):
            for row in calendar(*self.args, strict):
                cutoff = datetime.combine(row["origin"], datetime.min.time(), tzinfo=timezone.utc)
                for sensor in ("radar", "optical"):
                    if row[sensor] is not None:
                        ready = datetime.fromisoformat(row[sensor+"_ready"])
                        self.assertLess(ready, cutoff)
                        self.assertGreaterEqual(ready, cutoff-WEEK)
                        if strict:
                            stamp = datetime.fromisoformat(row[sensor+"_archive"])
                            self.assertLess(stamp, cutoff)

    def test_direct_average_and_joint_are_distinct(self):
        paired = [r for r in self.predictions if r["joint"] is not None]
        self.assertTrue(any(abs(r["joint"]-r["average"]) > 1e-5 for r in paired))
        for r in paired:
            self.assertLessEqual(r["n_both"], min(r["n_radar"], r["n_optical"]))

    def test_no_2025_data_in_historical_fit(self):
        history = [d for d in self.days if d["origin"].year < 2025]
        self.assertEqual(list(forecast(history)), [r for r in self.predictions if r["period"] == "2022-24"])
        later = [d for d in self.days if d["origin"].year == 2025]
        self.assertEqual(len(later), 47)
        self.assertTrue(any(d["available"] == "both" for d in later))
        self.assertEqual(len(records(OUT / "s1/scenes.csv")), 29)
