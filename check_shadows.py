"""Exploratory consistency check for the Durban sample, separate from the model."""
import csv
import math

import numpy as np
from PIL import Image

from field import HALF, ROOT, SCENES, crop_path, grid_azimuth, save


def exterior(image, radius, azimuth):
    """Look for the far edge of the cast shadow outside the down-sun rim."""
    gray = np.asarray(image.convert("L"))
    a = math.radians(azimuth)
    dx, dy = -math.sin(a), math.cos(a)
    offsets = np.linspace(-radius / 2, radius / 2, 31)[:, None]
    distances = np.arange(12.5, 111)
    along = np.sqrt(radius**2 - offsets**2) + distances
    x = np.rint(HALF + along * dx - offsets * dy).astype(int)
    y = np.rint(HALF + along * dy + offsets * dx).astype(int)
    if min(x.min(), y.min()) < 0 or x.max() >= image.width or y.max() >= image.height:
        raise ValueError("Insufficient image margin for exterior check")
    bright = gray[y, x] >= 65
    edges = bright[:, :-2] & bright[:, 1:-1] & bright[:, 2:]
    valid = ~bright[:, :3].any(axis=1) & edges.any(axis=1)
    widths = distances[edges[valid].argmax(axis=1)] - 0.5
    if len(widths) < 21:
        return len(widths), None, None
    width = float(np.median(widths))
    return len(widths), width, float(np.median(np.abs(widths - width)))


def audit():
    with (ROOT / "rims.csv").open() as f:
        rims = {(r["date"], r["tank"]): int(r["radius_px"]) for r in csv.DictReader(f)}
    checks = []
    with (ROOT / "measurements.csv").open() as f:
        for row in csv.DictReader(f):
            if row["group"] != "candidate" or row["status"] != "returned":
                continue
            date, tank = row["date"], row["tank"]
            inner = float(row["width_px"])
            with Image.open(crop_path(row)) as im:
                n, outer, mad = exterior(im, rims[date, tank], grid_azimuth(SCENES[date]))
            if outer is None or mad > 10:
                verdict = "inconclusive"
            else:
                verdict = "inner_longer" if inner > outer else "ordered"
            checks.append(dict(date=date, tank=tank, inner_px=inner, outer_px=outer,
                               outer_lines=n, outer_mad_px=mad, check=verdict))
    return checks


if __name__ == "__main__":
    checks = audit()
    save("exterior.csv", checks)
    for status in ("inner_longer", "ordered", "inconclusive"):
        print(status, sum(r["check"] == status for r in checks))
