"""Walk-forward comparison of image signals and frozen national inventory forecasts."""
from datetime import date, datetime, timedelta, timezone

import numpy as np

from cushing_images import records
from cushing_source import ROOT, write_csv

WEEK = timedelta(days=7)
TEST = date(2022, 1, 1)
MODELS = ("no_change", "mean", "inventory", "signal_only", "inventory_plus_signal")


def select(pairs, origin, feature, strict=False):
    cutoff = datetime.combine(origin, datetime.min.time(), tzinfo=timezone.utc)
    eligible = [p for p in pairs if p[feature] not in (None, "")
                and cutoff - WEEK <= datetime.fromisoformat(p["ready"]) < cutoff
                and (not strict or datetime.fromisoformat(p["catalogued"]) < cutoff)]
    return max(eligible, key=lambda p: p["later"][10:18], default=None)


def fit(train, signal):
    x, y, baseline = np.array(train, dtype=float).T
    beta = np.linalg.lstsq(np.column_stack([np.ones(len(x)), x]), y, rcond=None)[0]
    # Only one incremental coefficient. A zero signal leaves the benchmark unchanged.
    slope = np.linalg.lstsq(x[:, None], y-baseline, rcond=None)[0][0]
    return beta[0] + signal * beta[1], signal * slope


def forecast(weeks, pairs, feature, strict=False):
    history, results = [], []
    for week in weeks:
        origin = date.fromisoformat(week["origin"])
        if origin.year < 2019:
            continue
        pair = select(pairs, origin, feature, strict)
        # At 00:00 UTC the price for this Friday has not yet been observed.
        train = [values for t, values in history if t + WEEK < origin]
        signal = float(pair[feature]) if pair else None
        baseline = float(week["inventory"])
        raw = adjusted = None
        if signal is not None and len(train) >= 10:
            raw, correction = fit(train, signal)
            adjusted = baseline + correction
        if origin >= TEST:
            results.append(dict(origin=origin, feature=feature, strict_catalog=strict,
                                earlier=pair["earlier"] if pair else None,
                                later=pair["later"] if pair else None,
                                signal=signal, prior_weeks=len(train),
                                actual_change=float(week["actual_change"]),
                                no_change=float(week["no_change"]), mean=float(week["mean"]),
                                inventory=baseline, signal_only=raw,
                                inventory_plus_signal=adjusted,
                                fallback=baseline if adjusted is None else adjusted))
        if signal is not None:
            history.append((origin, (signal, float(week["actual_change"]), baseline)))
    return results


def interval(difference):
    """Percentile interval for the paired mean absolute loss difference."""
    n = len(difference)
    starts = np.random.default_rng(42).integers(n, size=(5000, (n+3)//4))
    ix = ((starts[:, :, None] + np.arange(4)) % n).reshape(5000, -1)[:, :n]
    return np.quantile(difference[ix].mean(axis=1), [.025, .975])


def metrics(rows, sample, models):
    if not rows:
        return []
    y = np.array([r["actual_change"] for r in rows])
    ref = np.abs(y - [r["inventory"] for r in rows])
    stats = []
    for model in models:
        error = y - [r[model] for r in rows]
        diff = np.abs(error) - ref
        low, high = interval(diff)
        stats.append(dict(feature=rows[0]["feature"], strict_catalog=rows[0]["strict_catalog"],
                          sample=sample, model=model, weeks=len(y),
                          mae=round(np.abs(error).mean(), 5), rmse=round(np.sqrt((error**2).mean()), 5),
                          delta_mae=round(diff.mean(), 5), lo=round(low, 5), hi=round(high, 5)))
    return stats


def diagnostics(prices, stocks, scenes):
    # The nearest Friday stock levels are only used for retrospective validation.
    def nearest(key):
        d = date.fromisoformat(scenes[key]["acquired"][:10])
        return d + timedelta(days=(4 - d.weekday() + 3) % 7 - 3)
    rows = []
    for r in prices:
        if r["strict_catalog"] or r["signal"] is None:
            continue
        a, b = nearest(r["earlier"]), nearest(r["later"])
        if a == b or a not in stocks or b not in stocks:
            continue
        rows.append(dict(feature=r["feature"], origin=r["origin"], earlier_friday=a,
                         later_friday=b, signal=r["signal"], change_kbbl=stocks[b]-stocks[a]))
    return rows


def main():
    weeks = records(ROOT.parent / "forecasts.csv")
    pairs = records(ROOT / "pairs.csv")
    results, scores = [], []
    for feature in ("adaptive", "contrast"):
        for strict in (False, True):
            rows = forecast(weeks, pairs, feature, strict)
            results.extend(rows)
            matched = [r for r in rows if r["signal_only"] is not None]
            scores.extend(metrics(matched, "paired", MODELS))
            scores.extend(metrics(rows, "all", ("inventory", "fallback")))
            print(feature, "strict" if strict else "generation", len(matched), "of", len(rows))
    write_csv(ROOT / "forecasts.csv", results)
    write_csv(ROOT / "scores.csv", scores)
    stocks = {date.fromisoformat(r["date"]): int(r["thousand_bbl"])
              for r in records(ROOT / "stocks.csv")}
    scenes = {r["id"]: r for r in records(ROOT / "scenes.csv")}
    diag = diagnostics(results, stocks, scenes)
    write_csv(ROOT / "inventory_check.csv", diag)
    for feature in ("adaptive", "contrast"):
        samples = [(r["signal"], r["change_kbbl"]) for r in diag if r["feature"] == feature]
        if len(samples) > 1:
            print(feature, "stock change correlation", len(samples),
                  np.corrcoef(np.array(samples).T)[0, 1])


if __name__ == "__main__":
    main()
