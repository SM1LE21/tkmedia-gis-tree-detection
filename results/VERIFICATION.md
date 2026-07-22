# Verification note

This note records exactly what was run and confirms the coordinate math. All
numbers below are real outputs of the script, not illustrations.

## What was run

- Script: `detect_trees.py` (repo root), default settings.
- Input: `data/OSBS_029.tif`, 400 x 400 px, 3-band RGB, EPSG:32617 (UTM zone
  17N), 0.1 m/px. NEON aerial imagery, Ordway-Swisher Biological Station,
  Florida, USA.
- Model: `weecology/deepforest-tree` (DeepForest pretrained tree-crown detector),
  run on CPU.
- Prediction method: `predict_image` (the tile fits one 400 px patch).
- Score threshold: 0.3.

## Real result

- Total tree crowns detected: 55.
- Per-zone counts (tile split into a 2 x 2 grid): NW = 10, NE = 15, SW = 14,
  SE = 16. These sum to 55 and match `summary.json` and the GeoJSON.
- Tile centre, native E,N = 404231.90, 3285122.90, reprojects to
  lon/lat = -81.989891, 29.692504. That is central Florida at the OSBS site,
  which is the expected location for this tile.

## Hand-checked coordinate (one detection)

Highest-confidence detection, score 0.7987.

- Bounding box in pixels: xmin = 330.0910, ymin = 342.6093, xmax = 373.7733,
  ymax = 391.7322.
- Centroid in continuous pixel space: col = 351.93216, row = 367.17075.
- Affine transform of this tile: a = 0.1, b = 0.0, c = 404211.9, d = 0.0,
  e = -0.1, f = 3285142.9.
- Hand computation:
  - easting  = c + a * col + b * row = 404211.9 + 0.1 * 351.93216 = 404247.0932
  - northing = f + d * col + e * row = 3285142.9 + (-0.1) * 367.17075 = 3285106.1829
- Value written by the script (GeoJSON property, native CRS):
  easting = 404247.093, northing = 3285106.183.
- Difference: below 0.001 m (rounding to three decimals only). Exact match.

The same detection reprojects to lon/lat = -81.989732, 29.692354 in the GeoJSON,
which matches an independent reprojection of the hand-computed easting/northing
to the last decimal.

Note on the offset convention: the script uses
`rasterio.transform.xy(transform, rows, cols, offset="ul")`. Using `offset="center"`
instead would shift each detection by half a pixel (0.05 m here), because the box
centroid is already a continuous coordinate and must not be re-centred. This was
checked explicitly and confirmed to be a 0.05 m error per axis.

## Caveats

- The model is pretrained and used as-is. There is no site-specific fine-tuning.
- The 55 count is the model's detection count at threshold 0.3. It has not been
  ground-truthed against a field survey for this tile, so treat it as a detection
  count, not a censused tree count.
- Positional accuracy of each point is the crown-box centroid mapped through the
  raster's own georeferencing. It inherits the orthophoto's georeferencing
  accuracy and does not model tree lean or canopy offset.
