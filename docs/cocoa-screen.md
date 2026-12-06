# Cocoa forest-change evidence pilot

This is a local screening tool for known cocoa plots. It does not validate the
supplier's chain of custody, confirm land was legally farmed, file a due
diligence statement, or return an EUDR eligibility decision. It does not call
Earth Engine, make network requests, or overwrite an existing evidence pack.

## Input

- GeoJSON FeatureCollection in WGS84 (longitude, latitude). Each Polygon or
  MultiPolygon has a unique string property named `plot_id`. Use the actual
  perimeter; an address, point, or city box is not a substitute. Antimeridian
  plots need preprocessing. Other properties are not copied to the export.
- UTF-8 CSV with columns `lot_id,supplier_id,plot_id`. Supply every plot in a
  lot. Missing/unknown plot IDs are rejected. Linking the wrong plots to a
  lot can still produce a misleading result; the links require separate review.
- Local, single-band byte GeoTIFF clips or mosaics of matching **Hansen GFC v1.13
  `lossyear` and `datamask`** ([download and license][hansen]). Preserve the
  original grid and classifications; zero in loss year means no mapped loss.
  Only datamask class 1 is mapped land. Receiver must preserve NoData.
- A local **JRC GFC2020 v4** ([official tiles][jrc]) single-band byte GeoTIFF
  clip or mosaic with classes 0 (nonforest) and 1 (forest). Preserve NoData.
  The CLI aligns the forest raster to the Hansen grid with nearest-neighbor
  sampling. Use one set of compatible inputs covering all requested plots.
  If the baseline is omitted, positive loss signals can still be flagged,
  but no lot/plot can receive a negative result.

```bash
python -m pip install -r requirements.txt
python cocoa_screen.py \
  --plots private-cocoa/plots.geojson --lots private-cocoa/lots.csv \
  --forest private-cocoa/jrc-2020.tif \
  --loss-year private-cocoa/hansen-lossyear.tif \
  --data-mask private-cocoa/hansen-datamask.tif \
  --out cocoa-evidence
(cd cocoa-evidence && sha256sum -c SHA256SUMS)
```

## Read the output

- `report.json`: per-plot coverage, loss counts by year, overlap with the
  2020 forest baseline, per-lot status, sources and input SHA-256 hashes.
- `evidence.csv`: one row per lot/supplier/plot link.
- `plots.geojson`: status-tagged boundaries for QGIS or a map viewer.
- `SHA256SUMS`: exact byte checksums for the three payloads, not a signature
  or evidence of compliance. Use immutable inputs during each run.

A plot with mapped 2021–2025 loss has `change_signal_review`, whether or not
the baseline shows forest. Fire, logging and plantation cycles may also register
as tree-cover loss. `no_signal_in_assessed_coverage` requires full joint
coverage of sampled plot pixel centers and no mapped loss. It does not rule out
small clearings, mapping errors, clouds in some acquisitions, or events after
2025. Other results, including water, out-of-tile plots, baseline gaps and
plots smaller than the sampling grid, are `insufficient_evidence` unless
positive loss is observed. A lot adopts its highest-priority status: review,
then insufficient evidence, then no signal. Counts are grid cells, not
verified hectares. Adjacent/off-plot loss is not counted.

Keep original plot geometry, lot records, and generated packs private. Add
current alert imagery and a documented human review before relying on the
pilot for live sourcing decisions. No live alert API or provider discovery
is included in this release.

[hansen]: https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/download.html
[jrc]: https://forobs.jrc.ec.europa.eu/GFC/v4

## Optional dated recent-alert check

Add `--recent-alerts private-cocoa/alerts.json --alert-as-of YYYY-MM-DD` to
the existing command. Default: last 90 days, high/highest confidence, 100 m
outside-plot search. Override with `--alert-days`, `--alert-nearby-m`, and
`--alert-min-confidence`. No network is used for this step. The JSON source
must be a licensed analytical export, not a rendered tile or screenshot.

```json
{
  "schema_version": 1,
  "source": {
    "kind": "analytical_export",
    "name": "Provider name",
    "version": "Version of the analytical dataset",
    "license": "License and attribution reference",
    "url": "https://example.org/data-catalog"
  },
  "from": "2026-09-07",
  "through": "2026-12-06",
  "coverage": null,
  "alerts": {
    "type": "FeatureCollection",
    "features": [{
      "type": "Feature",
      "geometry": {"type": "Point", "coordinates": [-6.63, 6.27]},
      "properties": {
        "alert_id": "unique-id",
        "detected_on": "2026-12-02",
        "confidence": "high"
      }
    }]
  }
}
```

Use a source-reported WGS84 Polygon/MultiPolygon for coverage, or `null` if
unavailable. Never put a request bbox here just because the request succeeded.
Supply coverage only when it describes the stated date span, chosen analytical
source and detection footprint. Absence is reported only when the supplied
coverage contains the full plot and spans the full requested window.
A mapped positive can still flag a plot even without full coverage.
The export checksum, reported dates, confidence counts, and nearby distance
appear in JSON; the CSV and GeoJSON expose recent status alongside the separate
archive status. This does not assert satellite completeness or compliance.
