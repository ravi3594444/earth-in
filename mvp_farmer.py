"""Local farmer records and published-source inputs; never uploads field locations."""
from datetime import date, datetime, time, timedelta, timezone
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit

from pyproj import Geod

from farmer_log import finite, location, read, text_field

LIMIT_BYTES = 16 * 1024 * 1024
MAX_OUTPUT = 100
GEOD = Geod(ellps="WGS84")
OSM_ATTRIBUTION = "© OpenStreetMap contributors (ODbL)"
FAOSTAT_URL = "https://data.fao.org/catalog/dataset/4e50bf79-ddf5-41b1-8608-468eca2697e2"


def document(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(LIMIT_BYTES + 1)
    if len(raw) > LIMIT_BYTES:
        raise ValueError("Local file is larger than 16 MiB")
    return json.loads(raw)


def records(path, array="records"):
    data = document(path)
    if isinstance(data, dict):
        data = data.get(array)
    if not isinstance(data, list):
        raise ValueError(f"Expected JSON array: {array}")
    return data


def validate(rows, convert):
    out, dropped = [], 0
    for item in rows:
        try:
            if not isinstance(item, dict):
                raise ValueError("expected a record")
            obj = convert(item)
            if obj is not None:
                out.append(obj)
        except (ValueError, TypeError, KeyError, OverflowError):
            dropped += 1
    return out, dropped


def href(value):
    value = text_field(value, 1000)
    u = urlsplit(value)
    if u.scheme != "https" or not u.hostname or u.username is not None or u.password is not None:
        raise ValueError("Expected a public HTTPS evidence URL without credentials")
    return value


def day(value):
    value = text_field(value)
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected YYYY-MM-DD date")
    return date.fromisoformat(value)


def contains(bounds, lon, lat):
    west, south, east, north = bounds
    x = west <= lon <= east if west <= east else lon >= west or lon <= east
    return x and south <= lat <= north


def as_list(value, maximum=50):
    if not isinstance(value, list) or len(value) > maximum:
        raise ValueError("Expected bounded list")
    return list(dict.fromkeys(text_field(x) for x in value))


def logs(inputs, options, as_of, bounds):
    if not inputs.get("farmer_db") or not options.get("field_id"):
        return {"status": "skipped", "reason": "Supply farmer_db and explicitly select field_id.", "events": []}
    try:
        cutoff = datetime.combine(as_of + timedelta(days=1), time.min, timezone.utc)
        point, rows, truncated = read(inputs["farmer_db"], options["field_id"], cutoff.isoformat(), limit=500)
        if point is None:
            reason = "The selected field was not found."
        elif not contains(bounds, *point):
            reason = "The selected field is outside the request area."
        else:
            return {"status": "partial" if truncated else "ok", "field_id": options["field_id"],
                    "evidence_type": "farmer_self_reported", "events": rows, "truncated": truncated}
    except (OSError, ValueError, OverflowError, sqlite3.Error):
        reason = "The selected farmer database could not be read."
    return {"status": "skipped", "reason": reason, "events": []}


def osm_shop(row):
    # Raw Overpass JSON. No generic garden shops, commercial contacts or unverified product claims.
    tags = row.get("tags")
    if not isinstance(tags, dict) or tags.get("shop") not in ("agrarian", "fertilizer"):
        return None
    kind, oid = row["type"], row["id"]
    if kind not in ("node", "way", "relation") or isinstance(oid, bool) or not isinstance(oid, int) or oid <= 0:
        raise ValueError("Invalid OSM feature identity")
    point = row if kind == "node" else row["center"]
    lon, lat = location(point["lon"], point["lat"])
    shop_id = f"{kind}/{oid}"
    name = text_field(tags["name"]) if tags.get("name") else None
    return {"shop_id": shop_id, "name": name, "lon": lon, "lat": lat, "category": tags["shop"],
            "source_url": f"https://www.openstreetmap.org/{shop_id}", "source": OSM_ATTRIBUTION}


def shop_confirmation(row):
    shop_id = text_field(row["shop_id"])
    checked = day(row["checked_on"]).isoformat()
    obj = {"shop_id": shop_id, "checked_on": checked, "products": as_list(row["products"]),
           "source_url": href(row["source_url"]), "name": text_field(row["name"]) if row.get("name") else None}
    if "lon" in row or "lat" in row:
        obj["lon"], obj["lat"] = location(row["lon"], row["lat"])
    return obj


def safe_rows(inputs, key, convert, array="records"):
    if not inputs.get(key):
        return [], None
    try:
        clean, dropped = validate(records(inputs[key], array), convert)
        return clean, dropped
    except (OSError, ValueError, OverflowError):
        return [], -1


def shops(inputs, center, bounds, as_of):
    mapped, osm_bad = safe_rows(inputs, "farmer_osm_shops", osm_shop, "elements")
    stock, stock_bad = safe_rows(inputs, "farmer_shop_records", shop_confirmation)
    keys = {r["shop_id"]: r for r in mapped}
    fresh = {}
    for row in stock:
        shop_id, checked = row["shop_id"], row["checked_on"]
        if checked > as_of.isoformat():
            continue
        if shop_id not in fresh or checked > fresh[shop_id]["checked_on"]:
            fresh[shop_id] = row
    for shop_id, row in fresh.items():
        if shop_id not in keys and {"lon", "lat"} <= row.keys():
            keys[shop_id] = {k: row[k] for k in ("shop_id", "name", "lon", "lat", "source_url")}
            keys[shop_id].update(source="submitted_stock_record", category=None)
    result = []
    clat, clon = center
    for shop_id, row in keys.items():
        lon, lat = row["lon"], row["lat"]
        if not contains(bounds, lon, lat):
            continue
        km = GEOD.inv(clon, clat, lon, lat)[2] / 1000
        current = fresh.get(shop_id)
        outcome = {**row, "distance_km": round(km, 3), "stock_status": "not_confirmed", "stock": None}
        if current:
            age = (as_of - day(current["checked_on"])).days
            outcome["stock_status"] = "dated_confirmation" if age <= 30 else "stale_confirmation"
            outcome["stock"] = {"last_reported_products": current["products"],
                                "checked_on": current["checked_on"], "age_days": age,
                                "source_url": current["source_url"],
                                "evidence_type": "submitted_confirmation_not_live_inventory"}
        result.append(outcome)
    result.sort(key=lambda r: (r["distance_km"], r["shop_id"]))
    return {"status": ("skipped" if osm_bad is None and stock_bad is None else
                       "partial" if not result or any(x is not None and x != 0 for x in (osm_bad, stock_bad))
                       or not any(r["stock_status"] == "dated_confirmation" for r in result) else "ok"),
            "records": result[:MAX_OUTPUT], "truncated": len(result) > MAX_OUTPUT,
            "source_input_errors": {
                "osm": osm_bad, "stock": stock_bad},
            "coverage_note": "Shop tags identify candidates; no stock or availability is implied by a map tag, old confirmation or omitted shop.",
            "osm_attribution": "© OpenStreetMap contributors, https://www.openstreetmap.org/copyright"}


def scope(row):
    country = text_field(row["country_code"]).upper()
    if not re.fullmatch(r"[A-Z]{2}", country):
        raise ValueError("Use a two-letter country code")
    level = row["level"]
    if level not in ("municipality", "district", "national"):
        raise ValueError("Invalid administrative level")
    aid = text_field(row["admin_id"]) if level != "national" else None
    return country, level, aid


def matches(record_scope, options):
    country, level, aid = record_scope
    selected = options.get("country_code")
    if not isinstance(selected, str) or country != selected.upper():
        return False
    return level == "national" or aid == options.get(f"{level}_id")


def advisory(row, options, as_of):
    record_scope = scope(row)
    if record_scope[1] not in ("district", "municipality") or not matches(record_scope, options):
        return None
    published = day(row["published_on"])
    ends = day(row["expires_on"]) if row.get("expires_on") else None
    if published > as_of or (ends and ends < published):
        raise ValueError("Invalid advisory publication range")
    return {"country_code": record_scope[0], "level": record_scope[1], "admin_id": record_scope[2],
            "agency": text_field(row["agency"]), "title": text_field(row["title"]), "source_url": href(row["source_url"]),
            "crops": as_list(row.get("crops", [])), "published_on": published.isoformat(),
            "expires_on": ends.isoformat() if ends else None,
            "validity": ("no_end_date_supplied" if not ends else "expired" if ends < as_of else "within_stated_dates"),
            "evidence_type": "submitted_published_advisory_link_not_field_diagnosis"}


def statistic(row, options, as_of):
    record_scope = scope(row)
    if record_scope[1] not in ("district", "national") or not matches(record_scope, options):
        return None
    year = row["year"]
    if isinstance(year, bool) or not isinstance(year, int) or not 1900 <= year <= as_of.year:
        raise ValueError("Invalid statistic year")
    value = finite(row["value"])
    if value < 0:
        raise ValueError("Invalid statistic")
    return {"country_code": record_scope[0], "level": record_scope[1], "admin_id": record_scope[2],
            "publisher": text_field(row["publisher"]), "source_url": href(row["source_url"]), "year": year,
            "metric": text_field(row["metric"]), "value": value, "unit": text_field(row["unit"]),
            "evidence_type": "administrative_aggregate_not_field_application"}


def collect(ctx):
    """Return opt-in private events and explicit/dated local-source matches."""
    inputs, options = ctx.get("inputs", {}), ctx.get("options", {})
    as_of = day(ctx["as_of"])
    log = logs(inputs, options, as_of, ctx["bounds"])
    shop = shops(inputs, ctx["center"], ctx["bounds"], as_of)
    a, ae = safe_rows(inputs, "farmer_advisories", lambda r: advisory(r, options, as_of))
    a.sort(key=lambda x: (x["published_on"], x["title"]), reverse=True)
    ad = {"status": ("skipped" if ae is None else "partial" if ae or not a or
                     not any(x["validity"] == "within_stated_dates" for x in a) else "ok"),
          "records": a[:MAX_OUTPUT], "truncated": len(a) > MAX_OUTPUT, "invalid_records": ae,
          "coverage_note": "Matches only configured administrative IDs; no match does not mean no pests or no advisories."}
    rows, se = safe_rows(inputs, "fertilizer_statistics", lambda r: statistic(r, options, as_of))
    rows.sort(key=lambda x: (x["year"], x["metric"]), reverse=True)
    district, national = ([x for x in rows if x["level"] == level] for level in ("district", "national"))
    st = {"status": ("skipped" if se is None else "partial" if se or not district or not national else "ok"),
          "district_records": district[:MAX_OUTPUT], "national_records": national[:MAX_OUTPUT],
          "truncated": max(len(district), len(national)) > MAX_OUTPUT, "invalid_records": se,
          "national_reference": FAOSTAT_URL,
          "coverage_note": "Administrative totals are not assigned to farms; no missing geography is backfilled from a country total."}
    layers = {"logs": log, "fertilizer_shops": shop, "advisories": ad, "fertilizer_statistics": st}
    missing = [k for k, v in layers.items() if v["status"] != "ok"]
    status = "ok" if not missing else "skipped" if all(v["status"] == "skipped" for v in layers.values()) else "partial"
    return {"status": status, **layers, "missing": missing, "private": bool(log["events"]),
            "note": "Farmer events are self-reported; satellites do not establish fertilizer use or pest species."}
