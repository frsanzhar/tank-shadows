"""Show satellite coverage and paired error changes, with physical units per target."""
from PIL import Image, ImageDraw

from cushing_images import records
from fusion_images import OUT

BG, PANEL, WHITE, DIM = "#101d2b", "#162838", "#f3f7fb", "#b8cbdb"
TEAL, GOLD = "#66e2c4", "#ffb968"
COLORS = {"both": TEAL, "radar": "#679ed9", "optical": "#c4a6ed", "neither": "#42576a"}


def plot():
    canvas = Image.new("RGB", (1360, 946), BG)
    d = ImageDraw.Draw(canvas)

    def text(x, y, msg, size=21, color=DIM):
        d.text((x, y), msg, font_size=size, fill=color)

    days = [r for r in records(OUT/"calendar.csv") if r["scenario"] == "primary"]
    text(34, 22, "Cushing    /    When did both satellites have a fresh signal?", 37, WHITE)
    for i, (key, title) in enumerate([("both", "Both sensors"), ("radar", "Radar only"),
                                      ("optical", "Optical only"), ("neither", "Neither")]):
        left = 37 + i*218
        d.rounded_rectangle((left, 92, left+18, 110), 3, fill=COLORS[key])
        text(left+29, 88, title, 21)
    text(1077, 88, "Both / eligible Fridays", 21)
    for i, year in enumerate(["2022", "2023", "2024", "2025"]):
        rows = [r for r in days if r["origin"].startswith(year)]
        y = 148 + i*40
        text(36, y-2, year, 22, WHITE)
        for j, row in enumerate(rows):
            x = 121+j*18
            d.rounded_rectangle((x, y, x+14, y+23), 2, fill=COLORS[row["available"]])
        n = sum(r["available"] == "both" for r in rows)
        text(1137, y-2, f"{n} / {len(rows)}", 22, TEAL)
    text(36, 317, "Each block is one eligible Friday, ordered within the year. Signals expire after seven days.", 20)
    d.line((34, 365, 1326, 365), fill="#445767", width=2)
    text(34, 387, "Change in mean absolute error after adding both sensors", 31, WHITE)
    text(35, 438, "Target", 19)
    text(347, 438, "Period", 19)
    text(512, 438, "Lower error", 19, TEAL)
    text(868, 438, "Higher error", 19, GOLD)
    text(1038, 438, "Change and 95% interval", 19)
    scores = [r for r in records(OUT/"scores.csv") if r["model"] == "joint"
              and r["reference"] == "matched_inventory" and r["scenario"] == "primary"]
    for i, (key, title, units, decimals) in enumerate([
            ("current", "Current EIA change", "thousand barrels", 1),
            ("next", "Next EIA change", "thousand barrels", 1),
            ("wti", "Next WTI change", "USD per barrel", 3)]):
        y = 481+i*116
        d.rounded_rectangle((30, y, 1330, y+106), 9, fill=PANEL)
        text(49, y+21, title, 24, WHITE)
        text(49, y+59, units, 19)
        group = [r for r in scores if r["target"] == key]
        scale = 215/max(abs(float(r[k])) for r in group for k in ("lower", "upper"))
        d.line((745, y+5, 745, y+101), "#95aabc", width=2)
        for j, row in enumerate(group):
            line = y + 31 + j*45
            value, lo, hi = [float(row[k]) for k in ("delta_mae", "lower", "upper")]
            tint = TEAL if value < 0 else GOLD
            text(347, line-12, row["period"], 20)
            left, right, centre = [745 + p*scale for p in (lo, hi, value)]
            d.line((left, line, right, line), tint, width=3)
            for x in (left, right):
                d.line((x, line-6, x, line+6), tint, width=2)
            d.ellipse((centre-7, line-7, centre+7, line+7), fill=tint, outline=BG, width=2)
            text(1034, line-12, f"{value:+.{decimals}f}", 20, tint)
            text(1116, line-12, f"[{lo:+.{decimals}f}, {hi:+.{decimals}f}]", 19)
    text(36, 851, "The vertical line marks zero. Each target has its own scale. Both models use the same training and test Fridays.", 20)
    text(36, 892, "Paired block bootstrap. Only 36 joint weeks in 2022-24 and 9 in 2025. Small samples limit precision.", 20)
    canvas.save(OUT / "comparison.png")


if __name__ == "__main__":
    plot()
