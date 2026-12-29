"""Optional public-source rebuild of one extension year per cache. Defaults to 2025."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date, datetime, timedelta
import hashlib
from io import StringIO
import json
from pathlib import Path

import numpy as np
import xlrd

from benchmark import PRICE, STOCKS
from cushing_source import SEARCH, clear_fraction, read_window, write_csv
from radar_source import ACCESS, SEARCH as RADAR_SEARCH, assemble, download, fetch

YEAR = 2025


def catalogue(collection, url, cache, year=YEAR):
    path = cache / (collection + ".json")
    if not path.exists():
        path.write_bytes(fetch(f"{url}?collections={collection}&bbox=-96.793,35.95,-96.792,35.951"
                               f"&datetime={year}-01-01T00:00:00Z/{year}-12-31T23:59:59Z&limit=300"))
    page = json.loads(path.read_bytes())
    if any(datetime.fromisoformat(item["properties"]["datetime"]).year != year
           for item in page["features"]):
        raise ValueError("Use a separate cache for each extension year")
    # Earth Search may supply a next link even when every match was returned.
    matched = page.get("numberMatched")
    more = any(link["rel"] == "next" for link in page["links"])
    if ((matched is None and more) or
            (matched is not None and matched != len(page["features"]))):
        raise ValueError("Incomplete catalogue")
    return sorted(page["features"], key=lambda f: f["properties"]["datetime"])


def radar_items(cache, year=YEAR, platforms=("SENTINEL-1A",)):
    for item in catalogue("sentinel-1-rtc", RADAR_SEARCH, cache, year):
        p = item["properties"]
        p["platform"] = p["platform"].upper()
        if (p["platform"] in platforms and p["sat:relative_orbit"] == 34
                and p["sat:orbit_state"] == "ascending" and p["sar:instrument_mode"] == "IW"
                and "vv" in item["assets"]):
            yield item


def optical_items(cache, year=YEAR):
    days = {}
    for item in catalogue("sentinel-2-l2a", SEARCH, cache, year):
        p = item["properties"]
        acquired = datetime.fromisoformat(p["datetime"])
        gen = datetime.fromisoformat(p["s2:generation_time"])
        if ("_14SPE_" not in item["id"] or p["eo:cloud_cover"] >= 70 or
                not timedelta(0) <= gen-acquired <= timedelta(hours=72)):
            continue
        d = acquired.date()
        if d not in days or gen < days[d][0]:
            days[d] = gen, item
    return [days[d][1] for d in sorted(days)]


def optical(item, cache):
    import rasterio

    key = item["id"]
    p = item["properties"]
    red, scl = [item["assets"][band]["href"] for band in ("red", "scl")]
    adjust = float(p["s2:processing_baseline"]) >= 4 and not p["earthsearch:boa_offset_applied"]
    row = dict(id=key, acquired=p["datetime"], generated=p["s2:generation_time"],
               catalogued=p["created"], elevation=p["view:sun_elevation"],
               azimuth=p["view:sun_azimuth"], cloud_pct=p["eo:cloud_cover"],
               subtract_dn=1000 if adjust else 0, clear_fraction=None, status="no_cog",
               mask_sha256=None, red_sha256=None, red_url=red, mask_url=scl)
    if not all(url.startswith("https:") for url in [red, scl]):
        return row, {}
    path = cache / (key+".npz")
    if not path.exists():
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="120",
                          GDAL_HTTP_MAX_RETRY="2", GDAL_HTTP_RETRY_DELAY="3"):
            data = {"mask": read_window(scl, 2)}
            if clear_fraction(data["mask"]) >= .80:
                data["red"] = read_window(red, 1)
        np.savez_compressed(path, **data)
    with np.load(path) as archive:
        clear = clear_fraction(archive["mask"])
        row.update(clear_fraction=clear, status="use" if clear >= .80 else "masked")
        arrays = {}
        for band in (["mask", "red"] if clear >= .80 else ["mask"]):
            data = archive[band]
            row[band+"_sha256"] = hashlib.sha256(data.tobytes()).hexdigest()
            arrays[key+"_"+band] = data
    return row, arrays


def images(cache, out, workers, year=YEAR, platforms=("SENTINEL-1A",)):
    (cache / "vv").mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    radar, visible = list(radar_items(cache, year, platforms)), optical_items(cache, year)
    print("Selected", len(radar), "radar and", len(visible), "optical products", flush=True)
    token = json.loads(fetch(ACCESS))["token"] if any(
        not (cache / "vv" / (f["id"]+".npz")).exists() for f in radar) else None

    def get(item):
        if item["id"].startswith("S1"):
            path = cache / "vv" / (item["id"]+".npz")
            if not path.exists():
                download(item, token, path)
            result = None
        else:
            result = optical(item, cache)
        print("Ready", item["id"], flush=True)
        return result

    rows, arrays = [], {}
    with ThreadPoolExecutor(workers) as pool:
        for result in pool.map(get, radar+visible):
            if result:
                row, data = result
                rows.append(row)
                arrays.update(data)
    assemble(radar, cache, out / "s1")
    (out / "s2").mkdir(exist_ok=True)
    write_csv(out / "s2/scenes.csv", rows)
    np.savez_compressed(out / "s2/windows.npz", **arrays)


def markets(cache, out, year=YEAR):
    """Reproduce the exact-Friday filters. Preserve earlier vintages."""
    def raw(name, url):
        path = cache / name
        if not path.exists():
            path.write_bytes(fetch(url))
        return path.read_bytes()

    wb = xlrd.open_workbook(file_contents=raw("us.xls", STOCKS))
    sheet = wb.sheet_by_index(1)
    levels = {}
    for i in range(3, sheet.nrows):
        t, value = sheet.row_values(i)[:2]
        levels[xlrd.xldate_as_datetime(t, wb.datemode).date()] = float(value)
    values = csv.reader(StringIO(raw("wti.csv", PRICE).decode()))
    next(values)
    wti = {date.fromisoformat(t): float(v) for t, v in values if v not in ("", ".")}
    week = timedelta(days=7)
    rows = []
    for t in sorted(wti):
        if t.year != year or t.weekday() != 4 or (t+week).year != year:
            continue
        if t+week in wti and t-2*week in levels and t-3*week in levels:
            change = (levels[t-2*week]-levels[t-3*week])/1000
            rows.append(dict(origin=t, stock_change_million_bbl=change, wti=wti[t],
                             next_wti=wti[t+week]))
    write_csv(out / "weekly.csv", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    images(args.cache, args.output, args.workers)
    markets(args.cache, args.output)
