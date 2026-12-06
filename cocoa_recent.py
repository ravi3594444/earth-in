"""Screen dated analytical alerts separately from archival cocoa loss."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from urllib.parse import urlsplit

from pyproj import CRS, Transformer
from shapely.geometry import box, shape
import numpy as np
from shapely import transform
from shapely.strtree import STRtree

MAX_BYTES = 20_000_000
MAX_ALERTS = 30_000
CONF = {"low": 1, "high": 2, "highest": 3}
CUTOFF = date(2020,12,31)


def iso_day(v):
    if not isinstance(v,str):
        raise ValueError("expected an ISO date")
    d = date.fromisoformat(v)
    if d.isoformat() != v:
        raise ValueError("expected YYYY-MM-DD")
    return d


def local_shape(obj, types):
    if not isinstance(obj,dict) or obj.get("type") not in types:
        raise ValueError("invalid alert evidence geometry type")
    g = shape(obj)
    if g.is_empty or not g.is_valid or g.has_z:
        raise ValueError("invalid, empty or non-2D alert evidence geometry")
    w,s,e,n = g.bounds
    if not (-180 <= w <= e <= 180 and -90 <= s <= n <= 90 and e-w < 180):
        raise ValueError("unsupported alert evidence bounds or antimeridian geometry")
    return g


def proof(path, plots, *, as_of, days=90, nearby_m=100, min_confidence="high"):
    """Return normalized, hashed spatial evidence from a supplier-independent export."""
    if not 1 <= days <= 365 or not 1 <= nearby_m <= 1000 or min_confidence not in CONF:
        raise ValueError("recent-alert window/distance/confidence outside allowed bounds")
    end = iso_day(as_of)
    if end > datetime.now(timezone.utc).date() or end <= CUTOFF:
        raise ValueError("recent alert as-of must follow the cutoff and not be in the future")
    start = max(CUTOFF+timedelta(days=1), end-timedelta(days=days-1))
    with path.open("rb") as f:
        raw = f.read(MAX_BYTES+1)
    if len(raw) > MAX_BYTES:
        raise ValueError("recent alert evidence exceeds 20 MB; crop to the requested region")
    d = json.loads(raw)
    if not isinstance(d,dict) or type(d.get("schema_version")) is not int or d["schema_version"] != 1:
        raise ValueError("recent alert evidence requires schema_version 1")
    src = d["source"]
    if not isinstance(src,dict):
        raise ValueError("expected a recent alert source")
    if src.get("kind") != "analytical_export":
        raise ValueError("provide a dated analytical export, not rendered map tiles")
    url = urlsplit(src["url"])
    if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError("provide a public HTTPS attribution URL without credentials or query parameters")
    public = {}
    for key in ("name","version","license"):
        value = src[key]
        if not isinstance(value,str) or not 0 < len(value.strip()) <= 200 or any(ord(c)<32 for c in value):
            raise ValueError("recent source name/version/license required")
        public[key] = value.strip()
    a,b = iso_day(d["from"]),iso_day(d["through"])
    if a > b or b > end:
        raise ValueError("invalid source interval or source through date is after the report cutoff")
    cover = None
    if d.get("coverage") is not None:
        cover = local_shape(d["coverage"], {"Polygon","MultiPolygon"})
    fc = d["alerts"]
    if not isinstance(fc,dict) or fc.get("type") != "FeatureCollection" or fc.get("crs"):
        raise ValueError("alerts must be a WGS84 GeoJSON FeatureCollection")
    features = fc["features"]
    if not isinstance(features,list) or len(features)>MAX_ALERTS:
        raise ValueError("alert collection exceeds the limit or has bad schema")
    seen, matching = set(), []
    for f in features:
        if not isinstance(f,dict) or f.get("type") != "Feature":
            raise ValueError("expected an alert feature")
        props = f["properties"]
        id_ = props["alert_id"]
        when = iso_day(props["detected_on"])
        conf = props["confidence"]
        if not isinstance(id_,str) or not id_.strip() or len(id_)>160 or id_ in seen or conf not in CONF or not a <= when <= b:
            raise ValueError("invalid or duplicate alert ID, confidence or date outside source window")
        seen.add(id_)
        g = local_shape(f["geometry"], {"Point","Polygon","MultiPolygon"})
        if start <= when <= end and CONF[conf] >= CONF[min_confidence]:
            matching.append((g,when,conf))
    index = STRtree([row[0] for row in matching])
    results = {}
    for pid, geom in plots.items():
        plot = local_shape(geom, {"Polygon","MultiPolygon"})
        on_plot_covered = bool(cover is not None and cover.covers(plot))
        date_covered = a <= start and b >= end
        # Candidate envelope uses geodesically padded corners. Distance is then
        # evaluated in a local azimuthal equidistant projection, not degrees.
        center = plot.representative_point()
        crs = CRS.from_proj4(f"+proj=aeqd +lat_0={center.y} +lon_0={center.x} +datum=WGS84 +units=m")
        to_m = Transformer.from_crs(4326,crs,always_xy=True)
        to_deg = Transformer.from_crs(crs,4326,always_xy=True)
        def project(g):
            return transform(g,lambda xy: np.column_stack(to_m.transform(xy[:,0],xy[:,1])))
        local = project(plot)
        candidate_bounds = to_deg.transform_bounds(*local.buffer(nearby_m+2).bounds,densify_pts=21)
        west,south,east,north = candidate_bounds
        if east < west:
            raise ValueError("nearby alert search crosses the antimeridian; split the field")
        near, on = [], []
        for i in index.query(box(west,south,east,north)):
            g,detection,confidence = matching[int(i)]
            if plot.intersects(g):
                on.append((detection,confidence,0.))
            else:
                distance = local.distance(project(g))
                if distance <= nearby_m:
                    near.append((detection,confidence,distance))
        if on:
            status = "on_plot_alert_review"
        elif near:
            status = ("nearby_alert_only_in_reported_coverage" if on_plot_covered and date_covered
                      else "nearby_alert_on_plot_unassessed")
        elif on_plot_covered and date_covered:
            status = "no_alert_in_reported_coverage"
        else:
            status = "insufficient_recent_evidence"
        results[pid] = {
            "status": status, "source_reports_full_plot_coverage":on_plot_covered,
            "source_spans_requested_dates":date_covered,
            "on_plot_count":len(on),"nearby_outside_plot_count":len(near),
            "on_plot_confidence":dict(Counter(v[1] for v in on)),
            "nearby_confidence":dict(Counter(v[1] for v in near)),
            "latest_on_plot_detection":max((v[0].isoformat() for v in on),default=None),
            "nearest_off_plot_m":round(min(v[2] for v in near),1) if near else None,
        }
    return {"status":"assessed_supplied_export", "mode":"local_analytical_export",
            "source": {**public,"url":src["url"]}, "source_sha256":hashlib.sha256(raw).hexdigest(),
            "requested_from":start.isoformat(), "requested_through":end.isoformat(),
            "source_from":a.isoformat(),"source_through":b.isoformat(),
            "minimum_confidence":min_confidence,"nearby_m":nearby_m,
            "limitations":["Coverage is reported by the export, not independently verified.",
                           "Coverage for nearby areas is not established; nearby counts are positive signals only.",
                           "Absence of alerts never proves no forest conversion or compliance."],
            "plots":results}
