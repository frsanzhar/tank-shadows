"""Cushing measurement checks and a separate weekly EIA/Sentinel-2 experiment."""
from datetime import date, timedelta
from itertools import pairwise
from statistics import median

import numpy as np

from cushing_backtest import TEST, WEEK, interval, select
from cushing_images import records
from cushing_source import ROOT, write_csv
from submetre_source import OUT


def nearest(day):
    return day + timedelta(days=(4-day.weekday()+3) % 7 - 3)


def calendar(rows):
    """Check the time gate before fitting anything. Ignore repeat views and variants."""
    result = []
    for panel in ("satellite", "aerial", "combined"):
        dates = sorted({date.fromisoformat(r["date"]) for r in rows
                        if panel == "combined" or (panel == "aerial") == (r["source"] == "NAIP")})
        gaps = [(b-a).days for a, b in pairwise(dates)]
        result.append(dict(panel=panel, dates=len(dates), pairs=len(gaps),
                           minimum_gap_days=min(gaps, default=None),
                           within_30_days=sum(d <= 30 for d in gaps)))
    return result


def changes(rows, stocks):
    for mode in ("raw", "stretch"):
        dates = {}
        for r in rows:
            if r["mode"] == mode:
                dates.setdefault(date.fromisoformat(r["date"]), {})[r["tank"]] = r
        for a, b in pairwise(sorted(dates)):
            fa, fb = nearest(a), nearest(b)
            start, end = dates[a], dates[b]
            for key in ("adaptive_index", "adaptive_pooled", "fixed_index"):
                common = sorted(k for k in start.keys() & end.keys()
                                if all(group[k][key] not in (None, "") for group in (start, end)))
                moves = [float(end[k][key]) - float(start[k][key]) for k in common]
                delta = stocks[fb] - stocks[fa]
                change = round(median(moves)*100, 4) if moves else None
                yield dict(mode=mode, index=key, earlier=a, later=b, gap_days=(b-a).days,
                           earlier_friday=fa, later_friday=fb, earlier_kbbl=stocks[fa],
                           later_kbbl=stocks[fb], change_kbbl=delta,
                           both_week_earlier_kbbl=stocks[fb-WEEK] - stocks[fa-WEEK],
                           both_week_later_kbbl=stocks[fb+WEEK] - stocks[fa+WEEK],
                           matched=len(moves), rising=sum(v > 0 for v in moves),
                           falling=sum(v < 0 for v in moves),
                           five_matches=len(moves) >= 5, index_change_pp=change,
                           same_direction=(change*delta > 0 if change and delta else None),
                           tanks=" ".join(common))


def weekly(weeks, pairs, stocks, lag_weeks=2):
    """Fit incremental WTI corrections and nowcast the origin Friday's local change."""
    if lag_weeks < 1:
        raise ValueError("Cushing input must precede the forecast origin")
    history = []
    for week in weeks:
        t = date.fromisoformat(week["origin"])
        if t.year < 2019:
            continue
        pair = select(pairs, t, "adaptive")
        if pair is None:
            continue
        prior = t - lag_weeks*WEEK
        local = stocks[prior] - stocks[prior-WEEK]
        signal = float(pair["adaptive"])
        us, price = float(week["inventory"]), float(week["actual_change"])
        observed = stocks[t] - stocks[t-WEEK]
        train = [values for origin, values in history if origin + WEEK < t]
        if t >= TEST and len(train) >= 10:
            lag, img, error, inventory = np.asarray(train).T
            x = np.column_stack([lag, img])
            today = np.array([local, signal])

            def predict(columns, target, intercept=False):
                design, point = x[:, columns], today[columns]
                if intercept:
                    design = np.column_stack([np.ones(len(train)), design])
                    point = np.r_[1., point]
                return float(point @ np.linalg.lstsq(design, target, rcond=None)[0])

            yield dict(origin=t, prior_weeks=len(train), lag_end=prior, lag_kbbl=local,
                       sentinel=signal, wti_actual=price, us=us,
                       us_image=us+predict([1], error),
                       us_local=us+predict([0], error),
                       us_local_image=us+predict([0, 1], error),
                       stocks_actual=observed, no_change=0,
                       local=predict([0], inventory, True),
                       local_image=predict([0, 1], inventory, True))
        history.append((t, (local, signal, price-us, observed)))


def score(rows):
    """Compare paired errors in target units. Negative delta means lower MAE."""
    for target, models, ref in [
            ("wti_actual", ["us", "us_image", "us_local", "us_local_image"], "us"),
            ("wti_actual", ["us_local_image"], "us_local"),
            ("stocks_actual", ["no_change", "local", "local_image"], "no_change"),
            ("stocks_actual", ["local_image"], "local")]:
        y = np.array([r[target] for r in rows])
        baseline = abs(y - [r[ref] for r in rows])
        for model in models:
            error = y - [r[model] for r in rows]
            diff = abs(error) - baseline
            lo, hi = interval(diff)
            yield dict(target=target, weeks=len(rows), model=model, reference=ref,
                       mae=round(abs(error).mean(), 5), rmse=round(np.sqrt((error**2).mean()), 5),
                       delta_mae=round(diff.mean(), 5), lower=round(lo, 5), upper=round(hi, 5),
                       wins=int((diff < 0).sum()))


def main():
    rows = records(OUT / "observations.csv")
    stocks = {date.fromisoformat(r["date"]): int(r["thousand_bbl"])
              for r in records(OUT / "stocks.csv")}
    write_csv(OUT / "calendar.csv", calendar(rows))
    write_csv(OUT / "changes.csv", list(changes(rows, stocks)))
    prior = records(ROOT.parent / "forecasts.csv")
    forecasts = list(weekly(prior, records(ROOT / "pairs.csv"), stocks))
    write_csv(OUT / "weekly.csv", forecasts)
    write_csv(OUT / "scores.csv", list(score(forecasts)))


if __name__ == "__main__":
    main()
