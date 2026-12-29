"""Regression checks for the archived experiment, not assertions of field accuracy."""
import csv
import unittest
from collections import Counter

from PIL import Image

import field
from check_shadows import audit, exterior


class Durban(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = field.run()
        cls.base = [row for row in cls.runs if row["threshold"] == field.BASE]

    def test_design(self):
        self.assertEqual(len(self.runs), 58 * 5)
        expected = Counter(candidate=24, dome=5)
        sets = []
        for date in field.SCENES:
            obs = [r for r in self.base if r["date"] == date]
            self.assertEqual(Counter(r["group"] for r in obs), expected)
            sets.append({r["tank"] for r in obs})
        self.assertEqual(len(sets[0]), 29)
        self.assertEqual(sets[0], sets[1])

    def test_baseline(self):
        s = field.summary(self.base)
        self.assertEqual((s["returned"], s["paired"], s["dome_returns"]), (31, 9, 0))
        self.assertEqual((s["visual_returns"], s["median_abs_diff_px"]), (9, 6))
        for row in self.base:
            if row["status"] == "unresolved":
                self.assertIsNone(row["width_px"])
                self.assertIsNone(row["apparent_gap_m"])
                self.assertLess(row["valid_lines"], 21)

    def test_exterior_failure_and_empty_image(self):
        self.assertEqual(exterior(Image.new("L", (448, 448)), 99, 34), (0, None, None))
        checks = audit()
        counts = Counter(r["check"] for r in checks)
        self.assertEqual(counts, Counter(inner_longer=12, ordered=13, inconclusive=6))
        bad = next(r for r in checks if r["tank"] == "B08" and r["date"] == "2022-04-14")
        self.assertEqual((bad["inner_px"], bad["outer_px"]), (174, 72))

    def test_archived_results(self):
        for filename, rows in [("measurements.csv", self.base), ("sweep.csv", self.runs),
                               ("exterior.csv", audit())]:
            with (field.ROOT / filename).open() as f:
                saved = list(csv.DictReader(f))
            self.assertEqual(saved, [{k: "" if v is None else str(v) for k, v in row.items()}
                                     for row in rows])
