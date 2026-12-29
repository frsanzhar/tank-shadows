# Additional Durban observations

© Maxar Technologies 2022, [Maxar Open Data Program](https://registry.opendata.aws/digital-globe-open-data/), [South Africa flooding collection](https://maxar-opendata.s3.amazonaws.com/events/southafrica-flooding22/collection.json). Accessed 29 December 2026. The RGB windows and illustrations containing them are available for noncommercial reuse under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Credit Maxar, link the licence and indicate modifications. The MIT licence on our code does not change those terms.

[scenes.json](scenes.json) contains the five original visual GeoTIFF and STAC URLs. A scene key combines date, sensor and the last digit of the tile identifier. The WorldView overpasses for the two neighbouring tiles overlap in time. The five tiles cover four overpasses. Two revisit previously observed tanks on new passes, and three show a new group of tanks, including on two passes already used in development.

| Tile suffix | Acquisition UTC | Sensor | Group | Tanks | Off nadir |
|---|---|---|---|---:|---:|
| 222 | 20 Apr 07:51:28 | GeoEye-1 | A, B | 29 | 30.1° |
| 222 | 21 Apr 08:11:20 | WorldView-3 | A, B | 29 | 21.9° |
| 221 | 14 Apr 08:01:41 | WorldView-3 | C | 11 | 14.8° |
| 221 | 20 Apr 08:11:39 | WorldView-2 | C | 11 | 12.5° |
| 221 | 21 Apr 08:11:19 | WorldView-3 | C | 11 | 22.0° |

We used the original A and B layouts and a visually selected group C in another industrial area of Durban. We cannot verify the individual products, roof types or gauge levels. Obvious domes serve as negative controls. C IDs are local and consistent by position. New acquisitions with greater off-nadir angles stress the near-vertical assumption.

[rims.csv](rims.csv) gives zero-based source pixel centres and radii. As in the [original sample](../durban/README.md), a local search for bright circular rims refined visual starting points. Initial radii for C ranged from 30 to 76 pixels. Three smaller circles (C07 on 14 and 20 April and C11 on 20 April) received manual centre/radius adjustments after visual inspection. The 448 × 448 RGB crops are losslessly encoded without rotation or rescaling. Each hash covers the decoded, row-major RGB bytes. Labels were read by the AI assistant on separate enlarged, sun-aligned views with a five-pixel ruler, before model scoring. Blank readings denote controls or ambiguous boundaries. No exposure adjustment was applied. The main limitations are shared rim placement, subjective visual judgements, selection of readable cases and repeated sites. See the [comparison plan](protocol.md).

## Rebuild from source tiles

The default comparison uses the committed crops. To rebuild them from the five GeoTIFFs instead, run from the repository root with the virtual environment active. Local filenames use the scene keys because two tiles from the same pass may share a source filename.

```bash
python -m pip install rasterio==1.5.2
mkdir -p /tmp/tank-validation
python -c 'import json; [print(k, s["url"]) for k,s in json.load(open("validation/scenes.json")).items()]' |
  while read -r key url; do curl -fL "$url" -o "/tmp/tank-validation/$key.tif"; done
python extract.py /tmp/tank-validation --validation
```

For the original extraction we used HTTP range requests to read only the relevant blocks of the cloud-optimized GeoTIFFs. The extractor checks the UTM grid and RGB hash of each window before saving it. The annotated comparison figure enlarges three centre crops, offsets the lines for readability and adds labels.
