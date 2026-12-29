# XGBoost and the two Cushing satellite signals

[Findings](../README.md#9-xgboost-at-cushing) · [Design committed before scoring](https://github.com/frsanzhar/tank-shadows/commit/c591b8f) · [Coverage](coverage.csv) · [Calendar](calendar.csv) · [Predictions](forecasts.csv) · [Scores](scores.csv)

**Which change helped?** Switching the regression to trees and adding satellite measurements are two different interventions. For the first question we compare XGBoost to the previous linear model using the same inputs on common dates. For the second we remove the measurements and refit XGBoost on those same dates. In the 2026 price test these comparisons give opposite answers.

## Data and rights

**Contains modified Copernicus Sentinel data (2019–2026).** We used public sources throughout. The [MIT licence](../LICENSE) covers our software and writing. Source data retain their original terms. The existing [radar](../radar/README.md#sources-and-geometry), [optical](../cushing/README.md#data-lineage) and [2025](../fusion/README.md#data-and-rights) studies supply earlier measurements. We queried 2026 on 29 December 2026, cropped the same region and used the existing [53 candidate tanks](../cushing/tanks.csv). Each sensor can use its last qualifying image of 2025 to form a January change.

* **Sentinel-1.** The [Planetary Computer RTC collection](https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-1-rtc) contains ESA data with terrain correction by Catalyst, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). On ascending relative orbit 34, the archive contains 14 Sentinel-1A acquisitions through 19 June and 15 Sentinel-1D acquisitions from 26 June. All 29 VV windows passed the 10 m grid and pixel checks. Differencing within each spacecraft gives 28 pairs. This avoids a jump across platforms, although their measurement properties could still differ. We kept Sentinel-1A alone for the earlier years. [Manifest](s1/scenes.csv) · [Windows](s1/windows.npz) · [Measurements](s1/observations.csv) · [Pairs](s1/pairs.csv).
* **Sentinel-2.** We used [Level-2A on AWS](https://registry.opendata.aws/sentinel-2-l2a-cogs/) through [Earth Search](https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a) under the [Copernicus terms](https://dataspace.copernicus.eu/terms-and-conditions). Of 88 catalogue items, 61 passed the tile, generation, cloud and daily selection rules. The regional mask retained 44. Of 43 consecutive pairs within 30 days, 34 returned the required five or more common tanks. [Manifest](s2/scenes.csv) · [Windows](s2/windows.npz) · [Measurements](s2/observations.csv) · [Pairs](s2/pairs.csv).
* **Inventories and prices.** [Local levels](stocks.csv) come from [EIA weekly Cushing stocks excluding the SPR](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=W&n=PET&s=W_EPC0_SAX_YCUOK_MBBL). The [2026 market extract](weekly.csv) uses [US commercial crude inventories](https://www.eia.gov/dnav/pet/hist_xls/WCESTUS1w.xls) and [EIA Cushing WTI spot prices via FRED](https://fred.stlouisfed.org/series/DCOILWTICO). We keep the published calendar through 2025. The extension requires Friday prices exactly seven days apart in 2026, lagged stocks and the inventory endpoints. This gives 44 origins from 2 January through 11 December, with outcomes through 18 December. We use this common calendar even for inventory, so some otherwise measurable stock changes fall outside the test. These series can contain revisions.

## What can enter each forecast?

At 00:00 UTC on Friday $t$, take the most recent qualifying pair of each kind that became ready in the preceding seven days. Assume a 48-hour delay after the end of a radar acquisition or the later optical product generation time. Drop stale pairs. The sensors may cover different intervals of up to 30 days. In the `archive` sensitivity, both radar assets must also have creation and modification times before the cutoff, and both optical catalogue records must predate it. Apply the same rule to past training examples. Reprocessing can make those stamps conservative. Neither timing convention verifies real-time delivery.

Let $S_t$ be Cushing stocks in thousands of barrels and $P_t$ the spot price in USD per barrel. Subscripts count days. The feature vector contains the lagged stock change $S_{t-14}-S_{t-21}$, the mean change in the radar offset across tanks and the median decrease in the apparent optical gap over matched tanks. Both image features are noisy proxies. Interpolation cannot resolve the true roof height. The panel yields at most one feature vector per Friday.

| Target | Realised change | Latest training origin | Tree response |
|---|---|---|---|
| Current inventory nowcast | $S_t-S_{t-7}$ | $t-14$ | Inventory change |
| Next inventory forecast | $S_{t+7}-S_t$ | $t-21$ | Inventory change |
| Next WTI forecast | $P_{t+7}-P_t$ | $t-14$ | Error of the national forecast |

We allow 14 days for inventory publication. For prices, the [corrected national regression](../radar/README.md#which-information-was-available) uses lagged US inventory changes and price outcomes ending strictly before $t$. It starts in 2000. For every historical origin $s$ we compute that origin's forecast $B_s$ using only its own earlier history. The tree learns $P_{s+7}-P_s-B_s$. At $t$ we add its prediction back to $B_t$. The Friday price $P_t$ is unknown at the cutoff and never enters as a predictor. This evaluates the price **change** without assuming we could trade at that day's spot quote.

## Learning and comparisons

Each Friday we refit a separate model for each outcome on an expanding history starting in 2019. We require ten mature training observations. The [protocol](protocol.md) fixes 40 squared-error boosting rounds with depth at most two, learning rate 0.05, minimum child weight 5 and L2 penalty 5. We use the training mean as the inventory starting value and zero for the price correction. The [implementation](../boosting_backtest.py) uses the [XGBoost histogram algorithm](https://xgboost.readthedocs.io/en/stable/parameter.html) on one CPU thread with seed 42 and full sampling. Shallow trees permit a split on one instrument to depend on the other. This flexibility can also fit noise when only a few earlier Fridays have both measurements.

* **Paired.** Both sensors must be fresh in training and at prediction. At the first 2022 forecast we had 20 shared training dates. At the start of 2026 we had 65. Compare `paired_both` to `joint`, the previous joint least-squares model. The `paired_local`, `paired_radar` and `paired_optical` trees keep the lagged local control and add neither or just one image variable. The previous individual linear models also appear with their own longer histories and as an equal-weight average.
* **All eligible Fridays.** The `all_` trees train on all eligible mature examples. We encode absent signals as NaN. XGBoost [learns a branch for missing values](https://xgboost.readthedocs.io/en/stable/faq.html) at training time. A measured zero stays zero. The earlier `combined_policy` uses the joint fit when possible, then an average, a single sensor or the inventory control. The `all_flags` model sees only lagged inventory and two indicators of availability. It tests whether the numerical measurements improve on knowing which sensors reported.
* **Information controls.** All price models described as inventory-only include the national forecast and a correction based on lagged Cushing stocks. The `us` column isolates the national model. The `zero` column predicts no change. The [previous column guide](../fusion/README.md#models-and-comparisons) explains all other linear predictions.

Read each [score](scores.csv) as the error of `model` minus that of `reference` on identical test dates. The file includes both directions so each model has MAE, RMSE and outright wins. Negative `delta_mae` favours the model. We resample paired absolute-error differences in circular blocks of four consecutive scored observations with 5,000 draws and seed 42. The bounds are the 2.5th and 97.5th percentiles. We omit them for four or fewer observations. Blocks may span irregular calendar intervals. The intervals condition on fitted forecasts, exclude model-selection uncertainty and have no adjustment for multiple comparisons. Very short samples warrant particular caution.

## Why the price result needs a timing check

The two timing assumptions yield the same **ten** shared forecast Fridays in 2026. They yield very different training histories. Only 20 past joint examples pass the archive check at the start of 2026, compared with 65 under the assumed delays. The history alone can therefore change the conclusion on identical test dates.

| Timing assumption | 2026 paired WTI MAE, linear | XGBoost | XGBoost minus linear | Wins for XGBoost |
|---|---:|---:|---:|---:|
| Assumed 48 hours | 6.260 | 5.882 | −0.378 | 7/10 |
| Also require archive timestamps | 5.811 | 6.565 | +0.754 | 3/10 |

A large miss illustrates the limitations. On 27 February the joint linear model forecast a rise of 1.19 USD/bbl and the tree forecast 1.96. The realised change was +23.81. XGBoost won that comparison while missing most of the move. This historical exercise cannot establish a trading advantage.

## Reproduction

Run from the repository root with Python 3.14. The committed windows and extracts support an offline replay after dependency installation.

```bash
python -m pip install -r requirements.txt
python boosting_images.py
python boosting_backtest.py
python boosting_figure.py
python -m unittest -v
```

The first script verifies the new window hashes and regenerates the two image features. The second reads the [earlier pairs](../fusion/README.md#reproduction), recomputes the corrected linear models and fits the trees. The calendar includes realised labels for audit. Only the explicit feature columns enter a fit. The tests check earlier predictions, timing, missing data, platform boundaries, a tree replay and paired loss calculations.

An optional source rebuild requires `curl` and Rasterio. Use a fresh cache dedicated to 2026 and a separate output directory.

```bash
python -m pip install rasterio==1.5.2
python boosting_source.py /tmp/cushing-cache-2026 /tmp/cushing-rebuild-2026
```

The download uses temporary public access at runtime and caches completed windows. Retry the command to resume. Compare scene IDs, pixel digests and the market and stock extracts with the committed versions. Remote catalogues and historical series can change.
