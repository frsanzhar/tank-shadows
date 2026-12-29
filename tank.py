"""Measure the inner rim shadow on a north-up, near-nadir tank crop."""
import argparse
import json
import math

import numpy as np
from PIL import Image


class UnresolvedShadow(ValueError):
    def __init__(self, valid_lines):
        self.valid_lines = valid_lines
        super().__init__("Insufficient resolved shadow edges")


def measure_shadow(image, x, y, radius, scale, elevation, azimuth, threshold):
    """Return apparent geometry without assuming a tank height or product."""
    if not all(map(math.isfinite, (x, y, radius, scale, elevation, azimuth, threshold))):
        raise ValueError("Non-finite metadata")
    if not (0 < elevation < 90 and scale > 0 and radius >= 15
            and 0 < threshold < 255):
        raise ValueError("Check sun elevation, dimensions and threshold")
    pixels = np.asarray(image.convert("L"))
    if min(x, y, image.width - 1 - x, image.height - 1 - y) < radius:
        raise ValueError("Incomplete tank crop")
    angle = math.radians(azimuth)
    dx, dy = -math.sin(angle), math.cos(angle)
    widths = []
    for offset in np.linspace(-radius / 2, radius / 2, 31):
        half = math.sqrt(radius**2 - offset**2)
        distance = np.arange(1.5, 2 * half - 1)
        u = np.rint(x + dx * (distance - half) - dy * offset).astype(int)
        v = np.rint(y + dy * (distance - half) + dx * offset).astype(int)
        dark = pixels[v, u] < threshold
        # Require a dark rim and three consecutive bright pixels.
        edges = np.flatnonzero(~dark[:-2] & ~dark[1:-1] & ~dark[2:])
        if dark[:2].all() and edges.size:
            widths.append(distance[edges[0]] - 0.5)
    if len(widths) < 21:
        raise UnresolvedShadow(len(widths))
    width = float(np.median(widths))
    gap = width * scale * math.tan(math.radians(elevation))
    return dict(width_px=width, valid_lines=len(widths),
                mad_px=float(np.median(np.abs(np.array(widths) - width))),
                gap_m=gap)


def measure(image, x, y, radius, scale, height, elevation, azimuth, threshold):
    if not math.isfinite(height) or height <= 0:
        raise ValueError("Invalid tank height")
    result = measure_shadow(image, x, y, radius, scale, elevation, azimuth, threshold)
    gap = result["gap_m"]
    if gap > height:
        raise ValueError("Inferred roof below floor")
    return dict(**result, fill=(height - gap) / height,
                volume_m3=math.pi * (radius * scale)**2 * (height - gap))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("crop")
    parser.add_argument("metadata")
    args = parser.parse_args()
    with Image.open(args.crop) as im, open(args.metadata) as f:
        print(json.dumps(measure(im, **json.load(f)), indent=2))
