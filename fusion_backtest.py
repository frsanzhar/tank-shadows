"""Walk forward through Cushing inventory and WTI changes with both satellite signals."""
from collections import Counter
from datetime import date, datetime, timedelta

import numpy as np

from cushing_backtest import TEST, WEEK, interval, select as optical_pair
from cushing_images import ROOT, records
from cushing_source import write_csv
from fusion_images import OUT
from radar_backtest import TARGETS, national, select as radar_pair
from radar_source import RADAR
from submetre_source import OUT as EIA

PERIODS = ("2022-24", "2025")
SENSORS = ("radar", "optical")
BOTH = ("local", "radar", "optical")


def inputs(extension=None):
    old = records(ROOT.parent / "weekly.csv")
    new = records(OUT / "weekly.csv")
    if extension:
        new.extend(records(extension / "weekly.csv"))
    weeks = records(ROOT.parent / "forecasts.csv")
    for row in new:
        weeks.append(dict(origin=row["origin"],
                          actual_change=round(float(row["next_wti"])-float(row["wti"]), 6)))
    weeks = national(old + new, weeks)
    stocks = {date.fromisoformat(r["date"]): int(r["thousand_bbl"])
              for r in records(EIA / "stocks.csv")}
    radar = records(RADAR / "pairs.csv") + records(OUT / "s1/pairs.csv")
    optical = records(ROOT / "pairs.csv") + records(OUT / "s2/pairs.csv")
    if extension:
        stocks.update({date.fromisoformat(r["date"]): int(r["thousand_bbl"])
                       for r in records(extension / "stocks.csv")})
        radar.extend(records(extension / "s1/pairs.csv"))
        optical.extend(records(extension / "s2/pairs.csv"))
    return weeks, stocks, radar, optical


def calendar(weeks, stocks, radar, optical, strict, *, platforms=("SENTINEL-1A",)):
    """One decision per eligible Friday. An absent signal stays missing."""
    radar = [r for r in radar if r["platform"] in platforms]
    for week in weeks:
        t = date.fromisoformat(week["origin"])
        if t.year < 2019:
            continue
        if week["last_price_outcome"] >= t:
            raise ValueError("Unavailable price used by national model")
        a = radar_pair(radar, t, both=True, archive=strict)
        b = optical_pair(optical, t, "adaptive", strict=strict)
        availability = ("both" if a and b else "radar" if a else "optical" if b else "neither")
        ready = datetime.fromisoformat(a["end"]) + timedelta(hours=48) if a else None
        yield dict(scenario="archive" if strict else "primary", origin=t,
                   period="training" if t < TEST else ("2022-24" if t.year < 2025 else str(t.year)),
                   available=availability, radar=float(a["offset"]) if a else None,
                   optical=float(b["adaptive"]) if b else None,
                   radar_start=a["earlier"] if a else None, radar_end=a["later"] if a else None,
                   radar_ready=ready.isoformat() if a else None,
                   radar_archive=a["archive"] if a else None,
                   optical_start=b["earlier"] if b else None, optical_end=b["later"] if b else None,
                   optical_ready=b["ready"] if b else None,
                   optical_archive=b["catalogued"] if b else None,
                   local=stocks[t-2*WEEK]-stocks[t-3*WEEK], local_end=t-2*WEEK,
                   us=week["inventory"], last_price_outcome=week["last_price_outcome"],
                   current=stocks[t]-stocks[t-WEEK], next=stocks[t+WEEK]-stocks[t],
                   wti=float(week["actual_change"]))


def predict(train, now, target, features):
    """Mature targets only. WTI is a correction to the national forecast."""
    if len(train) < 10 or any(now[f] is None for f in features):
        return None
    x = np.array([[r[f] for f in features] for r in train])
    point = np.array([now[f] for f in features])
    y = np.array([r[target] for r in train], dtype=float)
    if target == "wti":
        y -= [r["us"] for r in train]
        base = now["us"]
    else:
        x = np.column_stack([np.ones(len(x)), x])
        point = np.r_[1., point]
        base = 0.
    return float(base + point @ np.linalg.lstsq(x, y, rcond=None)[0])


def forecast(rows):
    history = []
    for now in rows:
        t = now["origin"]
        if history and t <= history[-1]["origin"]:
            raise ValueError("Calendar must be strictly increasing")
        if t >= TEST:
            for target in TARGETS:
                lag = 3 if target == "next" else 2
                past = [r for r in history if r["origin"] + lag*WEEK <= t]
                common = [r for r in past if r["available"] == "both"]
                matched = common if now["available"] == "both" else []
                row = dict(scenario=now["scenario"], period=now["period"], origin=t,
                           target=target, actual=now[target], available=now["available"],
                           train_through=t-lag*WEEK, n_all=len(past), n_both=len(common),
                           zero=0., us=now["us"] if target == "wti" else None,
                           inventory=predict(past, now, target, ("local",)),
                           matched_inventory=predict(matched, now, target, ("local",)))
                for sensor in SENSORS:
                    single = [r for r in past if r[sensor] is not None]
                    row["n_"+sensor] = len(single)
                    row[sensor] = predict(single, now, target, ("local", sensor))
                    row["matched_"+sensor] = predict(matched, now, target, ("local", sensor))
                    row[sensor+"_policy"] = (row[sensor] if row[sensor] is not None
                                              else row["inventory"])
                row["joint"] = predict(matched, now, target, BOTH)
                row["average"] = ((row["radar"]+row["optical"])/2
                                  if all(row[s] is not None for s in SENSORS) else None)
                # A prediction of zero is usable. Never substitute a stale signal.
                priority = ("joint", "average", *SENSORS, "inventory")
                row["used"] = next((k for k in priority if row[k] is not None), None)
                row["combined_policy"] = row.get(row["used"])
                yield row
        history.append(now)


def compare(rows, sample, model, reference):
    """Paired comparison on exactly the supplied dates."""
    y = np.array([r["actual"] for r in rows])
    err = y - [r[model] for r in rows]
    baseline = abs(y - [r[reference] for r in rows])
    diff = abs(err) - baseline
    # With one circular block covering the sample, resampling has no useful spread.
    lo, hi = (round(v, 5) for v in interval(diff)) if len(rows) > 4 else (None, None)
    first = rows[0]
    return dict(scenario=first["scenario"], period=first["period"], target=first["target"],
                sample=sample, model=model, reference=reference, weeks=len(rows),
                mae=round(abs(err).mean(), 5), rmse=round(np.sqrt((err**2).mean()), 5),
                ref_mae=round(baseline.mean(), 5), delta_mae=round(diff.mean(), 5),
                lower=lo, upper=hi, wins=int((diff < 0).sum()), ties=int((diff == 0).sum()))


def scores(forecasts):
    for period in PERIODS:
        for target in TARGETS:
            group = [r for r in forecasts if r["period"] == period
                     and r["target"] == target and r["inventory"] is not None]
            joint = [r for r in group if r["joint"] is not None]
            if joint:
                models = ["zero", "inventory", "matched_inventory", "matched_radar",
                          "matched_optical", *SENSORS, "average", "joint"]
                if target == "wti":
                    models.append("us")
                for model in models:
                    yield compare(joint, "paired", model, "matched_inventory")
                for reference in ("inventory", "matched_radar", "matched_optical",
                                  *SENSORS, "average"):
                    yield compare(joint, "paired", "joint", reference)
            if group:
                for model in ("inventory", "radar_policy", "optical_policy", "combined_policy"):
                    yield compare(group, "all", model, "inventory")
                for reference in ("radar_policy", "optical_policy"):
                    yield compare(group, "all", "combined_policy", reference)


def main():
    args = inputs()
    decisions, predictions, results, coverage = [], [], [], []
    for strict in (False, True):
        days = list(calendar(*args, strict))
        run = list(forecast(days))
        decisions.extend(days)
        predictions.extend(run)
        results.extend(scores(run))
        for period in ("training", *PERIODS):
            count = Counter(r["available"] for r in days if r["period"] == period)
            coverage.append(dict(scenario=days[0]["scenario"], period=period, total=count.total(),
                                 both=count["both"], radar_only=count["radar"],
                                 optical_only=count["optical"], neither=count["neither"]))
    write_csv(OUT / "calendar.csv", decisions)
    write_csv(OUT / "forecasts.csv", predictions)
    write_csv(OUT / "scores.csv", results)
    write_csv(OUT / "coverage.csv", coverage)
    for row in results:
        if row["model"] == "joint" and row["reference"] == "matched_inventory":
            print(row["scenario"], row["period"], row["target"], row["weeks"],
                  "paired weeks, MAE", row["ref_mae"], "->", row["mae"])


if __name__ == "__main__":
    main()
