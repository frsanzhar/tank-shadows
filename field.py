"""Run the original edge rule on the archived WorldView crops."""
import csv
import json
from statistics import mean, median

from PIL import Image

from extract import HALF, ROOT
from tank import measure_shadow, UnresolvedShadow

BASE = 115
THRESHOLDS = (65, 90, BASE, 140, 165)
SCENES = json.loads((ROOT / "scenes.json").read_text())


def grid_azimuth(scene):
    return scene["view:sun_azimuth"] - scene["grid_convergence_deg"]


def crop_path(row):
    return ROOT / "crops" / f"{row['date']}_{row['tank']}.png"


def predict(im, row, threshold):
    scene = SCENES[row["date"]]
    result = dict(date=row["date"], tank=row["tank"], group=row["group"],
                  threshold=threshold, visual_px=row["visual_px"])
    try:
        m = measure_shadow(im, HALF, HALF, int(row["radius_px"]), scene["pixel_m"],
                           scene["view:sun_elevation"], grid_azimuth(scene), threshold)
    except UnresolvedShadow as exc:
        return dict(**result, status="unresolved", valid_lines=exc.valid_lines,
                    width_px=None, mad_px=None, apparent_gap_m=None, abs_diff_px=None)
    diff = abs(m["width_px"] - float(row["visual_px"])) if row["visual_px"] else None
    return dict(**result, status="returned", valid_lines=m["valid_lines"],
                width_px=m["width_px"], mad_px=m["mad_px"],
                apparent_gap_m=round(m["gap_m"], 3), abs_diff_px=diff)


def run():
    rows = []
    with (ROOT / "rims.csv").open() as f:
        for row in csv.DictReader(f):
            with Image.open(crop_path(row)) as im:
                if im.size != (HALF * 2, HALF * 2):
                    raise ValueError(f"Unexpected image dimensions for {row['tank']}")
                for threshold in THRESHOLDS:
                    rows.append(predict(im, row, threshold))
    return rows


def summary(rows):
    candidates = [r for r in rows if r["group"] == "candidate"]
    hits = [r for r in candidates if r["status"] == "returned"]
    errors = [r["abs_diff_px"] for r in hits if r["abs_diff_px"] is not None]
    pairs = set.intersection(*({r["tank"] for r in hits if r["date"] == d}
                               for d in SCENES))
    return dict(threshold=rows[0]["threshold"], returned=len(hits),
                candidates=len(candidates), paired=len(pairs),
                dome_returns=sum(r["group"] == "dome" and r["status"] == "returned"
                                 for r in rows),
                visual_returns=len(errors),
                mean_abs_diff_px=round(mean(errors), 2) if errors else None,
                median_abs_diff_px=median(errors) if errors else None,
                max_abs_diff_px=max(errors, default=None))


def save(name, rows):
    with (ROOT / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    rows = run()
    save("measurements.csv", [r for r in rows if r["threshold"] == BASE])
    save("sweep.csv", rows)
    stats = [summary([r for r in rows if r["threshold"] == t]) for t in THRESHOLDS]
    save("summary.csv", stats)
    for row in stats:
        print(row)
