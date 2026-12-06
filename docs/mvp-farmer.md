# Farmer evidence: private app intake and local sources

This layer never transfers a field location to a map service or any other
remote source. It combines an opt-in, self-reported field log with curated
local source files. It does not guess fertilizer application or identify pest
species from imagery. Shop stock and published advisory records must be
supplied; the system does not contact shops or automatically read websites.

## Log from an app

Use a private directory and **one database per authorized account**. There
is no server, identity or multi-tenant access control in this MVP. The
application is responsible for authenticating users and authorizing the
database and field requested. Never let an untrusted client supply the
database path. The database defaults to mode 0600 and refuses a group- or
world-readable file on POSIX. On Windows use filesystem ACLs.

```bash
mkdir -p private-cocoa
python farmer_log.py --db private-cocoa/farmer.db register-field field-1 --lat 25.8 --lon 87.5
python farmer_log.py --db private-cocoa/farmer.db append <<'JSON'
{"field_id":"field-1","event_id":"app-001","occurred_at":"2026-12-05T08:30:00+05:30","kind":"watering","details":{"quantity":5,"unit":"mm"}}
JSON
python farmer_log.py --db private-cocoa/farmer.db list field-1
```

`farmer_log.register(db, field_id, lon, lat)`, `append(db, event)` and
`read(db, field_id, end_exclusive=None, limit=200)` expose the same
functions to a trusted Python app. `read` returns `(private point,
events, truncated)`; never send the raw point to a public report. The
collector does not return the registered point. Field and event IDs are
1–80 ASCII letters, digits, underscores and hyphens; retry the exact same
event ID and payload for idempotent app synchronization. An event must
have a nonfuture timezone-aware timestamp; it is stored in UTC.
Use private reports for any farmer events (including free-text notes);
do not publish or send them externally without approval.

| `kind` | Required `details` | Units / optional detail keys |
| --- | --- | --- |
| `crop` | `crop` | optional `variety`, `stage`; use for grass too |
| `watering` | `quantity`, `unit` | `L`, `m3`, `mm`; optional `method` |
| `fertilizer` | `product`, `quantity`, `unit` | `g`, `kg`, `t`, `mL`, `L`; optional `method` |
| `harvest` | `crop`, `quantity`, `unit` | `g`, `kg`, `t`, `count`; optional `note` |
| `pest` | `observed_label` | optional `note`; use “unknown” if unconfirmed |

## Collector input keys and scopes

Pass file paths through `ctx["inputs"]`. Json inputs accept an array or
`{"records":[...]}` except OSM, which accepts raw `{"elements":[...]}`.
Dates use YYYY-MM-DD; `as_of` is interpreted as a UTC reporting date.

- `farmer_db`: database produced above. The engine must also receive
  `options.field_id`. Only events for that field inside the requested bounds
  and before the end of `as_of` are returned, newest first, up to 500.
- `farmer_osm_shops`: use a licensed local OpenStreetMap/Overpass JSON
  extract; accepted `tags.shop` values are `agrarian` and `fertilizer`.
  Ways/relations need an exported `center`. Use [OSM attribution and
  ODbL obligations](https://www.openstreetmap.org/copyright). Example query
  for an authorized Overpass instance or offline mirror:
  `[out:json];nwr["shop"~"^(agrarian|fertilizer)$"](25.5,87.2,26.1,87.8);out center;`
  Shops within the bbox are sorted by WGS84 geodesic distance from its
  center; distance is not road distance. No inventory comes from OSM.
- `farmer_shop_records`: e.g.
  `{"shop_id":"node/123","checked_on":"2026-12-05","products":["compost"],"source_url":"https://example.org/dated-record"}`.
  Join using OSM `type/id`, or add public `name`, numeric `lon` and
  `lat` for independent suppliers. Confirmations over 30 days old are
  marked stale; even a recent check is not live stock.
- `farmer_advisories`: e.g. `{"country_code":"IN","level":"district","admin_id":"district-1","agency":"District extension","title":"Pest bulletin","published_on":"2026-12-01","expires_on":"2026-12-10","crops":["maize"],"source_url":"https://example.org/bulletin"}`.
  Use the actual public government or extension source URL. Country and
  district or municipality IDs must explicitly match `options.country_code`
  and `options.district_id` or `options.municipality_id`. The engine does not
  geocode jurisdiction names or independently authenticate supplied files.
  An archived advisory is retained with an explicit expired flag, not
  silently treated as current.
- `fertilizer_statistics`: e.g.
  `{"country_code":"IN","level":"national","publisher":"FAOSTAT","year":2024,"metric":"nitrogen use","unit":"t nutrients","value":100,"source_url":"https://example.org/dataset"}`.
  Replace example numbers with original, attributable values. District
  statistics also require `admin_id` and a matching configured district.
  Never extrapolate a [FAOSTAT national number](https://data.fao.org/catalog/dataset/4e50bf79-ddf5-41b1-8608-468eca2697e2)
  or a district value to a field. Preserve whether a figure is nutrient
  mass, product mass, use or sales; these are not interchangeable.

No API key is needed for the collector itself. It uses supplied data only,
even when the overall engine is online. Validate access and redistribution
rights separately for each submitted source file. No matches means no
records were supplied/matched, not that there are no pests, no shops or no
fertilizer use.
