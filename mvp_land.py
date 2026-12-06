"""Bounded vegetation, disturbance and building evidence for Earth Monitor."""
from collections import Counter
from datetime import date, timedelta
import json
import re
from pathlib import Path

import numpy as np
from pyproj import CRS, Transformer
import rasterio
from rasterio.features import shapes
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
import requests
from shapely.geometry import Point, Polygon, box, shape
from shapely.ops import transform, unary_union

from area_data import DataError, SignedAssets, analysis_grid, perimeter, stac_items

WC = "https://worldcover2021.esa.int/"
GFW = "https://datasets.wri.org/datasets/integrated-disturbance-alerts"
MS = "https://github.com/microsoft/GlobalMLBuildingFootprints"
OSM = "https://www.openstreetmap.org/copyright"
OVERPASS = "https://overpass-api.de/api/interpreter"
VALID_CLASSES = [10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100]
MAX_BYTES = 24_000_000
MAX_FEATURES = 30_000
MAX_TREE_PATCHES = 8000


def unavailable(source, reason, status="skipped"):
    return {"status": status, "source": source, "reason": reason}


def read_features(path):
    p = Path(path)
    if not p.is_file() or p.stat().st_size > MAX_BYTES:
        raise ValueError("GeoJSON missing or larger than 24 MB; provide an area clip")
    with p.open(encoding="utf-8-sig") as f:
        doc = json.load(f)
    if not isinstance(doc, dict) or doc.get("type") != "FeatureCollection" or doc.get("crs"):
        raise ValueError("expected a WGS84 GeoJSON FeatureCollection")
    rows = doc.get("features")
    if not isinstance(rows, list) or len(rows) > MAX_FEATURES:
        raise ValueError("expected up to 30,000 GeoJSON features")
    return rows


def feature(raw, types):
    if not isinstance(raw, dict) or raw.get("type") != "Feature":
        raise ValueError("invalid feature")
    geom, props = raw.get("geometry"), raw.get("properties") or {}
    if not isinstance(geom, dict) or geom.get("type") not in types or not isinstance(props, dict):
        raise ValueError("unsupported feature geometry")
    g = shape(geom)
    if g.is_empty or not g.is_valid:
        raise ValueError("invalid geometry")
    w, s, e, n = g.bounds
    if not (-180 <= w <= e <= 180 and -90 <= s <= n <= 90) or e-w >= 180:
        raise ValueError("coordinates must be WGS84 longitude/latitude")
    return g, props


class PublicWorldCover(SignedAssets):
    def url(self, item, key):
        name = item["id"]
        if key != "map" or not re.fullmatch(r"ESA_WorldCover_10m_2021_v200_[NS][0-9]{2}[EW][0-9]{3}", name):
            raise DataError("unexpected WorldCover item ID")
        return f"https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/{name}_Map.tif"


def worldcover(ctx, ring):
    opts = ctx["options"]
    src_path = ctx["inputs"].get("worldcover_geotiff")
    if opts.get("worldcover_resolution_m") is None:
        resolution = 10
    else:
        resolution = int(opts["worldcover_resolution_m"])
        if not 10 <= resolution <= 1000:
            raise ValueError("worldcover_resolution_m must be from 10 to 1000")
    grid = analysis_grid(ring, resolution)
    crs, dims, affine, aoi, step = grid
    out = np.full(dims, np.nan, dtype="float32")
    items = []
    failed = 0
    pathways = set()
    if src_path:
        path = Path(src_path)
        if not path.is_file():
            raise ValueError("WorldCover file not found")
        with rasterio.open(path) as src:
            if src.driver != "GTiff" or not src.crs or src.count != 1:
                raise ValueError("WorldCover must be a single-band GeoTIFF with a CRS")
            with WarpedVRT(src, crs=crs, transform=affine, width=dims[1], height=dims[0],
                           resampling=Resampling.nearest, nodata=np.nan, dtype="float32",
                           src_nodata=src.nodata if src.nodata is not None else 0) as vrt:
                out = vrt.read(1)
    else:
        with requests.Session() as session:
            catalog = stac_items(session, ctx["bounds"], None, None, limit=12, collection="esa-worldcover")
            paths = [(PublicWorldCover(session), "public ESA S3 COG"),
                     (SignedAssets(session), "Microsoft Planetary Computer COG")]
            for item in catalog:
                # The collection may contain both baselines. Do not mix years.
                props = item.get("properties", {})
                revision = (props.get("datetime") or props.get("start_datetime") or "")
                if not revision.startswith("2021"):
                    continue
                for assets, path_label in paths:
                    try:
                        a = assets.raster(item, "map", grid, "float32", float("nan"), src_nodata=0)
                    except (DataError, KeyError):
                        failed += 1
                        continue
                    valid = aoi & np.isin(a, VALID_CLASSES) & ~np.isfinite(out)
                    if valid.any():
                        out[valid] = a[valid]
                        items.append(item["id"])
                        pathways.add(path_label)
                        break
                if np.isfinite(out[aoi]).all():
                    break
    valid = aoi & np.isin(out, VALID_CLASSES)
    mapped = int(valid.sum())
    samples = int(aoi.sum())
    masks = (out == 10) & valid, (out == 50) & valid
    result = {
        "status": "ok" if mapped == samples else "partial" if mapped else "skipped",
        "source": WC, "via": "local_geotiff" if src_path else (", ".join(sorted(pathways)) or "2021 public COG sources"),
        "items": items, "reference_year": 2021, "native_resolution_m": 10,
        "sample_resolution_m": step, "aoi_samples": samples, "mapped_samples": mapped,
        "coverage_pct": round(100*mapped/samples, 2),
        "attribution": "ESA WorldCover project 2021, CC BY 4.0; sampled/reprojected",
        "note": "Tree cover is not a legal forest boundary. Built-up land is not evidence of active construction.",
    }
    for key, raster in zip(("tree_cover", "built_up"), masks):
        count = int(raster.sum())
        result[f"{key}_pct_of_mapped"] = round(100*count/mapped, 2) if mapped else None
        # analysis_grid is local UTM or polar stereographic; area is an explicitly approximate estimate.
        result[f"{key}_sampled_area_ha"] = round(count*step*step/10000, 3) if mapped else None
    if not mapped:
        result["reason"] = ("2021 source raster windows could not be read" if failed else
                            "no valid 2021 class pixels supplied for the area")
    return result, (masks[0], crs, affine, step, mapped)


def disturbance(path, aoi, as_of, window_days):
    counts = Counter()
    latest = None
    invalid = 0
    matches = 0
    start = as_of - timedelta(days=window_days-1)
    for raw in read_features(path):
        try:
            geom, props = feature(raw, {"Point", "MultiPoint", "Polygon", "MultiPolygon"})
            when = date.fromisoformat(props["detected_on"])
            confidence = props["confidence"]
            if confidence not in ("low", "high", "highest", "unknown"):
                raise ValueError("unsupported confidence")
        except (ValueError, TypeError, KeyError):
            invalid += 1
            continue
        if start <= when <= as_of and geom.intersects(aoi):
            counts[confidence] += 1
            matches += 1
            latest = max(latest, when) if latest else when
    return {
        "status": "partial", "source": GFW, "via": "provided_geojson_export",
        "window_start": start.isoformat(), "window_end": as_of.isoformat(),
        "matched_alert_features": matches, "latest_detection": latest.isoformat() if latest else None,
        "count_by_confidence": dict(counts), "invalid_features": invalid,
        "coverage_pct": None, "license": "retain dataset and constituent alert source attribution from the original export",
        "note": "Counts intersecting supplied features, not unique events or hectares. Missing alerts do not mean no loss. Alerts may include non-deforestation disturbances.",
    }


def projections(center):
    lat, lon = center
    to_area = Transformer.from_crs("EPSG:4326", CRS.from_proj4(
        f"+proj=laea +lat_0={lat} +lon_0={lon} +datum=WGS84 +units=m"), always_xy=True)
    return to_area.transform


def footprints(rows, aoi, center, source, *, osm=False, via="provided_geojson_export"):
    convert = projections(center)
    polygons = []
    invalid = construction = 0
    for raw in rows:
        try:
            geom, props = feature(raw, {"Polygon", "MultiPolygon"})
        except (ValueError, TypeError, KeyError):
            invalid += 1
            continue
        if osm and props.get("building") in (None, "", "no"):
            continue
        if not geom.intersects(aoi):
            continue
        clipped = geom.intersection(aoi)
        if clipped.is_empty or not clipped.area:
            continue
        polygons.append(transform(convert, clipped))
        if osm and (props.get("building") == "construction" or props.get("landuse") == "construction"):
            construction += 1
    area = unary_union(polygons).area if polygons else 0.0
    result = {"status": "partial", "source": source, "via": via,
              "observed_footprint_features": len(polygons), "clipped_union_area_m2": round(area, 2),
              "invalid_features": invalid, "coverage_pct": None,
              "license": "ODbL 1.0", "note": "No cross-provider merge or comparison by count. A footprint alone does not establish date, permits or activity."}
    if osm:
        result["attribution"] = "© OpenStreetMap contributors"
        result["tagged_construction_footprints"] = construction
    else:
        result["attribution"] = "Microsoft Global ML Building Footprints"
    return result


def overpass_rows(ctx):
    bounds = ctx["bounds"]
    w, s, e, n = bounds
    area = transform(projections(ctx["center"]), box(*bounds)).area
    if area > 25_000_000:
        raise ValueError("public OSM query limited to a 25 km² bbox; provide a local export")
    query = f'[out:json][timeout:12];way["building"]({s},{w},{n},{e});out tags geom 4001;'
    with requests.get(OVERPASS, params={"data": query}, timeout=(8, 17), stream=True,
                      headers={"User-Agent": "EarthMonitor-MVP/1 (interactive bounded building lookup)"}) as res:
        res.raise_for_status()
        buf = bytearray()
        for chunk in res.iter_content(65536):
            buf.extend(chunk)
            if len(buf) > 5_000_000:
                raise ValueError("public OSM response exceeded the 5 MB budget")
    answer = json.loads(buf)
    raw = answer.get("elements")
    if not isinstance(raw, list) or answer.get("remark") or len(raw) > 4000:
        raise ValueError("public OSM results incomplete or exceeded 4,000 ways; provide a local export")
    rows = []
    for way in raw:
        coords = [(p["lon"], p["lat"]) for p in way.get("geometry", [])]
        if len(coords) < 4 or coords[0] != coords[-1]:
            continue
        rows.append({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [coords]},
                     "properties": way.get("tags") or {}})
    return rows


def construction_sites(path, aoi, center, as_of, tree_grid):
    features = read_features(path)
    if len(features) > 3000:
        raise ValueError("provide up to 3,000 local construction records")
    records, geoms = [], []
    invalid = 0
    stages = {
        "proposed", "approved", "officially_started", "imagery_observed_activity",
        "completed", "osm_tagged_construction", "unknown"
    }
    for raw in features:
        try:
            geom, props = feature(raw, {"Point", "Polygon", "MultiPolygon"})
            stage, source = props["stage"], props["source"]
            when = date.fromisoformat(props["observed_on"])
            if stage not in stages or not isinstance(source, str) or not (0 < len(source.strip()) <= 500):
                raise ValueError("invalid evidence stage or source")
        except (ValueError, TypeError, KeyError):
            invalid += 1
            continue
        if when > as_of or not geom.intersects(aoi):
            continue
        clipped = geom.intersection(aoi)
        if geom.area and not clipped.area:
            continue
        records.append({"record_id": str(props.get("record_id", ""))[:100],
                        "stage": stage, "observed_on": when.isoformat(), "source": source,
                        "nearest_mapped_tree_cover_in_aoi_m": None})
        geoms.append(clipped)
    resolution = None
    if tree_grid is None:
        distance_note = "WorldCover unavailable."
    else:
        tree, crs, affine, resolution, mapped = tree_grid
        # Project for distance about the search center; separate from footprint area projection.
        convert = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform
        tree_polys = []
        for polygon, value in shapes(tree.astype("uint8"), mask=tree, transform=affine):
            if value == 1:
                tree_polys.append(shape(polygon))
            if len(tree_polys) > MAX_TREE_PATCHES:
                break
        if len(tree_polys) > MAX_TREE_PATCHES:
            distance_note = "Too many mapped tree patches for the MVP; request a smaller AOI or coarser sampling."
        elif not tree_polys:
            distance_note = "No in-AOI tree sample available; outside-AOI tree cover was not searched."
        else:
            from shapely.strtree import STRtree
            tree_index = STRtree(tree_polys)
            for record, geom in zip(records, geoms):
                projected = transform(convert, geom)
                nearest = tree_index.nearest(projected)
                record["nearest_mapped_tree_cover_in_aoi_m"] = round(projected.distance(tree_polys[nearest]), 1)
            distance_note = "Approximate projected distance from clipped site to nearest mapped 2021 tree cell within AOI, not a setback from a legal forest boundary. No search outside AOI."
    return {"status": "partial", "via": "provided_geojson_export", "coverage_pct": None,
            "matched_records": len(records), "records": records, "invalid_features": invalid,
            "tree_sampling_resolution_m": resolution, "distance_note": distance_note,
            "note": "Stages are supplied facts, not inferred from footprints; approvals are not active construction."}


def collect(ctx):
    bounds, center = ctx["bounds"], ctx["center"]
    inputs, opts = ctx["inputs"], ctx["options"]
    as_of = date.fromisoformat(ctx["as_of"])
    ring = ctx.get("ring")
    if ring is None:
        ring = perimeter(bounds)
    aoi = Polygon(ring)
    layers = {}
    tree_grid = None

    def safe(name, source, run):
        try:
            return run()
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, DataError,
                rasterio.errors.RasterioError, requests.RequestException) as exc:
            # Do not expose local file paths, signed URLs or response bodies.
            return unavailable(source, f"{name} unavailable ({type(exc).__name__}); check provider or file schema", "error")

    if not ctx["offline"] or inputs.get("worldcover_geotiff"):
        r = safe("WorldCover", WC, lambda: worldcover(ctx, ring))
        if isinstance(r, tuple):
            layers["worldcover"], tree_grid = r
        else:
            layers["worldcover"] = r
    else:
        layers["worldcover"] = unavailable(WC, "offline mode and no worldcover_geotiff supplied")
    days = opts.get("gfw_alert_days", 90)
    if not isinstance(days, int) or isinstance(days, bool) or not 1 <= days <= 365:
        raise ValueError("gfw_alert_days must be an integer 1–365")
    gfw = inputs.get("gfw_alerts_geojson")
    layers["forest_alerts"] = (safe("GFW alerts", GFW, lambda: disturbance(gfw, aoi, as_of, days))
                               if gfw else unavailable(GFW, "supply gfw_alerts_geojson with dated alerts; no live endpoint configured"))
    ms, osm = inputs.get("microsoft_buildings_geojson"), inputs.get("osm_buildings_geojson")
    layers["microsoft_buildings"] = (
        safe("Microsoft footprints", MS, lambda: footprints(read_features(ms), aoi, center, MS))
        if ms else unavailable(MS, "supply microsoft_buildings_geojson clipped to the area"))
    if osm:
        layers["osm_buildings"] = safe("OSM footprints", OSM, lambda: footprints(read_features(osm), aoi, center, OSM, osm=True))
    elif opts.get("allow_public_overpass") is True and not ctx["offline"]:
        layers["osm_buildings"] = safe("OSM Overpass", OSM, lambda: footprints(
            overpass_rows(ctx), aoi, center, OSM, osm=True, via="bounded_public_overpass_building_ways"))
    else:
        layers["osm_buildings"] = unavailable(OSM, "supply osm_buildings_geojson or explicitly opt in to bounded live Overpass")
    sites = inputs.get("construction_geojson")
    layers["construction"] = (
        safe("construction records", None, lambda: construction_sites(sites, aoi, center, as_of, tree_grid))
        if sites else unavailable(None, "supply construction_geojson with dated permit, inspection, imagery, or other official records"))
    statuses = {x["status"] for x in layers.values()}
    status = "ok" if statuses == {"ok"} else "partial" if statuses & {"ok", "partial", "error"} else "skipped"
    return {"status": status, "data": layers,
            "missing": [key for key, row in layers.items() if row["status"] in ("skipped", "error")]}
