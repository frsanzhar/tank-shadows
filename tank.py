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


def adaptive_shadow(image, x, y, radius, scale, elevation, azimuth):
    """Estimate a local shadow edge. No tank height or ground shadow is used."""
    if not all(math.isfinite(v) for v in (x, y, radius, scale, elevation, azimuth)):
        raise ValueError("Non-finite metadata")
    if not (0 < elevation < 90 and scale > 0 and radius >= 15):
        raise ValueError("Check sun elevation, dimensions and radius")
    if min(x, y, image.width - 1 - x, image.height - 1 - y) < radius:
        raise ValueError("Incomplete tank crop")

    # Unroll the curved sunward rim so equal shadow lengths line up.
    gray = np.asarray(image.convert("L"), dtype=float)
    a = math.radians(azimuth)
    dx, dy = -math.sin(a), math.cos(a)
    offset = np.linspace(-radius / 2, radius / 2, 31)[:, None]
    distance = np.arange(0.5, 1.6 * radius)
    along = distance - np.sqrt(radius**2 - offset**2)
    u = np.rint(x + dx * along - dy * offset).astype(int)
    v = np.rint(y + dy * along + dx * offset).astype(int)
    lines = gray[v, u]

    # At each possible transition compare two adjacent five-pixel windows.
    sums = np.cumsum(np.pad(lines, ((0, 0), (1, 0))), axis=1)
    avg = (sums[:, 5:] - sums[:, :-5]) / 5
    before, after = avg[:, :-5], avg[:, 5:]
    delta = after - before
    contrast = delta / (before + after + 50)
    vote = contrast.copy()
    vote[(after < 28) | (delta < 10) | (before > 95) | (contrast < 0.10)] = 0
    vote[np.median(lines[:, 2:6], axis=1) > 100] = 0

    # A small tilt accommodates viewing geometry and imperfect rim placement.
    # Give each line at most one vote, even at a high-contrast fitting.
    centres = np.arange(5, int(1.5 * radius) + 1)
    best_score, width, support = 0, None, 0
    for tilt in np.arange(-0.6, 0.61, 0.05):
        idx = np.rint(centres + offset * tilt).astype(int) - 5
        values = vote[np.arange(31)[:, None], idx.clip(0, vote.shape[1] - 1)]
        values[(idx < 0) | (idx >= vote.shape[1])] = 0
        scores = values.sum(axis=0)
        k = scores.argmax()
        if scores[k] > best_score:
            best_score = scores[k]
            centre = int(centres[k])
            accepted = values[:, k] > 0
            indices = idx[accepted, k, None] + np.arange(-2, 3)
            # Refine each accepted edge by its strongest nearby raw change.
            # This avoids a bias toward the dim side of a blurred transition.
            local = np.take_along_axis(delta[accepted],
                                       indices.clip(0, delta.shape[1] - 1), axis=1)
            local[(indices < 0) | (indices >= delta.shape[1])] = -np.inf
            width = float(centre + np.median(local.argmax(axis=1) - 2))
            support = int(np.count_nonzero(values[:, k]))
    if support < 16 or best_score < 3.5:
        raise UnresolvedShadow(support)
    return dict(width_px=width, valid_lines=support,
                gap_m=width * scale * math.tan(math.radians(elevation)))


def measure(image, x, y, radius, scale, height, elevation, azimuth, threshold=115,
            *, method="fixed"):
    """Calculate volume. Keep the original API default for existing users."""
    if not math.isfinite(height) or height <= 0:
        raise ValueError("Invalid tank height")
    args = image, x, y, radius, scale, elevation, azimuth
    if method == "fixed":
        result = measure_shadow(*args, threshold)
    elif method == "adaptive":
        result = adaptive_shadow(*args)
    else:
        raise ValueError("Unknown method")
    gap = result["gap_m"]
    if gap > height:
        raise ValueError("Inferred roof below floor")
    return dict(**result, fill=(height - gap) / height,
                volume_m3=math.pi * (radius * scale)**2 * (height - gap))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("crop")
    parser.add_argument("metadata")
    parser.add_argument("--method", choices=("fixed", "adaptive"), default="adaptive",
                        help="Use adaptive contrast (default) or the original threshold")
    args = parser.parse_args()
    with Image.open(args.crop) as im, open(args.metadata) as f:
        print(json.dumps(measure(im, **json.load(f), method=args.method), indent=2))
