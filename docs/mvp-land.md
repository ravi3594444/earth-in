# Forest and construction data

The land layer reports five independent sources. Their map dates, coverage
and caveats are not interchangeable. An absent input or empty export does
not imply absence on the ground. The adapter keeps provider data separate
and does not write raw third-party logs to its output.

| Input key | Accepted area clip and behavior |
| --- | --- |
| `worldcover_geotiff` | Single-band, georeferenced ESA WorldCover **2021 v200** GeoTIFF (categorical native codes preserved). Without this, online mode searches Planetary Computer for 2021 WorldCover and reads bounded byte-range raster windows from public ESA S3 or Planetary Computer. Reports tree cover (class 10) and built-up (50), both as a share of mapped samples and approximate projected sampled hectares. Mangroves are a separate WorldCover class, not included in class 10. |
| `gfw_alerts_geojson` | Local GeoJSON with points or polygons transformed from the source alert export. Each feature needs `detected_on` (`YYYY-MM-DD`) and `confidence` (`low`, `high`, `highest`, or `unknown`; preserve provider meaning when mapping). Counts supplied features in the date window and within or intersecting the AOI, not hectares or verified deforestation events. The adapter does not contact a live GFW endpoint. |
| `microsoft_buildings_geojson` | Polygon/MultiPolygon clip derived from Microsoft Global ML Building Footprints. The adapter measures feature count and clipped footprint-union area in a local equal-area projection, with no cross-provider deduplication or completeness claim. |
| `osm_buildings_geojson` | Polygon/MultiPolygon OSM clip retaining the `building` key. Counts `building=construction` or `landuse=construction` on a building footprint separately. Local extracts should retain original OSM attribution. |
| `construction_geojson` | Point, Polygon or MultiPolygon records with `observed_on` (`YYYY-MM-DD`), `source` (reference/title), `stage`, and optional `record_id`. Allowed stages: `proposed`, `approved`, `officially_started`, `imagery_observed_activity`, `completed`, `osm_tagged_construction`, `unknown`. Pair the appropriate type of permit, inspection, or imagery with each stage. Only records up to the report date and in or intersecting the area are included. |

All GeoJSON paths should be local WGS84 FeatureCollections (lon/lat), limited
to 24 MB and 30,000 features, or up to 3,000 for construction. A small custom
input radius/polygon can be applied if the engine supplies its perimeter.
Keep original source references and snapshot times when preparing extracts.
In particular, export a matched alert detection date rather than a dataset
download date. Counts are only of supplied records; incomplete exports are
not treated as complete coverage.

Options:

- `worldcover_resolution_m` defaults to 10 and accepts 10–1000; the engine
  may sample at coarser resolution to keep within its 2 million cell cap.
- `gfw_alert_days` defaults to 90 and accepts an integer 1–365 (inclusive
  of the report date).
- `allow_public_overpass` can opt in to a **single manual** live query for
  OSM building ways within a 25 km² bounding box when no local OSM extract
  is supplied, provided offline mode is off. It omits multipolygon
  relations and incomplete ways. This public service is rate/capacity
  constrained; production should bring its own licensed data or service.

Construction proximity is an approximate distance to the nearest **sampled
2021 WorldCover tree-cover cell within the analysis area**, not a survey of
today's forest edge, a regulatory setback, or assurance of no adjacent tree
cover. It is null when no within-area sample exists. Incomplete WorldCover
may miss nearer trees. Overlap with a sampled tree cell gives zero distance.
The adapter never turns a building footprint into a permit, construction
start, or completed project.

Sources: [ESA WorldCover](https://worldcover2021.esa.int/);
[WRI integrated disturbance alerts](https://datasets.wri.org/datasets/integrated-disturbance-alerts);
[Microsoft Global ML Building Footprints](https://github.com/microsoft/GlobalMLBuildingFootprints);
[OpenStreetMap copyright and ODbL](https://www.openstreetmap.org/copyright).
Retain attribution and comply with ODbL and other applicable terms before
redistributing source-derived datasets.
