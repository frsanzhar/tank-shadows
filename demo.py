"""Synthetic optical experiment. No satellite observations."""
import json
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from tank import measure


def render(fill, elevation=35, azimuth=90, seed=42):
    meta = dict(x=120, y=120, radius=100, scale=0.3, height=18,
                elevation=elevation, azimuth=azimuth, threshold=115)
    y, x = np.mgrid[-120:121, -120:121]
    d = 18 * (1 - fill) / math.tan(math.radians(elevation)) / 0.3
    a = math.radians(azimuth)
    lit = (x + d * math.sin(a))**2 + (y - d * math.cos(a))**2 <= 100**2
    level = np.where(x*x + y*y <= 100**2, np.where(lit, 180, 50), 27)
    raw = level + np.random.default_rng(seed).normal(0, 14, level.shape)
    return Image.fromarray(raw.clip(0, 255).astype('uint8')).filter(ImageFilter.GaussianBlur(1)), meta


if __name__ == "__main__":
    panel = Image.new("RGB", (723, 285), "#181818")
    draw = ImageDraw.Draw(panel)
    for i, fill in enumerate([0.2, 0.5, 0.8]):
        im, meta = render(fill)
        result = measure(im, **meta)
        left = i * 241
        panel.paste(im, (left, 0))
        draw.line((left + 220, 120, left + 220 - result['width_px'], 120), '#ffb34a', 3)
        draw.text((left + 15, 249), f"True {fill:.0%}   Measured {result['fill']:.1%}", size=16)
        if i == 1:
            im.save('crop.png')
            with open('crop.json', 'w') as f:
                json.dump(meta, f, indent=2)
    panel.save('experiment.png')
    errors = []
    for seed in range(5):
        for elevation in (25, 45, 60):
            for azimuth in range(0, 360, 45):
                for fill in (.2, .5, .8):
                    im, meta = render(fill, elevation, azimuth, seed)
                    errors.append(abs(measure(im, **meta)['fill'] - fill))
    print(len(errors), 'cases, mean/max absolute error (pp)', np.mean(errors)*100, max(errors)*100)
