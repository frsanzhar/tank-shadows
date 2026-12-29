"""Rebuild the Durban research sample from original Maxar visual GeoTIFFs."""
import csv
import hashlib
import json
from pathlib import Path
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parent / "durban"
HALF = 224


def extract(folder):
    import rasterio
    from rasterio.windows import Window

    (ROOT / "crops").mkdir(exist_ok=True)
    with (ROOT / "rims.csv").open() as f:
        rims = list(csv.DictReader(f))
    for date, info in json.loads((ROOT / "scenes.json").read_text()).items():
        path = folder / info["url"].split("/")[-1]
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != info["sha256"]:
                raise ValueError(f"Unexpected source file: {path}")
        with rasterio.open(path) as ds:
            if ds.res != (info["pixel_m"],) * 2 or ds.crs.to_epsg() != 32736:
                raise ValueError("Unexpected grid")
            for row in rims:
                if row["date"] != date:
                    continue
                window = Window(int(row["column"]) - HALF, int(row["row"]) - HALF,
                                2 * HALF, 2 * HALF)
                rgb = ds.read((1, 2, 3), window=window).transpose(1, 2, 0)
                Image.fromarray(rgb).save(ROOT / "crops" / f"{date}_{row['tank']}.png")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python extract.py DIRECTORY_WITH_ORIGINAL_TIFFS")
    extract(Path(sys.argv[1]))
