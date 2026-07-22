#!/usr/bin/env python3
"""Pretrained tree-crown detection on a georeferenced aerial GeoTIFF.

Coordinate method
-----------------
DeepForest returns each tree crown as an axis-aligned bounding box in pixel
space: xmin, ymin, xmax, ymax, where x is the column and y is the row, with the
origin at the top-left corner of the raster.

The box centroid in continuous pixel space is:
    col_c = (xmin + xmax) / 2
    row_c = (ymin + ymax) / 2

These are continuous image coordinates (col=0, row=0 is the upper-left corner of
the upper-left pixel), so they are mapped to world coordinates by applying the
raster's affine transform directly, with no half-pixel offset:
    easting, northing = affine * (col_c, row_c)

This is done with rasterio.transform.xy(transform, rows=row_c, cols=col_c,
offset="ul"). The "ul" (upper-left) offset is required: the "center" offset would
add +0.5 px to row and col, which is correct for integer pixel indices but wrong
for an already-continuous centroid. The resulting points are built into a
GeoDataFrame in the raster's native CRS, then reprojected to EPSG:4326 for
lon/lat output while the native easting/northing is preserved as attributes.
"""

from __future__ import annotations

import argparse
import json
import warnings
from pathlib import Path
from typing import Any

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.patches import Rectangle
from rasterio.transform import xy as transform_xy
from shapely.geometry import Point

DEFAULT_INPUT = str(Path(__file__).parent / "data" / "OSBS_029.tif")
MODEL_NAME = "weecology/deepforest-tree"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Detect tree crowns in a georeferenced GeoTIFF and export GIS-ready outputs."
    )
    p.add_argument("--input", default=DEFAULT_INPUT, help="Path to input GeoTIFF.")
    p.add_argument("--outdir", default="results", help="Output directory.")
    p.add_argument("--score-threshold", type=float, default=0.3, help="Minimum detection confidence to keep.")
    p.add_argument("--patch-size", type=int, default=400, help="Tile patch size (px) for predict_tile on large rasters.")
    p.add_argument("--patch-overlap", type=float, default=0.05, help="Fractional patch overlap for predict_tile.")
    return p.parse_args()


def load_model(score_threshold: float):
    from deepforest import main as deepforest_main

    model = deepforest_main.deepforest()
    model.load_model(MODEL_NAME)
    model.config["accelerator"] = "cpu"
    model.config["devices"] = 1
    model.config["workers"] = 0
    model.config["score_thresh"] = score_threshold
    model.model.score_thresh = score_threshold
    model.model = model.model.to("cpu")
    return model


def run_detection(model, input_path: str, patch_size: int, patch_overlap: float, width: int, height: int):
    if width <= patch_size and height <= patch_size:
        detections = model.predict_image(path=input_path)
        method = "predict_image"
    else:
        detections = model.predict_tile(
            path=input_path,
            patch_size=patch_size,
            patch_overlap=patch_overlap,
        )
        method = "predict_tile"
    if detections is None or len(detections) == 0:
        return np.empty((0, 5), dtype=float), method
    cols = ["xmin", "ymin", "xmax", "ymax", "score"]
    boxes = detections[cols].to_numpy(dtype=float)
    return boxes, method


def grid_zone(col_c: float, row_c: float, width: int, height: int) -> str:
    ns = "N" if row_c < height / 2 else "S"
    ew = "W" if col_c < width / 2 else "E"
    return ns + ew


def build_geodataframe(boxes: np.ndarray, transform, native_crs, width: int, height: int) -> gpd.GeoDataFrame:
    records: list[dict[str, Any]] = []
    geoms: list[Point] = []
    for xmin, ymin, xmax, ymax, score in boxes:
        col_c = (xmin + xmax) / 2.0
        row_c = (ymin + ymax) / 2.0
        easting, northing = transform_xy(transform, rows=row_c, cols=col_c, offset="ul")
        geoms.append(Point(easting, northing))
        records.append(
            {
                "score": round(float(score), 4),
                "easting": round(float(easting), 3),
                "northing": round(float(northing), 3),
                "native_crs": str(native_crs),
                "grid_zone": grid_zone(col_c, row_c, width, height),
            }
        )
    return gpd.GeoDataFrame(records, geometry=geoms, crs=native_crs)


def write_annotated_png(
    input_path: str, boxes: np.ndarray, out_path: Path, score_threshold: float
) -> None:
    with rasterio.open(input_path) as ds:
        rgb = np.transpose(ds.read()[:3], (1, 2, 0)).astype(np.uint8)
    fig, ax = plt.subplots(figsize=(10, 10), dpi=150)
    ax.imshow(rgb)
    for xmin, ymin, xmax, ymax, score in boxes:
        ax.add_patch(
            Rectangle(
                (xmin, ymin),
                xmax - xmin,
                ymax - ymin,
                fill=False,
                edgecolor="#39FF14",
                linewidth=0.7,
            )
        )
        ax.text(
            xmin,
            ymin - 2,
            f"{score:.2f}",
            color="#39FF14",
            fontsize=5,
            va="bottom",
            ha="left",
        )
    ax.set_title(
        f"Tree crowns: {len(boxes)} detections  (score >= {score_threshold})",
        fontsize=13,
    )
    ax.set_xticks([])
    ax.set_yticks([])
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    warnings.filterwarnings("ignore")
    args = parse_args()
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    with rasterio.open(args.input) as ds:
        assert ds.crs is not None, "Input raster has no CRS; cannot georeference detections."
        assert ds.transform is not None and not ds.transform.is_identity, (
            "Input raster has no valid affine transform; cannot georeference detections."
        )
        native_crs = ds.crs
        transform = ds.transform
        width, height = ds.width, ds.height
        pixel_size = (abs(transform.a), abs(transform.e))

    model = load_model(args.score_threshold)
    boxes, method = run_detection(model, args.input, args.patch_size, args.patch_overlap, width, height)
    boxes = boxes[boxes[:, 4] >= args.score_threshold] if len(boxes) else boxes

    gdf_native = build_geodataframe(boxes, transform, native_crs, width, height)
    gdf_wgs84 = gdf_native.to_crs(epsg=4326)

    geojson_path = outdir / "trees.geojson"
    gdf_wgs84.to_file(geojson_path, driver="GeoJSON")

    gpkg_path = outdir / "trees_native.gpkg"
    gpkg_written = True
    try:
        gdf_native.to_file(gpkg_path, driver="GPKG", layer="trees")
    except Exception as exc:  # noqa: BLE001 - GPKG is a bonus; never fail the run over it
        gpkg_written = False
        print(f"Note: GeoPackage export skipped ({exc}).")

    annotated_path = outdir / "annotated.png"
    write_annotated_png(args.input, boxes, annotated_path, args.score_threshold)

    zone_counts = {z: int((gdf_native["grid_zone"] == z).sum()) for z in ("NW", "NE", "SW", "SE")}
    summary = {
        "input_file": str(Path(args.input).resolve()),
        "native_crs": str(native_crs),
        "pixel_size_m": {"x": round(pixel_size[0], 6), "y": round(pixel_size[1], 6)},
        "raster_size_px": {"width": width, "height": height},
        "prediction_method": method,
        "score_threshold": args.score_threshold,
        "model": MODEL_NAME,
        "total_tree_count": int(len(boxes)),
        "zone_counts": zone_counts,
    }
    summary_path = outdir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print("Tree-crown detection complete.")
    print(f"  Input:        {args.input}")
    print(f"  Raster:       {width}x{height} px, {native_crs}, {pixel_size[0]:.3f} m/px")
    print(f"  Method:       {method}  (score >= {args.score_threshold})")
    print(f"  Outputs:      {geojson_path}, {gpkg_path if gpkg_written else '(gpkg skipped)'},")
    print(f"                {annotated_path}, {summary_path}")
    print(f"  Zone counts:  NW={zone_counts['NW']}  NE={zone_counts['NE']}  SW={zone_counts['SW']}  SE={zone_counts['SE']}")
    print(f"  TOTAL TREES:  {len(boxes)}")


if __name__ == "__main__":
    main()
