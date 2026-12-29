"""Optional rebuild of public, terrain-corrected Sentinel-1 VV windows over Cushing."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.parse import urlencode

import numpy as np

from cushing_source import ROOT, write_csv

RADAR = ROOT.parent / "radar"
API = "https://planetarycomputer.microsoft.com/api"
SEARCH = API + "/stac/v1/search"
ACCESS = API + "/sas/v1/token/sentinel-1-rtc"
LEFT, TOP, WIDTH, HEIGHT = 702400, 3980820, 256, 128


def fetch(url, *args):
    # Keep transient signed URLs out of command lines and archived outputs.
    run = subprocess.run(["curl", "-fsS", "--retry", "3", "--max-time", "90",
                          *args, "--config", "-"], input=f'url = "{url}"\n'.encode(),
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if run.returncode:
        raise OSError(f"curl exited with {run.returncode} for {url.split('?')[0]}")
    return run.stdout


def catalogue(cache):
    scenes = []
    for year in range(2019, 2025):
        path = cache / f"rtc{year}.json"
        if not path.exists():
            params = dict(collections="sentinel-1-rtc", bbox="-96.793,35.95,-96.792,35.951",
                          datetime=f"{year}-01-01T00:00:00Z/{year}-12-31T23:59:59Z", limit=500)
            path.write_bytes(fetch(SEARCH + "?" + urlencode(params)))
        page = json.loads(path.read_bytes())
        if any(link["rel"] == "next" for link in page["links"]):
            raise ValueError("Catalogue pagination changed")
        for f in page["features"]:
            p = f["properties"]
            if (p["sat:relative_orbit"] == 34 and p["sat:orbit_state"] == "ascending"
                    and p["sar:instrument_mode"] == "IW" and "vv" in f["assets"]
                    and p["platform"] in ("SENTINEL-1A", "SENTINEL-1B")):
                scenes.append(f)
    if len(scenes) != len({f["id"] for f in scenes}):
        raise ValueError("Duplicate product ID")
    return sorted(scenes, key=lambda s: s["properties"]["datetime"])


def download(f, token, path):
    import rasterio
    from rasterio.windows import Window

    url = f["assets"]["vv"]["href"].split("?")[0] + "?" + token
    headers = dict(line.split(": ", 1) for line in fetch(url, "--head").decode().lower()
                   .splitlines() if ": " in line)
    config = dict(GDAL_HTTP_TIMEOUT="60", GDAL_HTTP_MAX_RETRY="2",
                  GDAL_HTTP_RETRY_DELAY="3", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR")
    try:
        with rasterio.Env(**config), rasterio.open(url) as ds:
            r, c = ds.index(LEFT, TOP)
            if (ds.crs.to_epsg() != 32614 or ds.xy(r, c, offset="ul") != (LEFT, TOP)
                    or ds.res != (10, 10) or ds.transform.e != -10):
                raise ValueError("Unexpected grid")
            data = ds.read(1, window=Window(c, r, WIDTH, HEIGHT))
            grid = tuple(ds.transform)
    except Exception:
        raise RuntimeError("Check source raster or access for " + f["id"]) from None
    np.savez_compressed(path, data=data, grid=grid, created=headers["x-ms-creation-time"],
                        modified=headers["last-modified"])


def digest(data):
    return hashlib.sha256(data.astype("<f4", copy=False).tobytes()).hexdigest()


def assemble(features, cache, output):
    output.mkdir(exist_ok=True, parents=True)
    arrays, rows = {}, []
    for f in features:
        key, p = f["id"], f["properties"]
        with np.load(cache / "vv" / (key+".npz")) as file:
            data, grid = file["data"], file["grid"].tolist()
            created, modified = (parsedate_to_datetime(str(file[k])).isoformat()
                                 for k in ("created", "modified"))
        if (grid[:2] != [10, 0] or grid[3:5] != [0, -10] or
                (LEFT-grid[2]) % 10 or (grid[5]-TOP) % 10 or
                data.shape != (HEIGHT, WIDTH) or data.dtype != np.float32):
            raise ValueError("Unexpected window " + key)
        valid = bool(np.isfinite(data).all() and (data > 0).all())
        arrays[key] = data
        rows.append(dict(id=key, acquired=p["datetime"], end=p["end_datetime"],
                         platform=p["platform"], orbit=p["sat:relative_orbit"],
                         direction=p["sat:orbit_state"], created=created, modified=modified,
                         column=int((LEFT-grid[2])/10), row=int((grid[5]-TOP)/10),
                         stac_grid_matches=grid[:6] == p["proj:transform"][:6],
                         valid=valid, sha256=digest(data),
                         vv_url=f["assets"]["vv"]["href"].split("?")[0]))
    write_csv(output / "scenes.csv", rows)
    np.savez_compressed(output / "windows.npz", **arrays)


def rebuild(cache, output, workers):
    (cache / "vv").mkdir(exist_ok=True, parents=True)
    items = catalogue(cache)
    token = json.loads(fetch(ACCESS))["token"]

    def get(f):
        path = cache / "vv" / (f["id"] + ".npz")
        if not path.exists():
            download(f, token, path)
            print(f["id"], flush=True)

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(get, items))
    assemble(items, cache, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    rebuild(args.cache, args.output, args.workers)
