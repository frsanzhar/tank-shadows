# Public-image follow-up design

Exploratory follow-up to the [2019–24 protocol](../cushing/protocol.md). The old
WTI results and EIA series are already known. We inspected image returns and
overlap before recording this design. This is not a blind test.

1. Count distinct optical satellite dates, then consecutive pairs within 30 days.
   Multiple views on one day count once. No aerial date can fill a satellite gap.
   Keep the five-common-tank and ten-prior-week requirements. Do not score a
   sub-metre price model if an earlier gate fails.
2. For the separate, long-interval measurement check, measure all 53 candidate
   tanks in each sub-metre NAIP survey and 17 complete circles in the two
   SpaceEye-T close-ups. Keep raw adaptive and fixed widths. Because unadjusted
   adaptive coverage fell to zero in the 2025 survey, also run a local 5th–95th
   percentile intensity stretch. Report both. Do not optimise against stocks.
3. Compare 1 minus inner / exterior shadow length on the same tank. A missing
   width or inner longer than exterior gives no index. As a sensitivity test,
   replace exterior / radius with its median within the frame, allowing a tank
   with missing exterior to contribute. This adds a common aspect-ratio
   assumption. Report counts and median paired changes including thin samples,
   flag fewer than five matches. Compare each interval with the change in
   hub-wide EIA Cushing stocks on the nearest Fridays. The last interval is
   mixed-platform. Do not annualise, interpolate, or claim calibrated barrels.
4. For a weekly comparison, keep the original 64 Sentinel-2 test origins and
   signal weeks from 2019 for fitting. Use the weekly local EIA change ending
   14 days before the origin, mirroring the archived national lag. Regress
   earlier national forecast errors on local change, the old image proxy,
   or both, without another intercept. Compare the combined forecast with
   the local adjustment and the original national baseline. Separately nowcast
   the Cushing change ending on the origin Friday from zero, the lagged change
   or both predictors. Use an intercept in these inventory regressions.
   Train only on rows with origin + 7 days strictly before the forecast,
   require ten prior rows, and use the existing paired bootstrap.
