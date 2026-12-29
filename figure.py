"""Plot the baseline and exterior measurements along each central transect."""
import csv
import math

from PIL import Image, ImageDraw

from field import HALF, ROOT, SCENES, crop_path, grid_azimuth


def indexed(filename):
    with (ROOT / filename).open() as f:
        return {(r["date"], r["tank"]): r for r in csv.DictReader(f)}


def segment(draw, start, direction, length, colour):
    x, y = start
    dx, dy = direction
    end = (x + dx * length, y + dy * length)
    for c, w in [("#141821", 7), (colour, 3)]:
        draw.line([start, end], c, w)
        for u, v in (start, end):
            draw.line([(u - 7 * dy, v + 7 * dx), (u + 7 * dy, v - 7 * dx)], c, w)


def main():
    rims = indexed("rims.csv")
    data = indexed("exterior.csv")
    inner, outer, muted = "#71f7d6", "#ffbf60", "#c0cad7"
    panel = Image.new("RGB", (1424, 674), "#131c29")
    d = ImageDraw.Draw(panel)
    d.text((24, 17), "Durban   /   Measuring the same tank twice", font_size=32)
    d.text((899, 23), "Inner shadow", inner, font_size=23)
    d.text((1100, 23), "Ground shadow", outer, font_size=23)
    for i, key in enumerate([("2022-04-14", "B09"), ("2022-04-20", "B09"),
                             ("2022-04-14", "B08")]):
        date, tank = key
        row, check, scene = rims[key], data[key], SCENES[date]
        x = 24 + i * 464
        y = 106
        label = f"{tank}    /    {date[-2:]} Apr 2022    /    WorldView-{scene['platform'][-1]}"
        d.text((x, y-36), label, muted, font_size=22)
        with Image.open(crop_path(row)) as im:
            panel.paste(im, (x, y))
        angle = math.radians(grid_azimuth(scene))
        dx, dy = -math.sin(angle), math.cos(angle)
        for j, (field, colour) in enumerate([("inner_px", inner), ("outer_px", outer)]):
            radius = int(row["radius_px"]) * (2*j - 1)
            start = x + HALF + radius * dx, y + HALF + radius * dy
            length = float(check[field])
            segment(d, start, (dx, dy), length, colour)
            d.text((x + j*205, 566), f"{['Inner','Ground'][j]}   {length:g} px",
                   colour, font_size=25)
        d.text((x, 601), f"Visual reading   ~{row['visual_px']} px", muted, font_size=20)
    d.text((24, 642), "Median lengths shown on centre lines.     Imagery © Maxar Technologies 2022   /   CC BY-NC 4.0",
           muted, font_size=17)
    panel.save(ROOT / "comparison.png")


if __name__ == "__main__":
    main()
