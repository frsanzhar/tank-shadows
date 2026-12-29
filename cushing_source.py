"""Optional source rebuild. The ordinary backtest needs no network or Rasterio."""
import argparse
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import xlrd

ROOT = Path(__file__).resolve().parent / "cushing"
SEARCH = "https://earth-search.aws.element84.com/v1/search"
STOCKS = "https://www.eia.gov/dnav/pet/hist_xls/W_EPC0_SAX_YCUOK_MBBLw.xls"


def write_csv(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def cache_file(path, url):
    if not path.exists():
        with urlopen(url, timeout=120) as response:
            raw = response.read()
        path.write_bytes(raw)
    return path


def catalogue(cache):
    days = {}
    for year in range(2019, 2025):
        query = (f"{SEARCH}?collections=sentinel-2-l2a&bbox=-96.793,35.95,-96.792,35.951"
                 f"&datetime={year}-01-01T00:00:00Z/{year}-12-31T23:59:59Z&limit=300")
        page = json.loads(cache_file(cache / f"list{year}.json", query).read_text())
        if page["numberMatched"] != len(page["features"]):
            raise ValueError("Unexpected pagination. Check catalogue before refreshing.")
        for item in page["features"]:
            p = item["properties"]
            acq = datetime.fromisoformat(p["datetime"])
            gen = datetime.fromisoformat(p["s2:generation_time"])
            if "_14SPE_" not in item["id"] or p["eo:cloud_cover"] >= 70:
                continue
            if not 0 <= (gen - acq).total_seconds() <= 72 * 3600:
                continue
            day = acq.date()
            if day not in days or gen < days[day][0]:
                days[day] = (gen, item)
    return [days[d][1] for d in sorted(days)]


def read_window(url, factor):
    import rasterio
    from rasterio.windows import Window

    with rasterio.open(url) as ds:
        if ds.crs.to_epsg() != 32614 or tuple(ds.transform)[:6] != (
                10 * factor, 0, 600000, 0, -10 * factor, 4000020):
            raise ValueError(f"Grid mismatch at {url}")
        return ds.read(1, window=Window(10240//factor, 1920//factor, 256//factor, 128//factor))


def clear_fraction(mask):
    return np.isin(mask, [4, 5, 6, 7]).mean()


def rebuild(cache, output):
    cache.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    rows, arrays = [], {}
    for item in catalogue(cache):
        key = item["id"]
        p, assets = item["properties"], item["assets"]
        red, scl = (assets[k]["href"] for k in ("red", "scl"))
        # Current AWS conversions may already have removed the baseline 04+ offset.
        adjust = (float(p["s2:processing_baseline"]) >= 4
                  and not p.get("earthsearch:boa_offset_applied", False))
        row = dict(id=key, acquired=p["datetime"], generated=p["s2:generation_time"],
                   catalogued=p["created"], elevation=p["view:sun_elevation"],
                   azimuth=p["view:sun_azimuth"], cloud_pct=p["eo:cloud_cover"],
                   subtract_dn=1000 if adjust else 0, clear_fraction=None, status="no_cog",
                   mask_sha256=None, red_sha256=None, red_url=red, mask_url=scl)
        rows.append(row)
        if not all(s.startswith("https:") for s in [red, scl]):
            continue
        file = cache / f"{key}.npz"
        if not file.exists():
            data = dict(mask=read_window(scl, 2))
            if clear_fraction(data["mask"]) >= .80:
                data["red"] = read_window(red, 1)
            np.savez_compressed(file, **data)
        with np.load(file) as data:
            clear = clear_fraction(data["mask"])
            row.update(clear_fraction=clear, status="use" if clear >= .80 else "masked")
            for band in (["mask", "red"] if clear >= .80 else ["mask"]):
                a = data[band]
                dim = (128, 256) if band == "red" else (64, 128)
                if a.shape != dim:
                    raise ValueError(key)
                arrays[f"{key}_{band}"] = a
                row[f"{band}_sha256"] = hashlib.sha256(a.tobytes()).hexdigest()
    np.savez_compressed(output / "windows.npz", **arrays)
    write_csv(output / "scenes.csv", rows)
    book = xlrd.open_workbook(str(cache_file(cache / "cushing.xls", STOCKS)))
    sheet = book.sheet_by_index(1)
    local = []
    for i in range(3, sheet.nrows):
        stamp, barrels = sheet.row_values(i)[:2]
        day = xlrd.xldate_as_datetime(stamp, book.datemode).date()
        if 2018 <= day.year <= 2024:
            local.append(dict(date=day, thousand_bbl=int(barrels)))
    write_csv(output / "stocks.csv", local)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rebuild(args.cache, args.output)
