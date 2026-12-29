"""Rebuild the Durban research sample from original Maxar visual GeoTIFFs."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent / "durban"
HALF = 224


def extract(folder, validation=False):
    import rasterio
    from rasterio.windows import Window

    root = ROOT.parent / "validation" if validation else ROOT
    (root / "crops").mkdir(exist_ok=True)
    with (root / "rims.csv").open() as f:
        rims = list(csv.DictReader(f))
    for key, info in json.loads((root / "scenes.json").read_text()).items():
        path = folder / info["url"].split("/")[-1]
        if validation:
            # A single overpass can have identically named TIFFs in two tiles.
            path = folder / f"{key}.tif"
        else:
            with path.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != info["sha256"]:
                    raise ValueError(f"Unexpected source file: {path}")
        with rasterio.open(path) as ds:
            if ds.res != (info["pixel_m"],) * 2 or ds.crs.to_epsg() != 32736:
                raise ValueError("Unexpected grid")
            for row in rims:
                if row["scene" if validation else "date"] != key:
                    continue
                window = Window(int(row["column"]) - HALF, int(row["row"]) - HALF,
                                2 * HALF, 2 * HALF)
                rgb = ds.read((1, 2, 3), window=window).transpose(1, 2, 0)
                if validation and hashlib.sha256(rgb.tobytes()).hexdigest() != row["rgb_sha256"]:
                    raise ValueError(f"Unexpected RGB values in {key} {row['tank']}")
                Image.fromarray(rgb).save(root / "crops" / f"{key}_{row['tank']}.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--validation", action="store_true", help="Rebuild the five additional tiles")
    args = parser.parse_args()
    extract(args.folder, args.validation)
