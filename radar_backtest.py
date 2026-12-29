"""Chronological inventory and WTI tests for the recorded Sentinel-1 protocols."""
from datetime import date, datetime, timedelta, timezone

import numpy as np

from cushing_backtest import TEST, WEEK, interval
from cushing_images import records
from cushing_source import ROOT, write_csv
from radar_source import RADAR
from submetre_eval import nearest, weekly as optical_weekly, score as optical_score
from submetre_source import OUT

SCENARIOS = {
    "primary": {},
    "intensity": {"feature": "contrast"},
    "both_platforms": {"both": True},
    "delay_96h": {"hours": 96},
    "archive_check": {"archive": True},
}
TARGETS = ("current", "next", "wti")


def national(rows, weeks):
    """Recreate the national OLS with outcomes ending strictly before Friday."""
    dates = [date.fromisoformat(r["origin"]) for r in rows]
    x = np.array([[1., float(r["stock_change_million_bbl"])] for r in rows])
    y = np.array([float(r["next_wti"])-float(r["wti"]) for r in rows])
    lookup = {d: i for i, d in enumerate(dates)}
    result = []
    for w in weeks:
        t = date.fromisoformat(w["origin"])
        i = lookup[t]
        n = i
        while n and dates[n-1] + WEEK >= t:
            n -= 1
        beta = np.linalg.lstsq(x[:n], y[:n], rcond=None)[0]
        if abs(y[i]-float(w["actual_change"])) > 1e-5:
            raise ValueError("WTI target mismatch")
        result.append(dict(w, inventory=round(float(x[i] @ beta), 6),
                           last_price_outcome=dates[n-1]+WEEK,
                           archived_last_outcome=dates[i-1]+WEEK))
    return result


def select(pairs, origin, hours=48, both=False, archive=False):
    cutoff = datetime.combine(origin, datetime.min.time(), tzinfo=timezone.utc)
    eligible = []
    for row in pairs:
        if not both and row["platform"] != "SENTINEL-1A":
            continue
        ready = datetime.fromisoformat(row["end"]) + timedelta(hours=hours)
        if not cutoff-WEEK <= ready < cutoff:
            continue
        if archive and datetime.fromisoformat(row["archive"]) >= cutoff:
            continue
        eligible.append(row)
    return max(eligible, key=lambda r: r["end"], default=None)


def fit(history, t, target, local, radar):
    # A local target dated Friday d is assumed available at d + 14 days.
    # The forward target ends a week later. Price outcomes must end before t.
    lag = 3 if target == "next" else 2
    train = [r for r in history if r["origin"] + lag*WEEK <= t]
    if len(train) < 10:
        return None
    x = np.array([[r["lag_kbbl"], r["signal"]] for r in train])
    point = np.array([local, radar])
    y = np.array([r[target] for r in train])

    def predict(cols, outcome, intercept=True):
        design = x[:, cols]
        z = point[cols]
        if intercept:
            design = np.column_stack([np.ones(len(train)), design])
            z = np.r_[1., z]
        return float(z @ np.linalg.lstsq(design, outcome, rcond=None)[0])

    pred = {target+"_train": len(train), target+"_radar": predict([1], y)}
    if target == "wti":
        for ref in ("us", "archived"):
            errors = y - [r[ref] for r in train]
            for suffix, cols in [("local", [0]), ("radar", [1]), ("local_radar", [0, 1])]:
                pred[ref+"_"+suffix] = predict(cols, errors, False)
    else:
        pred[target+"_local"] = predict([0], y)
        pred[target+"_local_radar"] = predict([0, 1], y)
    return pred


def forecast(weeks, pairs, stocks, scenario):
    config = SCENARIOS[scenario].copy()
    feature = config.pop("feature", "offset")
    history = []
    for week in weeks:
        t = date.fromisoformat(week["origin"])
        if t.year < 2019:
            continue
        pair = select(pairs, t, **config)
        if not pair:
            continue
        signal = float(pair[feature])
        lag = stocks[t-2*WEEK] - stocks[t-3*WEEK]
        row = dict(scenario=scenario, origin=t, earlier=pair["earlier"], later=pair["later"],
                   feature=feature, signal=signal, lag_kbbl=lag, last_us_outcome=week["last_price_outcome"],
                   current=stocks[t]-stocks[t-WEEK], next=stocks[t+WEEK]-stocks[t],
                   wti=float(week["actual_change"]), zero=0., us=float(week["inventory"]),
                   archived=float(week["archived"]))
        if t >= TEST:
            for target in TARGETS:
                pred = fit(history, t, target, lag, signal)
                if pred is not None:
                    row.update(pred)
            for ref in ("us", "archived"):
                for suffix in ("local", "radar", "local_radar"):
                    key = ref+"_"+suffix
                    if key in row:
                        row[key] += row[ref]
            yield row
        history.append(row)


def paired(rows, target, model, ref):
    rows = [r for r in rows if model in r and ref in r]
    if not rows:
        return None
    y = np.array([r[target] for r in rows])
    err = y - [r[model] for r in rows]
    base = abs(y - [r[ref] for r in rows])
    diff = abs(err)-base
    lo, hi = interval(diff)
    return dict(scenario=rows[0]["scenario"], target=target, model=model, reference=ref,
                weeks=len(rows), mae=round(abs(err).mean(), 5),
                rmse=round(np.sqrt((err**2).mean()), 5), ref_mae=round(base.mean(), 5),
                delta_mae=round(diff.mean(), 5), lower=round(lo, 5), upper=round(hi, 5),
                wins=int((diff < 0).sum()))


def scores(rows):
    for target in ("current", "next"):
        group = [r for r in rows if target+"_train" in r]
        for model in ("zero", target+"_radar", target+"_local", target+"_local_radar"):
            yield paired(group, target, model, target+"_local")
    group = [r for r in rows if "wti_train" in r]
    for model in ("zero", "wti_radar", "us", "us_radar", "us_local", "us_local_radar"):
        yield paired(group, "wti", model, "us_local")
    for ref in ("us", "archived"):
        if ref == "archived":
            yield paired(group, "wti", ref+"_local_radar", ref+"_local")
        yield paired(group, "wti", ref+"_radar", ref)
        yield paired(group, "wti", ref+"_local_radar", ref)


def overlap(primary, optical, original):
    prior = {r["origin"]: r for r in optical}
    published = {r["origin"]: r for r in original}
    for r in primary:
        t = r["origin"]
        if t not in prior or "wti_train" not in r or "current_train" not in r:
            continue
        o, old = prior[t], published[t.isoformat()]
        if (r["wti"] != o["wti_actual"] or r["current"] != o["stocks_actual"]
                or r["us"] != o["us"] or r["archived"] != float(old["us"])):
            raise ValueError("Incompatible benchmark rows")
        yield dict(scenario="overlap", origin=t, current=r["current"], wti=r["wti"],
                   us=r["us"], archived=r["archived"], s1_current=r["current_local_radar"],
                   s2_current=o["local_image"], s1_wti=r["us_local_radar"],
                   s2_wti=o["us_local_image"], s1_archived=r["archived_local_radar"],
                   s2_archived=float(old["us_local_image"]), s1_us=r["us_radar"],
                   s2_us=o["us_image"])


def diagnostics(pairs, stocks):
    for pair in pairs:
        a, b = [nearest(date.fromisoformat(pair[k][:10])) for k in ("start", "end")]
        if b <= a:
            continue
        yield dict(earlier=pair["earlier"], later=pair["later"], platform=pair["platform"],
                   first_friday=a, last_friday=b, offset=pair["offset"],
                   contrast=pair["contrast"], change_kbbl=stocks[b]-stocks[a])


def correlations(diag, primary):
    """Descriptive checks separate changes between passes from weekly targets."""
    def summary(period, target, feature, rows, x, y):
        a, b = np.array([(float(r[x]), float(r[y])) for r in rows]).T
        return dict(period=period, target=target, feature=feature, count=len(a),
                    pearson=round(float(np.corrcoef(a, b)[0, 1]), 6),
                    same_sign=int((a*b > 0).sum()))

    sample = [r for r in diag if r["last_friday"] >= TEST and r["platform"] == "SENTINEL-1A"]
    for key in ("offset", "contrast"):
        yield summary("2022-24", "between_passes", key, sample, key, "change_kbbl")
        for year in sorted({r["last_friday"].year for r in sample}):
            group = [r for r in sample if r["last_friday"].year == year]
            yield summary(year, "between_passes", key, group, key, "change_kbbl")
    for target in TARGETS:
        yield summary("2022-24", target, "offset", primary, "signal", target)


def main():
    weeks = records(ROOT.parent / "forecasts.csv")
    adjusted = national(records(ROOT.parent / "weekly.csv"), weeks)
    for r, archived in zip(adjusted, weeks):
        r["archived"] = float(archived["inventory"])
    stocks = {date.fromisoformat(r["date"]): int(r["thousand_bbl"])
              for r in records(OUT / "stocks.csv")}
    pairs = records(RADAR / "pairs.csv")
    rows, results = [], []
    for case in SCENARIOS:
        run = list(forecast(adjusted, pairs, stocks, case))
        rows.extend(run)
        results.extend(s for s in scores(run) if s is not None)
    primary = [r for r in rows if r["scenario"] == "primary"]
    optical = list(optical_weekly(adjusted, records(ROOT / "pairs.csv"), stocks))
    common = list(overlap(primary, optical, records(OUT / "weekly.csv")))
    for target, field in [("current", "current"), ("wti", "wti"), ("wti", "archived"),
                          ("wti", "us")]:
        results.append(paired(common, target, "s1_"+field, "s2_"+field))
    diag = list(diagnostics(pairs, stocks))
    summary = list(correlations(diag, primary))
    print(len(primary), "primary weeks,", len(common), "matched optical weeks")
    print(summary[0])
    # Shorter training histories can leave some output columns blank.
    rows.sort(key=lambda r: (list(SCENARIOS).index(r["scenario"]), r["origin"]))
    fields = dict.fromkeys(k for r in rows for k in r)
    write_csv(RADAR / "forecasts.csv", [fields | r for r in rows])
    write_csv(RADAR / "inventory_check.csv", diag)
    write_csv(RADAR / "correlations.csv", summary)
    write_csv(RADAR / "overlap.csv", common)
    write_csv(RADAR / "scores.csv", results)
    write_csv(RADAR / "national.csv", [
        {key: r[key] for key in ("origin", "actual_change", "inventory", "archived",
                                  "last_price_outcome", "archived_last_outcome")}
        for r in adjusted])
    write_csv(RADAR / "optical.csv", optical)
    write_csv(RADAR / "optical_scores.csv", list(optical_score(optical)))


if __name__ == "__main__":
    main()
