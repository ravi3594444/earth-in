# Fetch archival cocoa screening inputs

`cocoa_acquire.py` clips three public source layers into local GeoTIFFs. Use a coarse regional box containing your farm plots (not exact farm bounds if possible), and keep private boundaries and supplier lots in local files. The tool accepts WGS84 west, south, east, north decimal degrees and defaults to a no-network plan.

```sh
# Inspect the data sources; no output files or network requests.
python cocoa_acquire.py --bbox -6.65 6.25 -6.60 6.30

# Make bounded HTTPS reads from the public providers, not full-tile downloads.
python cocoa_acquire.py --bbox -6.65 6.25 -6.60 6.30 \
  --allow-network --out private-cocoa/rasters

python cocoa_screen.py --plots private-cocoa/plots.geojson \
  --lots private-cocoa/lots.csv --forest private-cocoa/rasters/forest.tif \
  --loss-year private-cocoa/rasters/loss-year.tif \
  --data-mask private-cocoa/rasters/data-mask.tif --out cocoa-evidence
```

Outputs use native resolution, with a one-pixel halo where available. The two Hansen files share exactly the same pixel grid. The forest baseline remains on its own native grid and the screening CLI aligns it when reading. `sources.json` records provider URLs, dataset vintage, response validators when available, output dimensions, and local SHA-256 hashes.

No credentials are needed. TLS verification remains enabled and an origin that does not honor partial HTTP requests is refused. The named providers see asset URLs and requested byte ranges, which can reveal the regional area being queried. The downloader never opens or transmits private plot geometry, plot IDs, or supplier records. For locations that cannot be disclosed at all, prepare the clips separately on an approved machine and use only the offline screening CLI.

One common 10° tile per command; no antimeridian wrap or tile mosaicking. The common latitude limit is -60° to 80° and each native window is capped at 2 million pixels. If a plot crosses a tile boundary, prepare an aligned local mosaic (or use separately sourced inputs) rather than treating one clipped piece as the whole plot. Ocean tiles or endpoint failures cause a clear error; previously existing outputs are never replaced.

- **Forest baseline:** [JRC Global Forest Cover 2020 v4](https://forobs.jrc.ec.europa.eu/GFC/v4), [dataset DOI](https://doi.org/10.2905/JRC.3KATEH8). The official distribution uses a `LATEST` directory; the requested filename explicitly names v4 and the command fails rather than substituting a different version.
- **Loss year and data mask:** [Hansen et al. Global Forest Change v1.13](https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/download.html), Hansen/UMD/Google/USGS/NASA, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The original loss year archive is through 2025.
- There are no live alerts in this downloader. Do not infer 2026 coverage or EUDR compliance from these rasters.
