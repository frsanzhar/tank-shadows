"""Draw a native-pixel image comparison and the paired absolute loss by week."""
from datetime import date
from PIL import Image, ImageDraw
import numpy as np

from cushing_images import ROOT, checked, records


def plot():
    scenes = records(ROOT / "scenes.csv")
    bg, muted, cyan, gold = "#111e2d", "#c1cdda", "#61e2c7", "#ffb764"
    panel = Image.new("RGB", (1344, 894), bg)
    draw = ImageDraw.Draw(panel)
    draw.text((24, 16), "Cushing, Oklahoma    /    The same tanks at 10 m per pixel", font_size=32)
    with np.load(ROOT / "windows.npz") as data:
        for i, d in enumerate(["2019-12-06", "2021-07-13", "2024-12-04"]):
            row = next(r for r in scenes if r["acquired"].startswith(d))
            red = checked(data, row, "red")[10:74, 140:212].astype(float)
            stretch = np.clip((red-int(row["subtract_dn"])) * .037, 0, 255).astype("uint8")
            view = Image.fromarray(stretch).resize((432, 384), Image.Resampling.NEAREST)
            left = 12 + i * 444
            panel.paste(view, (left, 66))
            draw.text((left+8, 460), date.fromisoformat(d).strftime("%d %b %Y"), muted, font_size=23)
    draw.text((24, 510), "Change in absolute WTI forecast error   /   USD per barrel", font_size=29)
    series = [row for row in records(ROOT / "forecasts.csv")
              if row["feature"] == "adaptive" and row["strict_catalog"] == "False"]
    def error(row, k):
        return abs(float(row[k]) - float(row["actual_change"]))
    delta = [error(r, "inventory_plus_signal")-error(r, "inventory")
             if r["inventory_plus_signal"] else None for r in series]
    span = max(abs(v) for v in delta if v is not None)
    for y, label in [(578, f"+{span:.2f}"), (670, "0"), (762, f"-{span:.2f}")]:
        draw.line((104, y, 1316, y), fill="#46576a")
        draw.text((22, y-10), label, muted, font_size=19)
    years = set()
    for j, (r, v) in enumerate(zip(series, delta)):
        x = 109 + j*1200/(len(series)-1)
        year = r["origin"][:4]
        if year not in years:
            draw.text((x, 769), year, muted, font_size=20)
            years.add(year)
        if v is not None:
            dy = 92 * v / span
            draw.line((x, 670, x, 670-dy), cyan if v < 0 else gold, 6)
            draw.ellipse((x-3, 667-dy, x+3, 673-dy), cyan if v < 0 else gold)
    draw.text((24, 807), "Lower error with image signal", cyan, font_size=21)
    draw.text((371, 807), "Higher error", gold, font_size=21)
    draw.text((558, 807), "Blank slots = no paired forecast. One slot per eligible Friday.", muted,
              font_size=21)
    draw.text((24, 855), "Contains modified Copernicus Sentinel data (2019, 2021, 2024). Red band, identical display stretch. Baseline: US inventories.",
              muted, font_size=17)
    panel.save(ROOT / "comparison.png")


if __name__ == "__main__":
    plot()
