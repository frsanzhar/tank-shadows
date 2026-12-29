import unittest
from demo import render, measure


class Geometry(unittest.TestCase):
    def test_oblique(self):
        for fill in (.2, .5, .8):
            im, meta = render(fill, 45, 233)
            self.assertAlmostEqual(measure(im, **meta)['fill'], fill, delta=.02)

    def test_no_shadow_or_saturated(self):
        for fill in (1, 0):
            im, meta = render(fill, 10)
            with self.assertRaises(ValueError):
                measure(im, **meta)

    def test_bad_metadata(self):
        im, meta = render(.5)
        for bad in [dict(x=5), dict(height=1), dict(elevation=90)]:
            with self.assertRaises(ValueError):
                measure(im, **(meta | bad))
