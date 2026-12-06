"""Report which Earth Monitor test inputs are configured, without network or secrets."""
import argparse
import json
import os
from pathlib import Path

from earth_monitor import config


def readiness(inputs, options, env):
    def configured(key):
        return isinstance(env.get(key),str) and bool(env[key].strip())

    def entry(export, required=None, *, ready=True, note=None):
        if any(k in inputs for k in export):
            status = "export_present_not_checked"
        elif required is None:
            status = "needs_export"
        elif required and not ready:
            status = "needs_authorized_opt_in"
        elif required:
            status = "credential_present_not_tested"
        else:
            status = "needs_credential_or_export"
        d={"status":status, "accepted_input_keys":list(export)}
        if note:
            d["note"]=note
        return d

    live_weather = configured("OPENWEATHER_API_KEY") or configured("OPENWEATHERMAP_API_KEY")
    return {
        "scope":"Preflight only. No network calls, credential validation, or file content inspection.",
        "public_online_layers":["Sentinel-2", "NASA POWER", "SoilGrids", "ESA WorldCover"],
        "providers":{
            "openweather_current":entry(("openweather_current",),live_weather,note="OPENWEATHER_API_KEY"),
            "openweather_forecast":entry(("openweather_forecast",),live_weather,note="OPENWEATHER_API_KEY"),
            "openaq":entry(("openaq_snapshot",),configured("OPENAQ_API_KEY"),note="OPENAQ_API_KEY"),
            "sentinel5p":entry(("tropomi_no2",),configured("CDSE_CLIENT_ID") and configured("CDSE_CLIENT_SECRET"),
                               note="CDSE_CLIENT_ID and CDSE_CLIENT_SECRET"),
            "opencellid":entry(("opencellid_csv",),configured("OPENCELLID_API_KEY"),
                                ready=options.get("opencellid_api_authorized") is True,
                                note="OPENCELLID_API_KEY plus opencellid_api_authorized; mcc_mnc_csv supplies operator names"),
            "era5":entry(("era5_csv",)), "imerg":entry(("imerg_csv",)), "cams":entry(("cams_pm25",)),
            "gfw_area_alerts":entry(("gfw_alerts_geojson",),note="Cocoa analytical exports use a separate CLI input"),
            "microsoft_footprints":entry(("microsoft_buildings_geojson",)),
            "osm_footprints":entry(("osm_buildings_geojson",),
                                 note="Alternatively, explicit manual Overpass opt-in; public service reliability varies"),
            "construction_records":entry(("construction_geojson",)),
            "mlab":entry(("mlab_csv",)),
            "ookla":entry(("ookla_csv",),note="Commercial rights required; open noncommercial tiles are not used"),
            "starlink":entry(("starlink_json",),note="Dated manual check of specific address; not area-wide coverage"),
            "farmer_logs":entry(("farmer_db",),note="Explicit field_id required to report the field"),
            "fertilizer_inventory":entry(("farmer_shop_records",)),
            "municipal_advisories":entry(("farmer_advisories",)),
            "fertilizer_statistics":entry(("fertilizer_statistics",))
        }
    }


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config",type=Path)
    args=p.parse_args(argv)
    try:
        inputs, options=config(args.config)
        print(json.dumps(readiness(inputs,options,os.environ),indent=2))
    except (ValueError,OSError,TypeError) as exc:
        p.exit(2,f"earth_preflight: {exc}\n")


if __name__ == "__main__":
    main()
