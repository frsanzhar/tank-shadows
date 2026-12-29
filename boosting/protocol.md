# XGBoost design for Cushing

This follows the [linear comparison](../fusion/protocol.md). Its results through
2025 were already known. The 2026 catalogue and spacecraft transition were
inspected before recording these choices. We have not scored the trees yet.

* Preserve the 2019 training start, 2022–24 and 2025 evaluations, seven-day
  freshness window, 48-hour readiness assumption, strict timestamp check,
  53-tank features and price timing correction. Add a separate 2026 check on
  the available exact-Friday pairs with both EIA stock targets. Keep the
  original spacecraft rules through 2025. In 2026 use the ascending orbit 34
  series from Sentinel-1A and its successor on that track, Sentinel-1D,
  differencing only within each spacecraft. Do not fill missing weeks.
* At each origin, refit each model on mature outcomes only. Require ten
  observations. Predict the Cushing weekly changes ending this Friday and
  next Friday in thousands of barrels. Allow 14 days from each endpoint for
  publication. Forecast WTI dollar changes to the next Friday as a correction
  to the existing US inventory forecast using price outcomes ending strictly
  before the forecast Friday. Never use the old same-Friday baseline.
* Use XGBoost squared-error regression with CPU histogram trees, depth 2,
  40 rounds, learning rate 0.05, minimum child weight 5, L2 penalty 5, L1
  penalty 0, full row and column sampling, seed 42 and one thread. Start
  with the training mean for inventory changes and zero for WTI corrections.
  Fix the settings across all outcomes and scenarios. No tuning, validation
  split or early stopping on the test data.
* Main comparison on complete weeks: local lag, radar offset and adaptive
  optical change together versus the previous joint OLS model on identical
  train and test dates. Also compare to trees with the local control alone,
  or with either signal, to the earlier single-sensor regressions, their mean,
  and the inventory and no-change baselines.
* Second comparison on all eligible Fridays: fit XGBoost on the whole training
  calendar with unavailable sensor values encoded as missing. Compare it to
  the prior linear fallback rule, linear inventory baseline, inventory-only
  trees, trees with one sensor and trees given availability flags in place
  of measurements. This distinguishes the information in values from the
  potential information in coverage.
* Report all periods separately, MAE first, then RMSE, wins and paired
  differences with the existing four-observation circular block bootstrap
  (5,000 replicates, seed 42). Omit intervals with four or fewer observations.
  The extra year is a retrospective extension, not a live paper trade.
