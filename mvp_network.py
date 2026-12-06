"""Telecom observations, sample speeds, and address-level satellite availability."""
import csv
from datetime import date, datetime, timezone
import gzip
import json
import math
import os
from pathlib import Path
from statistics import median

from pyproj import Geod
import requests

CELL_API = "https://opencellid.org/cell/getInArea"
CELL_LICENSE = "https://creativecommons.org/licenses/by-sa/4.0/"
CELL_DOC = "https://wiki.opencellid.org/docs/api/cells-in-area"
MLAB = "https://www.measurementlab.net/data/ndt/"
OOKLA = "https://github.com/teamookla/ookla-open-data"
STARLINK = "https://www.starlink.com/map"
LAYER_NAMES = ("mobile_cells", "mlab_ndt", "ookla_speedtest", "starlink")
GEOD = Geod(ellps="WGS84")
RADIOS = {"LTE": "4G LTE", "NR": "5G NR"}


def _table(path, required):
    path = Path(path)
    opener = gzip.open if path.name.lower().endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not required.issubset(reader.fieldnames or ()):
            raise ValueError("CSV is missing required columns")
        yield from reader


def _number(raw, maximum=None):
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) and value >= 0 and (maximum is None or value <= maximum) else None


def _inside(bounds, lon, lat):
    try:
        x, y = float(lon), float(lat)
        w, s, e, n = bounds
        return w <= x <= e and s <= y <= n
    except (TypeError, ValueError):
        return False


def _area(bounds):
    w, s, e, n = bounds
    if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
        raise ValueError("telecom bounds must be an ordered geographic rectangle")
    # Break at one degree to approximate the latitude edges of a bounding box.
    count = max(1, math.ceil(e - w))
    xs = [w + (e - w) * i / count for i in range(count + 1)]
    poly_x, poly_y = xs + xs[::-1], [s] * len(xs) + [n] * len(xs)
    return abs(GEOD.polygon_area_perimeter(poly_x, poly_y)[0]) / 1_000_000


def _api(bounds, key):
    w, s, e, n = bounds
    bbox = ",".join(str(x) for x in (s, w, n, e))
    rows = []
    truncated = False
    with requests.Session() as session:
        for radio in RADIOS:
            for page in range(4):  # ceiling of 8 requests per CLI invocation
                response = session.get(CELL_API, params={"key": key, "BBOX": bbox, "format": "json",
                                                       "radio": radio, "limit": 50, "offset": page * 50},
                                       timeout=(4, 8), allow_redirects=False)
                if response.status_code != 200:
                    raise ValueError("OpenCellID API did not return an eligible response")
                data = response.json()
                if not isinstance(data, dict) or "error" in data or not isinstance(data.get("cells"), list):
                    raise ValueError("OpenCellID API returned an error or malformed data")
                batch = data["cells"]
                if len(batch) > 50 or not all(isinstance(cell, dict) for cell in batch):
                    raise ValueError("OpenCellID API returned malformed cells")
                rows.extend(batch)
                if len(batch) < 50:
                    break
            else:
                truncated = True
    return rows, truncated


def _codes(row):
    mnc = row.get("mnc") if row.get("mnc") not in (None, "") else row.get("net")
    a, b = str(row.get("mcc") or "").strip(), str(mnc if mnc is not None else "").strip()
    if len(a) != 3 or not 1 <= len(b) <= 3 or not a.isascii() or not b.isascii() or not a.isdigit() or not b.isdigit():
        return None
    return a, b


def _operator_map(path):
    exact, candidates = {}, {}
    if path:
        for row in _table(path, {"mcc", "mnc", "operator"}):
            code, label = _codes(row), str(row.get("operator") or "").strip()
            if not code or not label:
                raise ValueError("Operator mapping contains an invalid code or label")
            if code in exact and exact[code] != label:
                raise ValueError("Operator mapping contains conflicting labels")
            exact[code] = label
            candidates.setdefault((code[0], int(code[1])), set()).add(label)
    return exact, {k: next(iter(v)) for k, v in candidates.items() if len(v) == 1}


def _cells(ctx):
    bounds, inputs, options = ctx["bounds"], ctx["inputs"], ctx["options"]
    area_km2 = _area(bounds)
    mode, paginated = "local_export", False
    if inputs.get("opencellid_csv"):
        rows = _table(inputs["opencellid_csv"], {"radio", "mcc", "lon", "lat"})
    elif ctx["offline"]:
        return _missing("Offline: no opencellid_csv supplied.", CELL_DOC)
    elif options.get("opencellid_api_authorized") is not True or not os.environ.get("OPENCELLID_API_KEY"):
        return _missing("Supply an OpenCellID CSV or an authorized API key and opt-in.", CELL_DOC)
    elif date.fromisoformat(ctx["as_of"]) < datetime.now(timezone.utc).date():
        return _missing("Historical report: supply a dated OpenCellID export.", CELL_DOC)
    else:
        mode = "api"
        rows, paginated = _api(bounds, os.environ["OPENCELLID_API_KEY"])
    exact, fallback = _operator_map(inputs.get("mcc_mnc_csv"))
    keys, groups = set(), {}
    generations = {radio: 0 for radio in RADIOS}
    invalid_in_bbox, future_rows = 0, 0
    as_of = date.fromisoformat(ctx["as_of"])
    for row in rows:
        radio = str(row.get("radio") or "").strip().upper()
        if radio not in RADIOS or not _inside(bounds, row.get("lon"), row.get("lat")):
            continue
        stamp = row.get("updated")
        if stamp not in (None, ""):
            try:
                if datetime.fromtimestamp(int(stamp), tz=timezone.utc).date() > as_of:
                    future_rows += 1
                    continue
            except (ValueError, TypeError, OverflowError, OSError):
                invalid_in_bbox += 1
                continue
        codes = _codes(row)
        local = row.get("area")
        if local is None or local == "":
            local = row.get("lac")
        if local is None or local == "":
            local = row.get("tac")
        identifier = row.get("cell") if row.get("cell") not in (None, "") else row.get("cellid")
        if not codes or any(not str(value).isascii() or not str(value).isdigit() for value in (local, identifier)):
            invalid_in_bbox += 1
            continue
        mcc, mnc = codes
        key = (radio, mcc, mnc, int(local), int(identifier))
        if key in keys:
            continue
        keys.add(key)
        generations[radio] += 1
        label = exact.get(codes, fallback.get((mcc, int(mnc))))
        groups.setdefault((mcc, mnc, label), {r: 0 for r in RADIOS})[radio] += 1
    density = lambda n: round(n / area_km2, 6) if area_km2 > 0 else None
    note = "Crowdsourced logical cell records, not tower sites, signal coverage or RF exposure. Zero records does not mean no service."
    if mode == "api":
        note += " Provider coordinates can be rounded, so boundary assignments are approximate."
    totals = {}
    for (mcc, mnc, label), counts in groups.items():
        label_key = (mcc, label) if label else (mcc, f"MNC {mnc} (unmapped)")
        entry = totals.setdefault(label_key, {"mcc": mcc, "operator": label,
                                             "mnc_codes": [], "observed_lte_cells": 0, "observed_nr_cells": 0})
        entry["mnc_codes"].append(mnc)
        entry["observed_lte_cells"] += counts["LTE"]
        entry["observed_nr_cells"] += counts["NR"]
    for entry in totals.values():
        entry["mnc_codes"].sort()
        entry["observed_lte_cells_per_km2"] = density(entry["observed_lte_cells"])
        entry["observed_nr_cells_per_km2"] = density(entry["observed_nr_cells"])
    return {
        "status": "partial" if paginated or invalid_in_bbox else "ok",
        "source": {"name": "OpenCellID", "url": CELL_DOC, "license": CELL_LICENSE,
                   "attribution": "OpenCellID Project by Unwired Labs", "mode": mode},
        "bbox_area_km2": round(area_km2, 6), "observed_cells": len(keys),
        "observed_cells_per_km2": density(len(keys)), "api_page_limit_reached": paginated,
        "invalid_rows_in_bbox": invalid_in_bbox, "future_dated_rows_skipped": future_rows,
        "by_operator": [v for _, v in sorted(totals.items())],
        "by_generation": [{"radio": r, "generation": RADIOS[r], "observed_cells": n,
                           "observed_cells_per_km2": density(n)} for r, n in generations.items()],
        "by_mcc_mnc": [{"mcc": a, "mnc": b, "operator": label,
                        "observed_lte_cells": counts["LTE"], "observed_nr_cells": counts["NR"],
                        "observed_lte_cells_per_km2": density(counts["LTE"]),
                        "observed_nr_cells_per_km2": density(counts["NR"])}
                       for (a, b, label), counts in sorted(groups.items())],
        "limitations": [note, "Unmapped operator codes are not guessed; use a verified operator CSV.",
                        "The API returns a current snapshot, not a historical record. Local exports only filter by date when an updated timestamp is present.",
                        "Partial API results are not estimates of total service."],
    }


def _missing(reason, link):
    return {"status": "skipped", "reason": reason, "source_url": link}


def _mlab(ctx):
    path = ctx["inputs"].get("mlab_csv")
    if not path:
        return _missing("Supply a bounded M-Lab NDT BigQuery export.", MLAB)
    measures, days = {"download_mbps": [], "upload_mbps": [], "rtt_ms": []}, []
    matched = 0
    as_of = date.fromisoformat(ctx["as_of"])
    for row in _table(path, {"lat", "lon", "date", "download_mbps"}):
        if not _inside(ctx["bounds"], row["lon"], row["lat"]):
            continue
        try:
            day = date.fromisoformat(row["date"])
        except (ValueError, TypeError):
            continue
        if day > as_of:
            continue
        values = {k: _number(row.get(k), 2_000_000) for k in measures}
        if not any(x is not None for x in values.values()):
            continue
        days.append(day)
        matched += 1
        for k, value in values.items():
            if value is not None:
                measures[k].append(value)
    if not matched:
        return _missing("No usable geolocated NDT samples in this area on or before the report date.", MLAB)
    return {
        "status": "ok", "matched_measurement_rows": matched, "first_date": min(days).isoformat(),
        "last_date": max(days).isoformat(), "source": {"name": "M-Lab NDT", "url": MLAB,
        "license": "https://creativecommons.org/publicdomain/zero/1.0/", "mode": "local_export"},
        "metrics": {k: {"samples": len(v), "median": round(median(v), 3) if v else None}
                    for k, v in measures.items()},
        "limitations": ["IP geolocation is approximate; voluntary tests are not representative of all subscribers.",
                        "No carrier technology or household coverage is inferred."],
    }


def _ookla(ctx):
    path, options = ctx["inputs"].get("ookla_csv"), ctx["options"]
    if not path:
        return _missing("Supply a licensed CSV export of Ookla performance tiles.", OOKLA)
    allowed = options.get("ookla_commercial_rights") is True
    if not allowed and options.get("research_mode") is not True:
        return _missing("Open Ookla tiles are noncommercial; use research mode or authorized commercial data.", OOKLA)
    access = options.get("ookla_access_type")
    quarter = options.get("ookla_period_start")
    if access not in {"fixed", "mobile"} or not isinstance(quarter, str):
        raise ValueError("Provide Ookla access type and quarterly date")
    start = date.fromisoformat(quarter)
    if start.month not in (1, 4, 7, 10) or start.day != 1 or start > date.fromisoformat(ctx["as_of"]):
        raise ValueError("Invalid Ookla quarter start")
    tiles, tests = 0, 0
    weighted = {"download_mbps": 0.0, "upload_mbps": 0.0}
    seen = set()
    for row in _table(path, {"tile_x", "tile_y", "avg_d_kbps", "avg_u_kbps", "tests"}):
        if not _inside(ctx["bounds"], row["tile_x"], row["tile_y"]):
            continue
        point = float(row["tile_x"]), float(row["tile_y"])
        if point in seen:
            raise ValueError("Duplicate Ookla tile centroid; supply a single quarter and access type")
        seen.add(point)
        count = _number(row["tests"], 1_000_000_000)
        speeds = [_number(row[k], 2_000_000_000) for k in ("avg_d_kbps", "avg_u_kbps")]
        if not count or not count.is_integer() or any(x is None for x in speeds):
            continue
        tiles += 1
        tests += int(count)
        for k, value in zip(weighted, speeds):
            weighted[k] += value / 1000 * count
    if not tiles:
        return _missing("No usable Ookla tile centroids intersect this area.", OOKLA)
    return {
        "status": "ok", "matched_tile_centroids": tiles, "test_count": tests, "access_type": access,
        "period_start": start.isoformat(), "test_weighted_mean": {k: round(v / tests, 3) for k, v in weighted.items()},
        "source": {"name": "Speedtest by Ookla", "url": OOKLA, "mode": "local_export",
                   "license": "user-confirmed commercial rights" if allowed else "https://creativecommons.org/licenses/by-nc-sa/4.0/",
                   "research_only": not allowed},
        "limitations": ["Only tiles with centroids inside the bounding box are included. This is observed speed, not coverage."],
    }


def _starlink(ctx):
    path = ctx["inputs"].get("starlink_json")
    if not path:
        return _missing("Check the specific service address on the Starlink map. No public availability API is used.", STARLINK)
    with Path(path).open(encoding="utf8") as handle:
        data = json.load(handle)
    state = data.get("availability")
    if state not in {"available", "at_capacity", "unavailable", "unknown"}:
        raise ValueError("Invalid Starlink availability state")
    if not _inside(ctx["bounds"], data.get("lon"), data.get("lat")):
        return _missing("The checked address is outside the requested area.", STARLINK)
    day = date.fromisoformat(data["checked_on"])
    age = (date.fromisoformat(ctx["as_of"]) - day).days
    if not 0 <= age <= 30:
        return _missing("Checked date is after the report date or over 30 days old.", STARLINK)
    return {"status": "ok" if state != "unknown" else "partial",
            "availability_at_checked_address": state, "checked_on": day.isoformat(),
            "source": {"name": "Starlink address checker", "url": STARLINK, "mode": "user_supplied_manual_check"},
            "limitations": ["Supplied observation, not independently verified by the engine. Does not establish area-wide or future availability."]}


def collect(ctx):
    """Return connectivity evidence without exposing cell or test locations."""
    modules = (_cells, _mlab, _ookla, _starlink)
    links = (CELL_DOC, MLAB, OOKLA, STARLINK)
    data = {}
    for name, fn, url in zip(LAYER_NAMES, modules, links):
        try:
            data[name] = fn(ctx)
        except (ValueError, TypeError, AttributeError, KeyError, OSError, requests.RequestException, csv.Error):
            # Never emit a request/response error body, as a URL could contain the API key.
            data[name] = {"status": "skipped", "reason": "Invalid input or source request failed.", "source_url": url}
    statuses = [data[k]["status"] for k in LAYER_NAMES]
    return {
        "status": "ok" if all(s == "ok" for s in statuses) else "skipped" if all(s == "skipped" for s in statuses) else "partial",
        "data": data,
        "sources": [x["source"] for x in data.values() if "source" in x],
        "missing": [k for k, x in data.items() if x["status"] == "skipped"],
        "rf_exposure": {"status": "not_estimated", "reason": "Tower or cell density does not measure or estimate RF exposure."},
    }
