# Durban image sample

© Maxar Technologies 2022. Maxar Open Data Program, [South Africa floods collection](https://maxar-opendata.s3.amazonaws.com/events/southafrica-flooding22/collection.json), accessed 29 December 2026 via the [Registry of Open Data on AWS](https://registry.opendata.aws/digital-globe-open-data/). The imagery and imagery-based illustrations are shared for noncommercial research under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Retain attribution, the licence link and a description of modifications when sharing. No endorsement is implied.

The PNGs are 448 × 448 pixel windows of the RGB visual assets, with no resampling or colour adjustment by this project. Figures may add labels, guides and measurements. [scenes.json](scenes.json) records original GeoTIFF URLs, SHA-256 hashes, STAC links and selected metadata. The grid convergence is our approximation for this site. The [OpenGeos index](https://github.com/opengeos/maxar-open-data) helped locate the tiles.

## Annotation protocol

[rims.csv](rims.csv) uses zero-based column and row in each source raster. Each rim centre lands at (224, 224) in its crop. A and B identify the airport and coastal clusters. IDs are local visual matches by position within each cluster, independent of operator numbering. We selected the 15 and 14 large circular structures respectively, including five visually apparent domes as negative controls. The remaining structures are candidates. An exposed roof, operating status and contents cannot be established from these labels alone.

We located the rims visually and refined candidate circles by searching ±8 pixels around approximate centres and ±5 pixels around initial radii of 89 px (A) and 99 px (B). We favoured a bright rim relative to the interior using average grayscale contrast two pixels either side of the circle, clipped to [−60, 100]. Dome positions and radii are approximate. These annotations are inputs, not outputs of automatic tank detection.

Before running the estimator we selected five relatively legible examples on both dates and read the approximate centreline boundary by eye using ticks every five pixels from the sunward rim. The visual readings are AI-assisted annotations from the same pixels and geometry. There was no independent human rater or field instrument. Empty cells mean unlabelled. Keep the annotation table fixed when reproducing this run.

## Rebuild crops (optional)

The experiment runs offline using the committed crops. To independently extract them again with Python 3.14, install Rasterio and provide the two original GeoTIFFs (about 159 MB total). From the project root run

```bash
python -m pip install rasterio==1.5.2
mkdir -p /tmp/durban-tiles
python -c 'import json; print(*(s["url"] for s in json.load(open("durban/scenes.json")).values()), sep="\n")' |
  while read -r url; do curl -fL "$url" -o "/tmp/durban-tiles/${url##*/}"; done
python extract.py /tmp/durban-tiles
```

The script checks both file hashes and raster grids. Different PNG encoders can change file bytes without changing RGB samples.
