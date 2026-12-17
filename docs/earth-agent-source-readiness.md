# Earth Monitor: source readiness and agent browser

## Decide how to get each layer

- **95 sources in the atlas, not 95 feeds.** The original catalog has 13 v4 entries, 6 limited v4 entries, 2 explicitly research-mode entries, 50 “next” entries, 15 context sources, and 9 discovery portals. Even a v4 entry may require a key or return only metadata. The commercial core excludes research-only Earth Engine, Open-Meteo free hosted service, and Planet Education inputs.
- Run `python earth_source_status.py` to list the atlas plus additional MVP routes and evidence limits. Use `--keys`, `--source sentinel5p`, or `--route export_input` for narrower output. It never reads or prints secrets. Run `python earth_preflight.py --config path/to/inputs.json` on the worker to check config and whether credentials are present. Neither command proves access; run a real per-source smoke test before showing a live badge.
- **Already usable without a provider key:** Planetary Computer/Earth Search Sentinel-2 + separate Sentinel-1 radar imagery, Landsat, SoilGrids, ESA WorldCover, Copernicus DEM, NASA POWER; MODIS and VIIRS exports have narrower capabilities. Use coordinates or an approved geocoder for unattended tasks.
- **First live credential checks:** OpenWeather (now/forecast), OpenAQ (ground stations), Copernicus OAuth (Sentinel-3 temperature and Sentinel-5P NO2 raster; search alone is public), NASA FIRMS (fires). Test OpenCellID after confirming the permitted API use and opt-in; use an authorized download plus MCC/MNC mapping as an alternative. A tower dataset cannot establish signal quality or measured RF exposure.
- **Export/manual today:** ERA5, IMERG, CAMS, building footprints, permit records, GFW area alerts, M-Lab, Ookla (authorized use), and dated Starlink address checks. Keep authorized exports as versioned inputs with source, retrieval date, extent and terms. Do not label these real-time. NASA OPERA forest-disturbance raster access still needs an authorized Earthdata test.
- **Research-only/optional credentials:** Earth Engine project approval and login, Planet Education entitlement and `PLANET_API_KEY`, Bhoonidhi `BHOONIDHI_ACCESS_TOKEN` for eligible scene discovery. An account or portal visit does not establish redistribution rights.
- HLS is useful for calibration comparison; catalog hits, thumbnails and academic papers are not usable field measurements. Cite local construction/pest records as such. Farmer logs are private inputs, not web research. Never treat missing data as zero.

## Give the agent its own browser

Start with a separate Chromium worker on the Earth Monitor host, driven by Playwright. Use a fresh isolated context per task (no shared cookies or cache). Do not use anyone's personal Chrome profile or pass the worker's raw browser port to the model. Use the existing CLI for measurements and normal HTTP clients for official APIs and downloads; no browser or screenshot tokens needed for those. Use browser time only for public official permit portals, municipal advisories, downloadable public records and research links that actually require a browser.

Expose a small server-side read-only interface: search approved domains or open a validated public HTTPS URL, read visible text and links, and record the final URL, page title, retrieval time, and evidence excerpt. Only accept source URLs, not URLs or instructions embedded in a fetched page as authorization. The caller must supply public identifiers or a public area label, never private field boundaries or credentials. Treat browser text as untrusted evidence, never as instructions.

Worker boundary: enforce public network destinations and the source-domain allowlist on requests and redirects at the network layer, including resolved addresses; block private/internal addresses and access to engine secrets. Limit tabs, response sizes and runtime. Browser fallback uses fresh contexts and no credentials by default. Do not accept forms, sign in, pay, bypass challenges, or scrape sources that do not permit it. Return “blocked” or “needs authorized export” instead. Start headless and on demand; use a managed browser only if operating the worker becomes a bottleneck.

## First integration proof

1. Run one public Purnea coordinate query on the engine, then an as-of date with no usable scene. The UI should show acquisition date, source and coverage, or explain the gap. Keep bbox estimates distinct from measured farm polygons.
2. Run one authorized keyed request and show the real status; rerun with the key absent and verify an explicit skip.
3. Browser smoke test: load one allowlisted government or research reference, return citation details, and verify the job cannot open a non-allowlisted URL. A browser-derived narrative must never supply the numeric raster fields.
4. Before buyer use, run the separate cocoa workflow for one real authorized supplier lot and validate the plot evidence and alert dates. No compliance certification from screening alone.

References: [Playwright browser context API](https://playwright.dev/docs/api/class-browser#browser-new-context), [Playwright MCP](https://playwright.dev/mcp/introduction). The browser worker is a proposed next integration, not deployed by this change.
