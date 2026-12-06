# Earth-in: Area Data CLI

On-demand data pipeline: one public place, bounding box, or center/radius in; one structured JSON report and a deterministic summary out. The agent can run one process per request. This package does not run a server, queue, monitor, or payment workflow.

## Install and call it

Use Python 3.11+ (tested with 3.12).

```bash
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Recommended for an agent: use the already-selected coordinates, or configure your own approved Nominatim endpoint. Bounding boxes are **west south east north**; centers are **lat lon**.

```bash
python area_data.py --bbox 87.3131227 25.6173312 87.6331227 25.9373312 --label "Purnea, Bihar" --out result.json
python area_data.py --center 25.7773312 87.4731227 --radius-km 5 --label "Purnea 5 km" --out result.json
NOMINATIM_URL=https://YOUR_APPROVED_ENDPOINT python area_data.py --area "Purnea, Bihar" --out result.json
```

For a deliberate, single, user-triggered Purnea lookup through the public service:

```bash
python area_data.py --area "Purnea, Bihar" --public-nominatim --soil-point-check --lookback-days 30 --out purnea-bihar.json
```

**Public geocoding rules:** Read the [OSMF Nominatim policy](https://operations.osmfoundation.org/policies/nominatim/) before opting in. The public instance is not an agent's general or unattended geocoder: no autocomplete, batch jobs, background scans, or confidential inputs. The application operator must ensure allowed use and aggregate limits. This tool sets a non-stock User-Agent (override via `AREA_DATA_USER_AGENT`, ideally with operator contact), caches results for 30 days and serializes requests from processes that share the same SQLite cache with a 1.1-second gap. For distributed or commercial production traffic, use a self-hosted/approved provider or pass coordinates. Attribution to OpenStreetMap contributors appears in name-lookup output.

## Data contract

- With `--out`, the CLI atomically writes JSON and prints the short summary. Without it, stdout contains JSON with the same summary in `summary`.
- Exit `0`: core observations returned; weather may be intentionally skipped. Exit `3`: partial JSON saved, with a source-specific reason. Exit `2`: input/geocoding or output failed, with a diagnostic on stderr.
- `area.bbox` is WGS84. A place-name lookup uses the geocoder's bounding box, not the city or district boundary. Radius inputs use a geodesic circle. The analysis grid uses EPSG:6933 and is capped at two million cells. The actual sampling scale is reported. No antimeridian crossing or polar analysis.
- The report records scene IDs, timestamps, candidate coverage and decisions, denominator counts, topsoil coverage and WCS subset checksums. The summary interpolates those numbers; no LLM generates measurements. Use only `status: "ok"` layer numbers in downstream copy. Do not treat missing values as zero.

## Methods and data rights

| Output | Method and limitations |
| --- | --- |
| NDVI + green fraction | Microsoft Planetary Computer Sentinel-2 L2A, anonymous STAC search and ephemeral asset signing. Rasterio reads only the area grid from remote COG byte ranges. Check up to 36 acquisitions newest first (60-day default); a scene needs at least 80% locally observed area and 80% usable NDVI among its observed land by default. Use only SCL classes 4–6 for clear observations, exclude water for NDVI, apply B04/B08 radiometric offsets from product XML when required, and define green as NDVI ≥0.50 of valid land cells. A green cell is not necessarily crop or evidence of plant health. AOIs across tiles may need smaller boxes. |
| Surface water | Sentinel-2 SCL class 6, over assessed pixels only. Estimates include water already present and cannot confirm flooding. Unobserved pixels are not counted as clear. The water statistic uses Sentinel-2 only; the optional radar export is a separate observation, not a flood classifier. If there is no qualifying optical scene, the layer reports insufficient data. |
| Topsoil | ISRIC SoilGrids 2.0, 0–5 cm, 250 m. Numeric **area means** come from the three aligned, bounded WCS subsets (clay, sand and organic carbon) in the native equal-area projection. SoilGrids' REST interface reports a **point**, not an area; `--soil-point-check` also verifies the center via REST. When the area subset fails, any available point estimate is labeled separately and the area is still partial. Mask tagged nodata, out-of-range values and cells with a joint zero across all three layers, which the WCS can use as fill. These are modeled estimates, not field samples. |
| Current + forecast | Optional OpenWeather at the area's center, metric units. Set `OPENWEATHER_API_KEY` (or `OPENWEATHERMAP_API_KEY`) in the runtime environment. The five forecast days are consecutive groups of eight three-hour samples, with explicit UTC timestamps. With no key, return `skipped`; never store the key. `--as-of` limits satellite acquisitions; weather, if enabled, stays live. |

Sources: [Planetary Computer](https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a), [Copernicus Sentinel-2](https://sentiwiki.copernicus.eu/web/s2-products), [ISRIC SoilGrids and CC BY 4.0](https://docs.isric.org/globaldata/soilgrids/), [ISRIC WCS](https://docs.isric.org/globaldata/soilgrids/wcs.html), [ISRIC units](https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_01.html), [OpenWeather guide and ODbL conditions](https://openweathermap.org/guide). Preserve the output attribution (and observe provider data licensing obligations when redistributing a database). No Google Earth Engine or Open-Meteo calls.

TLS verification stays on. If the environment uses a corporate CA, set `REQUESTS_CA_BUNDLE` to a trusted CA bundle for both Requests and GDAL. If an isolated test sandbox still cannot verify GDAL HTTPS, explicitly setting `GDAL_HTTP_UNSAFESSL=YES` applies only to the raster reads; do not use it in production.

## Verification

The Purnea proof was obtained with the documented GDAL-only TLS workaround in the cloud sandbox. Normal installs should keep TLS verification on. The REST center check returned null values for all three properties; the confirmed area means are from bounded WCS subsets.

`purnea-bihar.json` is an actual source-backed CLI run when present. Run `python -m unittest -v` for deterministic checks, including consistency between the saved proof and its generated summary.

## On-demand evidence exports (v2)

The existing command remains report-only by default. Use a fresh export directory to return reusable geospatial data and preview images. For a low-cost run, omit both optional flags after `--export-dir`.

```bash
python -m pip install -r requirements.txt
python area_data.py --bbox 87.3131227 25.6173312 87.6331227 25.9373312 \
  --label "Purnea, Bihar" --lookback-days 30 \
  --all-sentinel2-bands --extra-layers all \
  --export-dir purnea-data --out purnea-report.json
```

Coordinates are west south east north. This is the original Purnea geocoded box, not a district boundary. Or replace the bbox and label with `--area "Purnea, Bihar" --public-nominatim` for a one-off public geocode. An agent calling this regularly should supply coordinates or use a compliant geocoder it operates; no unattended bulk requests to public Nominatim.

**Files and interpretation**

- **Always with `--export-dir` when data is usable:** Sentinel-2 natural-color PNG; NDVI and optical surface water PNG/GeoTIFF; original SCL classification GeoTIFF; raw B04/B08 stored samples; SoilGrids topsoil GeoTIFF (clay %, sand %, organic carbon g/kg); and source/file manifest. SoilGrids is modeled data, not lab samples. Health statistics and NDVI pixels use the same calibration and mask. The water view uses the same scene as the water statistic, which may differ from the selected NDVI scene if their quality tests pick different acquisitions. Water is not proof of flooding.
- **`--all-sentinel2-bands`:** Exports the 12 available L2A spectral bands as stored samples, not calibrated reflectance. B10 is not in L2A. The pixels are windowed, masked outside the area, and aligned by nearest neighbor to the report's bounded analysis grid. This is not a copy of the provider's native full-resolution scene; report resolution can be coarser than individual native bands.
- **`--extra-layers radar landsat elevation landcover climate fire`** (or `all`): Sentinel-1 VV/VH radar samples and VV PNG; Landsat 8/9 optical, thermal when present, QA bands and RGB preview; Copernicus DEM metres; ESA WorldCover 2021 classes; NASA POWER 30 daily center-point estimates; and FIRMS active fire points if keyed. For Landsat and radar the clip is from one acquisition, not a mosaic of different dates, and may be incomplete. Landsat may show cloud: the QA bands are provided and the output does not label it cloud-free. Static grids mosaic only bounding tiles on the requested output grid. Missing files, bands and coverage are in the manifest; there is no zero-fill pretending to be data. Radars are not used here to classify flood extent.
- **Current weather and forecast:** With the OpenWeather key, export both original JSON responses in addition to the report's summaries. Without it, report weather as skipped. FIRMS and OpenWeather require separate credentials; tests without keys exercise skip and fixture paths only.
- The JSON report and the per-directory `manifest.json` provide scene IDs, date, resolution, coverage, attribution and per-layer status. Use the GeoTIFFs for analysis; PNGs have legends for viewing but no coordinates. Raster and preview files use fixed filenames in a new or empty directory. The report JSON (if specified) must be outside that directory. Exit 0 means complete or explicitly skipped optional sources; 3 means partial with usable files when available; 2 means request or output error. Inspect each layer even on exit 0, because optional providers with no key are skipped.

### All 20 entries from the source brief (v4)

| # | Entry | Actual support |
|---|---|---|
| 1 | Sentinel-2 | RGB, clipped bands, SCL, NDVI, surface water. Choose Planetary Computer (default) or Earth Search. |
| 2 | Sentinel-1 | VV/VH radar GeoTIFF and browse PNG. Not a flood classifier. |
| 3 | Landsat 8/9 | Optical, available thermal, QA and natural-color preview. |
| 4 | MODIS + VIIRS | `modis` exports NDVI/EVI and QA from a 16-day 250 m MOD13Q1/MYD13Q1 composite. `viirs` exports dated NOAA-20 true-color and historical annual Black Marble PNGs from NASA GIBS. The VIIRS PNGs are **not** calibrated radiance. Both are keyless. |
| 5 | Sentinel-3 | `sentinel3` exports live scene metadata without credentials. Optional Copernicus Sentinel Hub processing exports land surface temperature in kelvin, uncertainty and quality flags at ~1 km. |
| 6 | Sentinel-5P | `sentinel5p` exports live NO₂ scene metadata without credentials. Optional Sentinel Hub processing exports tropospheric NO₂ column (mol/m²), minimum QA 75, at ~7 km output spacing. Not a ground-level concentration. |
| 7 | NASA FIRMS | NOAA-20 VIIRS fire detections as CSV with `FIRMS_MAP_KEY`. |
| 8 | Google Earth Engine | Research mode: clipped JRC Global Surface Water v1.4 historical raster. Requires an authenticated, registered Earth Engine project and optional Python dependency. |
| 9 | Microsoft Planetary Computer | Data catalog and COG delivery for multiple layers; no separate API key. |
| 10 | AWS Open Data / Earth Search | `--satellite-provider aws` is a verified keyless alternate Sentinel-2 backend. Uses the public Element 84 Sentinel-2 C1 L2A dataset and STAC scale/offset. No requester-pays bucket. |
| 11 | Planet Education | Research mode: entitled PlanetScope scene catalog and a bounded visual preview if the account allows tiles. No calibrated raster, tasking, order, activation or full download. Requires approved research/education access. |
| 12 | OpenWeather | Current conditions and 5-day forecast with `OPENWEATHER_API_KEY`. |
| 13 | Open-Meteo | Research mode: live verified current conditions, 5-day hourly/daily forecast, and up to 30 days of historical modeled data as JSON and CSV. No key. |
| 14 | SoilGrids | Area topsoil GeoTIFF and statistics. No key. |
| 15 | Elevation | Copernicus DEM GLO-30 GeoTIFF. See [required redistribution notice](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM). |
| 16 | ESA WorldCover | 2021 categorical area GeoTIFF. |
| 17 | ISRO Bhuvan / Bhoonidhi | `isro` searches documented online Resourcesat LISS-III/IV catalog collections with `BHOONIDHI_ACCESS_TOKEN`. Catalog only, no imagery export or full-scene download. A search match is not a license grant. |
| 18 | OpenStreetMap | Nominatim place lookup only, with attribution and public usage controls. |
| 19 | Google Maps | `googlemaps` gives a satellite-view URL only, no key. No downloading, copying or reselling Google's imagery. |
| 20 | NOAA / NASA POWER | NASA POWER daily modeled point series, no key. Separate NOAA climate feeds are not integrated. |

#### Which credentials you actually need

- `OPENWEATHER_API_KEY` and `FIRMS_MAP_KEY` unlock the optional weather and fire exports.
- One [Copernicus Data Space OAuth client](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Overview/Authentication.html): set `CDSE_CLIENT_ID` and `CDSE_CLIENT_SECRET` to enable both Sentinel-3 and Sentinel-5P raster exports. Without them only the scene catalogs are exported. Process results sample one UTC day at a time and preserve nodata. Catalog dates identify matching products, not per-pixel attribution. The credentialed request and raster parsing have automated tests; a real keyed call needs your account.
- `BHOONIDHI_ACCESS_TOKEN` is an optional short-lived [ISRO service bearer token](https://bhoonidhi.nrsc.gov.in/bhoonidhi-api/), used only for scene discovery. It is not read from the command or printed. Use eligible open products under [NRSC terms](https://bhoonidhi.nrsc.gov.in/bhoonidhi/htmls/TnC.html); this CLI does not automate login, ordering, or downloading.
- Nothing else is needed for the core sources, AWS, MODIS, the VIIRS preview, the two public Copernicus catalogs, or a [Google Maps link](https://developers.google.com/maps/documentation/urls/get-started). Keep credentials in the worker environment. Review each collection’s license and attribution before distributing a paid report.

#### Run only the new sources

```bash
python area_data.py --bbox 87.3131227 25.6173312 87.6331227 25.9373312 \
  --label "Purnea, Bihar" --lookback-days 45 --sources-only \
  --extra-layers modis viirs sentinel3 sentinel5p isro googlemaps \
  --export-dir purnea-extras --out purnea-extras.json
```

For a default report from the alternate AWS backend add `--satellite-provider aws` (without `--sources-only`). All older export flags still work. `--extra-layers all` includes the new optional sources; check each status. `catalog_only` means product metadata, `reference_only` is a link, `needs_credentials` is an unavailable credentialed query, and none of those three labels imply a data raster exists.

Datasets and service docs: [NASA MODIS VI](https://lpdaac.usgs.gov/documents/621/MOD13_User_Guide_V61.pdf), [NASA GIBS](https://nasa-gibs.github.io/gibs-api-docs/gis-usage/), [Sentinel-3 land temperature](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/S3SLSTRL2.html), [Sentinel-5P data](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/S5PL2.html), [Earth Search](https://github.com/Element84/earth-search).

#### Noncommercial research mode (new)

Keep research output separate from any commercial workflow. Research providers only run with explicit `--research-mode` plus `--extra-layers`. The output directory gets a `RESEARCH_ONLY.txt` notice and JSON exports identify noncommercial use. `all` without that flag still excludes the three research-only providers.

```bash
python -m pip install -r requirements.txt
python area_data.py --bbox 87.3131227 25.6173312 87.6331227 25.9373312 \
  --label "Purnea, Bihar" --research-mode --satellite-provider aws \
  --extra-layers all --export-dir purnea-research --out purnea-research.json
```

AWS supplies the core Sentinel-2 data in this example; Planetary Computer still supplies other requested datasets. Use `--sources-only --extra-layers openmeteo earthengine planet` to test only the three research adapters; omit the Sentinel-2 backend flag for that mode.

- **Open-Meteo:** No token needed for the [noncommercial hosted API](https://open-meteo.com/en/docs). Forecast and reanalysis are objectively scoped and never silently mixed. The forecast isn't fetched on a historical `--as-of` run.
- **Earth Engine:** Install `requirements-research.txt`, configure [Earth Engine authentication](https://developers.google.com/earth-engine/guides/auth), and set `EE_PROJECT` to a [registered, verified noncommercial Google Cloud project](https://developers.google.com/earth-engine/guides/access). Use standard authenticated worker credentials, or a valid short-lived `EE_ACCESS_TOKEN`. The adapter exports [JRC Global Surface Water v1.4](https://developers.google.com/earth-engine/datasets/catalog/JRC_GSW1_4_GlobalSurfaceWater) occurrence, seasonality, recurrence and extent (1984–2021), not a recent flood image. Request size is bounded; larger regions may have coarser samples. No storage or export job is started on Google.
- **Planet:** Set `PLANET_API_KEY` from [an approved education/research account](https://www.planet.com/industries/education-and-research/) with PlanetScope access. The adapter searches [permitted scenes](https://docs.planet.com/develop/apis/data/item-search/) and makes one private display preview from at most nine existing [visual tiles](https://docs.planet.com/develop/apis/tiles/) if the account permits them. Catalog-only results are not images. Never share the fetched tiles or preview beyond your account terms. No API key is written or embedded.

Live proof uses public coordinates for Purnea. Open-Meteo produced 30 historical days and 5 forecast days (120 hourly values per variable). Planet and Earth Engine request/response handling has fixture tests; no approved credentials were available for a live call. Other credentialed source requirements above still apply. Output type depends on the source: raster/data, browse PNG, catalog records, or external map link.

To verify a completed export directly from the pixel values rather than trusting the prose:

```bash
python verify_exports.py purnea-report.json purnea-data
python -m unittest -v
```

For faster agent responses, use report-only for numbers, use `--export-dir` for evidence files, and request extra sources only when needed. Broad requests read many separate windowed files; response time depends on upstream providers. Do not remove the pixel/response caps to speed up an area export.

## Earth Research Source Atlas

See the [research guide](docs/source-atlas/earth-research-guide.md), the [machine-readable source registry](docs/source-atlas/source-registry.json), and the [live catalog spot checks](docs/source-atlas/catalog-spot-checks.csv). The registry documents sources for future report workflows; not every entry is integrated into this CLI.

## Cocoa evidence pilot

The [cocoa forest-change CLI](docs/cocoa-screen.md) takes private plot
boundaries, a lot-to-plot CSV and local forest rasters. It outputs a
SHA-256-verified evidence pack for human review, not a compliance determination.

## Earth Monitor MVP

Use [Earth Monitor](docs/earth-monitor-mvp.md) for a single area report across
weather, soil, forest, construction, air, telecom, and farmer evidence.
The data CLI and cocoa evidence CLI remain available separately.
