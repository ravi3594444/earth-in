"""Independent ground observations, provider forecasts and satellite NO2 evidence."""
import csv
from datetime import date, datetime, time, timedelta, timezone
import json
import math
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import requests

OPENAQ = "https://api.openaq.org/v3"
CAMS = "https://ads.atmosphere.copernicus.eu/datasets/cams-global-atmospheric-composition-forecasts"
S5P = "https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/S5PL2.html"
GUIDELINE = "https://www.who.int/teams/environment-climate-change-and-health/air-quality-and-health/health-impacts/types-of-pollutants"
CAP = 2_000_000
PARAMETERS = {"pm25", "pm10", "no2", "o3", "co", "so2"}


def _datetime(s):
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("timezone missing")
    return t.astimezone(timezone.utc)


def _date(d):
    return datetime.combine(d, time.min, timezone.utc)


def _point(d):
    p = (float(d["latitude"]), float(d["longitude"]))
    if not (-90 <= p[0] <= 90 and -180 <= p[1] <= 180):
        raise ValueError("invalid coordinates")
    return p


def _within(point, bbox):
    lat, lon = point
    w, s, e, n = bbox
    return s <= lat <= n and w <= lon <= e


def _number(v):
    v = float(v)
    if not math.isfinite(v):
        raise ValueError("not finite")
    return v


def _text(v, n=120):
    return v.strip()[:n] if isinstance(v, str) else ""


def _path(path):
    p = Path(path)
    if p.stat().st_size > CAP:
        raise ValueError("snapshot is too large")
    return p


def _skip(reason, **kwargs):
    return {"status": "skipped", "reason": reason, **kwargs}


def _ground_rows(rows, bbox, ending):
    samples = {}
    for raw in rows:
        try:
            p = _point(raw)
            at = _datetime(raw["observed_at"])
            value = _number(raw["value"])
            param = _text(raw["parameter"]).lower()
            unit = _text(raw["unit"], 32)
            attribution = _text(raw["attribution"], 300)
            station, sensor = int(raw["location_id"]), int(raw["sensor_id"])
            lid = int(raw["license_id"])
            if (not _within(p, bbox) or not (ending - timedelta(hours=48) <= at < ending)
                    or value < 0 or param not in PARAMETERS or not unit or not attribution
                    or raw.get("commercial_use_allowed") is not True
                    or raw.get("redistribution_allowed") is not True or min(station, sensor, lid) <= 0):
                continue
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
            continue
        key = (station, sensor)
        if key not in samples or samples[key][0] < at:
            samples[key] = (at, {"location_id": station, "sensor_id": sensor,
                                 "parameter": param, "unit": unit, "value": value,
                                 "latitude": p[0], "longitude": p[1],
                                 "observed_at": at.isoformat(), "attribution": attribution,
                                 "license_url": f"https://api.openaq.org/v3/licenses/{lid}",
                                 "license_id": lid,
                                 "share_alike_required": raw.get("share_alike_required") is not False})
    return [entry[1] for _, entry in sorted(samples.items())][:150]


def _get(session, endpoint, key, params=None):
    with session.get(f"{OPENAQ}/{endpoint}", headers={"X-API-Key": key},
                     params=params, stream=True, timeout=(4, 7),
                     allow_redirects=False) as res:
        if res.status_code != 200:
            raise ValueError(f"HTTP {res.status_code}")
        data = bytearray()
        for chunk in res.iter_content(32_768):
            data.extend(chunk)
            if len(data) > CAP:
                raise ValueError("response exceeds cap")
    body = json.loads(data)
    rows = body["results"]
    if not isinstance(rows, list):
        raise ValueError("unexpected results")
    return rows


def _live_ground(key, bbox, ending):
    # Hard cap: one page with six stations; at most a dozen station/permission requests.
    rows, calls_failed, license_search = [], 0, {}
    with requests.Session() as session:
        stations = _get(session, "locations", key, {"bbox": ",".join(f"{v:.6f}" for v in bbox), "limit": 6})
        for loc in stations[:6]:
            if loc.get("isMobile") or loc.get("isMonitor") is not True:
                continue
            ids = {s.get("id"): s.get("parameter") or {} for s in (loc.get("sensors") or [])}
            station = int(loc["id"])
            if not loc.get("licenses"):
                continue
            try:
                latest = _get(session, f"locations/{station}/latest", key, {"limit": 30})
            except (requests.RequestException, ValueError, KeyError, TypeError):
                calls_failed += 1
                continue
            for row in latest[:30]:
                parameter = ids.get(row.get("sensorsId"), {})
                if parameter.get("name") not in PARAMETERS:
                    continue
                at = _datetime(row["datetime"]["utc"])
                if not ending - timedelta(hours=48) <= at < ending:
                    continue
                candidates = []
                for term in loc["licenses"]:
                    start, end = term.get("dateFrom"), term.get("dateTo")
                    if start and at.date() < date.fromisoformat(start[:10]):
                        continue
                    if end and at.date() > date.fromisoformat(end[:10]):
                        continue
                    candidates.append(term)
                if len(candidates) != 1:
                    continue
                term = candidates[0]
                lid = int(term["id"])
                if lid not in license_search:
                    if len(license_search) >= 6:
                        continue
                    try:
                        known = _get(session, f"licenses/{lid}", key)
                        license_search[lid] = known[0] if known else {}
                    except (requests.RequestException, ValueError, KeyError, TypeError):
                        license_search[lid] = {}
                        calls_failed += 1
                permission = license_search[lid]
                provider = (loc.get("provider") or {}).get("name", "")
                license_attribution = term.get("attribution")
                if isinstance(license_attribution, dict):
                    license_attribution = license_attribution.get("name")
                attribution = _text(license_attribution, 240) or _text(provider)
                rows.append({**(row.get("coordinates") or loc.get("coordinates") or {}),
                             "location_id": station, "sensor_id": row["sensorsId"],
                             "observed_at": at.isoformat(), "value": row.get("value"),
                             "parameter": parameter.get("name"), "unit": parameter.get("units"),
                             "attribution": attribution, "license_id": lid,
                             "commercial_use_allowed": permission.get("commercialUseAllowed"),
                             "redistribution_allowed": permission.get("redistributionAllowed"),
                             "share_alike_required": permission.get("shareAlikeRequired")})
    return rows, calls_failed, len(stations) >= 6


def _ground(ctx, bbox, ending):
    path = ctx["inputs"].get("openaq_snapshot")
    if path:
        body = json.loads(_path(path).read_text(encoding="utf-8"))
        rows, failed, limited, mode = body["observations"], 0, False, "snapshot"
        if not isinstance(rows, list):
            raise ValueError("observations must be an array")
    else:
        key = os.getenv("OPENAQ_API_KEY")
        if ctx["offline"] or not key:
            return _skip("Provide openaq_snapshot, or enable online mode with OPENAQ_API_KEY.",
                         source="OpenAQ v3")
        rows, failed, limited = _live_ground(key, bbox, ending)
        mode = "live"
    out = _ground_rows(rows, bbox, ending)
    if not out:
        return _skip("No eligible measurements within the area and 48-hour window.", source="OpenAQ v3",
                     mode=mode, requests_failed=failed, station_search_may_be_truncated=limited)
    return {"status": "partial" if failed or limited else "ok", "mode": mode,
            "source": "OpenAQ v3 and indicated providers", "observations": out,
            "requests_failed": failed, "station_search_may_be_truncated": limited,
            "note": "Latest point measurements in provider units. Not a regional mean or AQI. Honor each provider's redistribution terms."}


def _forecast(ctx, bbox, as_of, ending):
    path = ctx["inputs"].get("cams_pm25")
    if not path:
        return _skip("Provide a bounded CAMS surface PM2.5 point export as cams_pm25.", source=CAMS,
                     peak_day=None)
    rows = []
    with _path(path).open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            issue, valid = _datetime(row["issued_at"]), _datetime(row["valid_at"])
            point = _point(row)
            if not _within(point, bbox):
                # An official 0.4-degree grid point can be just outside a small AOI,
                # but never use a remote or undisclosed grid point.
                lat, lon = ctx["center"]
                if abs(lat - point[0]) > .21 or abs(lon - point[1]) > .21:
                    raise ValueError("CAMS sample point is too far from the area center")
            units = {"kg/m3": 1e9, "ug/m3": 1, "µg/m³": 1, "μg/m³": 1}
            value = _number(row["value"]) * units[row["unit"]]
            if not math.isfinite(value) or value < 0 or not timedelta(0) <= valid - issue <= timedelta(days=5):
                raise ValueError("invalid CAMS forecast value or lead time")
            if ending - timedelta(hours=48) <= issue < ending:
                rows.append((issue, valid, point, value))
    if not rows:
        return _skip("No CAMS cycle issued within 48 hours of the report cutoff.", source=CAMS,
                     peak_day=None)
    issue = max(r[0] for r in rows)
    points, values = set(), {}
    for run, valid, point, value in rows:
        if issue == run:
            points.add(point)
            if valid in values and values[valid] != value:
                raise ValueError("conflicting CAMS values at the same valid time")
            values[valid] = value
    if len(points) != 1:
        raise ValueError("CAMS export must contain a single point per forecast cycle")
    daily = []
    for offset in range(5):
        day = as_of + timedelta(days=offset)
        expected = [_date(day) + timedelta(hours=h) for h in range(0, 24, 3)]
        present = [values[t] for t in expected if t in values]
        mean = math.fsum(x / 8 for x in present) if len(present) == 8 else None
        daily.append({"date_utc": day.isoformat(), "samples_of_8": len(present),
                      "mean_pm25_ug_m3": mean, "above_guideline": mean > 15 if mean is not None else None})
    complete = [d for d in daily if d["mean_pm25_ug_m3"] is not None]
    peak = max(complete, key=lambda d: d["mean_pm25_ug_m3"], default=None)
    point = next(iter(points))
    return {"status": "ok" if len(complete) == len(daily) else "partial", "mode": "snapshot",
            "source": CAMS, "model_run_utc": issue.isoformat(),
            "grid_point": {"latitude": point[0], "longitude": point[1]},
            "grid_resolution_degrees": .4, "days_utc": daily, "complete_day_count": len(complete),
            "forecast_samples": [{"valid_at": t.isoformat(), "pm25_ug_m3": v}
                                 for t, v in sorted(values.items())
                                 if _date(as_of) <= t < _date(as_of + timedelta(days=5))],
            "peak_day": peak, "peak_day_flag": peak["above_guideline"] if peak else None,
            "peak_day_mean_threshold_ug_m3": 15, "threshold_source": GUIDELINE,
            "note": "Peak among complete UTC days only. Equal-weight mean of eight 3-hourly model samples; guideline comparison is not an AQI or an official alert."}


class _S5Sink:
    def __init__(self):
        self.summary = {}
        self.catalog = []

    def record(self, _name, **values):
        self.summary.update(values)

    def json(self, _name, _filename, rows):
        self.catalog = rows

    def raster(self, _name, _filename, arrays, *_args):
        self.summary["mean_no2_mol_m2"] = float(np.nanmean(arrays[0]))
        self.summary["valid_pixels"] = int(np.isfinite(arrays[0]).sum())


def _satellite(ctx, bbox, ending):
    path = ctx["inputs"].get("tropomi_no2")
    if path:
        a = json.loads(_path(path).read_text(encoding="utf8"))
        measured = _datetime(a["observed_at"])
        west, south, east, north = (float(x) for x in a["bbox"])
        w, s, e, n = bbox
        if not (-180 <= west <= w < e <= east <= 180 and -90 <= south <= s < n <= north <= 90):
            raise ValueError("NO2 summary bbox must cover the requested area")
        if max(abs(a-b) for a,b in zip((west,south,east,north), bbox)) > 1e-6:
            raise ValueError("NO2 summary must describe exactly the requested bbox")
        coverage = _number(a["coverage_pct"])
        min_qa = _number(a["min_qa_pct"])
        value = _number(a["mean_no2_mol_m2"])
        if not ending - timedelta(days=7) <= measured < ending or not 0 < coverage <= 100 or not 75 <= min_qa <= 100:
            return _skip("Satellite sample is stale, has no coverage, or has insufficient QA.", source=S5P)
        asset = _text(a["asset_id"])
        if not asset:
            raise ValueError("NO2 source asset ID is required")
        result = {"status": "ok" if coverage == 100 else "partial", "mode": "snapshot",
                  "asset_id": asset, "observed_at": measured.isoformat(),
                  "mean_no2_mol_m2": value, "coverage_pct": coverage, "min_qa_pct": min_qa}
    else:
        if ctx["offline"] or not (os.getenv("CDSE_CLIENT_ID") and os.getenv("CDSE_CLIENT_SECRET")):
            return _skip("Provide tropomi_no2, or enable online mode with CDSE_CLIENT_ID and CDSE_CLIENT_SECRET.", source=S5P)
        from additional_sources import sentinel
        from area_data import perimeter
        sink = _S5Sink()
        with requests.Session() as session:
            sentinel(session, {"bbox": bbox, "center": ctx["center"]}, perimeter(bbox),
                     SimpleNamespace(lookback_days=5, resolution_m=7_000), sink, ending, "sentinel5p", {})
        if "mean_no2_mol_m2" not in sink.summary:
            return _skip("No quantitative Sentinel-5P NO2 pixels available.", source=S5P,
                         catalog_matches=len(sink.catalog), mode="live")
        result = dict(sink.summary, mode="live", min_qa_pct=75)
    return {**result, "source": S5P,
            "note": "Tropospheric NO2 column in mol/m², not surface concentration or AQI."}


def collect(ctx):
    """Collect an air-quality evidence package without mixing evidence types."""
    as_of = date.fromisoformat(ctx["as_of"])
    bbox = ctx["bounds"]
    ending = min(_date(as_of + timedelta(days=1)), datetime.now(timezone.utc))
    parts = {}
    for name, fun, args in (("ground", _ground, (ctx,bbox,ending)),
                            ("forecast", _forecast, (ctx,bbox,as_of,ending)),
                            ("satellite", _satellite, (ctx,bbox,ending))):
        try:
            parts[name] = fun(*args)
        except Exception as exc:
            # Provider errors may include URLs or raw credentials. Only expose a safe type.
            parts[name] = _skip(f"{name} input or provider request failed ({type(exc).__name__}).")
    statuses = {p["status"] for p in parts.values()}
    status = "ok" if statuses == {"ok"} else "skipped" if statuses == {"skipped"} else "partial"
    return {"status": status, **parts, "note": "These sources cannot establish the cause of a peak."}
