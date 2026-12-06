"""Earth Monitor weather and soil evidence. No weather model or forecasts of our own."""
import csv
import hashlib
import io
import json
import math
import os
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import rasterio
import requests
from rasterio.features import geometry_window
from rasterio.io import MemoryFile

from area_data import (DataError, SOIL_CRS, WCS_CRS, bounds, fetch, perimeter,
                       polygon_mask, project_ring)

OW_CURRENT = "https://api.openweathermap.org/data/2.5/weather"
OW_FORECAST = "https://api.openweathermap.org/data/2.5/forecast"
POWER = "https://power.larc.nasa.gov/api/temporal/daily/point"
ERA5 = "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels"
IMERG = "https://gpm.nasa.gov/data/imerg"
ISRIC = "https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_01.html"
SOIL = {
    "clay": (10, "%", 1000), "sand": (10, "%", 1000), "soc": (10, "g/kg", None),
    "phh2o": (10, "pH in water", 140), "nitrogen": (100, "g/kg", None),
    "cec": (10, "cmol(c)/kg", None), "bdod": (100, "kg/dm³", None),
}
POWER_FIELDS = {"T2M": "temperature_mean_c", "T2M_MIN": "temperature_min_c",
                "T2M_MAX": "temperature_max_c", "RH2M": "humidity_mean_pct",
                "WS2M": "wind_mean_m_s", "PRECTOTCORR": "precipitation_mm"}


def number(value, low=None, high=None):
    if value is None or isinstance(value, bool):
        return None
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(value) or (low is not None and value < low) or (high is not None and value > high):
        return None
    return value


def unavailable(reason, **kw):
    return {"status": "skipped", "reason": reason, **kw}


def family_status(values):
    statuses = [v["status"] for v in values]
    return "ok" if statuses and all(s == "ok" for s in statuses) else "partial" if any(
        s in {"ok", "partial"} for s in statuses) else "skipped"


def year_day(day):
    return date.fromisoformat(day)


def utc_stamp(dt):
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def safe_error(exc):
    return str(exc) if isinstance(exc, DataError) else type(exc).__name__


def local_bytes(path, limit):
    with Path(path).open("rb") as handle:
        payload = handle.read(limit + 1)
    if len(payload) > limit:
        raise DataError("Local evidence exceeds the file size limit.")
    return payload


def load_json(session, ctx, name, url, params=None, *, fetch_if=True):
    supplied = ctx.get("inputs", {}).get(name)
    if supplied:
        payload = local_bytes(supplied, 4_000_000)
        origin = {"mode": "supplied_export", "sha256": hashlib.sha256(payload).hexdigest()}
    elif not ctx.get("offline") and fetch_if:
        payload = fetch(session, url, params, limit=4_000_000, service=name)
        origin = {"mode": "provider_live"}
    else:
        return None, None
    data = json.loads(payload)
    if not isinstance(data, dict):
        raise DataError("Expected a JSON object from the provider.")
    return data, origin


def ow_sample(data, *, forecast):
    fields = data.get("main", {})
    dt = datetime.fromtimestamp(int(data["dt"]), tz=UTC)
    labels = data.get("weather", [])
    codes = [int(i["id"]) for i in labels if str(i.get("id", "")).isdigit()]
    temp = number(fields.get("temp"), -110, 70)
    if temp is None:
        raise DataError("OpenWeather did not supply a valid air temperature.")
    cloud = number(data.get("clouds", {}).get("all"), 0, 100)
    rain_window = "3h" if forecast else "1h"
    rain = number(data.get("rain", {}).get(rain_window), 0)
    if "rain" not in data and codes and not any(200 <= c < 600 for c in codes):
        # A dry provider condition plus no rain object is a zero for rain,
        # not for snow and not when an expected rain field is malformed.
        rain = 0.0
    thunder = any(200 <= c <= 299 for c in codes) if codes else None
    sky = ("clear" if cloud == 0 else "mostly_clear" if cloud <= 25 else
           "partly_cloudy" if cloud < 75 else "mostly_cloudy" if cloud < 100 else "overcast") if cloud is not None else None
    wind = data.get("wind", {})
    return dt, {
        "temperature_c": temp,
        "temperature_feels_like_c": number(fields.get("feels_like"), -120, 100),
        "humidity_pct": number(fields.get("humidity"), 0, 100),
        "wind_speed_m_s": number(wind.get("speed"), 0),
        "wind_gust_m_s": number(wind.get("gust"), 0),
        "wind_direction_deg": number(wind.get("deg"), 0, 360),
        "cloud_cover_pct": cloud, "sky_cover": sky, "rain_mm": rain,
        "rain_window_hours": int(rain_window[0]),
        "thunderstorm_signal": thunder, "condition_codes": codes,
        "precipitation_probability_pct": None if not forecast else (
            round(float(data["pop"]) * 100, 3) if number(data.get("pop"), 0, 1) is not None else None),
    }


def weather_current(session, ctx, params, key):
    try:
        data, origin = load_json(session, ctx, "openweather_current", OW_CURRENT, params, fetch_if=bool(key))
        if data is None:
            return unavailable("OPENWEATHER_API_KEY not set or offline; supply openweather_current for replay.")
        dt, sample = ow_sample(data, forecast=False)
        return dict(status="ok", source="OpenWeather", url="https://openweathermap.org/current",
                    kind="provider_current_conditions", at_utc=utc_stamp(dt), **sample, **origin)
    except (DataError, OSError, ValueError, OverflowError, KeyError, AttributeError, TypeError) as exc:
        return unavailable(safe_error(exc), source="OpenWeather")


def stat(samples, src, op):
    observed = [s[src] for s in samples if s[src] is not None]
    return round(op(observed), 4) if observed else None


def tri_any(values):
    if True in values:
        return True
    return False if values and None not in values else None


def mean(v):
    return sum(v) / len(v)


def heat_spells(rows, threshold, minimum):
    """Flag contiguous complete daily maxima above an explicit screening threshold."""
    out = []
    run = []
    for row in rows:
        day = year_day(row["date"])
        high = row.get("temperature_max_c")
        if run and (day - run[-1]).days != 1:
            if len(run) >= minimum:
                out.append(run)
            run = []
        if row.get("complete_day") and high is not None and high >= threshold:
            run.append(day)
        elif run:
            if len(run) >= minimum:
                out.append(run)
            run = []
    if len(run) >= minimum:
        out.append(run)
    return [{"start": v[0].isoformat(), "end": v[-1].isoformat(), "days": len(v)} for v in out]


def forecast_days(data):
    raw = data["list"]
    if not isinstance(raw, list) or not 1 <= len(raw) <= 40:
        raise DataError("Expected 1–40 OpenWeather forecast samples.")
    offset = data.get("city", {}).get("timezone")
    if offset is not None and (isinstance(offset, bool) or not isinstance(offset, int) or abs(offset) > 50400):
        raise DataError("OpenWeather returned an invalid local UTC offset.")
    tz = timezone(timedelta(seconds=offset or 0))
    series = sorted((ow_sample(v, forecast=True) for v in raw), key=lambda v: v[0])
    stamps = [d for d, _ in series]
    if len(set(stamps)) != len(stamps):
        raise DataError("Duplicate OpenWeather forecast timestamps.")
    buckets = defaultdict(list)
    for dt, v in series:
        buckets[dt.astimezone(tz).date().isoformat()].append((dt, v))
    output = []
    for day, values in buckets.items():
        samples = [v for _, v in values]
        positions = [s for s, _ in values]
        gaps = any((b-a).total_seconds() != 10800 for a, b in zip(positions, positions[1:]))
        complete = len(samples) == 8 and not gaps
        # OpenWeather's rain.3h is the preceding 3 hours. For half-hour or
        # other unaligned offsets, these totals describe samples assigned by
        # their ending timestamps, not an exact midnight-to-midnight total.
        thunder = tri_any([s["thunderstorm_signal"] for s in samples])
        output.append({
            "date": day, "samples": len(samples), "complete_day": complete,
            "first_sample_utc": utc_stamp(positions[0]), "last_sample_utc": utc_stamp(positions[-1]),
            "temperature_mean_c": stat(samples, "temperature_c", mean),
            "temperature_min_c": stat(samples, "temperature_c", min),
            "temperature_max_c": stat(samples, "temperature_c", max),
            "humidity_min_pct": stat(samples, "humidity_pct", min),
            "humidity_max_pct": stat(samples, "humidity_pct", max),
            "wind_mean_m_s": stat(samples, "wind_speed_m_s", mean),
            "wind_max_m_s": stat(samples, "wind_speed_m_s", max),
            "wind_gust_max_m_s": stat(samples, "wind_gust_m_s", max),
            "cloud_cover_mean_pct": stat(samples, "cloud_cover_pct", mean),
            "clear_sky_samples": sum(s["sky_cover"] == "clear" for s in samples),
            "overcast_samples": sum(s["sky_cover"] == "overcast" for s in samples),
            "rain_mm": stat(samples, "rain_mm", sum) if not gaps and all(
                s["rain_mm"] is not None for s in samples) else None,
            "max_precipitation_probability_pct": stat(samples, "precipitation_probability_pct", max),
            "thunderstorm_signal": thunder,
            "thunderstorm_samples": sum(s["thunderstorm_signal"] is True for s in samples),
        })
    adjacent = all((b-a).total_seconds() == 10800 for a, b in zip(stamps, stamps[1:]))
    return output, series, offset, adjacent


def weather_forecast(session, ctx, params, key, threshold, minimum):
    try:
        data, origin = load_json(session, ctx, "openweather_forecast", OW_FORECAST, params, fetch_if=bool(key))
        if data is None:
            return unavailable("OPENWEATHER_API_KEY not set or offline; supply openweather_forecast for replay.")
        days, series, offset, adjacent = forecast_days(data)
        return dict(status="ok" if len(series) == 40 and adjacent else "partial", source="OpenWeather",
                    url="https://openweathermap.org/api/forecast5", kind="provider_forecast",
                    local_utc_offset_seconds=offset, grouping_zone="UTC fallback" if offset is None else "provider UTC offset",
                    days=days, intervals=[dict(at_utc=utc_stamp(d), **s) for d, s in series],
                    rain_scope="Sum of provider 3h rain windows assigned by ending timestamp; edge days can be partial.",
                    extremes_scope="Min/max of sampled temperatures, not official daily extrema.",
                    heat_screen={"threshold_c": threshold, "consecutive_days": minimum,
                                 "episodes": heat_spells(days, threshold, minimum),
                                 "not_an_official_warning": True},
                    note="Thunderstorm signals are OpenWeather condition IDs, not severe-weather warnings.", **origin)
    except (DataError, OSError, ValueError, OverflowError, KeyError, AttributeError, TypeError) as exc:
        return unavailable(safe_error(exc), source="OpenWeather")


def nasa_power(session, ctx, as_of, history_days):
    try:
        latitude, longitude = ctx["center"]
        end = as_of - timedelta(days=7)
        start = end - timedelta(days=history_days-1)
        params = {"latitude": latitude, "longitude": longitude, "start": start.strftime("%Y%m%d"),
                  "end": end.strftime("%Y%m%d"), "community": "AG", "parameters": ",".join(POWER_FIELDS),
                  "format": "JSON", "time-standard": "UTC"}
        data, origin = load_json(session, ctx, "nasa_power", POWER, params)
        if data is None:
            return unavailable("Offline; supply raw NASA POWER JSON to replay history.")
        header = data.get("header", {})
        if header.get("time_standard", "UTC") != "UTC":
            raise DataError("NASA POWER history must be UTC.")
        coords = data.get("geometry", {}).get("coordinates")
        if coords and (abs(float(coords[1])-latitude) > .01 or abs(float(coords[0])-longitude) > .01):
            raise DataError("NASA POWER data does not match the area center.")
        values = data["properties"]["parameter"]
        fill = header.get("fill_value", -999)
        rows = []
        for i in range(history_days):
            day = start + timedelta(days=i)
            k = day.strftime("%Y%m%d")
            row = {"date": day.isoformat()}
            for provider, normalized in POWER_FIELDS.items():
                v = values.get(provider, {}).get(k)
                lo = 0 if provider in ("WS2M", "PRECTOTCORR", "RH2M") else -110
                hi = 100 if provider == "RH2M" else 75 if provider.startswith("T2M") else None
                row[normalized] = number(v, lo, hi) if v != fill else None
            row["complete_day"] = all(v is not None for v in list(row.values())[1:])
            rows.append(row)
        complete = sum(r["complete_day"] for r in rows)
        if not any(r[name] is not None for r in rows for name in POWER_FIELDS.values()):
            return unavailable("NASA POWER returned no values for the requested UTC period.", source="NASA POWER")
        return dict(status="ok" if complete == history_days else "partial", source="NASA POWER",
                    source_url="https://power.larc.nasa.gov/docs/services/api/temporal/daily/",
                    kind="historical_modeled_point_daily", date_standard="UTC",
                    from_date=start.isoformat(), through_date=end.isoformat(), complete_days=complete,
                    days=rows, center_lat_lon=[latitude, longitude], **origin)
    except (DataError, OSError, ValueError, OverflowError, KeyError, AttributeError, IndexError, TypeError) as exc:
        return unavailable(safe_error(exc), source="NASA POWER")


ARCHIVES = {
    "era5_csv": {"source": "Copernicus ERA5", "url": ERA5, "tolerance": .18,
                 "cols": {"t2m_max_k": ("temperature_max_c", -273.15, 1, 160, 350),
                          "t2m_min_k": ("temperature_min_c", -273.15, 1, 160, 350),
                          "precipitation_m": ("precipitation_mm", 0, 1000, 0, None),
                          "wind_max_m_s": ("wind_max_m_s", 0, 1, 0, None)}},
    "imerg_csv": {"source": "NASA GPM IMERG Final", "url": IMERG, "tolerance": .08,
                  "cols": {"precipitation_mm": ("precipitation_mm", 0, 1, 0, None)}},
}


def archive_daily(ctx, key, as_of, threshold, minimum, wind_threshold):
    spec = ARCHIVES[key]
    path = ctx.get("inputs", {}).get(key)
    if not path:
        return unavailable(f"Supply {key}; no live downloads or account jobs are started for this archive.",
                           source=spec["source"], source_url=spec["url"])
    try:
        data = local_bytes(path, 2_000_000)
        reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
        required = {"date_utc", "latitude", "longitude", *spec["cols"]}
        if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)) or not required.issubset(reader.fieldnames):
            raise DataError("Archive CSV is missing required columns; see the weather/soil evidence docs.")
        rows = {}
        lat, lon = ctx["center"]
        grid_point = None
        for raw in reader:
            day = year_day(raw["date_utc"])
            if day >= as_of:
                continue  # Current/future days may not be complete archived observations.
            xy = (number(raw["latitude"], -90, 90), number(raw["longitude"], -180, 180))
            if None in xy or abs(xy[0]-lat) > spec["tolerance"] or abs(xy[1]-lon) > spec["tolerance"]:
                raise DataError("Archive contains coordinates outside the accepted center-grid tolerance.")
            if grid_point is None:
                grid_point = xy
            elif grid_point != xy:
                raise DataError("Archive must use one location, not mix values from multiple grid cells.")
            label = day.isoformat()
            if label in rows or len(rows) >= 3660:
                raise DataError("Archive contains duplicate dates or exceeds its bounded row limit.")
            row = {"date": label}
            for col, (name, offset, scale, lower, upper) in spec["cols"].items():
                val = number(raw[col], lower, upper)
                row[name] = round((val+offset)*scale, 5) if val is not None else None
            if key == "era5_csv":
                low, high = row["temperature_min_c"], row["temperature_max_c"]
                if low is not None and high is not None and low > high:
                    raise DataError("ERA5 daily minimum is higher than its daily maximum.")
                wind = row["wind_max_m_s"]
                row["strong_wind_screen"] = wind >= wind_threshold if wind is not None else None
            row["complete_day"] = all(row[name] is not None for name, *_ in spec["cols"].values())
            rows[label] = row
        days = [rows[k] for k in sorted(rows)]
        if not any(v is not None for row in days for k, v in row.items() if k != "date" and k != "complete_day"):
            return unavailable("Archive provided no usable historical values.", source=spec["source"])
        complete = sum(d["complete_day"] for d in days)
        expected_days = (year_day(days[-1]["date"])-year_day(days[0]["date"])).days + 1
        out = dict(status="ok" if complete == expected_days else "partial", source=spec["source"],
                   source_url=spec["url"], mode="supplied_export", kind="historical_reanalysis_point_daily"
                   if key == "era5_csv" else "historical_satellite_gauge_product_point_daily",
                   sha256=hashlib.sha256(data).hexdigest(), date_standard="UTC", grid_point=grid_point,
                   complete_days=complete, expected_days_in_date_span=expected_days, days=days,
                   provenance_note="Data identity and daily aggregation are supplied by the caller, not verified against the provider.")
        if key == "era5_csv":
            out["heat_screen"] = {"threshold_c": threshold, "consecutive_days": minimum,
                                  "episodes": heat_spells(days, threshold, minimum), "not_an_official_warning": True}
            out["wind_screen"] = {"threshold_m_s": wind_threshold,
                                  "note": "Strong analyzed 10m winds; not verified storm events or wind gusts."}
        return out
    except (DataError, OSError, ValueError, OverflowError, KeyError, AttributeError, IndexError, TypeError, csv.Error) as exc:
        return unavailable(safe_error(exc), source=spec["source"])


def soil_wcs(session, ring, key):
    native = project_ring(ring, SOIL_CRS)
    w, s, e, n = bounds(native)
    if not all(map(math.isfinite, (w, s, e, n))) or (e-w)*(n-s) > 100_000 * 10**6:
        raise DataError("SoilGrids area too large or across a projection interruption.")
    w, s, e, n = (math.floor(w/250)*250-250, math.floor(s/250)*250-250,
                  math.ceil(e/250)*250+250, math.ceil(n/250)*250+250)
    coverage = f"{key}_0-5cm_mean"
    endpoint = f"https://maps.isric.org/mapserv/{key}"
    params = [("SERVICE", "WCS"), ("VERSION", "2.0.1"), ("REQUEST", "GetCoverage"),
              ("COVERAGEID", coverage), ("FORMAT", "GEOTIFF_INT16"),
              ("SUBSET", f"X({w},{e})"), ("SUBSET", f"Y({s},{n})"),
              ("SUBSETTINGCRS", WCS_CRS), ("OUTPUTCRS", WCS_CRS)]
    return (fetch(session, endpoint, params, limit=16_000_000, service=f"SoilGrids WCS {key}"),
            {"mode": "provider_live", "endpoint": endpoint, "coverage_id": coverage})


def soil_metrics(payload, origin, ring, key):
    if payload[:4] not in (b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+"):
        raise DataError("SoilGrids response was not a GeoTIFF subset.")
    with MemoryFile(payload) as mem, mem.open() as dataset:
        if not dataset.crs or dataset.count != 1 or dataset.dtypes[0] not in ("int16", "uint16", "int32"):
            raise DataError("SoilGrids data must be a single-band integer GeoTIFF with CRS.")
        native = project_ring(ring, dataset.crs)
        if not all(math.isfinite(x) and math.isfinite(y) for x, y in native):
            raise DataError("SoilGrids area cannot be projected into this raster.")
        geometry = {"type": "Polygon", "coordinates": [native]}
        window = geometry_window(dataset, [geometry], boundless=True)
        if window.width * window.height > 2_000_000:
            raise DataError("SoilGrids subset exceeds the cell limit.")
        matrix = dataset.read(1, window=window, masked=True, boundless=True, fill_value=-32768
                              if dataset.dtypes[0] != "uint16" else 65535)
        transform = dataset.window_transform(window)
        aoi = polygon_mask(native, matrix.shape, transform)
        # Some WCS tiles represent masked pixels by untagged zeros. Ignore
        # these conservatively rather than counting no-data as valid zero.
        values = matrix.data.astype("float64")
        valid = aoi & ~np.ma.getmaskarray(matrix) & (values > 0) & (values != 65535)
        divisor, unit, maxraw = SOIL[key]
        if maxraw is not None:
            valid &= values <= maxraw
        count, total = int(valid.sum()), int(aoi.sum())
        if not count or not total:
            raise DataError("No valid SoilGrids pixels were mapped inside the area.")
        mean_value = float(values[valid].mean()) / divisor
        return dict(status="ok" if count == total else "partial", mean=round(mean_value, 4), unit=unit,
                    valid_pixels=count, sampled_area_pixels=total, mapped_pct=round(100*count/total, 4),
                    conversion_divisor=divisor, sha256=hashlib.sha256(payload).hexdigest(), **origin)


def soil(session, ctx):
    layers = {}
    ring = ctx.get("ring") or perimeter(ctx["bounds"])
    for key in SOIL:
        try:
            supply = ctx.get("inputs", {}).get(f"soilgrids_{key}")
            if supply:
                payload = local_bytes(supply, 16_000_000)
                origin = {"mode": "supplied_export"}
            elif not ctx.get("offline"):
                payload, origin = soil_wcs(session, ring, key)
            else:
                layers[key] = unavailable(f"Offline; supply soilgrids_{key}.")
                continue
            layers[key] = soil_metrics(payload, origin, ring, key)
        except (DataError, OSError, ValueError, OverflowError, KeyError, AttributeError, TypeError,
                rasterio.errors.RasterioError) as exc:
            layers[key] = unavailable(safe_error(exc))
    return {"status": family_status(layers.values()), "source": "ISRIC SoilGrids", "source_url": ISRIC,
            "license": "CC BY 4.0", "depth_cm": [0, 5], "nominal_native_resolution_m": 250,
            "operation": "Mean of mapped pixel centers per property; not a soil sample.",
            "zero_handling": "Zeros excluded conservatively because WCS can expose untagged zero-fill.",
            "properties": layers}


def collect(ctx):
    options = ctx.get("options", {})
    history_days = options.get("weather_history_days", 30)
    threshold = number(options.get("heat_threshold_c", 35), -20, 65)
    minimum = options.get("heat_min_days", 3)
    wind_threshold = number(options.get("historical_wind_threshold_m_s", 17.2), 1, 100)
    if (type(history_days) is not int or not 1 <= history_days <= 180 or type(minimum) is not int
            or not 2 <= minimum <= 10 or threshold is None or wind_threshold is None):
        raise ValueError("Invalid weather history or screening thresholds.")
    as_of = year_day(ctx["as_of"])
    lat, lon = ctx["center"]
    key = os.getenv("OPENWEATHER_API_KEY") or os.getenv("OPENWEATHERMAP_API_KEY")
    params = {"lat": lat, "lon": lon, "appid": key, "units": "metric"}
    # Each source fails independently; one missing key or file does not
    # suppress data successfully received from the other providers.
    with requests.Session() as session:
        session.headers.update({"User-Agent": "Earth-in-MVP/1.0"})
        current = weather_current(session, ctx, params, key)
        forecast = weather_forecast(session, ctx, params, key, threshold, minimum)
        history = {"nasa_power": nasa_power(session, ctx, as_of, history_days),
                   "era5": archive_daily(ctx, "era5_csv", as_of, threshold, minimum, wind_threshold),
                   "imerg": archive_daily(ctx, "imerg_csv", as_of, threshold, minimum, wind_threshold)}
        soil_result = soil(session, ctx)
    weather = {"status": family_status([current, forecast, *history.values()]), "center_lat_lon": [lat, lon],
               "current": current, "forecast": forecast, "historical": history}
    return {"status": family_status([weather, soil_result]), "weather": weather, "soil": soil_result}
