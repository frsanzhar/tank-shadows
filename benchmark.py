"""Run from the repository root. Use --refresh to rebuild weekly.csv."""
import csv
from datetime import date, timedelta
import sys
from urllib.request import urlopen

import numpy as np
import xlrd

STOCKS = 'https://www.eia.gov/dnav/pet/hist_xls/WCESTUS1w.xls'
PRICE = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILWTICO'


def prepare(book, prices):
    wb = xlrd.open_workbook(file_contents=book)
    sheet = wb.sheet_by_index(1)
    stocks = {}
    for i in range(3, sheet.nrows):
        t, value = sheet.row_values(i)[:2]
        stocks[xlrd.xldate_as_datetime(t, wb.datemode).date()] = float(value)
    wti = {date.fromisoformat(t): float(v) for t, v in
           list(csv.reader(prices.decode().splitlines()))[1:] if v not in ('', '.')}
    week = timedelta(days=7)
    with open('weekly.csv', 'w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(['origin', 'stock_change_million_bbl', 'wti', 'next_wti'])
        for t in sorted(wti):
            if t.weekday() != 4 or not 2000 <= t.year <= 2024 or (t + week).year > 2024:
                continue
            if t + week in wti and t - 2*week in stocks and t - 3*week in stocks:
                change = stocks[t - 2*week] - stocks[t - 3*week]
                out.writerow([t, change / 1000, wti[t], wti[t + week]])


def evaluate():
    rows = np.genfromtxt('weekly.csv', delimiter=',', skip_header=1, dtype=str)
    x, p, future = rows[:, 1:].astype(float).T
    y = future - p
    design = np.column_stack([np.ones(len(x)), x])
    start = np.searchsorted(rows[:, 0], '2015-01-01')
    predictions = []
    for i in range(start, len(y)):
        beta = np.linalg.lstsq(design[:i], y[:i], rcond=None)[0]
        predictions.append([0, y[:i].mean(), design[i] @ beta])
    errors = y[start:, None] - predictions
    print(start, len(errors), rows[start, 0], rows[-1, 0])
    for name, e in zip(['No change', 'Mean', 'Inventory'], errors.T):
        print(name, 'MAE', np.abs(e).mean(), 'RMSE', np.sqrt(np.mean(e**2)))
    np.savetxt('forecasts.csv', np.column_stack([rows[start:, 0], y[start:].round(6),
               np.round(predictions, 6)]), fmt='%s', delimiter=',',
               header='origin,actual_change,no_change,mean,inventory', comments='')


if __name__ == '__main__':
    if '--refresh' in sys.argv:
        prepare(urlopen(STOCKS, timeout=60).read(), urlopen(PRICE, timeout=60).read())
    evaluate()
