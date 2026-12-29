# Tank Shadows

### Can a satellite see an oil inventory change before the market prices it in?

A shadow on a floating roof can reveal how far the roof sits below the rim. The hard part is deciding where the shadow ends when the roof itself is dark. We tested two ways of making that decision on **149 satellite crops of 40 tanks** near Durban, South Africa.

![Three new cases. Adaptive contrast finds the visible edge on A01 and C04 but overshoots a short shadow on A02.](validation/edges.png)

*Orange shows the fixed threshold, teal the adaptive detector and white the approximate visual reading. A02 illustrates a failure. Cropped and annotated imagery © Maxar Technologies 2022, [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). [Sources](validation/README.md).*

**Field result.** On 27 new dark views with visually readable edges, the adaptive method came within 10 pixels of the visual reading **20 times**, up from **4** for the original method. These are comparisons with approximate image annotations. We lack the gauge readings needed to validate oil volumes.

**XGBoost follow-up.** On the ten 2026 Fridays with both satellite signals, XGBoost lowered WTI error from \$6.26 to \$5.88 per barrel versus the joint regression. Inventory-only XGBoost did better at \$5.36. The combined trees also raised both inventory errors versus the regression. [Compare the models on shared dates and all eligible weeks](#9-xgboost-at-cushing).

**Linear combined forecast.** Radar and optical signals together reduced next-week inventory error by about 22,000 barrels against a control trained on the same dates. The uncertainty intervals include zero. WTI error barely changed in 2022–24 and rose in the 2025 check. [See the paired comparison](#8-combining-radar-and-optical-observations).

**Cushing radar result.** Across 251 historical Sentinel-1 images we measured changes in radar returns around the original 53 tanks. The radar signal tracked some inventory movements between passes ($r=+0.401$ in 2022–24). On 81 forecast Fridays, adding radar raised average WTI error from \$3.502 to \$3.522 per barrel. [See the radar study and timing correction](#7-sentinel-1-radar-over-cushing).

**Earlier Cushing price test.** In 211 historical Sentinel-2 scenes, the tanks were too small for the native detector. An interpolated version raised weekly WTI forecast error from \$3.945 to \$3.994 per barrel on 64 matched dates. [See the Cushing backtest and its limits](#5-cushing-satellite-backtest).

**Higher-resolution follow-up.** One public SpaceEye-T date and four aerial surveys allowed a limited check against actual Cushing stocks. The adjusted index missed both inventory draws. [See the comparison](#6-higher-resolution-and-actual-cushing-stocks).

[Model comparison](#3-dark-roofs-and-local-contrast) · [Price benchmark](#4-does-inventory-help-forecast-wti) · [WTI backtest](#5-cushing-satellite-backtest) · [Radar](#7-sentinel-1-radar-over-cushing) · [Combined study](#8-combining-radar-and-optical-observations) · [XGBoost](#9-xgboost-at-cushing) · [Reproduce](#10-reproduce-the-work) · [MIT license](LICENSE)

## 1. From sunlight to barrels

Consider an open cylindrical tank with an external floating roof. Sunlight grazing the upper rim reaches the roof after travelling a horizontal distance $w$. If the solar elevation above the horizon is $\alpha$, elementary trigonometry gives

$$
g = w \tan(\alpha), \qquad
f = 1 - g/H, \qquad
V = \pi R^2 (H-g).
$$

Here $g$ is the vertical gap between rim and roof, $H$ the floor-to-rim height and $R$ the inner radius. With dimensions in metres, $V$ is in cubic metres. Multiply by about 6.29 for barrels. This idealised cylinder treats the roof surface as the liquid surface. Roof draft, minimum operating height and tank calibration matter for physical inventory. A fixed roof hides the signal entirely.

The introduction of [Monitoring of Oil Tank Filling with Spaceborne SAR using Coherent Scatterers](https://elib.dlr.de/142408/1/IEEE%20JSTARS%20-%20Oil%20storage.pdf) describes the optical principle and its viewing constraints. That paper develops a radar method. This implementation uses optical brightness only.

### Why measure lines instead of dark area?

In a vertical view the illuminated region is the intersection of the roof disk with a copy of the rim disk translated away from the sun. Along any parallel chord where both edges remain visible, the translation has the same length. A count of dark pixels would also depend on the curved boundary and on unrelated objects such as stairs.

The original fixed-threshold model in [tank.py](tank.py) samples 31 parallel lines across the central half of the diameter. Starting 1.5 pixels inside the sunward rim, it requires two dark samples followed eventually by three consecutive bright samples. It takes the median edge distance across at least 21 usable lines. The median absolute deviation (MAD) describes agreement between lines. It cannot detect a common bias in the assumed rim position.

For the synthetic example in [crop.png](crop.png), 43 pixels at 0.30 m/pixel and 35° solar elevation imply a 9.03 m gap in an 18 m tank, or **49.82% fill**. A one-pixel width error alone shifts fill by about 1.17 percentage points. Even perfect edge detection cannot correct an erroneous solar angle.

### What the simulation checks

![Synthetic roofs at 20, 50 and 80 percent fill with measured shadow widths in orange](experiment.png)

*Controlled example with the sun to the right. The inner shadow narrows as the roof rises.*

[demo.py](demo.py) renders the intersection of two disks, adds Gaussian noise and blurs the result. Five noise seeds × eight compass directions × three elevations (25°, 45°, 60°) × three fill levels (20%, 50%, 80%) give 360 cases. Mean absolute error was **0.275 percentage points**, with a maximum of **0.925**. All cases returned estimates.

The renderer and estimator share a physical model, exact metadata and strong contrast. The result checks code consistency. Real imagery introduces haze, uneven lighting, parallax and roof fittings. Thin shadows can disappear, while a fully shaded roof has no visible boundary. Rejected observations should remain missing. Substituting zero would manufacture inventory draws.

## 2. The original Durban experiment

On 14 April 2022, the shadow inside a storage tank in Durban measured 54 pixels. Six days later it measured 73. A longer shadow might mean the roof had fallen. But the shadow **outside the same tank** had grown almost proportionally, from 73 to 98 pixels. The wall had presumably stayed the same height. What else had changed?

![WorldView crops of B09 on two dates and a failure on B08. Teal lines measure the inner shadow and amber lines the external shadow.](durban/comparison.png)

*Left and centre show tank B09. On the right, the algorithm crosses much of B08's illuminated roof before finding a bright edge. Lines show median widths placed on the central transect. Cropped and annotated imagery © Maxar Technologies 2022, [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). [Source files and attribution](durban/README.md).*

### What was observed?

The [Maxar Open Data Program](https://registry.opendata.aws/digital-globe-open-data/) released imagery of the April 2022 floods in South Africa. We identified two acquisitions covering the same storage sites near the old Durban airport. [South Africa’s energy regulator](https://www.nersa.org.za/files/files/2025/07/NATCOSReasonsforDecision_PublicVersion.pdf#page=4) identifies a 15-tank crude storage facility at the airport. [Engen's filing](https://engen-admin.engen.co.za/storage/app/uploads/public/627/d13/c41/627d13c41025f872620626.pdf#page=11) describes crude and other petroleum products at the South Tank Farm. These sources establish local context. Neither provides day-specific contents for the individual roofs in our sample.

| Acquisition, UTC | Sensor | Sun elevation | Sun azimuth | Off nadir | Sensor GSD |
|---|---|---:|---:|---:|---:|
| [14 Apr 2022, 08:01:42](https://maxar-opendata.s3.amazonaws.com/events/southafrica-flooding22/ard/36/213131031222/2022-04-14/104001007602E200.json) | WorldView-3 | 42.0° | 39.7° | 15.0° | 0.33 m |
| [20 Apr 2022, 08:11:39](https://maxar-opendata.s3.amazonaws.com/events/southafrica-flooding22/ard/36/213131031222/2022-04-20/10300100D1983D00.json) | WorldView-2 | 41.7° | 35.0° | 11.9° | 0.49 m |

Both delivered RGB rasters have a **0.30517578125 m grid spacing**, from the visual asset transform. This spacing determines distances between pixels. Native ground sampling distance (GSD) describes the underlying acquisition. A fine output grid cannot restore lost detail. We subtract approximately 1° from true solar bearings to work in UTM zone 36S grid coordinates. The model assumes a vertical view, so the off-nadir angles make the reported gaps approximate. [Maxar metadata guide](https://developers.maxar.com/docs/specifications/ard-user-guide/ard-output-files/tile-metadata).

We matched 15 airport tanks (A) and 14 coastal tanks (B) by layout across both dates. Five obvious domes were retained as negative controls. The other 24 are **candidates** for an exposed roof. Dark surfaces, water, discoloration and structural details can all mimic shadow. Radius and centre were annotated per scene. This is a selected sample from two nearby sites during a flood, with repeated measurements on the same tanks.

### How often did the model return a width?

We kept the original grayscale threshold of 115 and the 21-of-31 line requirement. The [shadow-only function](tank.py) stops before applying the tank-height constraint because individual shell heights are unknown. It preserves the original edge rule. Blank numeric cells mean the edge was unresolved.

| Observation | 14 April | 20 April | Combined |
|---|---:|---:|---:|
| Candidate widths returned | 18 / 24 | 13 / 24 | 31 / 48 (64.6%) |
| Candidate widths unresolved | 6 / 24 | 11 / 24 | 17 / 48 |
| Dome widths returned | 0 / 5 | 0 / 5 | 0 / 10 |

Only **9 of 24 candidates** yielded a width on both dates. Summing every available reading would compare different tanks. Even a matched sample would favour roofs whose surface contrast happens to suit both sensors.

### How close were the visible edges?

Before scoring, we read the centreline edge to the nearest five pixels on five relatively clear tanks per date. These approximate AI visual readings share the same images and rim annotations as the model. They are a small diagnostic comparison with the median across transects. They have no independent ground truth.

| Tank | 14 Apr visual | 14 Apr model | 20 Apr visual | 20 Apr model |
|---|---:|---:|---:|---:|
| A10 | 45 | 47 | 60 | 60 |
| B01 | 55 | 66.5 | 70 | 82 |
| B08 | 60 | **174** | 75 | unresolved |
| B09 | 55 | 54 | 70 | 73 |
| B10 | 60 | 69 | 80 | 86 |

All values are in pixels. Across the nine returned comparisons, the median absolute difference was **6 px**, the mean **17.61 px** and the maximum **114 px**. On [B08](durban/crops/2022-04-14_B08.png), the illuminated roof is so dark that the algorithm appears to follow it to the opposite wall. The transects agree with one another fairly well (MAD 6 px) despite finding the wrong boundary.

Lowering the threshold to 90 reduced the mean difference to 3.29 px **among seven returned comparisons**. Overall coverage fell to 24/48. Different thresholds retain different observations. Choosing the lowest error here would tune on the same examples used to evaluate it. [Five-threshold summary](durban/summary.csv) · [All 290 attempts](durban/sweep.csv).

### Can the outer shadow expose a mistake?

We added this exploratory diagnostic **after** seeing the baseline failures. On level ground, under the same ideal geometry as section 1, the wall casts an exterior shadow of length $H / \tan(\alpha)$. The inner shadow is proportional to the smaller rim-to-roof gap. Thus a physically consistent pair should satisfy

$$
0 \leq w_{\mathrm{in}} \leq w_{\mathrm{out}}, \qquad
f_{\mathrm{apparent}} = 1 - \frac{w_{\mathrm{in}}}{w_{\mathrm{out}}}.
$$

[check_shadows.py](check_shadows.py) measures outward from the down-sun rim along the same 31 lines. It skips the first 12 pixels to clear the wall, requires three dark samples, then searches for three successive samples at or above 65 through 110.5 px. It abstains with fewer than 21 valid lines or a MAD above 10 px. These are exploratory choices. Dark roads, berms, standing water and nearby structures can alter the exterior edge.

| Outcome for 31 baseline returns | Count | Interpretation |
|---|---:|---|
| Inner longer than outer | 12 | At least one measurement or assumption is suspect |
| Exterior inconclusive | 6 | Insufficient evidence for this check |
| Inner no longer than outer | 13 | Passes one necessary condition only |

For **B09**, using the inner shadow alone suggests that the gap grew from 14.84 to 19.85 m. Yet the corresponding ratios imply apparent fill fractions of 26.0% and 25.5%. Both shadows changed by about a third while sun elevation moved only 0.3°. The satellite viewing direction changed from 103.1° to 223.5°. Parallax, the edge rule and background changes are plausible contributors. Two observations cannot disentangle them. For **B08**, the pair 174/72 violates the inequality outright. We retain that result in the data instead of clipping it into a plausible range.

[All 58 crops](durban/crops) · [Rim annotations](durban/rims.csv) · [Original results](durban/measurements.csv) · [Exterior checks](durban/exterior.csv) · [Provenance and reuse terms](durban/README.md)

## 3. Dark roofs and local contrast

### Why the original rule fails

A sunlit patch of dark paint can be dimmer than the threshold of 115. When the detector keeps looking for a bright patch, it can cross the entire roof and stop near the far wall. On B08 on 14 April, the original width was 174 px, the approximate visual reading was 60 px and the new result is 63 px. This case motivated the change, so it belongs to the development set.

The [adaptive detector](tank.py) uses the same 31 sun-aligned transects. Each begins at its own rim intersection so that a common shadow length should line up across the tank. Let $L$ and $R$ denote mean grayscale intensity in adjacent five-pixel windows before and after a possible edge. We score the local increase with

$$
C = \frac{R-L}{R+L+50}.
$$

A rise from 15 to 55 gives a score of 0.33 even though both sides are below 115. The constant dampens small fluctuations near black. We require a rise of at least 10 levels, $C \geq 0.10$, $L \leq 95$ and $R \geq 28$. A bright start also disqualifies a line. These empirical settings depend on the radiometry and resolution of the imagery.

The algorithm searches for a boundary shared across the transects, allowing a linear tilt of up to 0.6 pixels per pixel of lateral displacement. It maximises the sum of eligible scores and refines the winning centre distance using the median offset to the strongest raw increase within two pixels. A return requires at least 16 supporting lines and a total score of 3.5. The centre search spans 5 pixels to 1.5 radii. Very thin or extensive shadows may therefore go unresolved or be mistaken for another feature. The tilt allows modest misalignment but does not correct off-nadir geometry.

### What counted as an improvement?

We froze the [comparison plan and detector](https://github.com/frsanzhar/tank-shadows/commit/bfc9a94) before scoring new images and [recorded the visual readings](https://github.com/frsanzhar/tank-shadows/commit/ca9861a) separately. The original 58 crops informed the design. The new set contains **91 crops from five additional tiles**. Two passes revisit the original 29 tanks. Three tiles cover 11 previously unseen tanks in cluster C. Some tiles share an overpass, and all observations come from the same region and month. See the [source inventory and extraction instructions](validation/README.md).

We classified a view as dark if the 75th percentile of grayscale inside 55% of the tank radius was below 115. This describes image appearance. A deep shadow on light paint can qualify. We excluded 16 dome controls from candidate counts. Of 75 candidate observations, 56 had a legible centreline edge. The AI assistant read those edges on enlarged, sun-aligned images with five-pixel ticks. The readings and algorithms share rim annotations, so a misplaced rim can bias both. No independent surveyor or gauge verified these readings.

The main comparison counts estimates within 10 pixels of the visual reading across **all labelled views**, including abstentions in the denominator. Ten pixels represent two ruler intervals, or about 3.05 m in the image plane. The second comparison uses only the exact same labelled views on which both methods returned a width.

| New observations | Fixed threshold | Adaptive contrast |
|---|---:|---:|
| Within 10 px on dark views | 4 / 27 | **20 / 27** |
| Within 10 px on brighter views | 25 / 29 | **28 / 29** |
| Within 10 px overall | 29 / 56 | **48 / 56** |
| Mean absolute difference on 40 common returns | 16.63 px | **1.75 px** |
| Widths returned on all candidates | 48 / 75 | 55 / 75 |
| Widths returned on dome controls | 0 / 16 | 0 / 16 |

On the **27 dark labelled views**, the fixed model missed the tolerance eight times and abstained 15 times. The adaptive model missed three times and abstained four times. On the 11 dark cases both returned, mean absolute difference fell from 45.32 to 1.09 px. This small overlap omits several difficult cases. On the previously unseen cluster C, 20 of 25 labelled views met the tolerance with the original method and 24 with the adaptive one.

### Where does the new rule still fail?

On [A02 in the GeoEye-1 view](validation/crops/2022-04-20_GE01_2_A02.png), the adaptive method returned **91 px** against a visual reading near **10 px**. The original abstained. This view was 30.1° off nadir and the roof was mottled. A brightness transition inside the roof can look like a coherent shadow edge. The outer shadow measured 68 px, which also calls the 91 px result into question. This case disappears from the common-return metric. Across all 52 labelled adaptive returns the mean absolute difference was 3.97 px.

The exterior check flagged two widths for each model and was inconclusive on 19 fixed and 22 adaptive returns. Neither method used it to select predictions. The development set also shows a trade-off. Candidate returns there fell from 31 to 27 out of 48, although all ten adaptive readings with visual references were within tolerance. The evidence supports better edge localisation on this sample. It cannot quantify liquid-level accuracy, stored volume or trading performance.

In the [controlled experiment](validation/synthetic.csv), both methods returned all 360 original cases with 0.275 percentage points of mean absolute fill error. After multiplying every grayscale value by 0.32, the fixed method abstained on all 360. The adaptive method retained all 360 at the same rounded error. Uniform dimming isolates the threshold failure and leaves out real roof texture, sensor changes and parallax.

[Predictions and visual references](validation/predictions.csv) · [Results by scene and brightness](validation/summary.csv) · [Comparison code](compare.py) · [All new crops](validation/crops)

## 4. Does inventory help forecast WTI?

> **Timing note.** Sections 4–6 reproduce the original price benchmarks. Their national component can use a price observed later on the forecast Friday. [Section 7](#7-sentinel-1-radar-over-cushing) corrects this issue for the radar and optical comparisons.

A build might reflect weak demand and precede falling prices. Alternatively, firms may store crude because they already expect higher future prices. The same observed build can therefore have different implications. A public statistic may also have been anticipated. We start with a deliberately simple test of incremental predictive information.

[weekly.csv](weekly.csv) combines [EIA weekly US commercial crude stocks excluding the Strategic Petroleum Reserve](https://www.eia.gov/dnav/pet/hist_xls/WCESTUS1w.xls) with [EIA daily Cushing WTI spot prices via FRED, DCOILWTICO](https://fred.stlouisfed.org/series/DCOILWTICO). Stocks are converted from thousands to millions of barrels. Prices are nominal USD per barrel. The sample covers 2000–2024. A week enters only when both Friday prices exactly seven days apart and both required stock readings exist. Holidays thus create gaps.

For Friday $t$, the target is the dollar change to the following Friday. Dollar changes remain defined even at zero or negative prices. We regress

$$
P_{t+7}-P_t = a + b (S_{t-14}-S_{t-21}) + \varepsilon_{t+7}
$$

with subscripts in calendar days. The two-week lag allows time for reporting, at the cost of freshness. The downloaded series may contain revisions. This is a retrospective exercise without historical release vintages or a verified execution time.

[benchmark.py](benchmark.py) begins with 596 training pairs. At each test origin it refits ordinary least squares using only earlier pairs whose outcomes have matured by that Friday. The historical mean uses the same expanding window. The no-change model predicts zero. See [all 479 forecasts](forecasts.csv) from January 2015 through December 2024.

| Forecast | Mean absolute error ($/bbl) | Root mean squared error ($/bbl) |
|---|---:|---:|
| No change | 2.4049 | **3.3864** |
| Historical mean change | **2.4022** | 3.3878 |
| Mean plus inventory change | 2.4034 | 3.3899 |

Adding inventory to the mean worsened both scores. Against no change, the tiny absolute-error improvement reversed when larger misses received more weight. These are descriptive comparisons without a significance test. They offer little reason to prefer this specification. A national series also measures a different population from the visible tanks at one terminal.

## 5. Cushing satellite backtest

### Can this model improve a weekly oil price forecast?

**We found no improvement.** Across 64 matched weeks in 2022–24, adding the satellite signal increased mean absolute error by **\$0.048 per barrel**. The distinction between observing a tank and measuring its roof matters here. The available historical satellite data resolve the tank layout, but the inner shadow is often smaller than one pixel.

![Three historical red-band images of the same Cushing tanks and the weekly change in absolute forecast error when the image signal is added](cushing/comparison.png)

*Contains modified Copernicus Sentinel data (2019, 2021, 2024). Each image shows the same 720 × 640 m window. The lower panel subtracts the national-inventory model's absolute error from the combined model's error. Bars above zero mean the image signal made the forecast worse. Months with little coverage are visible as gaps.*

### What the satellites could measure

We located 53 candidate tanks using a [May 2017 USDA aerial survey](https://planetarycomputer.microsoft.com/api/stac/v1/collections/naip/items/ok_m_3509603_nw_14_1_20170507_20170725) and kept the coordinates fixed. The time series comes from [Copernicus Sentinel-2](https://registry.opendata.aws/sentinel-2-l2a-cogs/). After availability and regional cloud screening, **211 images from 2019–24** covered the panel. The [scene manifest](cushing/scenes.csv) records all 288 selected dates and identifies the three unavailable and 74 screened-out products.

At [10 m per red-band pixel](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/S2L2A.html), the annotated radii are 3.0–4.2 pixels. The published adaptive detector requires at least 15. **All 11,183 native observations failed that requirement.** For scale, a 5 m vertical gap at 45° solar elevation casts a 5 m shadow. That spans half a Sentinel-2 pixel. A direct historical price test of the high-resolution detector therefore remains open.

We tested two observable substitutes and kept them separate.

1. **Interpolated adaptive signal.** Enlarge each red-band window eightfold by bilinear interpolation and apply the existing detector with the corresponding pixel scale. It returned 4,159 apparent gaps. Interpolation adds no optical detail. These outputs can reflect mixed pixels, roof brightness and registration errors. For consecutive observations up to 30 days apart, require at least five of the same tanks on both dates. Take the negative median gap change, so a rising roof gives a positive signal. Of 205 pairs, 126 qualified.
2. **Native brightness contrast.** Divide the inner disk of each tank into sunward and opposite halves. Track the change in their normalised brightness difference across the fixed panel. This comparison needs no resolved shadow edge.

A useful intermediate question is whether these proxies follow **local inventory changes**. Matching each acquisition to the nearest [EIA Cushing stock observation](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=W&n=PET&s=W_EPC0_SAX_YCUOK_MBBL) gave a Pearson correlation of −0.016 for the adaptive signal (52 comparisons) and −0.028 for brightness contrast (69). The local series covers more tanks than the sample. Some image intervals overlap. These [diagnostics](cushing/inventory_check.csv) are descriptive, and local stocks stay out of the section 5 price models.

### A comparison on identical Fridays

We [recorded the rules before scoring](https://github.com/frsanzhar/tank-shadows/commit/38af0d5) after inspecting the 2019 images and the previous benchmark. Assume each product becomes usable 48 hours after generation. Each Friday at 00:00 UTC take the newest qualifying signal from the preceding week. Fit on completed outcomes from 2019 onward with at least ten training weeks. The target remains the following Friday's WTI spot price minus the current Friday's price. The standalone model fits an intercept and slope. The combined model adds a slope times the image signal to the **archived** inventory forecast, fitting that slope to earlier forecast errors.

Section 4's \$2.4034 inventory MAE spans 479 weeks starting in 2015. Comparing it directly with an image model scored only on later, more volatile dates would confound date selection with model quality. The following rows use exactly the same **64 Fridays**, with errors in USD per barrel.

| Forecast | MAE | RMSE |
|---|---:|---:|
| No price change | 3.9452 | 5.6173 |
| Historical mean change | 3.9495 | 5.6205 |
| Original US inventory model | 3.9454 | 5.6155 |
| Interpolated adaptive signal alone | 4.0350 | 5.6813 |
| US inventory plus adaptive signal | 3.9935 | 5.6452 |

The combined model reduced absolute error in **22 of 64 weeks**. A four-observation moving-block bootstrap gave a descriptive 95% interval of **+\$0.011 to +\$0.085 per barrel** for the increase in MAE. The interval is conditional on the available observations and modelling choices. It does not establish a general effect of satellite imagery.

### How much did coverage and timing matter?

* **Missing weeks.** The adaptive signal was available for 64 of 147 eligible test weeks, with no matched forecasts in May, June or July. Using the original inventory forecast whenever the image signal was absent raised full-period MAE from 3.3213 to 3.3422.
* **Archive timing.** For 108 of the 211 retained images the catalogue creation year differed from the acquisition year. Requiring both catalogue records to exist before the Friday cutoff, including in training, left 30 test weeks. MAE rose from 2.6163 to 2.7395. The paired interval included zero. Catalogue backfills make this a sensitivity check. Neither timestamp establishes exactly when a historical user could obtain a scene.
* **Native contrast.** On its own 83 matched dates, adding brightness contrast changed MAE from 3.5685 to 3.5714. That small difference is consistent with no gain.

For this sample, retaining the original benchmark is the better-supported decision. The failed inventory check leaves a measurement problem unresolved. The evidence cannot distinguish a weak oil-market relationship from the loss of information at 10 m resolution.

[Methods and image credits](cushing/README.md) · [Tank-level observations](cushing/observations.csv) · [Image pairs](cushing/pairs.csv) · [Weekly forecasts](cushing/forecasts.csv) · [All model scores](cushing/scores.csv)

## 6. Higher resolution and actual Cushing stocks

**Does seeing a sharper edge solve the forecasting problem?** A satellite price test needs observations that are both detailed enough to measure a roof and frequent enough to measure a change before the next forecast. The public sources we located satisfy these conditions separately.

[SI Imaging Services](https://www.linkedin.com/posts/si-imaging-services_cushing-oil-oklahoma-activity-7464480384764981248-62CY) published two close-ups and an overview from **20 April 2026**, outside the 2019–24 backtest. The provider quotes 25 cm for SpaceEye-T. The public files are reduced JPEG previews. Matching seven centres to our earlier map gives approximately **0.61 m per displayed pixel** in the overlapping close-up. The adaptive detector returned 10 widths in 17 attempts across the two close-ups, versus 11 for the fixed method. These counts measure coverage. We have no independent roof readings for this date.

For sub-metre optical imagery that leaves **one satellite date, zero satellite changes and no weekly WTI score**. The original rule requires two observations within 30 days. The closest pair, even allowing aircraft, is 370 days apart. Repeating a preview or carrying a year-old reading into each Friday would manufacture a sample.

### Do the observed shadows track EIA inventory?

[USDA aerial surveys](submetre/naip.csv) at 0.30–0.60 m per pixel give four additional dates over the original 53 tanks. The images reveal a second problem. On unadjusted pixels, the adaptive method returned 27 widths across 212 attempts, including **zero** in 2025 despite visible shadows. Only one tank had usable inner and exterior widths across any adjacent surveys. After seeing this failure we tested a local contrast stretch. It raised coverage to 111/212. In 2025, 18 of 39 returned widths were exactly seven pixels, a warning that the algorithm can select a rim feature repeatedly.

![Four matched tanks with inner and exterior widths on 15 April 2025 from an aircraft and 20 April 2026 from a satellite](submetre/comparison.png)

*The lines place measured widths on the central chord. The images show the original tones and the readings use the contrast stretch. For E14 the exterior line extends into the surrounding ground in 2026. An overlong exterior reading inflates the index. USDA NAIP 2025 and SpaceEye-T © 2026 Satrec Initiative, distributed by SI Imaging Services, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Cropped, resized and annotated. [Sources and methods](submetre/README.md).*

Without verified acquisition times or wall heights we used section 2's dimensionless index, $1-w_{\mathrm{in}}/w_{\mathrm{out}}$. We matched the same tanks at both ends of each interval and took the median of their individual changes. A positive reading suggests a rise. The comparison series is [EIA weekly Cushing crude stocks excluding the SPR](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=W&n=PET&s=W_EPC0_SAX_YCUOK_MBBL) on the nearest Fridays. The index uses percentage points and the EIA series covers the entire hub in millions of barrels. Only direction is comparable here.

| Image dates | Source | Common tanks | Index change (pp) | EIA change (million bbl) |
|---|---|---:|---:|---:|
| Aug 2019 to May 2021 | Aircraft | 9 | +13.16 | +1.084 |
| May 2021 to Jun 2023 | Aircraft | 1 | +38.05 | −3.870 |
| Jun 2023 to Apr 2025 | Aircraft | 4 | +5.26 | −17.016 |
| Apr 2025 to Apr 2026 | Aircraft to satellite | 4 | +12.46 | +5.549 |

The adjusted index rose in **every interval**, missing both draws. Only the first interval met the five-tank threshold, and moving both EIA dates one week earlier reverses the sign of that build. In the mixed comparison, two tank readings rose and two fell. Using a shared exterior-to-radius ratio within each frame gave more matches but still missed the largest draw. Four intervals with changing membership give little evidence of reliable inventory measurement. [All variants, dates and tank IDs](submetre/changes.csv).

### Does the earlier satellite signal add information beyond local inventories?

We can test this narrower question on the **same 64 Fridays** as section 5. We added the weekly change in actual Cushing stocks ending 14 days before each forecast, using the national benchmark's lag. We fitted corrections to earlier national forecast errors using local inventory, the earlier interpolated Sentinel-2 signal, or both. The higher-resolution images play no part in these regressions.

| Forecast of next week's WTI change | MAE (USD/bbl) | RMSE (USD/bbl) |
|---|---:|---:|
| Original US inventory model | 3.9454 | **5.6155** |
| US + Sentinel-2 | 3.9935 | 5.6452 |
| US + lagged Cushing stocks | **3.8687** | 5.6415 |
| US + lagged Cushing stocks + Sentinel-2 | 3.9140 | 5.6716 |

Adding local inventories reduced MAE by \$0.0767 per barrel, though RMSE rose and the paired 95% interval for the MAE difference included zero (−0.1905 to +0.0292). Holding local inventories in the model, **adding imagery raised MAE by \$0.0453** (interval +0.0123 to +0.0806). It helped on 20 of 64 dates. The combined model's advantage over the original benchmark therefore gives no evidence of an image benefit.

We also simulated a forecast of **the current Friday’s change in Cushing inventory** using the same information cutoff. On those 64 dates the no-change MAE was 1,029.2 thousand barrels. Using lagged Cushing changes reduced it to 953.7 thousand. Adding the image signal raised it to 955.5 thousand, a difference of +1.7 thousand barrels (interval −3.8 to +8.1 thousand). The result is consistent with no gain. This weekly target differs from section 5's stock change between image dates.

[Study design](submetre/design.md) · [Public imagery and data lineage](submetre/README.md) · [Tank measurements](submetre/observations.csv) · [Weekly forecasts](submetre/weekly.csv) · [Paired errors and intervals](submetre/scores.csv)

## 7. Sentinel-1 radar over Cushing

### What changes when we use radar?

Optical imagery needs sunlight and a clear view of a narrow shadow. [Sentinel-1](https://documentation.dataspace.copernicus.eu/Data/SentinelMissions/Sentinel1.html) supplies its own illumination and can observe through clouds. That addresses missing observations. Whether the radar return contains useful inventory information is a separate empirical question.

We extracted **251 radar scenes from 2019–24** from the [public terrain-corrected collection](https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-1-rtc). All cover the original 53 Cushing tank locations on ascending orbit 34. We used the 170 Sentinel-1A scenes for the main comparison. The other 81 come from Sentinel-1B, which ceased collecting before the test period. We kept its observations for a training sensitivity check.

A radar pulse can reflect from the ground and the near tank wall, or from the floating roof and the inner wall on the far side. In high-resolution radar, [these reflections can move relative to one another](https://elib.dlr.de/142408/) as the roof rises. Our data provide intensity on a 10 m grid with approximately 20 × 22 m resolution. A tank spans only a few resolution elements. We therefore estimated where the power was concentrated on each side, subtracted the near-side position from the far-side position, and tracked the mean change across the same tanks. A positive offset change suggests a shift toward the sensor on the far side. Bright pipework, moisture and speckle can also move that estimate. We cannot convert it into barrels.

![Sentinel-1 radar view of Cushing, comparison with EIA changes and weekly forecast errors](radar/comparison.png)

*Contains modified Copernicus Sentinel data (2022), terrain correction by Catalyst, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Orange circles identify 16 of the 53 candidates. The scatterplot compares changes between passes, while the error estimates use weekly targets. [Data, measurement and timing](radar/README.md).*

### What was knowable on Friday?

We [specified the comparison](radar/protocol.md) before scoring radar, after inspecting sample images and the previous studies. At 00:00 UTC each Friday, take the latest repeat-pass pair that became usable during the preceding seven days. The main replay assumes a 48-hour delay from acquisition. Train from 2019 using completed outcomes and evaluate in 2022–24. Keep the same 14-day publication allowance for Cushing stocks as in section 6.

**Timing correction.** The original national WTI regression could include a price change ending on the forecast Friday itself. This occurred on 459 of 479 archived dates. At our midnight cutoff that Friday's spot price was still unknown. We [refit the national model](radar/national.csv) using only price changes ending strictly earlier, then refit both optical and radar adjustments. On the original 64 optical dates the corrected MAE is 3.8665 with national and local inventories and 3.9118 after adding Sentinel-2. The conclusion in section 6 survives. The earlier tables retain the original numbers for reproducibility. [Corrected optical scores](radar/optical_scores.csv).

### Did the radar readings follow actual inventory changes?

For 84 Sentinel-1A intervals ending in 2022–24, the offset and the [EIA Cushing stock change](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=W&n=PET&s=W_EPC0_SAX_YCUOK_MBBL) between the nearest Fridays moved in the same direction **55 times**. Pearson's $r$ was **+0.401** overall, +0.449 in 2022, +0.481 in 2023 and +0.217 in 2024. By comparison the earlier optical proxy gave −0.016 across its own 52 intervals. The dates and lengths differ, so those two correlations cannot identify a sensor effect.

Why might a positive correlation fail to help a weekly forecast? The radar returns often describe a change that has already happened. In 57 of the 84 intervals the EIA observations were two weeks apart. On 70 of the 81 forecast dates, the EIA Friday nearest the later radar pass was **a week before** the forecast origin. The offset's correlation with the change ending on the forecast Friday was +0.257. For the following week's inventory change it was +0.012. These [descriptive checks](radar/correlations.csv) use the realised outcomes solely to assess the signal.

### Did radar improve predictions?

**There was no clear reduction in forecast error.** The main replay had fresh signals for 81 of the 147 eligible test Fridays. The inventory baseline uses lagged Cushing stock changes. The WTI baseline uses the national forecast plus a correction from the same lagged Cushing series. Each comparison holds the training dates and the test dates fixed. Lower mean absolute error (MAE) is better.

| Target | Baseline MAE | MAE with radar | Difference | Paired 95% interval |
|---|---:|---:|---:|---:|
| Inventory change ending this Friday, thousand bbl | 943.65 | 946.76 | +3.11 | −45.68 to +52.39 |
| Inventory change ending next Friday, thousand bbl | 1,026.52 | 1,032.67 | +6.15 | −13.16 to +26.70 |
| WTI change to next Friday, USD/bbl | 3.5021 | 3.5215 | +0.0194 | −0.0300 to +0.0688 |

Radar reduced absolute WTI error in 37 of 81 weeks. The zero-change and US-only forecasts scored 3.5354 and 3.5274 respectively. A radar-only regression scored 3.5493. The joint model beat the US-only forecast slightly, but the version with local stocks and no radar scored better. For the current inventory week, RMSE fell from 1,180.5 to 1,172.4 thousand barrels even as MAE rose. All three paired MAE intervals include zero. They resample blocks of four scored observations and do not account for every modelling choice.

### How does it compare with Sentinel-2?

On the **36 Fridays shared by both studies**, the following models use the same national price timing correction. Each retains its own historical training dates. This estimates the relative performance of complete forecast systems on their common dates.

| Target and inputs | Sentinel-2 MAE | Sentinel-1 MAE |
|---|---:|---:|
| Current inventory change, lagged local stocks + imagery, thousand bbl | 1,006.18 | 1,008.81 |
| WTI change, US stocks + imagery, USD/bbl | 4.1441 | 4.0885 |
| WTI change, US and local stocks + imagery, USD/bbl | 3.9806 | 4.0469 |

The price ranking reverses when local inventories are included. For the last row the paired difference was +0.0664 USD/bbl with a 95% interval of −0.0470 to +0.1924. Neither sensor has a convincing forecasting advantage in this small comparison.

**Robustness.** Replacing the relative offset with the far-to-near power ratio lowered current-week inventory MAE by 7.73 thousand barrels, with an interval spanning zero. It raised next-week inventory and price MAE. Adding Sentinel-1B pairs to the training data, assuming a 96-hour delay, or requiring the recorded archive timestamps all left the incremental WTI error positive. The archive check left 57 scored WTI weeks and changed MAE from 3.1876 to 3.2202 USD/bbl. The sample changes across these checks. Compare models within each run.

[Measurement and timing details](radar/README.md) · [251 image sources](radar/scenes.csv) · [EIA comparison](radar/inventory_check.csv) · [Weekly forecasts](radar/forecasts.csv) · [Matched sensors](radar/overlap.csv) · [Scores and uncertainty](radar/scores.csv)

## 8. Combining radar and optical observations

**Can two imperfect measurements help each other?** Radar can follow shifts in strong reflections even when clouds hide a roof. The optical proxy depends on light and contrast. If the two instruments capture different information about inventory, a model that sees both may improve on either alone. It also has fewer dates from which to learn.

We kept the [radar offset](#7-sentinel-1-radar-over-cushing) and [interpolated optical signal](#5-cushing-satellite-backtest) from the same 53-tank panel. We joined them by what was available before each forecast. The two passes can occur on different days and cover different intervals. Combining the forecasts does not recover detail below either sensor's resolution.

We [recorded the design](fusion/protocol.md) before scoring the combination. The 2022–24 comparison revisits a known sample. For a later check we extended the series with **29 Sentinel-1A and 39 usable Sentinel-2 scenes from 2025** and another 47 eligible Fridays. Both signals were fresh on 36 of 147 earlier Fridays and 9 of 47 later Fridays.

![Satellite coverage by Friday and changes in inventory and WTI forecast errors with paired uncertainty intervals](fusion/comparison.png)

*The top panel counts weeks with observations that meet the assumed timing rules. The lower panel compares the joint regression with an inventory model fitted on exactly the same dates. Values below zero favour adding the images.*

### How should we compare the models?

The **joint model** fits separate slopes for radar, optical and the lagged change in [EIA Cushing stocks](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=W&n=PET&s=W_EPC0_SAX_YCUOK_MBBL). For [WTI](https://fred.stlouisfed.org/series/DCOILWTICO) it uses those predictors to correct the national model's past errors under section 7's price cutoff. The **forecast average** gives equal weight to the two separately fitted single-sensor predictions. This lets each use weeks when the other instrument was missing.

There are two useful controls. To isolate the information in the images, fit an inventory model only on the same shared training weeks as the joint model. To judge whether the combination is worth using, also compare with the earlier models that had access to their full histories. At the first 2022 forecast, the joint regression had only 20 mature examples for the current inventory change, compared with 73 for radar and 34 for optical.

### Results on the same forecast dates

Each cell is mean absolute error. The first two columns measure weekly inventory changes in **thousands of barrels**. The third measures the next Friday's WTI change in **USD per barrel**. Lower values are better. Each row uses the period's identical test dates. The single-sensor rows retain their own training histories.

| Period | Model | Current inventory | Next inventory | Next WTI |
|---|---|---:|---:|---:|
| 2022–24 · 36 weeks | Inventory, shared training dates | 1,021.8 | 1,166.1 | 3.895 |
| | Radar + inventory | 1,008.8 | 1,128.8 | 4.047 |
| | Optical + inventory | 1,006.2 | 1,109.3 | 3.981 |
| | Equal forecast average | 998.7 | 1,119.0 | 4.003 |
| | **Joint model** | **1,037.4** | **1,144.3** | **3.898** |
| 2025 · 9 weeks | Inventory, shared training dates | 517.9 | 623.9 | 1.946 |
| | Radar + inventory | 573.3 | 619.3 | 1.912 |
| | Optical + inventory | 519.5 | 740.6 | 1.905 |
| | Equal forecast average | 546.4 | 674.3 | 1.908 |
| | **Joint model** | **516.5** | **601.9** | **2.276** |

**Inventory.** The joint model lowered next-week error by about 21.9 thousand barrels in each period against the shared-training control. The paired 95% intervals for that difference were −121.2 to +72.8 thousand barrels and −148.9 to +116.2 thousand barrels. Both include zero. In 2022–24, letting the inventory control use all eligible training dates brought its error down to 1,097.2 thousand barrels, beating the joint model. The apparent gain depends on the comparison.

**Prices.** In 2022–24 the joint forecast beat both previous single-sensor forecasts, yet its error was marginally higher than the shared-training inventory control. Fitting radar alone on those same training dates gave 3.882 USD/bbl. In 2025 the joint model raised error by 0.330 USD/bbl against the control and lost to both single-sensor models. Nine weeks give little precision. The evidence does not support adding both signals to a weekly WTI model.

### What happens when a satellite observation is missing?

We also tried a rule that makes a prediction on every eligible Friday. Use the joint model when both signals are fresh, the available single-sensor model when only one is fresh, and the inventory model otherwise. Here the control uses all eligible training dates.

| Period | Current inventory MAE | Next inventory MAE | WTI MAE |
|---|---:|---:|---:|
| 2022–24 · 147 weeks, inventory only | 955.4 | 1,033.2 | 3.3021 |
| 2022–24 · available sensors | 968.1 | 1,058.3 | 3.2996 |
| 2025 · 47 weeks, inventory only | 753.0 | 716.7 | 2.1102 |
| 2025 · available sensors | 731.9 | 704.5 | 2.2038 |

The all-week rule reduced both inventory errors in 2025 after increasing them in 2022–24. Its earlier price advantage was about a quarter of a cent per barrel and reversed in 2025. Requiring the recorded archive timestamps before every cutoff left just **four and six** scorable joint weeks respectively. The direction of the price comparison reversed under that check. This sensitivity, the different observation intervals and limited shared history make a persistent advantage difficult to establish.

[Sources and methods](fusion/README.md) · [Observation calendar](fusion/calendar.csv) · [Individual forecasts](fusion/forecasts.csv) · [All comparisons and intervals](fusion/scores.csv)

## 9. XGBoost at Cushing

**Could the radar signal be useful only under certain optical conditions?** The joint regression in section 8 assigns each instrument a constant slope. A shallow tree can first split on the optical reading and then use different rules for radar on either side. That flexibility costs data. The first joint forecast in 2022 had only 20 mature training weeks for three predictors.

We [fixed the design before scoring the trees](boosting/protocol.md). We knew the earlier results through 2025, so we added a separate 2026 check using **29 radar and 44 usable optical scenes** over the same 53 candidates. The radar series switches from Sentinel-1A to Sentinel-1D in June. We only difference observations from the same spacecraft. The 2026 extension is retrospective. Earlier outcomes in the year enter subsequent fits once enough time has elapsed for publication.

We kept the previous Friday cutoffs, seven-day signal lifetime and corrected national price forecast. Each Friday we trained 40 shallow trees per model and outcome, with no tuning on any test period. The inventory models estimate this week's as-yet-unpublished change and next week's change in [EIA Cushing stocks](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=W&n=PET&s=W_EPC0_SAX_YCUOK_MBBL). For [WTI](https://fred.stlouisfed.org/series/DCOILWTICO), the trees learn to correct the national forecast of the next Friday-to-Friday price change.

### What changed when both satellites reported?

Compare the first two rows of each period to see what replacing the linear regression with XGBoost did. Compare the two XGBoost rows to see what the images contributed. All three models train and score on the same shared weeks. Each cell is mean absolute error (MAE), so **lower is better**. Inventory errors are in thousands of barrels and WTI errors in USD per barrel.

| Period | Model | Current inventory | Next inventory | Next WTI |
|---|---|---:|---:|---:|
| 2022–24 · 36 Fridays | Previous joint regression | 1,037.4 | 1,144.3 | 3.898 |
| | **XGBoost with radar and optical** | **1,082.1** | **1,141.1** | **4.111** |
| | XGBoost with inventory alone | 1,004.5 | 1,285.5 | 3.936 |
| 2025 · 9 Fridays | Previous joint regression | 516.5 | 601.9 | 2.276 |
| | **XGBoost with radar and optical** | **664.8** | **781.0** | **1.766** |
| | XGBoost with inventory alone | 689.4 | 625.1 | 1.810 |
| 2026 · 10 Fridays | Previous joint regression | 1,000.5 | 955.4 | 6.260 |
| | **XGBoost with radar and optical** | **1,104.0** | **1,089.0** | **5.882** |
| | XGBoost with inventory alone | 1,038.9 | 1,140.8 | 5.358 |

**Inventory.** In 2022–24 the tree reduced next-week MAE by just 3,200 barrels versus the joint regression. It raised that error by 179,100 barrels in 2025 and 133,700 in 2026. For the current week the regression won in all three periods. On the ten shared Fridays in 2026 the earlier radar-only and optical-only regressions, each with the inventory control and its own training history, also beat the combined trees on next-week inventory (930.9 and 931.1 thousand barrels respectively).

**Prices.** XGBoost beat the joint regression on seven of ten shared Fridays in 2026. The mean improvement was 0.378 USD/bbl, with a paired 95% interval for the error difference of −1.364 to +0.647. Removing both image inputs from XGBoost lowered error further, to 5.358 USD/bbl. The combined tree beat that simpler tree only twice. In 2025 the combined tree also beat the regression, but an optical-only tree with the same inventory control did better still (1.571 USD/bbl). The price results give little reason to credit the combination of sensors.

![Changes in 2026 forecast error against the earlier regression and against XGBoost without imagery on ten shared and 44 eligible Fridays](boosting/comparison.png)

*The left column asks whether the new model beat the previous system. The right asks whether the measurements improved XGBoost itself. Negative differences favour XGBoost with satellite data. Intervals use a paired block bootstrap and are descriptive, particularly with ten observations.*

### Can it forecast every eligible week?

In 2026, only ten of 44 eligible Fridays had both signals. Thirteen had radar alone, eleven had optical alone and ten had neither. We therefore trained a separate XGBoost model on **all eligible weeks**, letting the trees learn how to handle missing readings. The earlier rule falls back from joint regression to the available single-sensor forecasts or inventory alone. These results use a different training sample from the table above.

| Period | Model | Current inventory | Next inventory | Next WTI |
|---|---|---:|---:|---:|
| 2022–24 · 147 Fridays | Previous linear rule | 968.1 | 1,058.3 | 3.300 |
| | XGBoost, available sensors | 1,005.8 | 1,032.4 | 3.390 |
| | XGBoost, inventory alone | 1,002.0 | 1,046.3 | 3.344 |
| 2025 · 47 Fridays | Previous linear rule | 731.9 | 704.5 | 2.204 |
| | XGBoost, available sensors | 730.7 | 771.0 | 2.148 |
| | XGBoost, inventory alone | 746.7 | 743.2 | 2.081 |
| 2026 · 44 Fridays | Previous linear rule | 975.6 | 946.6 | 5.945 |
| | XGBoost, available sensors | 973.7 | 972.7 | 5.972 |
| | XGBoost, inventory alone | 955.9 | 957.9 | 5.874 |
| | XGBoost, inventory and availability flags | 958.9 | 955.3 | 5.877 |
| | Linear regression, inventory alone | 968.9 | 939.0 | 5.909 |

**The broader test weakens the case for adding both sensors.** The image model had higher WTI error than inventory-only XGBoost in every period. In 2026, even replacing the readings with two yes/no availability flags gave lower errors on all three outcomes. All three 2026 intervals against the earlier linear rule include zero. The small drop in current-week error is too uncertain to justify replacing that rule.

**Timing matters.** Requiring the recorded archive timestamps to precede each forecast kept the same ten shared 2026 test dates but cut the starting joint training history from 65 weeks to 20. Under that rule, WTI error rose from 5.811 for the regression to 6.565 for XGBoost. Neither assumed processing delays nor archive timestamps establish actual historical delivery times. The next useful test would record those times prospectively and compare against inventory-only forecasts on a fresh period.

[Data, model and reproduction](boosting/README.md) · [Coverage](boosting/coverage.csv) · [Observation calendar](boosting/calendar.csv) · [Forecasts](boosting/forecasts.csv) · [MAE, RMSE, wins and intervals for every comparison](boosting/scores.csv)

## 10. Reproduce the work

Tested with Python 3.14. From the repository root on macOS or Linux, run

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python field.py
python check_shadows.py
python figure.py
python compare.py
python plot_edges.py
python -m unittest -v
python demo.py
python tank.py crop.png crop.json --method adaptive
python tank.py crop.png crop.json --method fixed
python benchmark.py
python cushing_images.py
python cushing_backtest.py
python cushing_figure.py
python submetre_images.py
python submetre_eval.py
python submetre_figure.py
python radar_images.py
python radar_backtest.py
python radar_figure.py
python fusion_images.py
python fusion_backtest.py
python fusion_figure.py
python boosting_images.py
python boosting_backtest.py
python boosting_figure.py
```

The committed data support offline analysis after installation. The three `cushing_` scripts reproduce section 5, including both timing scenarios. The three `submetre_` scripts above reproduce section 6 using the archived data. The three `radar_` scripts above check the Sentinel-1 windows, rebuild section 7 and regenerate the figure. The `fusion_` scripts extend the image pairs through 2025 and reproduce the joint forecasts and coverage chart. The `boosting_` scripts extend the pairs through 2026, fit the trees and regenerate the error comparisons. [XGBoost rebuild](boosting/README.md#reproduction) · [Combined study rebuild](fusion/README.md#reproduction) · [Radar rebuild](radar/README.md#reproduction) · [Sentinel-2 rebuild](cushing/README.md#reproduction) · [NAIP and EIA rebuild](submetre/README.md#reproduction).

For the Durban comparison alone run `python compare.py` followed by `python plot_edges.py`. The first script verifies the new RGB samples and regenerates the per-crop, summary and synthetic tables. The second redraws the three examples above. The older `field.py`, `check_shadows.py` and `figure.py` reproduce the fixed-threshold study in section 2. Original GeoTIFF extraction is optional for both [development](durban/README.md#rebuild-crops-optional) and [additional data](validation/README.md#rebuild-from-source-tiles).

The CLI now defaults to adaptive contrast. Use `--method fixed` to reproduce the original estimator. The Python function `measure()` keeps its original default for compatibility. Pass `method="adaptive"` to opt in. When shell height is unknown, use `adaptive_shadow()` for apparent width and gap only.

Running `python benchmark.py --refresh` downloads both source series and overwrites the weekly sample and forecasts. Revisions may change results. The demo regenerates the example files, so keep new crops under separate names.

To analyse a new scene, supply a north-up, near-nadir optical crop with square ground pixels and a copy of [crop.json](crop.json). Set `x,y` to the inner rim centre in pixels from the upper left, `radius` in pixels, `scale` in metres per pixel and `height` in metres. Use acquisition-time sun `azimuth` clockwise from north and `elevation` above the horizon, both in degrees. Only the fixed method uses a grayscale `threshold` between shaded and illuminated roof brightness on the 0–255 scale. Inspect the boundary manually. The program requires a known tank and does not locate tanks automatically.

## 11. The next empirical test

For radar, test whether a shorter repeat interval captures information before the next EIA release. Record actual feed delivery times and hold out a new period. For optical imagery, obtain repeated sub-metre observations within 30 days of one another, acquisition and delivery logs, and a fixed panel of confirmed floating-roof crude tanks. Compare roof estimates against independent gauge readings on held-out dates. Report both error and rejection rates by solar angle. For changes, compare the same tanks on consecutive dates so a cloud over one large tank cannot masquerade as a decline.

Then timestamp when each image actually became available. First test whether the aggregate improves a forecast of the next local inventory release over public information alone. Only then add the image signal to a price model, freeze the design before a fresh holdout and use paired block bootstrap intervals for loss differences. This sequence separates measurement failure from a market that already knows the news.

## License

The original software and accompanying documentation are available under the [MIT License](LICENSE). Third-party data retain their own terms. The Maxar satellite imagery and figures containing it are shared under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). See credits for the [original images](durban/README.md) and [additional images](validation/README.md). The Cushing study contains modified Copernicus Sentinel data (2019–2024). See [Cushing source terms and credits](cushing/README.md#data-lineage). The SpaceEye-T previews and derived comparison are credited under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [higher-resolution imagery credits](submetre/README.md#sources-and-rights). The radar study contains modified Copernicus Sentinel data (2019–2024). See [radar credits and licence](radar/README.md#sources-and-geometry). The combined study also contains modified Copernicus Sentinel data (2025). [Extension data and credits](fusion/README.md#data-and-rights). The XGBoost study adds modified Copernicus Sentinel data (2026). [2026 data and credits](boosting/README.md#data-and-rights).
