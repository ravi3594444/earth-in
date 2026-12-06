# Earth Monitor: connectivity evidence

Inputs belong in the report manifest’s `inputs` object; controls belong in `options`.

| Input | Required columns / fields |
| --- | --- |
| `opencellid_csv` | CSV or CSV.GZ with header. OpenCellID bulk names `radio,mcc,net,area,cell,lon,lat` or normalized names `radio,mcc,mnc,lac,cellid,lon,lat`. Keeps LTE and NR only. Optional `updated` Unix seconds filters records newer than the report date. Use a country export or smaller file. |
| `mcc_mnc_csv` | Optional `mcc,mnc,operator` lookup from a reviewed current list. Include all codes relevant to each operator in the area. Keep MNCs with leading zeros as text. Unknown names remain null; counts still group by code. |
| `mlab_csv` | Bounded M-Lab NDT export normalized to `lat,lon,date,download_mbps`, plus optional `upload_mbps,rtt_ms`. Use client Geo coordinates and UTC dates. Upload-only rows may leave download blank. Do not export IPs or identifiers. |
| `ookla_csv` | One quarter and access type with `tile_x,tile_y,avg_d_kbps,avg_u_kbps,tests`. Set `options.ookla_period_start` (quarter start YYYY-MM-DD) and `options.ookla_access_type` to `fixed` or `mobile`. The commercial Earth Monitor CLI rejects research-mode switches, so open tiles are excluded here. Set `options.ookla_commercial_rights: true` only for separately authorized data. |
| `starlink_json` | Human-checked address result, e.g. `{"lat":25.751,"lon":87.473,"checked_on":"2026-12-06","availability":"available"}`. States: `available`, `at_capacity`, `unavailable`, `unknown`. The report never copies the coordinates. The result does not apply to other addresses. It is skipped after 30 days. |

## Live and file-backed behavior

- OpenCellID can use an authorized API account instead of a CSV. Set
  `OPENCELLID_API_KEY` in the environment and set
  `options.opencellid_api_authorized: true` after confirming the provider's
  terms cover your use. Do not place tokens in the manifest. Do not assume a
  community key authorizes paid use; see [commercial access][oc-business].
  Offline mode prevents requests. Live API results are current snapshots;
  past dates require files. Requests are bounded to four pages of 50 per radio.
  At the cap the result is marked partial. Coordinates are approximate.
- Export M-Lab NDT from [BigQuery][mlab-bq] with a date partition and lat/lon
  filter. Its CC0 license allows reuse. Cloud access is required for the
  export; the MVP does not call BigQuery itself or spend query credits.
- The [Ookla Open Data license][ookla] is CC BY-NC-SA 4.0. Open tiles are
  research-only and are not included by the commercial CLI. Separate commercial rights must be verified by the operator.
- Check [Starlink's official map][starlink] for a specific address. The layer
  reads the supplied result; it does not scrape the map, send an address,
  purchase service, or infer area-wide availability.

## What the output means

Cell records are deduplicated by radio, MCC, MNC, area identifier, and cell
identifier. Observed densities use the bounding box’s geodesic area, not a
measured service footprint. `by_mcc_mnc` retains per-code detail.
`by_operator` merges mapped codes, and raw IDs and coordinates are omitted.
Sparse or zero records do not mean poor or absent service, and several cells
may share one tower. Source: **OpenCellID Project by Unwired Labs**, with
[CC BY-SA 4.0 attribution][oc-attribution]; counts and aggregates were
calculated by Earth Monitor. Treat sharing of licensed data appropriately.

M-Lab medians cover supplied geolocated test rows. Ookla means are weighted
by test count in tiles whose centroids lie inside the box. Neither source is
a representative survey or coverage map. The engine does not estimate RF
exposure: cell counts are insufficient for that.

[oc-business]: https://wiki.opencellid.org/wiki/Commercial_users
[oc-attribution]: https://wiki.opencellid.org/docs/downloads/attribution
[mlab-bq]: https://www.measurementlab.net/kb/getting-started-bigquery/
[ookla]: https://github.com/teamookla/ookla-open-data
[starlink]: https://starlink.com/map
