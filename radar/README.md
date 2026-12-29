# Sentinel-1 at Cushing

[Forecast design](protocol.md) · [Source manifest](scenes.csv) · [Measurements](observations.csv) · [Pairs](pairs.csv) · [Forecasts](forecasts.csv) · [Scores](scores.csv)

The relative position of the two radar returns tracked the direction of Cushing stock changes between passes in 55 of 84 intervals. In the weekly test, adding radar raised mean absolute error for all three primary targets. [Results and interpretation](../README.md#7-sentinel-1-radar-over-cushing).

![Cushing radar returns, EIA comparison and paired changes in forecast error](comparison.png)

## Sources and geometry

**Contains modified Copernicus Sentinel data (2019–2024).** The public [Sentinel-1 RTC collection](https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-1-rtc) on Microsoft Planetary Computer credits Catalyst for radiometric terrain correction of ESA Ground Range Detected products. The catalogue lists [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See also the [Copernicus terms](https://dataspace.copernicus.eu/terms-and-conditions). We extracted VV windows, constructed summary features and annotated a grayscale display. The project's MIT licence covers our code and writing. The image and source data retain their original terms.

On 29 December 2026 we queried each year from 2019 through 2024 with a small bounding box inside the study area (96.793°–96.792° W, 35.950°–35.951° N). We selected right-looking ascending IW products on relative orbit 34. The [sample item](https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-1-rtc/items/S1A_IW_GRDH_1SDV_20221225T002855_20221225T002920_046481_0591AE_rtc) illustrates the metadata. The VV channel records vertically transmitted and vertically received power, terrain corrected to gamma nought. The assets contain linear intensity. These products provide no complex phase for interferometry.

We checked all 251 GeoTIFF grids against the original UTM 14N window (EPSG:32614). The upper left edge is 702,400 m east, 3,980,820 m north. Each window covers 2.56 × 1.28 km with 256 × 128 samples. Five catalogue transforms from 27 October to 14 December 2024 specify a different origin and row direction. The raster headers themselves give consistent north-up 10 m grids. We used the headers and recorded the disagreement in [scenes.csv](scenes.csv). The archive keeps one float32 array per product ID, with SHA-256 computed over its row-major little-endian bytes.

There are 170 Sentinel-1A acquisitions and 81 Sentinel-1B acquisitions. [Sentinel-1B stopped delivering data in December 2021](https://documentation.dataspace.copernicus.eu/Data/SentinelMissions/Sentinel1.html). Using A throughout keeps the spacecraft constant in training and evaluation. A secondary run adds same-spacecraft B pairs during training. A 10 m grid is finer than the reported 20 m range and 22 m azimuth resolution. Adjacent pixels are correlated. A 60 m tank spans only about three resolution elements across its diameter.

The targets and predictors use [EIA Cushing ending stocks excluding the SPR](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=W&n=PET&s=W_EPC0_SAX_YCUOK_MBBL), [US commercial crude stocks](https://www.eia.gov/dnav/pet/hist_xls/WCESTUS1w.xls) and [EIA Cushing WTI spot prices via FRED](https://fred.stlouisfed.org/series/DCOILWTICO). The inputs are the [local extract](../submetre/stocks.csv), [national regression data](../weekly.csv) and [archived predictions](../forecasts.csv). We retain the original holiday exclusions. These are historical extracts subject to revisions. No first-release vintages or verified trade execution times are available.

## From backscatter to a candidate inventory signal

In ideal side-looking radar geometry, the ground and the tank's outer wall can produce a bright reflection on the near side. Another reflection arises from the floating roof and the inner wall on the far side. As a roof rises, its return may move toward the sensor in the image. [Villamil Lopez and Stilla (2021), figures 3–4](https://elib.dlr.de/142408/1/IEEE%20JSTARS%20-%20Oil%20storage.pdf) describe these effects for high-resolution SAR. Their method exploits coherent scatterers. Our coarser intensity images motivate a simpler question about the distribution of brightness around two arcs.

1. Keep the [53 earlier candidate circles](../cushing/tanks.csv), measured on a 2017 aircraft image. We do not know the roof type, product, capacity or operating status of every tank. Approximate increasing range by a bearing of 79° clockwise from grid north, based on the footprint orientation. The sensor lies toward the west. This single bearing approximates the geometry across the site.
2. Use nine parallel lines with transverse offset $v$ evenly spaced from $-R/2$ to $R/2$. On each line the near and far arcs are at $-h$ and $+h$ from the centre, where $h=\sqrt{R^2-v^2}$. Sample each arc at 17 positions $s$ from −1 to +3 pixels, moving toward the sensor as $s$ increases. The range coordinate is $\pm h-s$. Bilinear sampling on linear intensity smooths the calculation. Quarter-pixel sampling cannot create new radar resolution.
3. For each arc take the weighted mean $c=\sum sI/\sum I$ over the lines and positions, using sampled power $I$. The main per-tank index is $c_{far}-c_{near}$. Subtracting the near return may reduce sensitivity to registration differences. A change in wall brightness, moisture, adjacent infrastructure or speckle can also move either centroid. Our second index uses $10\log_{10}(\sum I_{far}/\sum I_{near})$ in decibels.
4. Difference consecutive acquisitions from the same spacecraft and orbit, at most 30 calendar days apart. Average the within-tank changes with equal weights. Positive offset change is the hypothesised build direction. The regression learns its own sign on earlier observations. Do not interpret these offsets as calibrated roof heights or volumes. The 53 measurements on a date yield one observation for forecasting.

[observations.csv](observations.csv) contains the two arc positions, their difference and the power ratio for each tank. [pairs.csv](pairs.csv) lists both signal changes and the later of the two files' creation and last-modification timestamps. [inventory_check.csv](inventory_check.csv) compares consecutive passes to stock changes between the nearest EIA Fridays, at most three days from either pass. This retrospective comparison can use observations released after acquisition. We never feed those matched changes into the forecasting regression.

## Which information was available?

At 00:00 UTC each Friday, we use the latest pair assumed to have become ready in the preceding seven days, strictly before that cutoff. The main assumption adds 48 hours to the acquisition end. We have no historical feed log. Some earlier scenes entered the current archive years later. The 96-hour run changes the assumed delay. The archive check keeps the original seven-day window and additionally requires both files' creation and last-modification timestamps before the origin, including in training. A later modification does not prove that no earlier copy existed.

**Price timing correction.** [The 2015–24 benchmark](../benchmark.py) fits on rows preceding the forecast row. In uninterrupted weeks its last training change ends on the forecast Friday. At the radar experiment's midnight cutoff that price is still unknown. The new analysis refits the national slope and intercept on the original data from 2000 using only outcomes ending strictly before the origin. The main `us` columns use those refits and `last_us_outcome` records the cutoff check. The `archived` columns preserve the old convention for comparison only. The same adjustment applies to the Sentinel-2 model in the common-date comparison. [national.csv](national.csv) gives both national forecasts and their last training dates. [optical.csv](optical.csv) and [optical_scores.csv](optical_scores.csv) give the corrected 64-week comparison. This correction has no effect on inventory predictions.

## Targets and scoring

Write $S_t$ for EIA Cushing stocks in thousands of barrels and $P_t$ for WTI in USD per barrel, with lags in days. The local inventory control is the weekly change $L_t=S_{t-14}-S_{t-21}$. Let $X_t$ denote the radar feature. On eligible weeks we refit from 2019 forward, using at least ten mature training outcomes.

| Column | Target | Most recent training origin allowed |
|---|---|---|
| `current` | $S_t-S_{t-7}$, current-week nowcast | $t-14$ |
| `next` | $S_{t+7}-S_t$, following week's change | $t-21$ |
| `wti` | $P_{t+7}-P_t$, next Friday's spot price change | $t-14$ |

For each inventory target, compare zero change, ordinary least squares with intercept on $L_t$, on $X_t$, and on both. For WTI, start from the national forecast and regress its earlier errors (actual minus predicted) on the same three predictor sets without an extra intercept. Add the fitted correction. We also show a standalone radar regression with intercept. The national model has a longer training history than these corrections. A missing image gives no paired test observation.

* [forecasts.csv](forecasts.csv) has five scenarios. The primary run uses A and offset. The other runs change one choice each, using brightness contrast, both platforms, 96-hour readiness or archive verification. A blank prediction indicates insufficient training. Every model in a given comparison uses the same test dates.
* [scores.csv](scores.csv) reports MAE and RMSE in target units. The difference is candidate MAE minus reference MAE. Negative favours the candidate. Wins count strictly smaller absolute errors. We resample differences using 5,000 circular moving-block bootstrap replicates of four scored observations with seed 42. These descriptive intervals condition on the fitted forecasts. The dates are irregular, the period was studied before, and comparing several variants increases the risk of chance findings.
* [overlap.csv](overlap.csv) intersects radar dates with the earlier Sentinel-2 adaptive proxy. The `current` and `wti` sensor columns include lagged Cushing stocks. The `us` sensor columns add only the specified sensor to the national WTI model. The `archived` sensor columns use the previous national timing with local stocks and imagery. These are comparisons of complete forecast systems, each retaining its own eligible training weeks. A sensor advantage here cannot isolate the effect of the instrument.

## Reproduction

With the root requirements installed, the committed archive supports offline reproduction.

```bash
python radar_images.py
python radar_backtest.py
python radar_figure.py
python -m unittest -v
```

To pull the radar windows again, install Rasterio, ensure `curl` is on the path and use separate cache and output directories.

```bash
python -m pip install rasterio==1.5.2
python radar_source.py /tmp/cushing-radar-cache /tmp/cushing-radar-rebuild
```

The public token endpoint returned temporary read access without credentials during this study. Access rules and catalogue contents can change. The first run downloaded compressed TIFF blocks by HTTP byte range and decoded the original blocks with Rasterio. The source script uses Rasterio's remote window reader and caches each result locally. Check the array hashes in the two manifests. No temporary access URLs are committed.
