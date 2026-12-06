"""Earth Monitor MVP: area evidence and human-review recommendations."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import importlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace

import requests
import rasterio
import area_data as area_pipeline

UTC = timezone.utc
ADAPTERS = {
    "weather_soil": "mvp_weather_soil", "land": "mvp_land", "air": "mvp_air",
    "network": "mvp_network", "farmer": "mvp_farmer"
}
KEY = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
COMMERCIAL_GATES = {"research_mode", "enable_noncommercial_sources"}


def config(path):
    if path is None:
        return {}, {}
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or set(doc) - {"inputs", "options"}:
        raise ValueError("config must contain only inputs and options objects")
    inputs, options = (doc.get(k, {}) for k in ("inputs", "options"))
    if not all(isinstance(v, dict) and all(KEY.fullmatch(k) for k in v) for v in (inputs, options)):
        raise ValueError("inputs and options must be objects with snake_case keys")
    if any(options.get(k) for k in COMMERCIAL_GATES):
        raise ValueError("the commercial MVP does not enable research-only sources")
    local = {}
    for k,v in inputs.items():
        if not isinstance(v, str) or not v or "://" in v:
            raise ValueError(f"{k}: expected a local file path")
        p = (path.parent / v).resolve()
        if not p.is_file():
            raise ValueError(f"{k}: local input file not found")
        local[k] = str(p)
    return local, options


def result(status, reason, **fields):
    return {"status": status, "reason": reason, **fields}


def core(ctx, area, args):
    source = ctx["inputs"].get("core_json")
    if source:
        doc = json.loads(Path(source).read_text(encoding="utf8"))
        if not isinstance(doc, dict) or doc.get("usage"):
            raise ValueError("core_json invalid or research-only")
        snapshot = doc.get("area") or {}
        if snapshot.get("bbox") != area.get("bbox") or (area.get("input") == "radius") != (snapshot.get("input") == "radius"):
            raise ValueError("core_json extent or geometry does not match request")
        if area.get("input") == "radius" and (area["center"] != snapshot.get("center") or area["radius_km"] != snapshot.get("radius_km")):
            raise ValueError("core_json circle does not match request")
        def validate(layer):
            if not isinstance(layer, dict):
                return result("insufficient_data", "No layer in supplied snapshot")
            captured = layer.get("captured_at")
            if layer.get("status") == "ok" and (not isinstance(captured, str) or date.fromisoformat(captured[:10]) > args.as_of):
                return result("insufficient_data", "No dated observation by requested as-of date")
            return layer
        veg, water = (validate(doc.get(k)) for k in ("vegetation", "surface_water"))
        return {"status": "ok" if all(d.get("status") == "ok" for d in (veg,water)) else "partial",
                "mode": "saved", "vegetation": veg, "surface_water": water,
                "satellite_evidence": doc.get("satellite_evidence", {}) if all(d.get("status") == "ok" for d in (veg,water)) else {}}
    if ctx["offline"]:
        return result("skipped", "Supply core_json or run online for satellite evidence")
    satellite_args = SimpleNamespace(as_of=args.as_of, lookback_days=60, min_coverage=.80,
        green_threshold=.50, resolution_m=20, satellite_provider=args.satellite_provider,
        all_sentinel2_bands=False)
    with requests.Session() as session:
        session.headers["User-Agent"] = os.getenv("AREA_DATA_USER_AGENT") or "EarthMonitor/1.0 (user-triggered area observations)"
        veg, water, evidence = area_pipeline.satellite(session, area, ctx["ring"], satellite_args, datetime.now(UTC))
    return {"status": "ok" if veg.get("status") == "ok" and water.get("status") == "ok" else "partial",
            "mode": "live_provider", "vegetation": veg, "surface_water": water, "satellite_evidence": evidence}


def guarded(fn):
    try:
        out = fn()
        if not isinstance(out, dict) or out.get("status") not in {"ok", "partial", "skipped", "unavailable", "error", "needs_credentials", "insufficient_data"}:
            return result("error", "Adapter returned an invalid status")
        json.dumps(out, allow_nan=False)
        return out
    except (ValueError, KeyError, AttributeError, TypeError, IndexError, OSError, OverflowError,
            area_pipeline.DataError, rasterio.errors.RasterioError, requests.RequestException) as exc:
        # Never echo exception text: provider exceptions can contain keys in URLs.
        return result("error", f"Layer could not complete ({type(exc).__name__}); check input schema and provider access")


def safe_num(value):
    return value if isinstance(value, (int,float)) and not isinstance(value, bool) and math.isfinite(value) else None


def decide(layers, ctx, now=None):
    now = (now or datetime.now(UTC)).date()
    farm = layers.get("farmer", {}).get("logs") or {}
    events = farm.get("events") or []
    forecast = ((layers.get("weather_soil", {}).get("weather") or {}).get("forecast") or {})
    notes = []
    if ctx["as_of"] != now.isoformat():
        return result("skipped", "No operational guidance for a historical report")
    field = farm.get("field_id")
    if not field or not events:
        return result("skipped", "Select a field with recent farm logs before giving field-specific guidance")

    def recency(event):
        try:
            raw = event.get("occurred_at")
            return date.fromisoformat(raw[:10]) if isinstance(raw,str) else None
        except ValueError:
            return None
    recent = [e for e in events if (d := recency(e)) and timedelta(0) <= now-d <= timedelta(days=7)]
    if any(e.get("kind") == "pest" for e in recent):
        notes.append({"type": "pest_review", "action": "Review the sighting with a local extension adviser before treating. A sighting is not a species diagnosis or a spray recommendation.",
                      "evidence": ["farmer.logs"], "requires_human_review": True})

    def day_key(d):
        return d.get("date") or d.get("local_date") or ""
    # Replayed files are evidence, not a reason to change field operations.
    operational_forecast = (forecast.get("mode") == "provider_live" and forecast.get("kind") == "provider_forecast"
                            and forecast.get("status") == "ok" and not ctx["offline"])
    days = [d for d in (forecast.get("days") or []) if operational_forecast and isinstance(d,dict)
            and d.get("complete_day") is True and day_key(d) in {(now+timedelta(days=i)).isoformat() for i in (1,2)}]
    days.sort(key=day_key)
    ready = bool(ctx["options"].get("harvest_ready") is True)
    if ready and days:
        risky = next((d for d in days if d.get("thunderstorm_signal") is True or (safe_num(d.get("rain_mm")) or 0) >= 5), None)
        if risky:
            notes.append({"type":"harvest_review", "action":"If the crop is ready, review harvesting before the provider’s rain or storm window, if conditions and labor allow.",
                          "forecast_date":day_key(risky), "provider_rain_mm":safe_num(risky.get("rain_mm")), "evidence":["weather_soil.weather.forecast","operator.harvest_ready"], "requires_human_review":True})
    threshold = safe_num(ctx["options"].get("irrigation_rain_threshold_mm"))
    tomorrow = next((d for d in days if day_key(d) == (now+timedelta(days=1)).isoformat()), None)
    rain = safe_num(tomorrow.get("rain_mm")) if tomorrow else None
    if threshold is not None and 0 < threshold <= 100 and rain is not None and rain >= threshold and any(e.get("kind") == "watering" for e in recent):
        notes.append({"type":"irrigation_review",
                      "action":"Check soil moisture and the updated forecast before irrigating. Consider delaying only if field conditions and the crop’s needs allow.",
                      "forecast_date":day_key(tomorrow), "provider_rain_mm":rain, "user_threshold_mm":threshold,
                      "evidence":["farmer.logs","weather_soil.weather.forecast"], "requires_human_review":True})
    return {"status":"ok" if notes else "skipped", "field_id":field, "recommendations":notes,
            "scope":"Advisory only. No automatic application, irrigation, harvesting, or weather prediction."}


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--bbox", nargs=4, type=float)
    g.add_argument("--center", nargs=2, type=float, metavar=("LAT","LON"))
    g.add_argument("--area", help="Public place name only")
    p.add_argument("--radius-km", type=float)
    p.add_argument("--label")
    p.add_argument("--nominatim-url", default=os.getenv("NOMINATIM_URL"))
    p.add_argument("--public-nominatim", action="store_true")
    p.add_argument("--cache", type=Path, default=Path(os.getenv("XDG_CACHE_HOME", Path.home()/".cache"))/"area-data/nominatim.sqlite3")
    p.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(UTC).date())
    p.add_argument("--offline", action="store_true")
    p.add_argument("--config", type=Path)
    p.add_argument("--layers", nargs="+", choices=["core",*ADAPTERS])
    p.add_argument("--satellite-provider", choices=["planetary","aws"], default="aws")
    p.add_argument("--out", type=Path)
    return p


def run(args):
    if args.offline and args.area:
        raise ValueError("offline use requires --bbox or --center, not a geocoder")
    if args.as_of > datetime.now(UTC).date():
        raise ValueError("as-of date cannot be in the future")
    inputs, options = config(args.config)
    with requests.Session() as session:
        session.headers["User-Agent"] = os.getenv("AREA_DATA_USER_AGENT") or "EarthMonitor/1.0 (user-triggered area observations)"
        area, ring = area_pipeline.build_area(args, session)
    ctx = {"bounds":tuple(area["bbox"]), "center":tuple(area["center"]), "ring":ring,
           "inputs":inputs, "options":options, "offline":args.offline, "as_of":args.as_of.isoformat()}
    todo = list(dict.fromkeys(args.layers or ["core",*ADAPTERS]))
    def compute(name):
        if name == "core":
            return guarded(lambda: core(ctx, area, args))
        module = importlib.import_module(ADAPTERS[name])
        return guarded(lambda: module.collect(ctx))
    with ThreadPoolExecutor(max_workers=4) as worker:
        layers = dict(zip(todo,worker.map(compute,todo)))
    statuses = {name: d["status"] for name,d in layers.items()}
    decisions = decide(layers,ctx)
    summary = f"{area['label']}: " + "; ".join(f"{k.replace('_',' ')} {v.replace('_',' ')}" for k,v in statuses.items()) + "."
    return {"schema_version":"earth-monitor-1", "status":"ok" if all(v == "ok" for v in statuses.values()) else "partial",
            "area":area, "as_of":ctx["as_of"], "offline":ctx["offline"], "layers":layers,
            "recommendations":decisions, "summary":summary}


def main(argv=None):
    p = parser()
    args = p.parse_args(argv)
    try:
        report = run(args)
        encoded = json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
        if args.out:
            out = args.out
            out.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=out.parent,mode="w",encoding="utf8",delete=False) as f:
                tmp = Path(f.name)
                try:
                    f.write(encoded)
                    f.flush()
                    os.link(tmp,out)  # exclusive: never overwrite a prior report or input
                finally:
                    tmp.unlink()
            print(report["summary"])
        else:
            print(encoded,end="")
    except (OSError, ValueError, area_pipeline.DataError, KeyError, TypeError) as exc:
        p.exit(2, f"earth_monitor: {exc}\n")


if __name__ == "__main__":
    main()
