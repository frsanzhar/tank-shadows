import csv
import unittest

from compare import NEW, ROOT, evaluate, summaries


class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = evaluate()
        cls.stats = list(summaries(cls.rows))

    def test_same_baseline(self):
        with (ROOT / "measurements.csv").open() as f:
            original = {(r["date"], r["tank"]): float(r["width_px"]) if r["width_px"] else None
                        for r in csv.DictReader(f)}
        self.assertEqual(original, {(r["scene"], r["tank"]): r["fixed_px"]
                                    for r in self.rows if r["split"] == "development"})

    def test_paired_metrics(self):
        rows = [r for r in self.rows if r["split"] == "new"]
        self.assertEqual(len({(r["scene"], r["tank"]) for r in rows}), 91)
        self.assertEqual(len({r["tank"] for r in rows}), 40)
        for stat in self.stats:
            self.assertEqual(stat["returned"], stat["ordered"] + stat["inner_longer"]
                             + stat["inconclusive"])
            self.assertLessEqual(stat["common"], stat["labelled_returns"])
            self.assertLessEqual(stat["within_10"], stat["labelled_returns"])
        dark = [s for s in self.stats if s["sample"] == "new_dark"]
        self.assertEqual([(s["method"], s["labelled"], s["within_10"]) for s in dark],
                         [("fixed", 27, 4), ("adaptive", 27, 20)])

    def test_reproduce_tables(self):
        for filename, rows in [("predictions.csv", self.rows), ("summary.csv", self.stats)]:
            with (NEW / filename).open() as f:
                saved = list(csv.DictReader(f))
            self.assertEqual(saved, [{k: "" if v is None else str(v) for k, v in r.items()}
                                     for r in rows])
