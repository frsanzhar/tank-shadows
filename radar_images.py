"""Construct Sentinel-1 signals from radar pixels and coordinates only."""
from datetime import datetime
from itertools import pairwise

import numpy as np

from cushing_images import records
from cushing_source import ROOT, write_csv
from radar_source import RADAR, digest

BEARING = 79
SHIFTS = np.linspace(-1, 3, 17)


def sampling_grid(tanks):
    """Sample the two arcs. Columns increase eastward and rows southward."""
    x, y, radius = (np.array([float(r[k]) for r in tanks])[:, None, None, None]
                    for k in ("x", "y", "radius"))
    theta = np.deg2rad(BEARING)
    dx, dy = np.sin(theta), -np.cos(theta)
    across = radius * np.linspace(-.5, .5, 9)[:, None]
    half = np.sqrt(radius**2 - across**2)
    # Increasing shift is toward the sensor for both arcs.
    along = np.array([-1, 1])[:, None, None] * half - SHIFTS
    return x + along*dx - across*dy, y + along*dy + across*dx


def sample(data, grid):
    u, v = grid
    x, y = np.floor(u).astype(int), np.floor(v).astype(int)
    if min(x.min(), y.min()) < 0 or x.max()+1 >= data.shape[1] or y.max()+1 >= data.shape[0]:
        raise ValueError("Arc outside the image")
    a, b = u-x, v-y
    return ((1-b)*((1-a)*data[y, x] + a*data[y, x+1])
            + b*((1-a)*data[y+1, x] + a*data[y+1, x+1]))


def measure(data, grid):
    power = sample(data, grid)
    totals = power.sum(axis=(2, 3))
    if not np.isfinite(totals).all() or (totals <= 0).any():
        raise ValueError("Missing power")
    near, far = ((power * SHIFTS).sum(axis=(2, 3))/totals).T
    ratio = 10*np.log10(totals[:, 1]/totals[:, 0])
    return near, far, ratio


def extract(scenes, archive, tanks):
    grid = sampling_grid(tanks)
    observations, levels = [], {}
    for scene in scenes:
        key = scene["id"]
        data = archive[key]
        if data.shape != (128, 256) or digest(data) != scene["sha256"]:
            raise ValueError("Invalid radar window " + key)
        if scene["valid"] != "True" or not np.isfinite(data).all() or (data <= 0).any():
            continue
        near, far, ratio = measure(data, grid)
        levels[key] = np.column_stack([far-near, ratio])
        for i, tank in enumerate(tanks):
            observations.append(dict(id=key, tank=tank["tank"], near_px=round(near[i], 8),
                                     far_px=round(far[i], 8), offset_px=round(far[i]-near[i], 8),
                                     contrast_db=round(ratio[i], 8)))
    return observations, levels


def pairs(scenes, levels):
    groups = {}
    for s in scenes:
        if s["id"] in levels:
            k = s["platform"], s["orbit"], s["direction"]
            groups.setdefault(k, []).append(s)
    rows = []
    for (platform, orbit, _), group in groups.items():
        for earlier, later in pairwise(sorted(group, key=lambda s: s["end"])):
            a, b = earlier["id"], later["id"]
            t1, t2 = [datetime.fromisoformat(s["end"]) for s in (earlier, later)]
            if not 0 < (t2.date()-t1.date()).days <= 30:
                continue
            timestamp = max(datetime.fromisoformat(s[k]) for s in [earlier, later]
                            for k in ("created", "modified"))
            if levels[a].shape != levels[b].shape:
                raise ValueError("Panel changed")
            offset, intensity = (levels[b]-levels[a]).mean(axis=0)
            rows.append(dict(platform=platform, orbit=orbit, earlier=a, later=b,
                             start=t1.isoformat(), end=t2.isoformat(),
                             days=(t2.date()-t1.date()).days, archive=timestamp.isoformat(),
                             tanks=len(levels[a]), offset=round(offset, 9),
                             contrast=round(intensity, 9)))
    return sorted(rows, key=lambda r: r["end"])


def main():
    scenes = records(RADAR / "scenes.csv")
    with np.load(RADAR / "windows.npz") as data:
        observations, levels = extract(scenes, data, records(ROOT / "tanks.csv"))
    changes = pairs(scenes, levels)
    print(len(levels), "valid windows,", len(observations), "tank views,", len(changes), "pairs")
    write_csv(RADAR / "observations.csv", observations)
    write_csv(RADAR / "pairs.csv", changes)


if __name__ == "__main__":
    main()
