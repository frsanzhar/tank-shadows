"""Compare two edge estimators on identical RGB crops and fixed annotations."""
import csv
import hashlib
import json
from statistics import mean

import numpy as np
from PIL import Image

from check_shadows import exterior
from demo import render
from field import BASE, HALF, ROOT, grid_azimuth
from tank import UnresolvedShadow, adaptive_shadow, measure_shadow

NEW = ROOT.parent / "validation"
METHODS = ("fixed", "adaptive")


def write_csv(name, rows):
    with (NEW / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def predict(im, geom, method):
    try:
        if method == "fixed":
            return measure_shadow(im, **geom, threshold=BASE)
        return adaptive_shadow(im, **geom)
    except UnresolvedShadow:
        return None


def score(im, label, scene, split):
    r = int(label["radius_px"])
    a = grid_azimuth(scene)
    geom = dict(x=HALF, y=HALF, radius=r, scale=scene["pixel_m"],
                elevation=scene["view:sun_elevation"], azimuth=a)
    y, x = np.ogrid[-HALF:HALF, -HALF:HALF]
    core = np.asarray(im.convert("L"))[x*x + y*y <= (.55 * r)**2]
    q75 = float(np.percentile(core, 75))
    ref = int(label["visual_px"]) if label["visual_px"] else None
    _, outer, mad = exterior(im, r, a)
    if mad is not None and mad > 10:
        outer = None
    row = dict(split=split, scene=label.get("scene") or label["date"], tank=label["tank"],
               group=label["group"], core_q75=q75, dark=q75 < BASE, visual_px=ref,
               outer_px=outer)
    for m in METHODS:
        result = predict(im, geom, m)
        w = result["width_px"] if result else None
        row[m + "_px"] = w
        row[m + "_abs_diff"] = abs(w - ref) if ref is not None and w is not None else None
        row[m + "_check"] = (None if w is None or outer is None
                              else "inner_longer" if w > outer else "ordered")
    return row


def evaluate():
    rows = []
    for split, root in [("development", ROOT), ("new", NEW)]:
        scenes = json.loads((root / "scenes.json").read_text())
        with (root / "rims.csv").open() as f:
            for label in csv.DictReader(f):
                key = label.get("scene") or label["date"]
                path = root / "crops" / f"{key}_{label['tank']}.png"
                with Image.open(path) as im:
                    if im.size != (HALF * 2, HALF * 2) or im.mode != "RGB":
                        raise ValueError(f"Unexpected dimensions or format: {path}")
                    if "rgb_sha256" in label:
                        if hashlib.sha256(im.tobytes()).hexdigest() != label["rgb_sha256"]:
                            raise ValueError(f"RGB mismatch: {path}")
                    rows.append(score(im, label, scenes[key], split))
    return rows


def average(values):
    return round(mean(values), 3) if values else None


def summarise(name, rows):
    candidates = [r for r in rows if r["group"] == "candidate"]
    domes = [r for r in rows if r["group"] == "dome"]
    labelled = [r for r in candidates if r["visual_px"] is not None]
    common = [r for r in labelled if all(r[m+"_px"] is not None for m in METHODS)]
    for m in METHODS:
        hits = [r for r in candidates if r[m+"_px"] is not None]
        diffs = [r[m+"_abs_diff"] for r in labelled if r[m+"_px"] is not None]
        yield dict(sample=name, method=m, candidates=len(candidates), returned=len(hits),
                   domes=len(domes), dome_returns=sum(r[m+"_px"] is not None for r in domes),
                   labelled=len(labelled), labelled_returns=len(diffs),
                   within_10=sum(d <= 10 for d in diffs), mean_abs_px=average(diffs),
                   common=len(common), common_mean_abs_px=average([r[m+"_abs_diff"] for r in common]),
                   ordered=sum(r[m+"_check"] == "ordered" for r in hits),
                   inner_longer=sum(r[m+"_check"] == "inner_longer" for r in hits),
                   inconclusive=sum(r[m+"_check"] is None for r in hits))


def summaries(rows):
    for split in ["development", "new"]:
        subset = [r for r in rows if r["split"] == split]
        yield from summarise(split, subset)
        for dark in [True, False]:
            yield from summarise(split + ("_dark" if dark else "_bright"),
                                 [r for r in subset if r["dark"] == dark])
        if split == "new":
            for key in sorted({r["scene"] for r in subset}):
                yield from summarise(key, [r for r in subset if r["scene"] == key])
            yield from summarise("C", [r for r in subset if r["tank"].startswith("C")])


def synthetic():
    errors = {(k, m): [] for k in ("original", "dim") for m in METHODS}
    for seed in range(5):
        for elevation in (25, 45, 60):
            for azimuth in range(0, 360, 45):
                for fill in (.2, .5, .8):
                    im, geom = render(fill, elevation, azimuth, seed)
                    height = geom.pop("height")
                    geom.pop("threshold")
                    for key, crop in [("original", im), ("dim", im.point(lambda p: p*.32))]:
                        for m in METHODS:
                            result = predict(crop, geom, m)
                            if result:
                                estimate = 1 - result["gap_m"] / height
                                errors[key, m].append(100 * abs(estimate - fill))
    return [dict(sample=k, method=m, attempted=360, returned=len(v), mean_abs_pp=average(v))
            for (k, m), v in errors.items()]


if __name__ == "__main__":
    rows = evaluate()
    write_csv("predictions.csv", rows)
    write_csv("summary.csv", list(summaries(rows)))
    write_csv("synthetic.csv", synthetic())
    print((NEW / "summary.csv").read_text())
    print((NEW / "synthetic.csv").read_text())
