import unittest

from PIL import Image

from demo import render
from tank import measure, UnresolvedShadow


class AdaptiveEdges(unittest.TestCase):
    def test_dim_roof(self):
        for azimuth in (0, 51, 136, 275):
            im, meta = render(.4, 39, azimuth)
            dim = im.point(lambda p: p * .32)
            with self.assertRaises(UnresolvedShadow):
                measure(dim, **meta, method="fixed")
            self.assertAlmostEqual(measure(dim, **meta, method="adaptive")["fill"],
                                   .4, delta=.02)

    def test_no_edge(self):
        _, meta = render(.5)
        for level in (0, 30, 100, 190):
            with self.assertRaises(UnresolvedShadow):
                measure(Image.new("L", (241, 241), level), **meta, method="adaptive")

    def test_partial_crop(self):
        im, meta = render(.4)
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            measure(im, **(meta | {"x": 30}), method="adaptive")
