"""Walk-forward XGBoost comparison with the original Cushing linear forecasts."""
from bisect import bisect_right
from collections import Counter

import numpy as np
import xgboost as xgb

from boosting_images import OUT
from boosting_source import PLATFORMS
from cushing_source import write_csv
from fusion_backtest import PERIODS, TARGETS, calendar, compare, forecast, inputs

PERIODS_TO_SCORE = (*PERIODS, "2026")
PARAMETERS = dict(objective="reg:squarederror", device="cpu", tree_method="hist",
                  max_depth=2, eta=.05, min_child_weight=5, reg_lambda=5, reg_alpha=0,
                  subsample=1, colsample_bytree=1, seed=42, nthread=1)
ROUNDS = 40
# The only inputs are lagged local stocks, two image changes and their presence.
COLUMNS = {"local": (0,), "radar": (0, 1), "optical": (0, 2),
           "both": (0, 1, 2), "flags": (0, 3, 4)}


def features(days):
    # None becomes NaN. A measured zero must remain a numerical input.
    return np.array([[r["local"], r["radar"], r["optical"],
                      r["radar"] is not None, r["optical"] is not None]
                     for r in days], dtype=np.float32)


def predict(x, y, point, target):
    if len(y) < 10:
        return None
    initial = 0. if target == "wti" else float(y.mean())
    train = xgb.DMatrix(x, label=y, missing=np.nan, nthread=1)
    model = xgb.train(dict(PARAMETERS, base_score=initial), train, num_boost_round=ROUNDS)
    return float(model.inplace_predict(point)[0])


def boosted(days):
    """Add tree forecasts to the old models, sharing their training cutoffs."""
    dates = [d["origin"] for d in days]
    x = features(days)
    complete = ~np.isnan(x[:, 1:3]).any(axis=1)
    # The national prediction in each past residual is itself walk-forward.
    labels = {k: np.array([r[k] - (r["us"] if k == "wti" else 0.) for r in days])
              for k in TARGETS}
    index = {t: i for i, t in enumerate(dates)}
    for row in forecast(days):
        i = index[row["origin"]]
        end = bisect_right(dates, row["train_through"])
        mask = complete[:end]
        if end != row["n_all"] or mask.sum() != row["n_both"]:
            raise ValueError("Linear and tree training dates differ")
        target = row["target"]
        y = labels[target][:end]
        base = days[i]["us"] if target == "wti" else 0.
        for prefix, paired in (("paired_", True), ("all_", False)):
            train_x, train_y = (x[:end][mask], y[mask]) if paired else (x[:end], y)
            for name, cols in COLUMNS.items():
                if paired and name == "flags":
                    continue
                estimate = None
                if not paired or complete[i]:
                    estimate = predict(train_x[:, cols], train_y, x[i:i+1, cols], target)
                row[prefix+name] = base + estimate if estimate is not None else None
        if (row["paired_both"] is None) != (row["joint"] is None):
            raise ValueError("Linear and tree forecast dates differ")
        yield row


def scores(rows):
    """Each reference gets its own error levels and a paired comparison to XGBoost."""
    for period in PERIODS_TO_SCORE:
        for target in TARGETS:
            group = [r for r in rows if r["period"] == period and r["target"] == target]
            for sample in ("paired", "all"):
                if sample == "paired":
                    subset = [r for r in group if r["joint"] is not None]
                    refs = ["joint", "matched_inventory", "matched_radar", "matched_optical",
                            "radar", "optical", "average"]
                else:
                    subset = group
                    refs = ["combined_policy", "radar_policy", "optical_policy", "all_flags"]
                if not subset:
                    continue
                refs += ["inventory", "zero", sample+"_local", sample+"_radar", sample+"_optical"]
                if target == "wti":
                    refs.append("us")
                for ref in refs:
                    yield compare(subset, sample, sample+"_both", ref)
                    yield compare(subset, sample, ref, sample+"_both")


def main():
    sources = inputs(OUT)
    decisions, runs, results, coverage = [], [], [], []
    for strict in (False, True):
        days = list(calendar(*sources, strict, platforms=PLATFORMS))
        scenario = days[0]["scenario"]
        print("Fitting", scenario, flush=True)
        run = list(boosted(days))
        decisions.extend(days)
        runs.extend(run)
        results.extend(scores(run))
        for period in ("training", *PERIODS_TO_SCORE):
            count = Counter(r["available"] for r in days if r["period"] == period)
            coverage.append(dict(scenario=scenario, period=period, total=count.total(),
                                 both=count["both"], radar_only=count["radar"],
                                 optical_only=count["optical"], neither=count["neither"]))
    write_csv(OUT / "calendar.csv", decisions)
    write_csv(OUT / "coverage.csv", coverage)
    write_csv(OUT / "forecasts.csv", runs)
    write_csv(OUT / "scores.csv", results)
    for r in results:
        if r["reference"] in ("joint", "combined_policy"):
            print(r["scenario"], r["period"], r["target"], r["sample"], r["weeks"],
                  "MAE", r["ref_mae"], "->", r["mae"])


if __name__ == "__main__":
    main()
