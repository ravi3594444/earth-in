"""Offline, plot-level cocoa forest-change screening. Not a compliance decision."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import geometry_mask, geometry_window
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from rasterio.warp import transform_geom
from shapely.geometry import shape

END_YEAR = 2025
BASELINE = "https://forobs.jrc.ec.europa.eu/GFC/v4"
LOSS = "https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/download.html"
LIMIT = 2_000_000
UNASSESSED = "insufficient_evidence"
FLAGGED = "change_signal_review"
NEGATIVE = "no_signal_in_assessed_coverage"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load_plots(path):
    doc = json.loads(path.read_text(encoding="utf8"))
    if doc.get("type") != "FeatureCollection" or not doc.get("features"):
        raise ValueError("plots must be a nonempty GeoJSON FeatureCollection")
    if doc.get("crs"):
        raise ValueError("plots must use GeoJSON longitude/latitude, WGS84")
    plots = {}
    for feature in doc["features"]:
        pid = (feature.get("properties") or {}).get("plot_id")
        geom = feature.get("geometry") or {}
        if feature.get("type") != "Feature" or not isinstance(pid, str) or not pid.strip() or pid != pid.strip() or pid in plots:
            raise ValueError("each plot needs a unique nonempty string plot_id")
        if geom.get("type") not in ("Polygon", "MultiPolygon"):
            raise ValueError(f"{pid}: expected a polygon or multipolygon")
        g = shape(geom)
        if not g.is_valid or g.is_empty or g.has_z or not g.area:
            raise ValueError(f"{pid}: invalid, non-2D or empty polygon")
        west, south, east, north = g.bounds
        if not (-180 <= west < east <= 180 and -90 <= south < north <= 90) or east-west >= 180:
            raise ValueError(f"{pid}: invalid coordinates or unsupported antimeridian geometry")
        plots[pid] = geom
    return plots


def load_lots(path, plots):
    lots = defaultdict(set)
    with path.open(encoding="utf-8-sig", newline="") as f:
        table = csv.DictReader(f)
        cols = {"lot_id", "supplier_id", "plot_id"}
        if not table.fieldnames or len(set(table.fieldnames)) != len(table.fieldnames) or not cols.issubset(table.fieldnames):
            raise ValueError("lots CSV must include lot_id,supplier_id,plot_id")
        for row in table:
            lot, supplier, pid = ((row[name] or "").strip() for name in ("lot_id", "supplier_id", "plot_id"))
            if None in row or not all((lot, supplier, pid)) or pid not in plots:
                raise ValueError(f"lot CSV line {table.line_num}: missing field or unknown plot")
            lots[lot].add((supplier, pid))
    if not lots:
        raise ValueError("lots CSV is empty")
    return lots


def screen(pid, geom, loss, mask, forest):
    transformed = transform_geom("EPSG:4326", loss.crs, geom)
    window = geometry_window(loss, [transformed], boundless=True)
    w, h = int(window.width), int(window.height)
    base = {"plot_id": pid, "plot_pixels": None, "hansen_mapped_land_pixels": None,
            "joint_assessed_pixels": None, "joint_assessed_pct": None,
            "mapped_2020_forest_pixels": None, "post_cutoff_loss_pixels": None,
            "post_cutoff_loss_on_2020_forest_pixels": None, "loss_pixels_by_year": {},
            "status": UNASSESSED}
    inside_window = window.col_off >= 0 and window.row_off >= 0 and window.col_off+w <= loss.width and window.row_off+h <= loss.height
    if not inside_window:
        return dict(base, reason="plot extends beyond supplied raster grid; use a mosaic")
    if not w or not h or w*h > LIMIT:
        return dict(base, reason="plot window empty or exceeds pixel safety limit")
    inside = geometry_mask([transformed], out_shape=(h, w), transform=loss.window_transform(window), invert=True)
    n = int(inside.sum())
    if not n:
        return dict(base, plot_pixels=0, reason="no raster pixel centers inside plot")
    ly = loss.read(1, window=window, masked=True)
    dm = mask.read(1, window=window, masked=True)
    land = inside & ~np.ma.getmaskarray(ly) & ~np.ma.getmaskarray(dm) & (dm.data == 1) & (ly.data >= 0) & (ly.data <= END_YEAR-2000)
    baseline = forest.read(1, window=window, masked=True) if forest else np.ma.masked_all((h, w), dtype="uint8")
    joint = land & ~np.ma.getmaskarray(baseline) & np.isin(baseline.data, [0, 1])
    mapped_forest = joint & (baseline.data == 1)
    change = land & (ly.data > 20)
    count = int(change.sum())
    assessed = int(joint.sum())
    info = dict(base, plot_pixels=n, hansen_mapped_land_pixels=int(land.sum()),
                joint_assessed_pixels=assessed, joint_assessed_pct=round(100*assessed/n, 4),
                mapped_2020_forest_pixels=int(mapped_forest.sum()) if assessed else None,
                post_cutoff_loss_pixels=count if land.any() else None,
                post_cutoff_loss_on_2020_forest_pixels=int((change & mapped_forest).sum()) if assessed else None,
                loss_pixels_by_year=dict(sorted(Counter(str(2000+int(v)) for v in ly.data[change]).items())))
    if count:
        return dict(info, status=FLAGGED, reason="mapped post-2020 tree-cover loss; cause and land use require review")
    if assessed != n:
        return dict(info, reason="incomplete joint mapped pixel-center coverage")
    return dict(info, status=NEGATIVE, reason="no mapped tree-cover loss in 2021–2025 among sampled pixel centers")


def write_pack(args):
    plots = load_plots(args.plots)
    lots = load_lots(args.lots, plots)
    files = {"plots_geojson": args.plots, "lot_links_csv": args.lots, "hansen_lossyear": args.loss_year,
             "hansen_datamask": args.data_mask}
    if args.forest:
        files["jrc_2020_forest"] = args.forest
    used = sorted({pid for links in lots.values() for _, pid in links})
    with ExitStack() as stack:
        loss, mask = (stack.enter_context(rasterio.open(p)) for p in (args.loss_year, args.data_mask))
        if not loss.crs or (loss.crs, loss.transform, loss.shape) != (mask.crs, mask.transform, mask.shape):
            raise ValueError("Hansen loss-year and data-mask grids must match")
        if any(s.count != 1 or s.dtypes[0] != "uint8" for s in (loss, mask)) or loss.nodata == 0:
            raise ValueError("expected single-band byte Hansen rasters with valid zero loss code")
        forest = None
        if args.forest:
            src = stack.enter_context(rasterio.open(args.forest))
            if not src.crs or src.count != 1 or src.dtypes[0] != "uint8" or src.nodata in (0, 1):
                raise ValueError("expected a single-band byte JRC raster with valid classes 0 and 1")
            forest = stack.enter_context(WarpedVRT(
                src, crs=loss.crs, transform=loss.transform, width=loss.width, height=loss.height,
                nodata=255, resampling=Resampling.nearest))
        result = {pid: screen(pid, plots[pid], loss, mask, forest) for pid in used}
    recent = None
    if args.recent_alerts:
        from cocoa_recent import proof
        recent = proof(args.recent_alerts, {pid: plots[pid] for pid in used},
                       as_of=args.alert_as_of, days=args.alert_days,
                       nearby_m=args.alert_nearby_m, min_confidence=args.alert_min_confidence)
    rank = {NEGATIVE: 0, UNASSESSED: 1, FLAGGED: 2}
    lot_rows = [{"lot_id": lot, "status": max((result[pid]["status"] for _, pid in links), key=rank.get),
                 "links": [{"supplier_id": supplier, "plot_id": pid} for supplier, pid in sorted(links)]}
                for lot, links in sorted(lots.items())]
    report = {"schema_version": 1, "commodity": "cocoa", "cutoff": "2020-12-31",
              "loss_year_range": [2021, END_YEAR], "not_a_compliance_decision": True,
              "inputs_sha256": {k: sha(v) for k, v in files.items()},
              "sources": {"baseline": {"version": "JRC GFC2020 v4", "url": BASELINE,
                                         "citation": "Bourgoin et al. (2026), Global map of forest cover 2020 - version 4, European Commission, Joint Research Centre",
                                         "doi": "10.2905/JRC.3KATEH8"},
                          "annual_loss": {"version": "Hansen GFC v1.13", "url": LOSS,
                                          "credit": "Hansen/UMD/Google/USGS/NASA",
                                          "license": "https://creativecommons.org/licenses/by/4.0/"}},
              "limitations": ["No assessment after the 2025 archival release.",
                              "Coverage is mapped grid coverage, not cloud-free verification every year.",
                              "Tree-cover loss does not establish deforestation, legality or lot traceability.",
                              "Supplier and plot links are user-reported and not independently verified.",
                              "Raster pixels are screening signals, not an area estimate."],
              "plots": list(result.values()), "lots": lot_rows}
    if recent:
        report["recent_alerts"] = recent
        # Archive status remains dated; never overwrite the two evidence tracks.
        report["recent_alerts"]["lots_requiring_on_plot_review"] = [
            row["lot_id"] for row in lot_rows if any(
                recent["plots"][link["plot_id"]]["status"] == "on_plot_alert_review"
                for link in row["links"]
            )
        ]
    out = args.out
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    def write_json(name, doc):
        with (out/name).open("x", encoding="utf8") as f:
            json.dump(doc, f, ensure_ascii=False, allow_nan=False, indent=2)
            f.write("\n")
    write_json("report.json", report)
    write_json("plots.geojson", {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": plots[pid], "properties": {"plot_id": pid, "status": data["status"], **({"recent_alert_status": recent["plots"][pid]["status"]} if recent else {})}}
        for pid, data in result.items()]})
    fields = ["lot_id", "supplier_id", "lot_status", *next(iter(result.values()))]
    if recent:
        fields += ["recent_alert_status","recent_on_plot_count","recent_nearby_count"]
    def safe(value):
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
        return value
    with (out/"evidence.csv").open("x", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in lot_rows:
            for link in row["links"]:
                data = dict(result[link["plot_id"]])
                data["loss_pixels_by_year"] = json.dumps(data["loss_pixels_by_year"])
                if recent:
                    alert = recent["plots"][link["plot_id"]]
                    data.update(recent_alert_status=alert["status"], recent_on_plot_count=alert["on_plot_count"],
                                recent_nearby_count=alert["nearby_outside_plot_count"])
                writer.writerow({k: safe(v) for k, v in dict(data, lot_id=row["lot_id"],
                                 supplier_id=link["supplier_id"], lot_status=row["status"]).items()})
    payloads = ["report.json", "plots.geojson", "evidence.csv"]
    (out/"SHA256SUMS").write_text("".join(f"{sha(out/p)}  {p}\n" for p in payloads), encoding="utf8")
    return Counter(r["status"] for r in lot_rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("plots", "lots", "loss-year", "data-mask", "out"):
        parser.add_argument("--"+flag, required=True, type=Path)
    parser.add_argument("--forest", type=Path, help="JRC GFC2020 v4 local GeoTIFF; no negative status without it")
    parser.add_argument("--recent-alerts", type=Path, help="Dated local analytical alert export; separate evidence track")
    parser.add_argument("--alert-as-of", help="Required report date (YYYY-MM-DD) with --recent-alerts")
    parser.add_argument("--alert-days", type=int, default=90)
    parser.add_argument("--alert-nearby-m", type=int, default=100)
    parser.add_argument("--alert-min-confidence", choices=("low", "high", "highest"), default="high")
    args = parser.parse_args(argv)
    if bool(args.recent_alerts) != bool(args.alert_as_of):
        parser.error("--recent-alerts and --alert-as-of must be provided together")
    try:
        counts = write_pack(args)
    except (ValueError, OSError, TypeError, KeyError, rasterio.errors.RasterioError) as exc:
        parser.exit(2, f"cocoa_screen: {exc}\n")
    print(json.dumps(dict(counts), sort_keys=True))


if __name__ == "__main__":
    main()
