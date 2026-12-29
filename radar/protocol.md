# Sentinel-1 comparison design

We have seen the earlier price and inventory results, the new catalogue, example
2019 radar returns, archive timestamps and the late-2024 grid discrepancy.
These decisions precede scoring radar against either outcome. This is a
retrospective test of a new signal on a familiar period.

## Observations

* Retrieve the 2019–24 public Sentinel-1 terrain-corrected VV intensity windows
  for ascending relative orbit 34 from Planetary Computer. Use the original
  53 Cushing candidate locations. Verify a 256 × 128 window on the original
  10 m UTM grid from each GeoTIFF. Reject missing or invalid returns.
* Keep Sentinel-1A throughout as the primary series, since 1B is absent in
  2022–24. Pair consecutive passes of the same spacecraft within 30 days.
  Also test pooling 1A and 1B pairs for fitting, without cross-platform
  differences. No optical shadow or SAR phase measurements enter the features.
* Approximate ground range by a bearing of 79 degrees clockwise from grid
  north, based on the ascending, right-looking footprints. Across the central
  half of each tank, sample VV intensity at the far and near arcs at offsets
  from −1 to +3 pixels toward the sensor. Compute a power-weighted offset
  for each arc. Take far minus near to reduce common registration shifts.
  The main signal is the mean change in this difference over the same tanks.
  Positive means an apparent shift of the far return toward the sensor.
  As a separate check use mean change in far-to-near intensity ratio in dB.
  These are proxies, with no conversion to heights or barrels.
* Compare both signals descriptively with EIA changes between the nearest
  Fridays. Those matched EIA values never serve as predictors.

## Forecasts

* In the main replay assume readiness 48 hours after the end of acquisition.
  At Friday 00:00 UTC select the most recent qualifying pair newly ready
  within the previous seven days. Also test a 96-hour delay, and separately
  the 48-hour window with a requirement that both Azure assets' creation and
  last-modification times precede the cutoff, including in training. Avoid
  carrying stale signals forward. These scenarios cannot establish actual
  delivery at the time.
* Use the archived Friday calendar. Start fitting in 2019 and score 2022–24.
  Require ten prior signal weeks with mature targets. At Friday t the local
  regressor is the weekly change in EIA Cushing stocks ending 14 days earlier.
  Estimate both the current reporting week's inventory change (nowcast) and
  the next Friday's change (forward forecast). Allow 14 days from the end
  of the inventory target for training. Compare no change and OLS with an
  intercept on lagged stocks, radar alone, or both.
* Forecast the change in WTI spot prices between t and t + 7 days. Train
  only on outcomes ending strictly before t. Use the frozen national forecast,
  and fit corrections to its errors without an intercept on lagged Cushing
  stocks, radar alone or both. Include no price change as a reference.
* Main comparisons are the incremental change in MAE from adding the 1A
  offset to the local models. Report RMSE, wins and paired 95% descriptive
  intervals from 5,000 circular moving-block resamples of four scored
  observations, seed 42. Report other specifications without choosing a winner
  from the holdout. For a direct comparison with the previous Sentinel-2
  study intersect the test dates and retain each model's original training
  history. Explicitly distinguish that comparison from the nested comparisons.

### Timing amendment before radar scoring

Reading the original benchmark code revealed that fitting on all preceding
rows can include a spot-price change ending on the origin Friday. That is
too late for the 00:00 UTC assumption. Preserve the frozen national forecasts
for an exact replication, labelled archived. For the forecast interpretation
also refit the national component at each origin from 2000 with price outcomes
ending strictly earlier. Recompute all corrections, including the optical
comparison, against that series. Present the corrected result first. No
inventory model uses the WTI forecast as an input.
