# tkmedia-gis-tree-detection

Detect and count tree crowns on a georeferenced aerial tile, and export the
result as real-world GIS coordinates.

![Poster](media/poster.jpg)

[Demo video](media/demo.mp4)

## What it does

The script opens a georeferenced GeoTIFF, runs a pretrained DeepForest
tree-crown detector on it, converts every detected crown from pixel space to
real-world coordinates using the raster's own affine transform, and writes
standard GIS outputs:

- `trees.geojson`: a point layer, one feature per tree, geometry in lon/lat
  (EPSG:4326, WGS84). Each point also carries the confidence score, the native
  easting/northing, the native CRS, and a grid-zone label (NW, NE, SW, SE).
- `trees_native.gpkg`: the same points in the raster's native projected CRS,
  for GIS tools that prefer a projected coordinate system over lat/lon.
- `annotated.png`: the tile with every detection box, its confidence score,
  and the total count drawn on top.
- `summary.json`: input file, native CRS, pixel size, raster size, prediction
  method, score threshold, model name, total count, per-zone counts.

## Coordinate method

DeepForest returns each tree crown as an axis-aligned bounding box in pixel
space (`xmin, ymin, xmax, ymax`), with x as column and y as row, origin at the
top-left corner of the raster. The script takes the box centroid in
continuous pixel space:

```
col_c = (xmin + xmax) / 2
row_c = (ymin + ymax) / 2
```

and maps it directly to world coordinates through the raster's affine
transform, via `rasterio.transform.xy(transform, rows=row_c, cols=col_c,
offset="ul")`. The `ul` (upper-left) offset matters: the centroid is already a
continuous coordinate, so no half-pixel shift should be added. Using
`offset="center"` instead would silently move every point by half a pixel.

Points are built into a GeoDataFrame in the raster's native CRS, then
reprojected to EPSG:4326 for the GeoJSON output, with the native
easting/northing kept as attributes.

This math has been hand-verified against one detection end to end, including
a check that the `ul` vs `center` offset choice matters by a measurable
amount (0.05 m per axis on this tile). See `results/VERIFICATION.md` for the
full worked example.

## Quickstart

```
./run.sh
```

That creates a `.venv` if one does not exist, installs `requirements.txt`
into it, and runs `detect_trees.py` with default settings. Equivalent by
hand:

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python detect_trees.py
```

Tested on Python 3.12, macOS arm64, CPU only.

### What you should see

Running the default command against the bundled tile produces:

```
Tree-crown detection complete.
  Input:        data/OSBS_029.tif
  Raster:       400x400 px, EPSG:32617, 0.100 m/px
  Method:       predict_image  (score >= 0.3)
  Zone counts:  NW=10  NE=15  SW=14  SE=16
  TOTAL TREES:  55
```

55 tree crowns detected at the default score threshold of 0.3, in a few
seconds on a laptop (4 to 7 s measured across runs, model load excluded).
These are real numbers from an actual run, copied from `results/summary.json`.

## Sample output

![Annotated detections](results/annotated.png)

Three real features from `results/trees.geojson`:

```json
{ "type": "Feature", "properties": { "score": 0.7987, "easting": 404247.093, "northing": 3285106.183, "native_crs": "EPSG:32617", "grid_zone": "SE" }, "geometry": { "type": "Point", "coordinates": [ -81.989732477612733, 29.692354168888084 ] } },
{ "type": "Feature", "properties": { "score": 0.7744, "easting": 404235.141, "northing": 3285120.443, "native_crs": "EPSG:32617", "grid_zone": "SE" }, "geometry": { "type": "Point", "coordinates": [ -81.989857264124154, 29.692481926682479 ] } },
{ "type": "Feature", "properties": { "score": 0.748, "easting": 404246.337, "northing": 3285136.585, "native_crs": "EPSG:32617", "grid_zone": "NE" }, "geometry": { "type": "Point", "coordinates": [ -81.989742983970459, 29.69262844591055 ] } }
```

`trees.geojson` opens directly in QGIS: Layer > Add Layer > Add Vector Layer,
point it at the file, and the points render on top of the source tile if you
load that too.

## Usage

```
python detect_trees.py [--input <geotiff>] [--outdir <dir>]
                        [--score-threshold <float>] [--patch-size <int>]
                        [--patch-overlap <float>]
```

- `--input`: input GeoTIFF (default: `data/OSBS_029.tif`).
- `--outdir`: output directory (default: `results`).
- `--score-threshold`: minimum detection confidence to keep (default: `0.3`).
- `--patch-size`: tile patch size in px for `predict_tile` on rasters larger
  than the patch size (default: `400`). Rasters that fit within one patch use
  `predict_image` instead.
- `--patch-overlap`: fractional patch overlap for `predict_tile` (default:
  `0.05`).

## Data

`data/OSBS_029.tif`: 400 x 400 px, 3-band RGB, EPSG:32617 (UTM zone 17N),
0.1 m ground sample distance. NEON (National Ecological Observatory Network)
Airborne Observation Platform RGB imagery from the Ordway-Swisher Biological
Station (site code OSBS), Florida, USA, distributed as a bundled sample tile
in the open-source DeepForest package (weecology/DeepForest).

NEON data is open and freely available under NEON's data policy. NEON
requests that its data be cited when used. DeepForest is open-source
software.

## Model

Pretrained DeepForest tree-crown detector (`weecology/deepforest-tree`), used
as-is with no site-specific fine-tuning.

## Limitations

- The detection count (55 at threshold 0.3) has not been checked against a
  field survey for this tile. Treat it as a model detection count, not a
  censused tree count.
- The model is a generalist pretrained detector, not tuned to this site or
  species mix.
- Positional accuracy of each point is the crown-box centroid mapped through
  the raster's own georeferencing. It inherits whatever georeferencing
  accuracy the source orthophoto has, and does not model tree lean or canopy
  offset from trunk position.

## Built by

Tun Keltesch, TK MEDIA (Luxembourg). tkmedia.lu. Contact:
tun.keltesch@tkmedia.lu.
