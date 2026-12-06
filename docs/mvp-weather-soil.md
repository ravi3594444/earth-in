# Weather and topsoil MVP evidence

Weather is sampled at the area center. Soil is a spatial summary inside the
area boundary. Neither is a farm instrument reading.

## Sources and inputs

| Layer | Default online | Optional local input key under inputs |
|---|---|---|
| OpenWeather current | OPENWEATHER_API_KEY (or OPENWEATHERMAP_API_KEY); metric current endpoint | openweather_current: raw metric JSON |
| OpenWeather 5-day forecast | same key; /data/2.5/forecast | openweather_forecast: raw metric JSON |
| NASA POWER history | Daily Point API, no key | nasa_power: raw UTC JSON for requested dates and location |
| Copernicus ERA5 history | Not fetched; no Copernicus job started | era5_csv: normalized daily export (schema below) |
| NASA GPM IMERG Final rain history | Not fetched; no Earthdata account request started | imerg_csv: normalized daily export |
| ISRIC SoilGrids top 0–5 cm | Seven independently fetched bounded WCS TIFF windows; no key | soilgrids_clay, soilgrids_sand, soilgrids_soc, soilgrids_phh2o, soilgrids_nitrogen, soilgrids_cec, soilgrids_bdod: raw integer single-band GeoTIFFs |

File values are trusted local paths, not URLs. Local inputs take precedence.
Offline mode never contacts a provider, even if an OpenWeather key exists.
No keys belong in the config or in sample files. The service does not use
Google Earth Engine or Open-Meteo. Confirm the OpenWeather plan's usage and
attribution terms before distributing data commercially.

- [OpenWeather current][ow-current] and [five-day forecast][ow-forecast].
- [NASA POWER daily documentation][power]. NASA POWER daily history is a
  modeled, coarse-gridded point product, not measured on the farm. Defaults
  to 30 UTC days ending seven days before as-of to accommodate product latency.
  The payload keys are T2M, T2M_MIN, T2M_MAX, RH2M, WS2M and PRECTOTCORR.
- [ERA5 Copernicus Climate Change Service][era5] and [NASA GPM IMERG Final][imerg].
- [ISRIC SoilGrids conversion table][isric]. ISRIC – World Soil Information,
  SoilGrids, CC BY 4.0; mean prediction layers, not surveyed farm soil. Display
  units are clay/sand (%), soil organic carbon and nitrogen (g/kg), water pH,
  cation exchange capacity (cmol(c)/kg), and bulk density (kg/dm³).
  The property-specific area mean uses valid pixel centers and reports coverage
  and the subset SHA-256. Unmarked zeros are excluded conservatively; local
  GeoTIFFs must preserve raw values/NoData rather than rescale to display units.

## Local archive CSV contract

ERA5 daily CSV uses these headers:

    date_utc,latitude,longitude,t2m_max_k,t2m_min_k,precipitation_m,wind_max_m_s

One row per UTC date at the same native grid point nearest the report's center.
Daily air temperature min/max are extrema across the 24 hourly ERA5 2 m
samples; precipitation is total water-equivalent metres over the UTC day
(use ERA5 accumulation semantics, not the sum of cumulated values); wind is
the maximum hourly speed derived from the 10 m wind vector, not a gust.
Download/preprocess an official dataset to this shape separately. An optional
strong-wind screen (default 17.2 m/s) is not evidence that a storm occurred.

IMERG CSV uses:

    date_utc,latitude,longitude,precipitation_mm

One row per UTC date at the same nearest native grid point. Use the Final
product daily accumulation in mm, not a rate or a forecast. Missing values
are empty fields, not zero. Future days and the as-of UTC day are excluded
from archive inputs. Archive identity and preprocessing are caller-supplied;
the report publishes each file digest and labels it a supplied export.

## Daily output and limits

OpenWeather owns the prediction. The engine retains up to 40 provider
3-hour intervals and groups interval-end timestamps by the provider's UTC
offset. Depending on start time, the 5-day horizon can touch six local dates.
Edge dates or dates with missing timestamps are partial. Daily min and max are
the extrema of sampled air temperatures, not guaranteed extrema between model
hours. Three-hour rainfall amounts are summed when supplied; dry coded
intervals with no rain object count as zero, unknown amounts remain unknown.
These sums are by sample end time, not exact local-calendar accumulation.
Cloud cover and clear/overcast samples describe sky cover, not daylight or
measured sunlight. A 2xx condition is a provider thunderstorm signal, not
an official warning. A configurable heat screen (35 °C for three consecutive
complete days by default) is a screening rule, not a declared heatwave.

Options: weather_history_days (1–180), heat_threshold_c, heat_min_days (2–10)
and historical_wind_threshold_m_s. Supplied observations and forecasts should
be checked for timestamp freshness before using them in recommendations.

[ow-current]: https://openweathermap.org/current
[ow-forecast]: https://openweathermap.org/api/forecast5
[power]: https://power.larc.nasa.gov/docs/services/api/temporal/daily/
[era5]: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels
[imerg]: https://gpm.nasa.gov/data/imerg
[isric]: https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_01.html
