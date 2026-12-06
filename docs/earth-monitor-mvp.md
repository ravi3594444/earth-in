# Earth Monitor MVP

One area in, one JSON evidence report out. This is a local Python engine and
farmer-log intake, not a hosted dashboard or an autonomous farm controller.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python earth_monitor.py \
  --bbox 87.3131227 25.6173312 87.6331227 25.9373312 \
  --label "Purnea, Bihar" --out purnea-mvp.json
```

Bounding boxes are west, south, east, north. For a radius, use
`--center LAT LON --radius-km 5`; the report identifies sampling scope per
layer. A city name uses `--area "Purnea, Bihar"` and a configured HTTPS
`NOMINATIM_URL`. Use `--public-nominatim` only for eligible, deliberate
public-place lookups, not private addresses or an automated app. Use
`--layers core network` or another subset to avoid unnecessary data requests.
`--offline` disables provider calls and requires coordinates. A partial run is
a usable report, not proof that missing sources returned zero.

## Integrations and inputs

| Section | Default or live when configured | Supplied evidence / limitations |
| --- | --- | --- |
| Satellite | Sentinel-2 via Earth Search (default) or Planetary Computer | `core_json` allows matching, dated snapshots. NDVI and surface water are evidence, not observed crop yield or confirmed flooding. |
| [Weather and soil](mvp-weather-soil.md) | OpenWeather current and 5-day forecast with a key; NASA POWER history; SoilGrids WCS | ERA5 and IMERG archived exports, provider replay, clipped SoilGrids rasters. Forecast, historical reanalysis, and modeled soil stay distinct. |
| [Forest and construction](mvp-land.md) | WorldCover baseline; optional bounded OpenStreetMap query | GFW dated alerts, Microsoft/OSM footprints, construction records. Footprints do not prove current construction; alert absence does not prove no loss. |
| [Air](mvp-air.md) | OpenAQ monitor measurements; Sentinel-5P through configured Copernicus access | CAMS PM2.5 forecast export, monitor and satellite snapshots. A NO₂ atmospheric column is not ground concentration or AQI. |
| [Telecom](mvp-network.md) | Authorized OpenCelliD with key, or OpenCelliD data export | Observed 4G/5G cells, not physical towers or coverage. M-Lab measurements, licensed Ookla exports, dated human-checked Starlink results. No RF exposure estimate. |
| [Farmer inputs](mvp-farmer.md) | Local SQLite intake; no upload of private logs | Crop, watering, fertilizer, harvest, pest sightings; local advisories, supplier stock records and statistics from separate sources. |
| [Cocoa evidence](cocoa-screen.md) | Separate plot/lot workflow with [bounded source acquisition](cocoa-acquire.md) | Hashes evidence; never decides EUDR compliance. No supplier coordinates in Git. |

Do not commit provider keys, raw user files, or evidence packs. Read provider
terms and set credentials in the runtime environment, not the config file.
No free Earth Engine, Open-Meteo, or other noncommercial tiers run in this CLI.
Upstream credentials do not in themselves grant commercial reuse rights.

A local JSON config looks like:

```json
{
  "inputs": {
    "core_json": "purnea-bihar.json",
    "opencellid_csv": "private-monitor/cells.csv.gz",
    "mcc_mnc_csv": "private-monitor/operators.csv",
    "farmer_db": "private-monitor/fields.sqlite3"
  },
  "options": {
    "field_id": "field-42",
    "irrigation_rain_threshold_mm": 8
  }
}
```

Supply only files you have. Paths resolve relative to the config file. Update
per-source date, bounds and licensing fields as shown in each adapter guide.
For quick satellite replay only, use a config with just `core_json` and the
sample bbox above. Use `--offline --layers core`.

## Recommendations

The engine does not generate a weather forecast. It can flag a recent farmer
pest sighting for adviser review, suggest checking irrigation before a provider
rain window (requires recent watering evidence and your threshold), or suggest
reviewing harvest timing (requires `harvest_ready: true`). Weather-based
recommendations require a complete live provider forecast, an explicit field,
and a current run. Replayed and older forecasts are evidence only. An agent
can explain the evidence and advise a human. It must not directly spray, water,
harvest, or treat uncertain satellite or farmer evidence as a diagnosis.

Use a new output path. File output is private by default (0600 on POSIX);
sharing any report remains the operator’s responsibility. The CLI will not
overwrite an existing report. Always check per-source status and dates.

## Quick smoke test without credentials

```bash
python -m unittest discover
python mvp_demo.py --out-dir private-monitor/demo
```

The smoke test uses the saved source-backed Sentinel observations shipped with
the repo. Its other included files are deliberately synthetic fixtures.
It must not be used to describe real weather, cellular coverage, air quality,
buildings, or a farm in Purnea.

For a credential/input inventory without calling a provider or printing a
secret, run `python earth_preflight.py --config private-monitor/config.json`
(or omit the config). An existing file or a configured key is not a verified
feed or confirmed provider entitlement.
