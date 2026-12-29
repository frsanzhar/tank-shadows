"""Extract Cushing image proxies without reading inventories or prices."""
import csv
from datetime import datetime, timedelta
import hashlib
import math
from statistics import median

import numpy as np
from PIL import Image

from cushing_source import ROOT, clear_fraction, write_csv
from tank import UnresolvedShadow, adaptive_shadow

ZOOM = 8
GRID_CONVERGENCE = 1.33


def records(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def checked(archive, row, band):
    data = archive[row["id"] + "_" + band]
    if hashlib.sha256(data.tobytes()).hexdigest() != row[band + "_sha256"]:
        raise ValueError("Corrupt source window for " + row["id"])
    return data


def intensity(raw, row):
    red = np.maximum(0, raw.astype(float) - int(row["subtract_dn"]))
    return Image.fromarray(np.rint(red * .0255).clip(0, 255).astype(np.uint8))


def halves(gray, x, y, r, azimuth):
    """Native-pixel contrast of the two halves of a disk, no edge localisation."""
    y0, x0 = int(y) - 5, int(x) - 5
    a = gray[y0:y0+12, x0:x0+12]
    dy, dx = np.ogrid[y0:y0+12, x0:x0+12]
    inside = (dx-x)**2 + (dy-y)**2 <= (.85*r)**2
    angle = math.radians(azimuth)
    sunward = (dx-x)*math.sin(angle) - (dy-y)*math.cos(angle) >= 0
    near = a[inside & sunward].mean()
    far = a[inside & ~sunward].mean()
    return (near - far) / (near + far + 1)


def measure_scene(im, scene, tanks):
    az = float(scene["azimuth"]) - GRID_CONVERGENCE
    el = float(scene["elevation"])
    gray = np.asarray(im)
    enlarged = im.resize((im.width * ZOOM, im.height * ZOOM), Image.Resampling.BILINEAR)
    result = []
    for t in tanks:
        x, y, r = (float(t[k]) for k in ["x", "y", "radius"])
        # Test the published input guard on real data rather than changing it.
        try:
            adaptive_shadow(im, x, y, r, 10, el, az)
        except ValueError as exc:
            if r >= 15 or str(exc) != "Check sun elevation, dimensions and radius":
                raise
        else:
            raise ValueError("Unexpected native resolution acceptance")
        u, v = ((p+.5)*ZOOM-.5 for p in (x, y))
        left, top = int(u)-40, int(v)-40
        crop = enlarged.crop((left, top, left+82, top+82))
        gap = None
        try:
            est = adaptive_shadow(crop, u-left, v-top, r*ZOOM, 10/ZOOM, el, az)
            gap = round(est["gap_m"], 6)
        except UnresolvedShadow:
            pass
        result.append(dict(id=scene["id"], tank=t["tank"], native="undersized",
                           interpolated_gap_m=gap, contrast=round(halves(gray, x, y, r, az), 8)))
    return result


def pairs(scenes, observations):
    results = []
    for first, second in zip(scenes, scenes[1:]):
        a, b = first["id"], second["id"]
        dt = datetime.fromisoformat
        lag = (dt(second["acquired"]).date() - dt(first["acquired"]).date()).days
        if not 0 < lag <= 30:
            continue
        old = observations[a]
        new = observations[b]
        diffs, changes = [], []
        for x, y in zip(old, new, strict=True):
            if x["tank"] != y["tank"]:
                raise ValueError("Mismatched tanks")
            if x["interpolated_gap_m"] is not None and y["interpolated_gap_m"] is not None:
                diffs.append(x["interpolated_gap_m"] - y["interpolated_gap_m"])
            changes.append(y["contrast"] - x["contrast"])
        ready = max(dt(first["generated"]), dt(second["generated"])) + timedelta(hours=48)
        results.append(dict(earlier=a, later=b, days=lag, ready=ready.isoformat(),
                            catalogued=max(dt(first["catalogued"]), dt(second["catalogued"])).isoformat(),
                            matched=len(diffs), adaptive=round(median(diffs), 6) if len(diffs)>=5 else None,
                            contrast=round(median(changes), 8)))
    return results


def main():
    tanks = records(ROOT / "tanks.csv")
    used, obs = [], {}
    with np.load(ROOT / "windows.npz") as archive:
        for scene in records(ROOT / "scenes.csv"):
            if scene["status"] == "no_cog":
                continue
            if clear_fraction(checked(archive, scene, "mask")) < .80:
                continue
            im = intensity(checked(archive, scene, "red"), scene)
            obs[scene["id"]] = measure_scene(im, scene, tanks)
            used.append(scene)
    rows = [r for group in obs.values() for r in group]
    write_csv(ROOT / "observations.csv", rows)
    signals = pairs(used, obs)
    write_csv(ROOT / "pairs.csv", signals)
    print(len(used), "scenes,", len(rows), "tank observations,",
          sum(r["interpolated_gap_m"] is not None for r in rows), "interpolated returns,",
          len(signals), "scene pairs,", sum(r["adaptive"] is not None for r in signals),
          "adaptive pairs")


if __name__ == "__main__":
    main()
