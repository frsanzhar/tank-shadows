# Cushing at higher resolution

[Main results](../README.md#6-higher-resolution-and-actual-cushing-stocks) · [Design](design.md) · [Source dates](calendar.csv) · [Forecast scores](scores.csv)

The [original study](../cushing/README.md) had repeat visits but no resolved inner shadows at native resolution. Here we ask how much more we can learn when a tank radius spans tens of pixels. Measurement, inventory validation and forecasting require different observations. We keep separate records of which comparisons were possible.

## Sources and rights

Public sources checked on 29 December 2026. The [MIT licence](../LICENSE) covers our software and writing. The source imagery retains the terms below.

* **SpaceEye-T, Cushing Hub, Oklahoma, 20 April 2026.** © 2026 Satrec Initiative, distributed by [SI Imaging Services](https://www.linkedin.com/posts/si-imaging-services_cushing-oil-oklahoma-activity-7464480384764981248-62CY), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) as marked on the images. [Close-up A](preview0.jpg), [close-up B](preview1.jpg) and [overview](preview2.jpg) are the public 800 × 450 JPEG files, preserved with their date and credit lines. [Hashes](sha256.txt). The overview establishes the site layout. We used only the close-ups for measurement. The [comparison](comparison.png) includes resized and annotated crops from close-up B and NAIP. The figure is available under CC BY 4.0.
* **USDA National Agriculture Imagery Program (NAIP)** via [Microsoft Planetary Computer](https://planetarycomputer.microsoft.com/api/stac/v1/collections/naip). These are orthophotographs taken from aircraft. [USDA describes its aerial photography and digital orthophotography as public domain](https://www.fpacbc.usda.gov/geospatial-services/customer-services). [naip.csv](naip.csv) links the four source items and records grid spacing and checksums. We took the collection date from each item and did not treat its timestamp as a verified exposure time. A mosaic can combine multiple flight lines.
* **US Energy Information Administration.** [Weekly Cushing crude stocks excluding the SPR](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=W&n=PET&s=W_EPC0_SAX_YCUOK_MBBL) in thousands of barrels, [workbook](https://www.eia.gov/dnav/pet/hist_xls/W_EPC0_SAX_YCUOK_MBBLw.xls), [frozen extract](stocks.csv), 5 January 2018 through 24 April 2026. The shared observations through 2024 match the earlier extract. The US baseline and [EIA WTI prices via FRED](https://fred.stlouisfed.org/series/DCOILWTICO) come from the [archived forecasts](../forecasts.csv). Revisions and missing release vintages limit historical interpretation.
* The weekly comparison reuses features derived from **modified Copernicus Sentinel data (2019–2024)**. [Original image credits, selection and processing](../cushing/README.md#data-lineage).

### What else was available?

We screened the [Maxar Open Data catalogue](https://maxar-opendata.s3.amazonaws.com/events/catalog.json). None of the 55 [collection envelopes](maxar_extents.csv) intersected 96.80°–96.71° W, 35.90°–35.99° N. This checks the listed public events only. The event metadata come from Maxar Technologies, [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). [Synspective's Cushing sample](https://www.synspective.com/gallery/cushing-usa/) contains radar observations. A dark region in a radar image has different geometry from a sunlight shadow. The [Planet finance example](https://www.planet.com/industries/finance/) shows the site, but the published image asset is labelled 3 m. We could verify a single date of usable sub-metre optical satellite previews. Other archives may contain more dates.

## Which tanks correspond?

The [satellite annotations](satellite_rims.csv) give manually estimated centres and radii in pixels from the top left. We selected 17 clear, complete rim circles, avoiding clipped tanks. IDs beginning with S are local to these previews. The seven E labels were assigned from the pattern of neighbouring tanks, roads and the overview using the [original panel](../cushing/tanks.csv). Candidate roof type and contents remain unverified.

In close-up B we fitted a single rotation, uniform scale and translation to seven matching centres. In image coordinates with positive y downward this is a complex least-squares fit of the form $q_i = a p_i + b$, with the panel coordinates expressed in metres. The fitted scale is 0.613 m per preview pixel and the in-sample centre residual is 1.95 m RMS. This check uses approximate panel locations. It does not measure the optical resolving power, verify the provider's quoted 25 cm resolution, or supply a scale for close-up A.

The [NAIP archive](naip.npz) contains lossless grayscale patches named by ISO date, underscore and tank ID. Each 192 m square is 320 × 320 pixels at 0.60 m or 640 × 640 at 0.30 m. We read RGB from a common 1,980 × 1,320 m window starting at 702,979.8 m E, 3,980,800.2 m N in UTM zone 14N, converted with Pillow's L mode and cropped without resampling. We use the previous UTM positions as approximate seeds. Small datum differences, parallax and the approximate original annotations can shift the apparent centres.

[The measurement script](../submetre_images.py) finds a bright circular strip near each aerial seed. Across 120 directions it scores twice the rim brightness minus the brightness 1.8 m on either side. The coarse search steps 1.2 m across ±9.6 m in each coordinate and ±4.8 m in radius. The second pass searches ±1.2 m at 0.3 m increments. A grid finer than a pixel does not add detail. A roof fitting or a neighbouring ring can win this search.

## How the shadow test works

1. Run the [unchanged inner-edge estimators](../tank.py) on original grayscale and in a separate exploratory pass after mapping the local 5th and 95th percentiles to 0 and 255. The square extends two radii each side of the centre, clipped to image bounds. The stretch was motivated by rejection on the 2025 images. Its performance should be checked on new scenes.
2. For each date and processing mode, estimate the direction away from the sun by taking the circular mean of directions to dark pixels at 1.1, 1.2 and 1.3 radii. Weight each by the amount its grayscale value falls below 110. The opposite bearing points toward the sun relative to the image top. We pool both satellite close-ups, assuming a common orientation. We use only pixel widths. The neutral scale and elevation arguments in the code affect the discarded metric gap.
3. For the exterior check, trace 31 parallel lines outward from the opposite rim starting at 3.5 px and stopping before 1.4 radii. Require three initial samples below 100 followed by a run of three samples at or above 100. Take the median transition across at least 16 valid lines. Reject if the median absolute deviation exceeds the larger of 3 px and one quarter of the width. This shorter search differs from the Durban procedure. The ground and shell can be confused.
4. Retain $1-w_{in}/w_{out}$ only when both widths exist and the inner width does not exceed the exterior. In a sensitivity check, estimate each exterior width as its radius times the frame median of observed exterior width divided by radius. This assumes comparable height-to-radius ratios within the frame. It can also hide a faulty measurement. Neither version corrects perspective or establishes capacity.
5. Take the median of **within-tank** changes for common returns. Empty cells remain missing. The index can be zero. Match acquisition days to the nearest EIA Friday, at most three days away, only for retrospective comparison. [changes.csv](changes.csv) includes shifts of both stock observation dates by one week in either direction, added as a timing sensitivity. No long interval enters the weekly forecast.

| Date | Source | Attempts | Raw adaptive | Raw fixed | Stretched adaptive | Stretched with own exterior |
|---|---|---:|---:|---:|---:|---:|
| 12 Aug 2019 | NAIP 0.60 m | 53 | 2 | 0 | 26 | 23 |
| 6 May 2021 | NAIP 0.60 m | 53 | 14 | 0 | 26 | 17 |
| 15 Jun 2023 | NAIP 0.30 m | 53 | 11 | 1 | 20 | 4 |
| 15 Apr 2025 | NAIP 0.60 m | 53 | 0 | 0 | 39 | 39 |
| 20 Apr 2026 | SpaceEye-T previews | 17 | 10 | 11 | 13 | 11 |

The [458 rows](observations.csv) are two treatments of **229 tank views**. They yield four time intervals, of which three use aircraft at both ends. With stretched images and the pooled exterior, the matched counts are 13, 12, 17 and 4 and the median changes are +16.66, −1.40, +7.74 and +27.07 percentage points. The second interval changes sign relative to the individual exterior check. Both variants report a rise during the largest EIA draw. A stable regional estimate would need less sensitivity to the normalization and better representation of hub capacity.

## Weekly experiment

The [calendar](calendar.csv) fails the original 30-day rule before any sub-metre price regression can be fitted. The [weekly code](../submetre_eval.py) instead uses the previously studied Sentinel-2 series. All models use the same eligible signal dates for estimating corrections, starting in 2019. The national baseline itself is frozen. At 00:00 UTC on Friday $t$ let $L_t = S_{t-14}-S_{t-21}$ for local EIA stocks in thousands of barrels and let $X_t$ be the previous Sentinel-2 adaptive proxy available under the [original generation-time assumption](../cushing/protocol.md). Two related questions have different targets.

* **Inventory.** Estimate the change $S_t-S_{t-7}$ ending on Friday $t$. Compare zero change and ordinary least squares with intercept on either $L_t$ alone or both $L_t$ and $X_t$. This is a nowcast under assumed publication delays.
* **WTI.** Start from the section 4 national forecast. Fit its prior errors (realised minus forecast) on $L_t$, $X_t$ or both without another intercept. Add each fitted correction to the national forecast. The target is the next Friday's WTI spot price less this Friday's price, in USD per barrel.

For both tasks require at least ten earlier samples with origin plus seven days strictly before the new origin. The origin's local inventory outcome is never a predictor. [weekly.csv](weekly.csv) contains the 64 joint test observations. Fields ending in `image` always refer to the earlier **interpolated Sentinel-2 proxy**. [scores.csv](scores.csv) gives paired errors against each stated reference. Negative differences favour the candidate. The descriptive 95% intervals use 5,000 circular moving-block bootstrap replicates of the paired loss differences, with four scored observations per block and seed 42. Irregular dates, small samples, model selection and revised data all limit inference.

## Reproduction

From the repository root with [requirements](../requirements.txt) installed, these commands work offline.

```bash
python submetre_images.py
python submetre_eval.py
python submetre_figure.py
python -m unittest -v
```

The first script verifies the JPEG hashes and digests of the grayscale arrays in tank ID order. The second reads the frozen EIA inputs, original image pairs and national price benchmark. The third draws all four common returns from the mixed interval using the contrast-adjusted measurements over the original tones.

To rebuild the NAIP patches and EIA extract in a separate directory, run the optional online step below with `curl` on the system path. It requests temporary public access from Planetary Computer at runtime. No private account or saved access URL is required. Compare the patch digests in both copies of `naip.csv`. Source revisions can change the extract.

```bash
python -m pip install rasterio==1.5.2
python submetre_source.py /tmp/submetre-rebuild
```
