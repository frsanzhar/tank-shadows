"""Show all common stretch-index returns in the only mixed-platform interval."""
import math

import numpy as np
from PIL import Image, ImageDraw

from cushing_images import records
from submetre_source import OUT

TEAL, GOLD, TEXT = "#4cffe1", "#ffb859", "#c6d5e1"


def annotate(source, row, size):
    x, y, r, az = (float(row[k]) for k in ("x", "y", "radius", "bearing_deg"))
    dx, dy = -math.sin(math.radians(az)), math.cos(math.radians(az))
    span = 4.2*r
    left = max(0, min(x-span/2, source.width-span))
    top = max(0, min(y-span/2, source.height-span))
    box = (left, top, left+span, top+span)
    view = source.convert("RGB").resize((size, size), Image.Resampling.BICUBIC, box=box)
    draw = ImageDraw.Draw(view)
    for sign, key, color in [(-1, "adaptive_px", TEAL), (1, "exterior_px", GOLD)]:
        p, q = sign*r, sign*r + float(row[key])
        points = [((x+.5-left+t*dx)*size/span, (y+.5-top+t*dy)*size/span) for t in (p, q)]
        draw.line(points, "#101927", width=8)
        draw.line(points, color, width=4)
        for u, v in points:
            draw.ellipse((u-4, v-4, u+4, v+4), fill=color, outline="#101927")
    return view


def plot():
    pair = next(p for p in records(OUT / "changes.csv") if p["mode"] == "stretch"
                and p["index"] == "adaptive_index" and p["later"] == "2026-04-20")
    obs = {(r["date"], r["tank"]): r for r in records(OUT / "observations.csv")
           if r["mode"] == "stretch"}
    chart = Image.new("RGB", (1280, 952), "#111e2d")
    draw = ImageDraw.Draw(chart)
    draw.text((26, 15), "Cushing    /    Four tanks with paired shadow readings", font_size=35)
    draw.text((27, 67), "Inner edge", TEAL, font_size=23)
    draw.text((165, 67), "Exterior edge", GOLD, font_size=23)
    draw.text((335, 67), "Widths in pixels. Index = 1 - inner / exterior. Each crop scaled to its rim.", TEXT,
              font_size=22)
    with np.load(OUT / "naip.npz") as aerial, Image.open(OUT / "preview1.jpg") as space:
        for i, (key, title) in enumerate([("earlier", "USDA NAIP   /   15 April 2025   /   Aircraft"),
                                          ("later", "SpaceEye-T   /   20 April 2026   /   Satellite preview")]):
            day = pair[key]
            top = 115 + i*390
            draw.text((26, top), title, font_size=26)
            for j, tank in enumerate(pair["tanks"].split()):
                left = 28 + j*312
                row = obs[day, tank]
                source = Image.fromarray(aerial[day + "_" + tank]) if not i else space
                chart.paste(annotate(source, row, 286), (left, top+42))
                inner, outer, ratio = [float(row[k]) for k in
                                       ("adaptive_px", "exterior_px", "adaptive_index")]
                draw.text((left+2, top+337), f"{tank}      {inner:g} / {outer:g}      {ratio:.1%}",
                          TEXT, font_size=23)
    draw.text((26, 905), "USDA NAIP 2025  |  SpaceEye-T © 2026 Satrec Initiative, distributed by SI Imaging Services, CC BY 4.0. Cropped and annotated.",
              TEXT, font_size=18)
    chart.save(OUT / "comparison.png")


if __name__ == "__main__":
    plot()
