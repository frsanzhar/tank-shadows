# Tank Shadows
### Can a shadow reveal an inventory change before the oil market prices it in?

A satellite sees a roof. A trader cares about unexpected changes in available oil. Between those observations lie two empirical questions. How accurately can we measure the position of a floating roof? And how much information does an inventory change add to a price forecast?

![Synthetic roofs at 20, 50 and 80 percent fill with measured shadow widths in orange](experiment.png)

*Controlled experiment with the sun to the right. As the roof rises, less of the wall stands above it and the inner shadow narrows.*

**Finding.** The geometry works under controlled conditions. On historical data, a simple lagged inventory model produced almost identical weekly price errors to assuming WTI would stay unchanged. The experiments are separate. The repository contains no observed satellite time series, so the forecasting value of satellite measurements remains untested.

## 1. From sunlight to barrels

Consider an open cylindrical tank with an external floating roof. Sunlight grazing the upper rim reaches the roof after travelling a horizontal distance $w$. If the solar elevation above the horizon is $\\alpha$, elementary trigonometry gives

$$
g = w \\tan(\\alpha), \\qquad
f = 1 - g/H, \\qquad
V = \\pi R^2 (H-g).
$$

Here $g$ is the vertical gap between rim and roof, $H$ the floor-to-rim height and $R$ the inner radius. With dimensions in metres, $V$ is in cubic metres. Multiply by about 6.29 for barrels. This idealised cylinder treats the roof surface as the liquid surface. Roof draft, minimum operating height and tank calibration matter for physical inventory. A fixed roof hides the signal entirely.

The introduction of [Monitoring of Oil Tank Filling with Spaceborne SAR using Coherent Scatterers](https://elib.dlr.de/142408/1/IEEE%20JSTARS%20-%20Oil%20storage.pdf) describes the optical principle and its viewing constraints. That paper develops a radar method. This implementation uses optical brightness only.

### Why measure lines instead of dark area?

In a vertical view the illuminated region is the intersection of the roof disk with a copy of the rim disk translated away from the sun. Along any parallel chord where both edges remain visible, the translation has the same length. A count of dark pixels would also depend on the curved boundary and on unrelated objects such as stairs.

[tank.py](tank.py) samples 31 parallel lines across the central half of the diameter. Starting 1.5 pixels inside the sunward rim, it requires two dark samples followed eventually by three consecutive bright samples. It takes the median edge distance across at least 21 usable lines. The median absolute deviation (MAD) describes agreement between lines. It cannot detect a common bias in the assumed rim position.

For the included crop, 43 pixels at 0.30 m/pixel and 35° solar elevation imply a 9.03 m gap in an 18 m tank, or **49.82% fill**. A one-pixel width error alone shifts fill by about 1.17 percentage points. Even perfect edge detection cannot correct an erroneous solar angle.

### What the simulation checks

[demo.py](demo.py) renders the intersection of two disks, adds Gaussian noise and blurs the result. Five noise seeds × eight compass directions × three elevations (25°, 45°, 60°) × three fill levels (20%, 50%, 80%) give 360 cases. Mean absolute error was **0.275 percentage points**, with a maximum of **0.925**. All cases returned estimates.

The renderer and estimator share a physical model, exact metadata and strong contrast. The result checks code consistency. Real imagery introduces haze, uneven lighting, parallax and roof fittings. Thin shadows can disappear, while a fully shaded roof has no visible boundary. Rejected observations should remain missing. Substituting zero would manufacture inventory draws.

## 2. Does inventory help forecast WTI?

A build might reflect weak demand and precede falling prices. Alternatively, firms may store crude because they already expect higher future prices. The same observed build can therefore have different implications. A public statistic may also have been anticipated. We start with a deliberately simple test of incremental predictive information.

[weekly.csv](weekly.csv) combines [EIA weekly US commercial crude stocks excluding the Strategic Petroleum Reserve](https://www.eia.gov/dnav/pet/hist_xls/WCESTUS1w.xls) with [EIA daily Cushing WTI spot prices via FRED, DCOILWTICO](https://fred.stlouisfed.org/series/DCOILWTICO). Stocks are converted from thousands to millions of barrels. Prices are nominal USD per barrel. The sample covers 2000–2024. A week enters only when both Friday prices exactly seven days apart and both required stock readings exist. Holidays thus create gaps.

For Friday $t$, the target is the dollar change to the following Friday. Dollar changes remain defined even at zero or negative prices. We regress

$$
P_{t+7}-P_t = a + b (S_{t-14}-S_{t-21}) + \\varepsilon_{t+7}
$$

with subscripts in calendar days. The two-week lag allows time for reporting, at the cost of freshness. The downloaded series may contain revisions. This is a retrospective exercise without historical release vintages or a verified execution time.

[benchmark.py](benchmark.py) begins with 596 training pairs. At each test origin it refits ordinary least squares using only earlier pairs whose outcomes have matured by that Friday. The historical mean uses the same expanding window. The no-change model predicts zero. See [all 479 forecasts](forecasts.csv) from January 2015 through December 2024.

| Forecast | Mean absolute error ($/bbl) | Root mean squared error ($/bbl) |
|---|---:|---:|
| No change | 2.4049 | **3.3864** |
| Historical mean change | **2.4022** | 3.3878 |
| Mean plus inventory change | 2.4034 | 3.3899 |

Adding inventory to the mean worsened both scores. Against no change, the tiny absolute-error improvement reversed when larger misses received more weight. These are descriptive comparisons without a significance test. They offer little reason to prefer this specification. A national series also measures a different population from the visible tanks at one terminal.

## 3. Reproduce the work

Tested with Python 3.14. From the repository root on macOS or Linux, run

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest
python demo.py
python tank.py crop.png crop.json
python benchmark.py
```

The committed data support offline analysis after installation. Running `python benchmark.py --refresh` downloads both source series and overwrites the weekly sample and forecasts. Revisions may change results. The demo regenerates the example files, so keep new crops under separate names.

To analyse a new scene, supply a north-up, near-nadir optical crop with square ground pixels and a copy of [crop.json](crop.json). Set `x,y` to the inner rim centre in pixels from the upper left, `radius` in pixels, `scale` in metres per pixel and `height` in metres. Use acquisition-time sun `azimuth` clockwise from north and `elevation` above the horizon, both in degrees. Choose a grayscale `threshold` between shaded and illuminated roof brightness on the 0–255 scale. Inspect the boundary manually. The program requires a known tank and does not locate tanks automatically.

## 4. The next empirical test

Begin with repeated, licensed high-resolution observations of a fixed set of confirmed crude tanks at Cushing. Compare roof estimates against independent gauge readings on held-out dates. Report both error and rejection rates by solar angle. For changes, compare the same tanks on consecutive dates so a cloud over one large tank cannot masquerade as a decline.

Then timestamp when each image actually became available. First test whether the aggregate improves a forecast of the next local inventory release over public information alone. Only then add the image signal to a price model, freeze the design before a fresh holdout and use paired block bootstrap intervals for loss differences. This sequence separates measurement failure from a market that already knows the news.
