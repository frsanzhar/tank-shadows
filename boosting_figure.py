"""Show the separate effects of changing the learner and adding image inputs."""
from PIL import Image, ImageDraw

from boosting_images import OUT
from cushing_images import records
from fusion_figure import BG, DIM, GOLD, PANEL, TEAL, WHITE


def plot():
    data = {(r["sample"], r["target"], r["reference"]): r
            for r in records(OUT / "scores.csv") if r["scenario"] == "primary"
            and r["period"] == "2026" and r["model"] == r["sample"]+"_both"}
    canvas = Image.new("RGB", (1440, 965), BG)
    d = ImageDraw.Draw(canvas)

    def text(x, y, msg, size=21, color=DIM, anchor="la"):
        d.text((x, y), msg, font_size=size, fill=color, anchor=anchor)

    text(38, 28, "Cushing   /   Did XGBoost improve the forecast in 2026?", 39, WHITE)
    text(40, 92, "Change in mean absolute error for XGBoost with satellite inputs", 25)
    text(995, 94, "Lower error", 22, TEAL)
    text(1170, 94, "Higher error", 22, GOLD)
    d.line((38, 146, 1402, 146), "#435869", width=2)
    text(45, 174, "Forecast target", 23, WHITE)
    columns = [(600, "vs. earlier linear model"), (1135, "vs. inventory-only XGBoost")]
    for centre, label in columns:
        text(centre, 174, label, 23, WHITE, "ma")
    targets = [("current", "Current EIA change"), ("next", "Next EIA change"),
               ("wti", "Next WTI change")]
    for i, (sample, linear, title) in enumerate([
            ("paired", "joint", "Both sensors available"),
            ("all", "combined_policy", "All eligible weeks")]):
        top = 221 + 314*i
        count = data[sample, "wti", linear]["weeks"]
        d.rounded_rectangle((33, top, 1407, top+295), radius=14, fill=PANEL)
        text(52, top+14, f"{title}    /    {count} Fridays", 22, WHITE)
        for j, (key, label) in enumerate(targets):
            y = top + 77 + 78*j
            digits = 3 if key == "wti" else 1
            # Same scale within each outcome type, across both samples and columns.
            limit = 1.5 if key == "wti" else 300
            text(53, y-8, label, 22, WHITE)
            text(53, y+22, "USD per barrel" if key == "wti" else "Thousand barrels", 18)
            for (centre, _), reference in zip(columns, (linear, sample+"_local"), strict=True):
                r = data[sample, key, reference]
                value, lo, hi = [float(r[k]) for k in ("delta_mae", "lower", "upper")]
                tint = TEAL if value < 0 else GOLD
                d.line((centre-213, y, centre+213, y), "#3d5366", 2)
                d.line((centre, y-15, centre, y+15), DIM, 2)
                a, b, dot = [centre+213*v/limit for v in (lo, hi, value)]
                d.line((a, y, b, y), tint, 4)
                for x in (a, b):
                    d.line((x, y-6, x, y+6), tint, 2)
                d.ellipse((dot-8, y-8, dot+8, y+8), fill=tint, outline=BG, width=2)
                text(centre-48, y+17, f"{value:+.{digits}f}", 21, tint, "ra")
                text(centre-28, y+18, f"[{lo:+.{digits}f}, {hi:+.{digits}f}]", 20)
    text(40, 863, "Each dot shows the error difference. The short vertical line marks zero. Bars show 95% paired bootstrap intervals.", 21)
    text(40, 905, "The linear comparison uses joint regression above and the earlier fallback rule below. Small samples limit precision.", 21)
    canvas.save(OUT / "comparison.png")


if __name__ == "__main__":
    plot()
