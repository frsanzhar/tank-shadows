# Cushing data and methods

## Data lineage

**Contains modified Copernicus Sentinel data (2019–2024).** [Sentinel-2 Cloud-Optimized GeoTIFFs](https://registry.opendata.aws/sentinel-2-l2a-cogs/) were accessed on 29 December 2026 through Element 84 [Earth Search](https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a). See [Copernicus terms](https://dataspace.copernicus.eu/terms-and-conditions) and [band and classification definitions](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/S2L2A.html). We extracted small raster windows and computed features. The example figure displays a fixed contrast stretch of the red band with nearest-neighbour enlargement. The imagery retains its source terms.

[scenes.csv](scenes.csv) records acquisition, product generation and STAC creation times, source URLs, metadata, screening decisions and SHA-256 digests of the uncompressed arrays. [windows.npz](windows.npz) stores each available 20 m scene classification window under `<id>_mask` and each retained 10 m red window under `<id>_red`. The arrays are unsigned 8-bit and little-endian unsigned 16-bit respectively. Load with NumPy and leave pickle disabled.

We queried tile 14SPE, UTM 14N (EPSG:32614), using a point-sized bounding box inside the tile to find products. The image rectangle starts at column 10,240 and row 1,920 of the 10 m grid. Its upper left corner is 702,400 m E, 3,980,820 m N. The 256 × 128 pixel window covers 2.56 × 1.28 km south of Cushing, Oklahoma. We used the same ground rectangle for the 128 × 64 classification grid. The first pixel centre in the red window is (0, 0) in [tanks.csv](tanks.csv). The 53 candidate tank locations and approximate radii were read visually from a [USDA NAIP aerial photograph dated 7 May 2017](https://planetarycomputer.microsoft.com/api/stac/v1/collections/naip/items/ok_m_3509603_nw_14_1_20170507_20170725). The aerial photograph provided geometry only and is not part of the satellite time series. Letters A–E denote local groupings. Operators, products, roof types and operational status are unverified.

## From archive to signal

1. Choose the earliest qualifying product generation per UTC acquisition date, requiring tile cloud cover below 70% and generation within 72 hours. Of 288 selected dates, three lacked the required HTTPS GeoTIFF assets. Of 285 masks, 74 failed the requirement of at least 80% of the window in classes 4–7 (vegetation, bare or built surfaces, water or unclassified). The remaining 211 dates yielded 37, 34, 33, 39, 32 and 36 images by year from 2019 through 2024.
2. We observed bright roofs labelled as probable cloud on otherwise legible images. The regional mask leaves individual pixels untouched, so undetected cloud, haze and snow remain risks. Subtract 1,000 digital counts for processing baselines from 04.00 when the catalogue indicates the offset has not already been applied. Convert to grayscale by multiplying by 255/10,000, rounding and clipping. Use the scene solar angles and subtract 1.33° from solar azimuth for approximate grid convergence. We do not correct individual shifts or viewing parallax.
3. [cushing_images.py](../cushing_images.py) calls the existing adaptive estimator on every native tank. All are below its 15-pixel minimum radius. For a sensitivity experiment, interpolate the full red image eightfold using bilinear weights, transform pixel centres consistently and set nominal spacing to 1.25 m. This keeps distances in the same units. It creates no new spatial detail. Of 11,183 attempts, 4,159 yielded an apparent gap after interpolation. The values in [observations.csv](observations.csv) are algorithm outputs, unsuitable as physical measurements.
4. Of 205 consecutive scene pairs within 30 days, 126 share at least five returned tanks. For each of these, use the median of the earlier minus later apparent gap over the **same tanks**. A positive sign is intended to indicate a build. The set of matched tanks can vary across pairs. The secondary native-pixel contrast uses pixels inside 85% of each radius. Split by the projected solar direction and take the difference of sunward and opposite mean intensities divided by their sum plus one grayscale unit. Use the median of later minus earlier contrast across all 53 tanks. See [pairs.csv](pairs.csv).
5. [stocks.csv](stocks.csv) contains [EIA weekly Cushing commercial crude stocks](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=W&n=PET&s=W_EPC0_SAX_YCUOK_MBBL), in thousands of barrels. Match each acquisition to its nearest Friday. Discard same-Friday pairs or missing endpoints. This [inventory check](inventory_check.csv) uses selected test-period signals and is contemporaneous, not a forecast. It never enters the WTI models.

## Forecast construction

[The evaluation plan](protocol.md) predates price scoring. The satellite cutoff is 00:00 UTC on Friday. For each signal independently, take the newest eligible pair whose later product generation plus 48 hours falls in the preceding seven days. The more restrictive run also requires both catalogue creation times before the cutoff, including for the estimation history. This can discard legitimate observations because some catalogue items were backfilled. None of these times establishes historical user access. In particular, 108 retained products have a catalogue creation year different from their acquisition year.

Use [the original weekly predictions](../forecasts.csv) exactly as archived, including their six-decimal rounding. The target is the **change from Friday spot price to the next Friday**, USD per barrel. The original benchmark is anchored at the Friday price and may fit outcomes ending that Friday. The new signal and its regression use the earlier cutoff and include only training outcomes ending strictly before the origin Friday. The experiment does not assume the current Friday price is known at midnight.

Let $y_t$ be the price change, $b_t$ the archived inventory forecast and $x_t$ the new signal. Each estimation window begins in 2019 and expands over weeks with a signal. Require ten completed training outcomes. The standalone OLS regression has an intercept. The incremental forecast uses only a slope fitted to historical benchmark errors,

$$
\widehat y_t = b_t + x_t
\frac{\sum_{s \in T_t} x_s(y_s-b_s)}{\sum_{s \in T_t} x_s^2}.
$$

With no estimate, the all-week comparison falls back to $b_t$. The paired comparisons omit that week for **every** model. The 2022–24 test follows the existing benchmark's exact Friday and holiday exclusions. [forecasts.csv](forecasts.csv) has one row per eligible Friday for each signal and timing scenario. [scores.csv](scores.csv) reports errors and paired differences against the same-date inventory forecast. Negative differences favour the tested model. The 95% percentile intervals resample circular blocks of four scored observations 5,000 times with seed 42. They describe paired losses conditional on this sample. They do not refit models, account for all design choices or turn irregular observations into consecutive calendar weeks.

## Reproduction

From the project root, run `python cushing_images.py`, `python cushing_backtest.py` and `python cushing_figure.py` in order. This is offline and checks raw window hashes. To independently refresh the source data, use a separate cache and output folder. The request can take several minutes and current catalogue contents or revised stock data may differ.

```bash
python -m pip install rasterio==1.5.2
python cushing_source.py /tmp/cushing-cache /tmp/cushing-rebuild
```

The source builder reads only the relevant windows of each GeoTIFF. The original run used HTTP byte ranges to cache those raster blocks before decoding with Rasterio. The rebuild uses Rasterio's URL window reader directly. Compare the array hashes in the two scene manifests. The original project MIT licence covers the software. Third-party observations remain subject to the upstream terms.
