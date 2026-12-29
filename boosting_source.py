"""Optional public rebuild of the separate 2026 Cushing archive."""
import argparse
from pathlib import Path

import xlrd

from cushing_source import STOCKS, write_csv
from fusion_source import images, markets
from radar_source import fetch

YEAR = 2026
PLATFORMS = ("SENTINEL-1A", "SENTINEL-1D")


def outcomes(cache, out):
    cache.mkdir(exist_ok=True, parents=True)
    out.mkdir(exist_ok=True, parents=True)
    path = cache / "cushing.xls"
    if not path.exists():
        path.write_bytes(fetch(STOCKS))
    wb = xlrd.open_workbook(file_contents=path.read_bytes())
    sheet = wb.sheet_by_index(1)
    stocks = []
    for i in range(3, sheet.nrows):
        t, bbl = sheet.row_values(i)[:2]
        day = xlrd.xldate_as_datetime(t, wb.datemode).date()
        if day.year == YEAR:
            stocks.append(dict(date=day, thousand_bbl=int(bbl)))
    write_csv(out / "stocks.csv", stocks)
    markets(cache, out, YEAR)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    outcomes(args.cache, args.output)
    images(args.cache, args.output, args.workers, YEAR, PLATFORMS)
