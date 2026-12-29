"""Rebuild public NAIP grayscale patches and the newer EIA extract (optional)."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image
import xlrd

from cushing_images import records
from cushing_source import ROOT, STOCKS, write_csv

OUT = ROOT.parent / 'submetre'
NAIP = "https://planetarycomputer.microsoft.com/api/stac/v1/collections/naip/items/"
ITEMS = ("ok_m_3509603_nw_14_060_20190812_20190926",
         "ok_m_3509603_nw_14_060_20210506",
         "ok_m_3509603_nw_14_030_20230615_20230927",
         "ok_m_3509603_nw_14_060_20250415")


def patches(rgb, scale):
    # All four windows have the same upper left edge in NAD83 / UTM 14N.
    image = Image.fromarray(rgb).convert("L")
    side = round(96 / scale)
    result = {}
    for row in records(ROOT / "tanks.csv"):
        east = 702400 + (float(row["x"]) + .5) * 10
        north = 3980820 - (float(row["y"]) + .5) * 10
        u = round((east - 702979.8) / scale)
        v = round((3980800.2 - north) / scale)
        if min(u, v, image.width-u, image.height-v) < side:
            raise ValueError("Incomplete patch")
        result[row["tank"]] = np.asarray(image.crop((u-side, v-side, u+side, v+side)))
    return result


def save_windows(output, windows):
    rows, arrays = [], {}
    for item, rgb in windows:
        day = item["properties"]["datetime"][:10]
        scale = item["properties"]["gsd"]
        data = patches(rgb, scale)
        digest = hashlib.sha256()
        for key in sorted(data):
            arrays[day + "_" + key] = data[key]
            digest.update(data[key].tobytes())
        rows.append(dict(date=day, metres_per_px=scale, metadata=NAIP + item["id"],
                         patches_sha256=digest.hexdigest()))
    write_csv(output / "naip.csv", sorted(rows, key=lambda r: r["date"]))
    np.savez_compressed(output / "naip.npz", **arrays)


def fetch(url):
    # Use the operating system's curl trust store, including on macOS.
    return subprocess.check_output(["curl", "-fsSL", "--retry", "2",
                                    "--max-time", "90", url])


def download():
    import rasterio
    from rasterio.windows import Window

    token = json.loads(fetch("https://planetarycomputer.microsoft.com/api/sas/v1/token/naip"))["token"]

    def window_for(name):
        item = json.loads(fetch(NAIP + name))
        scale = item["properties"]["gsd"]
        # Bound individual HTTP range requests, not the entire scene download.
        config = dict(GDAL_HTTP_TIMEOUT="60", GDAL_HTTP_MAX_RETRY="2",
                      GDAL_HTTP_RETRY_DELAY="3", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR")
        with rasterio.Env(**config), rasterio.open(item["assets"]["image"]["href"] + "?" + token) as ds:
            r, c = ds.index(702980, 3980800)
            if ds.res != (scale, scale) or not np.allclose(
                    ds.xy(r, c, offset="ul"), [702979.8, 3980800.2], rtol=0, atol=.001):
                raise ValueError("Unexpected source grid")
            window = Window(c, r, round(1980 / scale), round(1320 / scale))
            rgb = ds.read((1, 2, 3), window=window).transpose(1, 2, 0)
            print("Read", name, flush=True)
            return item, rgb

    with ThreadPoolExecutor(max_workers=4) as pool:
        yield from pool.map(window_for, ITEMS)


def save_stocks(output, raw):
    book = xlrd.open_workbook(file_contents=raw)
    sheet = book.sheet_by_index(1)
    rows = []
    for i in range(3, sheet.nrows):
        stamp, barrels = sheet.row_values(i)[:2]
        day = xlrd.xldate_as_datetime(stamp, book.datemode).date()
        if date(2018, 1, 1) <= day <= date(2026, 4, 24):
            rows.append(dict(date=day, thousand_bbl=int(barrels)))
    write_csv(output / "stocks.csv", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    output.mkdir(exist_ok=True, parents=True)
    save_stocks(output, fetch(STOCKS))
    save_windows(output, download())
