"""List evidence routes for Earth Monitor's agent; no network or secret access."""
import argparse
from collections import Counter
import json
from pathlib import Path

ATLAS = Path(__file__).resolve().parent / "docs/source-atlas/source-registry.json"

# Route labels describe this checkout, not current provider health or entitlement.
# Keep these names in sync with earth_preflight.py and the evidence adapters.
ROUTES = {
    "osm-geocoder": ("operator_geocoder", [], [], "Use coordinates or an approved endpoint; do not use public Nominatim for unattended jobs."),
    "s2": ("public_pipeline", [], ["core_json"], "Measured coverage, date, source and calibration are required."),
    "s1": ("public_export", [], [], "Radar observation; not in itself a flood classifier."),
    "landsat": ("public_export", [], [], "Optical/thermal when available, with QA."),
    "modis-viirs": ("public_export", [], [], "MODIS index raster and VIIRS browse image are different evidence types."),
    "worldcover": ("public_pipeline", [], ["worldcover_geotiff"], "Static land cover; not recent forest loss."),
    "soilgrids": ("public_pipeline", [], [], "Modeled bounded WCS estimates, not soil samples."),
    "copdem": ("public_export", [], [], "Elevation; record resolution."),
    "nasa-power": ("public_pipeline", [], [], "Point climate variables used as context, not parcel-scale observations."),
    "openweather": ("credential_or_export", ["OPENWEATHER_API_KEY"], ["openweather_current", "openweather_forecast"], "OPENWEATHERMAP_API_KEY is an alias; presence does not prove live access."),
    "firms": ("credential_export", ["FIRMS_MAP_KEY"], [], "Active fire detections, not a burned-area map."),
    "sentinel3": ("public_catalog_keyed_raster", ["CDSE_CLIENT_ID", "CDSE_CLIENT_SECRET"], [], "Catalog without OAuth; surface-temperature raster requires OAuth."),
    "sentinel5p": ("public_catalog_keyed_raster", ["CDSE_CLIENT_ID", "CDSE_CLIENT_SECRET"], ["tropomi_no2"], "Catalog without OAuth; NO2 column is not a surface concentration."),
    "openaq": ("credential_or_export", ["OPENAQ_API_KEY"], ["openaq_snapshot"], "Ground station coverage and license vary."),
    "era5-land": ("export_input", [], ["era5_csv"], "MVP accepts a dated archive export; no live CDS pull."),
    "gpm": ("export_input", [], ["imerg_csv"], "MVP accepts a dated rainfall export; no live IMERG pull."),
    "cams": ("export_input", [], ["cams_pm25"], "Forecast export; not a ground measurement."),
    "gfw-glad": ("export_input", [], ["gfw_alerts_geojson"], "General area input; cocoa analytical alert exports have separate formats and access."),
    "hls": ("report_comparison", [], [], "Used for NDVI calibration comparison; not an Earth Monitor MVP layer."),
    "bhoonidhi": ("credential_catalog", ["BHOONIDHI_ACCESS_TOKEN"], [], "Optional eligible scene search; not image delivery."),
    "openmeteo": ("research_only", [], [], "Excluded from the commercial core."),
    "catalog-gee": ("research_only", [], [], "Needs an approved authenticated Earth Engine project; not enabled in commercial core."),
    "jrc-water": ("research_only", [], [], "This specific v4 route goes through Earth Engine; standalone JRC data rights and other routes are separate."),
    "planet-edu": ("research_only", ["PLANET_API_KEY"], [], "Approved entitlement required; no automatic ordering or activation."),
    "opencellid": ("credential_or_export", ["OPENCELLID_API_KEY"], ["opencellid_csv", "mcc_mnc_csv"], "API requires explicit opt-in; operator mapping alone is not a tower input."),
    "microsoft-footprints": ("export_input", [], ["microsoft_buildings_geojson"], "Footprints alone are not evidence of construction activity."),
    "osm-footprints": ("export_input", [], ["osm_buildings_geojson"], "Prefer a licensed extract; MVP permits explicit one-off Overpass opt-in."),
    "construction-records": ("export_input", [], ["construction_geojson"], "Use an official local permit or record export with the jurisdiction and date."),
    "mlab": ("export_input", [], ["mlab_csv"], "Measurement samples do not prove universal service coverage."),
    "ookla": ("export_input", [], ["ookla_csv"], "Commercial use requires authorized data; no noncommercial tiles in core."),
    "starlink": ("manual_address_check", [], ["starlink_json"], "Dated address-only check, not blanket area coverage."),
    "farmer-logs": ("local_input", [], ["farmer_db"], "Private field data; explicit field ID required."),
    "local-farm-records": ("local_input", [], ["farmer_shop_records", "farmer_advisories", "fertilizer_statistics"], "Separate farmer, shop, and authority evidence."),
    "opera-dist-alert": ("account_required_not_wired", [], [], "Earthdata access needed for analytical rasters; discovery does not count as a live layer."),
}
FALLBACK = {
    "next": "catalog_only", "research": "context_only", "discovery": "discovery_only",
    "v4": "v4_documented", "v4_limited": "v4_limited", "v4_research": "research_only",
}


def inventory():
    registry = json.loads(ATLAS.read_text(encoding="utf-8"))
    rows = {}
    for s in registry["sources"]:
        key = s["id"]
        if key in rows:
            raise ValueError(f"Duplicate source: {key}")
        route, env, inputs, note = ROUTES.get(key, (FALLBACK[s["pipeline_status"]], [], [], s["use_and_limit"]))
        rows[key] = dict(id=key, source=s["source"], theme=s["theme"], route=route, env=env,
                         inputs=inputs, note=note, url=s["primary_source_url"],
                         atlas_status=s["pipeline_status"], terms_to_check=s["terms_to_check"])
    for key, (route, env, inputs, note) in ROUTES.items():
        if key not in rows:
            rows[key] = dict(id=key, source=key, theme="Agent runtime and MVP", route=route,
                             env=env, inputs=inputs, note=note, url=None, atlas_status=None,
                             terms_to_check=None)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    filters = parser.add_mutually_exclusive_group()
    filters.add_argument("--source", help="Exact source ID, for example sentinel5p")
    filters.add_argument("--route", help="Show one route class, for example export_input")
    filters.add_argument("--keys", action="store_true", help="Show credentialed routes and variable names (never values)")
    args = parser.parse_args()
    rows = inventory()
    if args.source and args.source not in rows:
        parser.error(f"unknown source: {args.source}")
    if args.route and args.route not in {r["route"] for r in rows.values()}:
        parser.error(f"unknown route: {args.route}")
    selected = [r for r in rows.values() if
                (not args.source or r["id"] == args.source) and
                (not args.route or r["route"] == args.route) and
                (not args.keys or r["env"])]
    print(json.dumps(dict(schema="earth_source_status/1",
                          scope="Static routing map. Not a live availability or entitlement check.",
                          atlas_count=sum(r["atlas_status"] is not None for r in rows.values()),
                          route_counts=dict(sorted(Counter(r["route"] for r in rows.values()).items())),
                          sources=sorted(selected, key=lambda r: r["id"])), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
