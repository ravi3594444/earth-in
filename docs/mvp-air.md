# Air quality evidence (MVP)

Layer inputs are private local files configured by the caller, or official provider
credentials in the process environment. The engine reports station observations,
a model forecast, and satellite columns separately. There is no local model,
causal attribution, surface AQI calculation, or claim of neighborhood-wide coverage.

## OpenAQ ground observations

Set `OPENAQ_API_KEY` and enable online mode. The implementation calls
[OpenAQ v3 locations](https://docs.openaq.org/resources/locations) with the requested
bounding box, then fetches [latest measurements](https://docs.openaq.org/resources/latest)
for up to six stationary monitoring stations and checks
[their applicable licenses](https://docs.openaq.org/resources/licenses).
Only measurements whose license allows both commercial use and redistribution
are returned. The packet carries attribution, a license ID and the share-alike
flag; consumers must honor those terms if they redistribute data. Results
only include observations no older than 48 hours at the report cutoff and
preserve original units. A found count at the station cap is explicitly
partial, not a statement that the area has only six stations.

For offline use set `openaq_snapshot` to a UTF-8 JSON object with an
`observations` array. Each observation has these fields (here illustrated
with synthetic data):

```json
{"observations":[{"location_id":42,"sensor_id":7,"license_id":33,"parameter":"pm25","unit":"µg/m³","latitude":25.7,"longitude":87.5,"observed_at":"2026-12-05T07:00:00Z","value":27.2,"commercial_use_allowed":true,"redistribution_allowed":true,"share_alike_required":false,"attribution":"Provider from source metadata"}]}
```

Only set permission fields from the applicable provider license. The caller is
responsible for verifying the snapshot's origin and rights. The engine skips
missing observations; it does not treat them as clean air.

## CAMS surface PM2.5 forecast

CAMS is currently file-backed. In the
[CAMS global atmospheric composition forecast](https://ads.atmosphere.copernicus.eu/datasets/cams-global-atmospheric-composition-forecasts)
Atmosphere Data Store, retrieve a current run of single-level surface
`Particulate matter d < 2.5 µm (PM2.5)` values for a bounded area and a
three-hour cadence. This retrieval can require an ADS account/token and
accepting its terms. Outside this engine, extract the closest model grid
point from the provider's NetCDF/GRIB using a GIS or xarray. Preserve the
initialization time, valid time and the actual grid coordinates. Convert
coordinates to WGS84; store original values with unit `kg/m3`, or correctly
converted values with unit `ug/m3`. Set `cams_pm25` to the resulting CSV:

```csv
issued_at,valid_at,latitude,longitude,value,unit
2026-12-06T00:00:00Z,2026-12-06T03:00:00Z,25.6,87.6,1.5e-8,kg/m3
```

The collector uses the latest cycle issued within 48 hours of the report
cutoff and returns available provider samples for the five requested UTC days.
A daily estimate requires eight slots (00:00 through 21:00 UTC at three-hour
intervals). The highest complete daily mean is the peak candidate. A separate
flag applies only when it exceeds the
[WHO 24-hour guideline of 15 µg/m³](https://www.who.int/teams/environment-climate-change-and-health/air-quality-and-health/health-impacts/types-of-pollutants).
Partial days do not count as zero or as below-threshold. This compares a modeled
sample mean to a guideline, not an official warning, AQI or forecast verification.
CAMS's coarse model grid is not street-level.

## Sentinel-5P / TROPOMI NO₂

Set `CDSE_CLIENT_ID` and `CDSE_CLIENT_SECRET` to enable the existing Copernicus
Data Space/Sentinel Hub adapter online. The search uses bounded windows,
instrument-appropriate resolution and a minimum pixel QA of 75%.
Alternatively set `tropomi_no2` to a single UTF-8 JSON summary derived from
a real QA-filtered [Sentinel-5P L2 NO₂](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/S5PL2.html)
AOI raster. The bbox must match the request; maintain the original
asset ID, acquisition timestamp, measured coverage and signed mean value.
This is a tropospheric column retrieval in mol/m², not a surface measurement.

```json
{"bbox":[87.3,25.6,87.7,26],"observed_at":"2026-12-05T06:30:00Z","coverage_pct":83,"min_qa_pct":75,"mean_no2_mol_m2":0.00012,"asset_id":"Provider's TROPOMI asset ID"}
```

OpenAQ and CDSE live paths require real accounts; offline and mocked response
tests do not prove those accounts are enabled. No live CAMS download is built in.
