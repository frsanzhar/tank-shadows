"""Measure apparent shadow widths on the public Cushing images without price inputs."""
import hashlib
import math

import numpy as np
from PIL import Image

from cushing_images import records
from cushing_source import ROOT, write_csv
from submetre_source import OUT
from tank import UnresolvedShadow, adaptive_shadow, measure_shadow

SPACE = "2026-04-20"


def refine(gray, radius, scale):
    """Find a bright circular rim near the 2017 NAIP location, in two grid passes."""
    x = y = (len(gray)-1) / 2
    r = radius / scale
    theta = np.arange(120) * (2 * np.pi / 120)
    for step, reach, dr in [(1.2/scale, 8, 4), (.3/scale, 4, 4)]:
        dx, dy, delta = np.mgrid[-reach:reach+1, -reach:reach+1, -dr:dr+1]
        u, v, rad = [z.ravel()[:, None] * step + base
                     for z, base in [(dx, x), (dy, y), (delta, r)]]

        def sample(offset):
            a = np.rint(u + (rad + offset/scale) * np.cos(theta)).astype(int)
            b = np.rint(v + (rad + offset/scale) * np.sin(theta)).astype(int)
            return gray[b, a].astype(float)

        # Reward a light strip against both neighbours round the circumference.
        score = (2*sample(0) - sample(-1.8) - sample(1.8)).mean(axis=1)
        i = score.argmax()
        x, y, r = (float(z[i, 0]) for z in (u, v, rad))
    return x, y, r


def bearing(views):
    """Image-relative bearing toward the sun from pooled dark exterior pixels."""
    a = np.deg2rad(np.arange(360))
    weights = np.zeros_like(a)
    for _, _, im, x, y, r in views:
        for factor in (1.1, 1.2, 1.3):
            u = np.rint(x - factor*r*np.sin(a)).astype(int)
            v = np.rint(y + factor*r*np.cos(a)).astype(int)
            ok = (u >= 0) & (v >= 0) & (u < im.width) & (v < im.height)
            weights[ok] += np.maximum(110. - np.asarray(im)[v[ok], u[ok]], 0)
    return round(np.rad2deg(np.angle(weights @ np.exp(1j*a))) % 360, 1)


def exterior(image, x, y, r, azimuth):
    """Look for the far edge of a dark band outside the down-sun wall."""
    a = math.radians(azimuth)
    dx, dy = -math.sin(a), math.cos(a)
    offset = np.linspace(-r/2, r/2, 31)[:, None]
    distance = np.arange(3.5, 1.4*r)
    along = distance + np.sqrt(r*r - offset**2)
    u = np.rint(x + dx*along - dy*offset).astype(int)
    v = np.rint(y + dy*along + dx*offset).astype(int)
    ok = (u >= 0) & (v >= 0) & (u < image.width) & (v < image.height)
    dark = np.asarray(image)[v.clip(0, image.height-1), u.clip(0, image.width-1)] < 100
    light = ok & ~dark
    edges = light[:, :-2] & light[:, 1:-1] & light[:, 2:]
    good = (dark & ok)[:, :3].all(axis=1) & edges.any(axis=1)
    if good.sum() < 16:
        return None
    widths = distance[edges[good].argmax(axis=1)] - .5
    w = np.median(widths)
    if np.median(abs(widths - w)) > max(3, w/4):
        return None
    return float(w)


def stretch(im, x, y, r):
    """Map local 5th and 95th percentiles to 0 and 255, without resizing."""
    a = np.asarray(im, dtype=float)
    local = a[max(0, int(y-2*r)):int(y+2*r), max(0, int(x-2*r)):int(x+2*r)]
    lo, hi = np.percentile(local, [5, 95])
    if hi == lo:
        return im
    return Image.fromarray(np.clip(np.rint((a-lo)*255/(hi-lo)), 0, 255).astype("uint8"))


def index(inner, outer):
    if inner is None or not outer or inner > outer:
        return None
    return round(1-inner/outer, 6)


def measure(day, views, mode):
    if mode == "stretch":
        views = [(k, src, stretch(im, x, y, r), x, y, r) for k, src, im, x, y, r in views]
    az = bearing(views)
    rows = []
    for label, source, image, x, y, r in views:
        outer = exterior(image, x, y, r, az)
        row = dict(date=day, mode=mode, source=source, tank=label, x=round(x, 2), y=round(y, 2),
                   radius=round(r, 2), bearing_deg=az, exterior_px=outer)
        # Scale and elevation only affect gap_m, which we discard.
        for name, func, extra in [("adaptive", adaptive_shadow, ()),
                                  ("fixed", measure_shadow, (115,))]:
            try:
                ans = func(image, x, y, r, 1, 45, az, *extra)
                lines, w = ans["valid_lines"], ans["width_px"]
            except UnresolvedShadow as err:
                lines, w = err.valid_lines, None
            row[name+"_lines"] = lines
            row[name+"_px"] = w
            row[name+"_index"] = index(w, outer)
        rows.append(row)
    for row in rows:
        ratios = [k["exterior_px"]/k["radius"] for k in rows
                  if k["source"] == row["source"] and k["exterior_px"]]
        pooled = float(np.median(ratios)) * row["radius"] if ratios else None
        row["pooled_exterior_px"] = round(pooled, 6) if pooled else None
        row["adaptive_pooled"] = index(row["adaptive_px"], pooled)
        yield row


def satellite():
    for line in (OUT / "sha256.txt").read_text().splitlines():
        digest, name = line.split()
        if hashlib.sha256((OUT.parent / name).read_bytes()).hexdigest() != digest:
            raise ValueError(name)
    views = []
    for rim in records(OUT / "satellite_rims.csv"):
        with Image.open(OUT / rim["frame"]) as im:
            views.append((rim["tank"], rim["frame"], im.convert("L"),
                          *[float(rim[k]) for k in ("x", "y", "radius")]))
    return views


def aerial():
    tanks = records(ROOT / "tanks.csv")
    with np.load(OUT / "naip.npz") as archive:
        for meta in records(OUT / "naip.csv"):
            day, scale = meta["date"], float(meta["metres_per_px"])
            digest = hashlib.sha256()
            views = []
            for tank in sorted(tanks, key=lambda t: t["tank"]):
                label = tank["tank"]
                data = archive[day + "_" + label]
                digest.update(data.tobytes())
                circle = refine(data, float(tank["radius"])*10, scale)
                views.append((label, "NAIP", Image.fromarray(data), *circle))
            if digest.hexdigest() != meta["patches_sha256"]:
                raise ValueError(day)
            yield day, views


def registration():
    """Fit a 2D similarity to the common tank centres, using image y positive down."""
    grid = {r["tank"]: complex(float(r["x"]), float(r["y"])) * 10
            for r in records(ROOT / "tanks.csv")}
    points = {k: complex(x, y) for k, src, _, x, y, _ in satellite()
              if src == "preview1.jpg" and k in grid}
    x, y = np.array(list(points.values())), np.array([grid[k] for k in points])
    scale, shift = np.linalg.lstsq(np.column_stack([x, np.ones(len(y))]), y, rcond=None)[0]
    errors = abs(x*scale + shift - y)
    return len(points), abs(scale), np.sqrt(np.mean(errors**2))


def main():
    rows = []
    for day, views in [*aerial(), (SPACE, satellite())]:
        for mode in ("raw", "stretch"):
            batch = list(measure(day, views, mode))
            counts = [sum(r[k] is not None for r in batch) for k in
                      ("adaptive_px", "fixed_px", "adaptive_index", "adaptive_pooled")]
            print(day, mode, len(batch), "adaptive, fixed, index, pooled", *counts)
            rows.extend(batch)
    print("Satellite registration (centres, m/px, RMS m)", *registration())
    write_csv(OUT / "observations.csv", rows)


if __name__ == "__main__":
    main()
