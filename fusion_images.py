"""Extend the earlier signals one year using the original tank coordinates and algorithms."""
from collections import ChainMap

import numpy as np

import cushing_images as optical
import radar_images as radar
from cushing_images import ROOT, records
from cushing_source import write_csv
from radar_source import RADAR

OUT = ROOT.parent / "fusion"


def extend_radar(tanks, out=OUT, previous=RADAR):
    dest = out / "s1"
    prior = [s for s in records(previous / "scenes.csv")
             if s["platform"] == "SENTINEL-1A" and s["valid"] == "True"]
    scenes = prior[-1:] + records(dest / "scenes.csv")
    with np.load(previous / "windows.npz") as old, np.load(dest / "windows.npz") as new:
        obs, levels = radar.extract(scenes, ChainMap(new, old), tanks)
    pairs = radar.pairs(scenes, levels)
    write_csv(dest / "observations.csv", [r for r in obs if r["id"] != prior[-1]["id"]])
    write_csv(dest / "pairs.csv", pairs)
    print("Radar:", len(levels)-1, "new valid scenes,", len(pairs), "pairs")


def extend_optical(tanks, out=OUT, previous=ROOT):
    dest = out / "s2"
    prior = [s for s in records(previous / "scenes.csv") if s["status"] == "use"]
    used, obs = [], {}
    with np.load(previous / "windows.npz") as old, np.load(dest / "windows.npz") as new:
        archive = ChainMap(new, old)
        for s in prior[-1:] + records(dest / "scenes.csv"):
            if s["status"] == "no_cog":
                continue
            if optical.clear_fraction(optical.checked(archive, s, "mask")) < .8:
                continue
            image = optical.intensity(optical.checked(archive, s, "red"), s)
            obs[s["id"]] = optical.measure_scene(image, s, tanks)
            used.append(s)
    pairs = optical.pairs(used, obs)
    write_csv(dest / "observations.csv", [r for s in used[1:] for r in obs[s["id"]]])
    write_csv(dest / "pairs.csv", pairs)
    print("Optical:", len(used)-1, "new valid scenes,", len(pairs), "pairs,",
          sum(r["adaptive"] is not None for r in pairs), "with five common tanks")


if __name__ == "__main__":
    panel = records(ROOT / "tanks.csv")
    extend_radar(panel)
    extend_optical(panel)
