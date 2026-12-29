# Combining the two Cushing signals

The 2022–24 results for each sensor and the 36 shared Fridays are known.
We inspected the 2025 catalogues before writing these rules. Record them before
scoring any combined forecasts. This is a retrospective extension with a later
calendar check, not a prospective test.

* Keep the earlier Friday calendar, the 53 candidates and the existing primary
  features. Extend through 2025 under the same rules, retaining only Friday
  price pairs in the same calendar year. Use ascending Sentinel-1A orbit 34
  relative offset and the interpolated Sentinel-2 adaptive signal. At 00:00 UTC
  choose each independently from the preceding seven days. Assume readiness
  48 hours after radar acquisition ends and 48 hours after optical product
  generation. Never carry an old signal forward. Check both archives' recorded
  timestamps as a separate, stricter replay, including during training.
* Fit expanding regressions from 2019. Score 2022–24 and 2025 separately. Each
  2025 forecast may use earlier 2025 outcomes once mature. At origin t use the
  Cushing weekly inventory change ending t−14 days. Estimate changes ending t
  and t+7 days with OLS and intercept. Admit training labels 14 days after their
  endpoint. For next-Friday WTI use the timing-corrected national forecast
  and regress past residuals on the predictors without another intercept.
  Require price outcomes ending strictly before t. Require ten mature examples.
* Primary model uses lagged local stocks and both image features together.
  Compare against local stocks alone and each sensor separately on identical
  training and test dates. Also compare with the prior single-sensor systems
  trained on all weeks available to each, and with their equal-weight mean.
  The previous optical study lacked a next-week inventory model. Fit that
  comparator under the same release rules. Retain no-change and national
  references.
* Evaluate coverage separately. On all eligible Fridays use the joint model
  when available, a single available model otherwise, and the inventory control
  trained on all eligible dates when neither is available. If both individual
  models exist before a joint fit is possible, average them. Compare this rule
  with the all-date inventory control and each single system falling back to
  that control.
* Report MAE, RMSE and differences in paired absolute error. Use the same
  5,000 circular moving-block bootstrap replicates of four scored observations
  with seed 42. Treat intervals as descriptive, particularly for very short
  samples. Keep all specifications regardless of performance.
