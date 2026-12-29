import unittest
from datetime import date, timedelta

import numpy as np

from cushing_images import records
from radar_backtest import WEEK, forecast, national, select
from radar_images import measure, pairs, sampling_grid
from radar_source import RADAR, ROOT


class RadarGeometry(unittest.TestCase):
    def test_shape_and_direction(self):
        tanks = [dict(x=30, y=30, radius=5)]
        grid = sampling_grid(tanks)
        self.assertEqual(grid[0].shape, (1, 2, 9, 17))
        near, far, ratio = measure(np.ones((60, 60)), grid)
        self.assertEqual(near[0], far[0])
        self.assertAlmostEqual(ratio[0], 0)
        y, x = np.ogrid[:60, :60]

        def peak(cx, cy):
            return np.exp(-((x-cx)**2+(y-cy)**2)/2)
        fixed = peak(25, 31)
        low = fixed + peak(35, 29)
        high = fixed + peak(33, 29)
        a, b, _ = measure(low, grid)
        c, d, _ = measure(high, grid)
        self.assertGreater((d-c)[0], (b-a)[0])
        np.testing.assert_allclose(measure(high*5, grid), measure(high, grid), atol=1e-10)
        with self.assertRaises(ValueError):
            measure(np.zeros((60, 60)), grid)

    def test_platform_orbit_and_gap(self):
        scenes = []
        for i, (s, orbit, day) in enumerate([("A", 34, 0), ("B", 34, 6), ("A", 34, 12),
                                             ("A", 35, 24), ("A", 34, 48)]):
            stamp = str(date(2021, 1, 1)+timedelta(days=day))+"T00:00:00Z"
            scenes.append(dict(id=i, platform=s, orbit=orbit, direction="ascending",
                               end=stamp, created=stamp, modified=stamp))
        signals = {i: np.ones((53, 2))*i for i in range(len(scenes))}
        results = pairs(scenes, signals)
        self.assertEqual([(r["earlier"], r["later"]) for r in results], [(0, 2)])
        self.assertEqual(results[0]["offset"], 2)


class RadarTiming(unittest.TestCase):
    def test_strict_cutoffs_and_staleness(self):
        t = date(2022, 1, 14)
        row = dict(platform="SENTINEL-1A", end="2022-01-12T00:00:00Z",
                   archive="2022-01-14T00:00:00Z")
        self.assertIsNone(select([row], t))
        self.assertIs(select([row], t+WEEK), row)
        row["end"] = "2022-01-11T23:59:59Z"
        self.assertIs(select([row], t), row)
        self.assertIsNone(select([row], t+WEEK))
        self.assertIsNone(select([row], t, archive=True))
        self.assertIsNone(select([row], t, hours=96))

    def test_exclude_origin_price(self):
        rows = records(ROOT.parent / "weekly.csv")
        weeks = records(ROOT.parent / "forecasts.csv")[-1:]
        t = date.fromisoformat(weeks[0]["origin"])
        old = national(rows, weeks)[0]
        self.assertLess(old["last_price_outcome"], t)
        prior = next(r for r in rows if r["origin"] == str(t-WEEK))
        prior["next_wti"] = 9999
        self.assertEqual(old, national(rows, weeks)[0])

    def test_holdout_invariance(self):
        weeks, signals, stocks = [], [], {}
        t = date(2022, 1, 7)
        for j in range(-3, 21):
            stocks[t+j*WEEK] = j*j + 1000
        for j in range(20):
            d = t+j*WEEK
            weeks.append(dict(origin=str(d), last_price_outcome=d-WEEK,
                              actual_change=j, inventory=.1, archived=.2))
            signals.append(dict(platform="SENTINEL-1A", earlier="a", later="b", offset=j%3,
                                end=str(d-timedelta(days=3))+"T12:00:00Z"))
        first = list(forecast(weeks, signals, stocks, "primary"))[-1]
        self.assertEqual(first["current_train"], 18)
        self.assertEqual(first["next_train"], 17)
        self.assertEqual(first["wti_train"], 18)
        for j in [18, 19]:
            weeks[j]["actual_change"] = 9000
            stocks[t+j*WEEK] = -j
        revised = list(forecast(weeks, signals, stocks, "primary"))[-1]
        for key in ("us_local_radar", "next_local_radar", "current_local_radar", "wti_radar"):
            self.assertEqual(first[key], revised[key])


class RadarArchive(unittest.TestCase):
    def test_paired_results(self):
        rows = [r for r in records(RADAR / "forecasts.csv") if r["scenario"] == "primary"]
        self.assertEqual(len(rows), 81)
        for target, base, joint in [("current", "current_local", "current_local_radar"),
                                    ("next", "next_local", "next_local_radar"),
                                    ("wti", "us_local", "us_local_radar")]:
            score = next(r for r in records(RADAR / "scores.csv") if r["scenario"] == "primary"
                         and r["model"] == joint and r["reference"] == base)
            difference = [abs(float(r[target])-float(r[joint]))
                          - abs(float(r[target])-float(r[base])) for r in rows]
            self.assertAlmostEqual(np.mean(difference), float(score["delta_mae"]), places=5)
            self.assertEqual(sum(d < 0 for d in difference), int(score["wins"]))
        audit = [r for r in records(RADAR / "forecasts.csv") if r["scenario"] == "archive_check"]
        checks = {p["later"]: p for p in records(RADAR / "pairs.csv")}
        for row in audit:
            self.assertLess(checks[row["later"]]["archive"][:10], row["origin"])

    def test_matching_and_maturity(self):
        rows = records(RADAR / "forecasts.csv")
        primary = {r["origin"]: r for r in rows if r["scenario"] == "primary"}
        optical = {r["origin"]: r for r in records(ROOT.parent / "submetre" / "weekly.csv")}
        common = records(RADAR / "overlap.csv")
        self.assertEqual([r["origin"] for r in common], sorted(primary.keys() & optical.keys()))
        for r in common:
            t = r["origin"]
            self.assertEqual(r["s2_archived"], optical[t]["us_local_image"])
            self.assertEqual(r["s1_wti"], primary[t]["us_local_radar"])
        for r in rows:
            self.assertLess(r["last_us_outcome"], r["origin"])
            for k in ("wti", "current", "next"):
                if r[k+"_train"]:
                    self.assertGreaterEqual(int(r[k+"_train"]), 10)

    def test_hashes_and_grids(self):
        from radar_source import digest
        scenes = records(RADAR / "scenes.csv")
        self.assertEqual(len(scenes), 251)
        self.assertEqual(sum(s["stac_grid_matches"] == "False" for s in scenes), 5)
        with np.load(RADAR / "windows.npz") as archive:
            self.assertEqual(len(archive.files), len(scenes))
            for s in scenes:
                data = archive[s["id"]]
                self.assertEqual(data.shape, (128, 256))
                self.assertEqual(digest(data), s["sha256"])
