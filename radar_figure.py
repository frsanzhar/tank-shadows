"""Plot a fixed geographic window, inventory diagnostic and paired test errors."""
from datetime import date

import numpy as np
from PIL import Image, ImageDraw

from cushing_images import records
from radar_source import RADAR, ROOT

BG, MUTED, GRID = "#101d2b", "#c0d0dd", "#3a5265"
CYAN, GOLD = "#61e2c7", "#ffb764"


def plot():
    chart = Image.new("RGB", (1320, 950), BG)
    d = ImageDraw.Draw(chart)

    def label(x, y, value, size=20, color=MUTED):
        d.text((x, y), value, fill=color, font_size=size)

    label(32, 17, "Cushing, Oklahoma    /    Can radar improve the weekly forecast?", 34, "white")
    scenes = records(RADAR / "scenes.csv")
    data = [r for r in records(RADAR / "inventory_check.csv")
            if r["platform"] == "SENTINEL-1A" and r["last_friday"] >= "2022-01-01"]
    scene = next(s for s in scenes if s["id"] == data[0]["later"])
    label(32, 83, "Sentinel-1A   /   " + date.fromisoformat(scene["end"][:10]).strftime("%d %b %Y"),
          24, "white")
    with np.load(RADAR / "windows.npz") as archive:
        crop = archive[scene["id"]][10:80, 137:207]
    db = 10*np.log10(crop)
    view = Image.fromarray(np.clip((db+18)*255/38, 0, 255).astype("uint8"))
    chart.paste(view.resize((420, 420), Image.Resampling.NEAREST), (32, 128))
    for t in records(ROOT / "tanks.csv"):
        if t["tank"].startswith("B"):
            x = 32 + (float(t["x"])-137+.5)*6
            y = 128 + (float(t["y"])-10+.5)*6
            r = float(t["radius"])*6
            d.ellipse((x-r, y-r, x+r, y+r), outline=GOLD, width=2)
    label(32, 558, "Group B   /   16 mapped tanks in a 700 m square", 18, GOLD)
    label(32, 586, "VV intensity, display range -18 to +20 dB", 18)

    label(501, 83, "Between passes   /   Cushing inventory change", 24, "white")
    x = np.array([float(r["offset"]) for r in data])
    y = np.array([int(r["change_kbbl"])/1000 for r in data])
    label(501, 122, f"Nearest EIA Fridays, million barrels     /     {len(x)} pairs     /     r = {np.corrcoef(x,y)[0,1]:+.3f}")
    xlim = np.ceil(abs(x).max()*10)/10
    ylim = np.ceil(abs(y).max())
    for sign in (-1, 0, 1):
        py = 350-165*sign
        px = 910+350*sign
        color = "#7895a8" if not sign else GRID
        d.line((560, py, 1260, py), color, 2)
        d.line((px, 185, px, 515), color, 2)
        label(503, py-12, f"{ylim*sign:g}", 18)
        label(px-16, 528, f"{xlim*sign:.1f}", 18)
    for u, v in zip(x, y):
        px, py = 910+350*u/xlim, 350-165*v/ylim
        d.ellipse((px-5, py-5, px+5, py+5), fill=CYAN, outline=BG)
    label(699, 572, "Change in mean relative radar offset (pixels)", 20)
    d.line((32, 630, 1288, 630), GRID, 2)

    label(32, 651, "Forecast error with radar   /   Change in MAE relative to the model with local inventories",
          26, "white")
    scores = [r for r in records(RADAR / "scores.csv") if r["scenario"] == "primary"]
    targets = [("Current inventory", "current_local_radar", "thousand bbl"),
               ("Next inventory", "next_local_radar", "thousand bbl"),
               ("Next WTI price change", "us_local_radar", "USD/bbl")]
    for i, (name, model, units) in enumerate(targets):
        row = next(r for r in scores if r["model"] == model and r["reference"].endswith("local"))
        left = 34+i*431
        value = float(row["delta_mae"])
        amt = 3 if i == 2 else 1
        label(left, 711, f"{name}   /   {row['weeks']} weeks", 21, "white")
        label(left, 748, f"{value:+.{amt}f} {units}", 31, CYAN if value < 0 else GOLD)
        label(left, 800, f"95% interval   [{float(row['lower']):+.{amt}f}, {float(row['upper']):+.{amt}f}]", 20)
    label(32, 857, "Negative values mean lower error. The intervals use paired blocks of four scored observations.", 20)
    label(32, 900, "Contains modified Copernicus Sentinel data (2022). Terrain correction by Catalyst. EIA stocks and WTI spot prices, 2022-24.", 18)
    chart.save(RADAR / "comparison.png")


if __name__ == "__main__":
    plot()
