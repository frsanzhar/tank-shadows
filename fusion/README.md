# Joint radar and optical forecasts for Cushing

[Results](../README.md#8-combining-radar-and-optical-observations) · [Design](protocol.md) · [Coverage](coverage.csv) · [Forecasts](forecasts.csv) · [Paired scores](scores.csv)

**Research question.** Does a fresh optical observation add information beyond radar, and does radar add information beyond optical? A single regression can use both signals only when both exist. That selection changes the available training sample. We therefore test predictions on common dates and report a separate rule for all eligible weeks.

## Data and rights

**Contains modified Copernicus Sentinel data (2019–2025).** The software and writing use the [MIT licence](../LICENSE). Source observations retain their respective terms. The 2019–24 features are the published [Sentinel-1 pairs](../radar/pairs.csv) and [Sentinel-2 pairs](../cushing/pairs.csv). We queried the same Cushing location for 2025 on 29 December 2026 and used the same [53 candidate tanks](../cushing/tanks.csv). We cropped the imagery, extracted measurements and calculated differences. The first pair in each new series can use the last eligible image from 2024.

* **Sentinel-1.** [Planetary Computer Sentinel-1 RTC](https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-1-rtc), ESA observations with Catalyst terrain correction, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We retained 29 Sentinel-1A acquisitions on ascending orbit 34, IW mode, VV polarisation. Two Sentinel-1C products did not meet the spacecraft rule. Each [scene](s1/scenes.csv) passed the original grid and valid-pixel checks. [Windows](s1/windows.npz) · [Tank observations](s1/observations.csv) · [Pairs](s1/pairs.csv) · [Radar method](../radar/README.md).
* **Sentinel-2.** [Copernicus Level-2A on AWS](https://registry.opendata.aws/sentinel-2-l2a-cogs/) via [Earth Search](https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a), [Copernicus terms](https://dataspace.copernicus.eu/terms-and-conditions). Of 87 catalogue items, 55 met the tile, cloud, generation and daily selection criteria. Of these, 39 passed the regional mask. Of 39 consecutive pairs within 30 days, 29 had at least five tanks with returns on both dates. [Scene metadata](s2/scenes.csv) · [Windows](s2/windows.npz) · [Tank observations](s2/observations.csv) · [Pairs](s2/pairs.csv) · [Optical method](../cushing/README.md).
* **Market data.** [Local Cushing stocks](../submetre/stocks.csv) come from [EIA weekly ending stocks excluding the SPR](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=W&n=PET&s=W_EPC0_SAX_YCUOK_MBBL), in thousands of barrels. The [47 additional Friday pairs](weekly.csv) use [US commercial crude inventories](https://www.eia.gov/dnav/pet/hist_xls/WCESTUS1w.xls) and [EIA daily Cushing WTI spot prices via FRED](https://fred.stlouisfed.org/series/DCOILWTICO). We retain the [earlier history](../weekly.csv) and require actual Friday prices one week apart within the same calendar year for the extension. This drops holiday gaps and the year boundary. A difference in nominal USD per barrel is defined even when spot prices are negative. The public series can contain revisions.

## Observation timing

We followed the [design recorded before joint scoring](https://github.com/frsanzhar/tank-shadows/commit/afa599d). We had already examined results for each sensor through 2024. The 2025 extension is a later chronological check with expanding fits. Earlier 2025 observations may enter training once their outcomes have matured. No model or threshold was chosen by comparing 2025 results.

1. At 00:00 UTC each eligible Friday, independently select the latest pair of each kind that became usable during the preceding seven days, including the beginning of that window and excluding the forecast instant. Use 48 hours after acquisition ends for radar and 48 hours after the later product generation time for optical. These delays are assumptions. Historical publication logs are unavailable.
2. Define $R_t$ as the mean change across tanks in the relative far-side radar offset. Define $O_t$ as the negative median change in the interpolated optical gap across common returns. The latter is a proxy built from 10 m imagery below the detector's native size threshold. Neither feature is an estimate in barrels. Pair lengths differ and the underlying images need not cover the same days.
3. The [calendar](calendar.csv) includes the IDs and timing of both pairs, the control variables, the three realised outcomes and the last price outcome used by the national model. The outcomes serve only for scoring and later training. Missing images stay blank. A zero-valued signal remains usable.
4. The archive sensitivity additionally requires both radar assets' creation and modification times and both optical catalogue records to precede the origin. This restriction applies during fitting as well. Backfills can make the test conservative. There were no shared archive-qualified training weeks in 2019–21. Of 14 shared dates in 2022–24, ten were needed to start training. Only four remained for joint scoring. The six shared dates in 2025 were scorable.

## Models and comparisons

Let $S_t$ be local EIA stocks and $P_t$ the WTI spot price. Time subscripts count calendar days. Use $L_t=S_{t-14}-S_{t-21}$ as the lagged Cushing control. The inventory regressions use an intercept and the three predictors $L_t,R_t,O_t$. Each target gets its own coefficients. The WTI regression uses $B_t$, the corrected national inventory forecast from [section 7](../radar/README.md#which-information-was-available). It fits the previous price errors relative to $B$ with no extra intercept.

| Target | Outcome | Joint prediction | Latest training origin |
|---|---|---|---|
| Current inventory, nowcast | $S_t-S_{t-7}$ | $a+bL_t+cR_t+dO_t$ | $t-14$ |
| Next inventory, forecast | $S_{t+7}-S_t$ | $a+bL_t+cR_t+dO_t$ | $t-21$ |
| Next WTI price change | $P_{t+7}-P_t$ | $B_t+bL_t+cR_t+dO_t$ | $t-14$ |

Allow 14 days after each inventory endpoint before training. All price changes used to fit the national model or its corrections must end strictly before the forecast Friday. The national model uses data from 2000. Other fits start in 2019 and need at least ten mature examples. These are unregularised least-squares models with fixed predictors. Small training samples can make the estimated slopes unstable.

The [forecast file](forecasts.csv) has one row per timing scenario, origin and target. The [score file](scores.csv) compares models with a named reference. All rows in a paired comparison share exactly the same test dates.

| Forecast columns | Interpretation |
|---|---|
| `matched_inventory`, `matched_radar`, `matched_optical`, `joint` | Train on the same mature weeks with both sensors. Start with the inventory control, then add radar, optical or both. This isolates the incremental information from the images. |
| `inventory` | Use the inventory control with every eligible mature week, irrespective of imagery. |
| `radar`, `optical` | Include the local control and use the full available history for that sensor. These reproduce the earlier single-sensor forecasts on the original dates. The optical next-week inventory regression is new. |
| `average` | Arithmetic mean of the two individually fitted predictions. This combines outputs and requires no joint coefficients. |
| `zero`, `us` | No change, and for WTI only, the national forecast on its own. |
| `combined_policy` | Use the joint fit, otherwise the average if both individual fits exist, otherwise the single available prediction, otherwise the full-history inventory control. The `used` column identifies the choice. |
| `radar_policy`, `optical_policy` | Single-sensor predictions with the same full-history inventory fallback. |

**Uncertainty.** MAE and RMSE use the units of the target. Negative MAE differences favour the candidate. We counted outright wins and ties separately. The 95% intervals use the [existing circular block bootstrap](../cushing_backtest.py) on paired absolute loss differences, with 5,000 draws, four scored observations per block and seed 42. With at most four observations we suppress the interval because a single circular block exhausts the sample. Nine paired Fridays in 2025 leave little independent information. Dates can be irregular and observation intervals overlap. The intervals condition on fitted predictions, omit model-selection uncertainty and do not demonstrate profitability.

## Reproduction

From the project root with the [existing requirements](../requirements.txt), these commands work offline.

```bash
python fusion_images.py
python fusion_backtest.py
python fusion_figure.py
python -m unittest -v
```

The image script verifies the extension window hashes and reuses the existing extractors. To regenerate all earlier pairs first, run `python radar_images.py` and `python cushing_images.py`. The tests check sensor expiry, release delays, unknown future values, prior forecasts, matched samples and the 2025 boundary.

To rebuild the 2025 source archive into a separate folder, install Rasterio and have `curl` on the path.

```bash
python -m pip install rasterio==1.5.2
python fusion_source.py /tmp/fusion-cache /tmp/fusion-rebuild
```

The script requests temporary public access at runtime, downloads only relevant windows and caches each completed product. Running it again resumes an interrupted download. Compare the pixel digests in the scene manifests and the market extract. Public catalogues, access conditions and historical data may change.
