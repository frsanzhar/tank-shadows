"""Display estimated and visually read widths on the same measurement axis."""
import csv
import json
import math

from PIL import Image, ImageDraw

from compare import NEW, HALF, grid_azimuth
from figure import segment


def indexed(name):
    with (NEW / name).open() as f:
        return {(r["scene"], r["tank"]): r for r in csv.DictReader(f)}


def plot():
    scenes = json.loads((NEW / "scenes.json").read_text())
    labels = indexed("rims.csv")
    scores = indexed("predictions.csv")
    canvas = Image.new("RGB", (1280, 624), "#111b28")
    d = ImageDraw.Draw(canvas)
    teal, orange, gray = "#63f0d4", "#ffaf70", "#becbd7"
    d.text((24, 20), "Dark roofs   /   Where does the shadow end?", font_size=32)
    for i, (key, tank) in enumerate([("2022-04-21_WV03_2", "A01"),
                                     ("2022-04-14_WV03_1", "C04"),
                                     ("2022-04-20_GE01_2", "A02")]):
        obs = scores[key, tank]
        radius = int(labels[key, tank]["radius_px"])
        x, y = 24 + i * 416, 108
        sensor = "GeoEye-1" if "GE01" in key else "WorldView-3"
        d.text((x, 72), f"{tank}    /    {key[8:10]} Apr 2022    /    {sensor}",
               gray, font_size=22)
        with Image.open(NEW / "crops" / f"{key}_{tank}.png") as im:
            # 400-pixel viewport, 1.4 display pixels per source pixel.
            h = 200 / 1.4
            tile = im.resize((400, 400), Image.Resampling.BICUBIC,
                             box=(HALF-h, HALF-h, HALF+h, HALF+h))
            canvas.paste(tile, (x, y))
        a = math.radians(grid_azimuth(scenes[key]))
        dx, dy = -math.sin(a), math.cos(a)
        sx, sy = x + 200 - 1.4*radius*dx, y + 200 - 1.4*radius*dy
        for m, shift, colour in [("fixed", -7, orange), ("adaptive", 7, teal)]:
            value = obs[m+"_px"]
            if value:
                segment(d, (sx - shift*dy, sy + shift*dx), (dx, dy), float(value)*1.4, colour)
            text = f"{float(value):g} px" if value else "no edge"
            d.text((x + (0 if m == "fixed" else 187), 518),
                   f"{m.capitalize()}   {text}", colour, font_size=22)
        ref = int(obs["visual_px"])
        cx, cy = sx + 1.4*ref*dx, sy + 1.4*ref*dy
        d.ellipse((cx-5, cy-5, cx+5, cy+5), fill="white", outline="black", width=2)
        d.text((x, 552), f"Visual reference   ~{ref} px", font_size=20)
    d.text((24, 594), "White dot = centreline reading.    Lines offset for clarity.    Imagery © Maxar Technologies 2022   /   CC BY-NC 4.0",
           gray, font_size=16)
    canvas.save(NEW / "edges.png")


if __name__ == "__main__":
    plot()
