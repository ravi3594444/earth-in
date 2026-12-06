# Earth Research Source Atlas
**For an engine that can research any city or area. Compiled 6 December 2026 UTC.**

This is a practical source map, not a claim that every dataset, municipal portal or paper is enumerated. It covers global datasets, regional and local sources, published studies, and the catalogs used to discover more. Product eligibility, scope, timeliness, access and licenses must be checked per request. A source listed here is not necessarily connected to the existing CLI.

## What the engine should do

1. **Resolve the place.** Return the country, subnational area, boundary type and geometry version. A geocoder's bounding box is only a search box. Use an official geometry where possible, a labeled open boundary as fallback, or the supplied shape. Clarify ambiguous place names and whether “near” means a buffer around a site, a city, or the metro area. Do not print personal project contacts or infer individual activity from images.
2. **Turn the question into an evidence plan.** Extract topic, time window, comparison period, geographic scale and requested outputs. Check the registry for applicable layers. Plan an observations source, an official record or assessment, and a publication/method when useful. Prefer two genuinely independent sources for important claims. Two mirrors of one Sentinel acquisition are one observation.
3. **Check availability before retrieval.** Intersect the requested polygon and time window with catalog footprints. Report the newest **usable** capture date; a newer scene may be too cloudy or may cover only part of the area. Match native resolution to the question, set a pixel and request cap, use windowed reads, and never make paid access or download charges automatic. Ground measurements, satellite estimates and model forecasts are different things.
4. **Search published research and official pages together.** Search OpenAlex for papers plus Crossref for DOI verification, DataCite for datasets and versions, and author/university or agency sites for open copies and methods. Add jurisdiction portals, official bulletins, and release notes. Search English and local-language place names. An indexed title or abstract is a lead, not proof of a finding. Check what was studied, where, when, what the method actually measures, and whether a correction/retraction exists. Use news to find leads or independently corroborate timing, not as the only source for physical measurements.
5. **Build a claim-to-evidence table.** Every numeric statement links to a computed observation, administrative record, or reported number. Record the observation period separately from publication/retrieval time, and preserve the mask, unit and denominator used. Show official warnings as quoted/paraphrased agency findings, not as the engine's own emergency advice.
6. **Return the report and evidence bundle.** One short summary, detailed findings by question, usable maps or previews, downloadable evidence, methods, limitations, and links. Tag findings as **observed**, **official record**, **estimated/modelled**, **forecast**, **published interpretation**, or **insufficient evidence**. Contradictions and unavailable sources remain visible.

### Evidence record to store with each claim
```text
claim_id; statement; evidence_type; provider; dataset_or_paper_id;
stable_source_url; exact_area_and_boundary_version;
observed_start_utc; observed_end_utc; published_utc; retrieved_utc;
native_resolution_or_station; output_resolution; valid_coverage_pct;
units; denominator; method; uncertainty_or_quality;
access_status; usage_license; attribution
```
For papers, add DOI, study period, study geography, and the page/figure/table supporting the claim. Do not store API keys, signed asset URLs, unpublished personal information, or scraped copies of restricted full text.

## Four first-class report types

### 1. Construction in or near an area

**Start with local records**, not satellite imagery: building permits, planning applications and decisions, public capital-project dashboards, inspection/completion notices, environmental assessments and agency project pages. Examples: [NYC DOB approved permits](https://data.cityofnewyork.us/d/rbx6-tga4), [England planning data](https://www.planning.data.gov.uk/), [Bihar RERA registered projects](https://rera.bihar.gov.in/RegisteredPP.aspx). The latter is a registration list, not a verified building permit or active-site record. A [national permits survey](https://www.census.gov/construction/bps/index.html) gives aggregate context, not a site list.

**Add physical evidence** from dated before/after Sentinel-2, Landsat, or sharper official aerial imagery when available. [Overture building footprints](https://docs.overturemaps.org/) and [GHSL built-up area epochs](https://human-settlement.emergency.copernicus.eu/ghs_buS2023.php) supply context, not construction starts. Research search example: `"city" "built-up change" construction remote sensing` and the local planning vocabulary.

**Return:** project references, observed location, distance from the supplied geometry, each stage's date, evidence links, and before/after images where appropriate. Keep `proposed`, `approved`, `work observed`, and `complete` separate. Where no permit feed exists, return image-based “possible site change,” not permission status or an exact project date. No reliable worldwide permit feed is assumed.

### 2. Heat waves in a city or region

**Start with local weather stations and meteorological authority advisories**. [NOAA GHCN-Daily](https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily) is a useful worldwide station fallback with gaps. [ERA5-Land](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land) adds gridded historical context; [WMO Extreme Heat](https://public.wmo.int/themes/extreme-heat) and local agency definitions guide interpretation. Forecasts must show model issue date, validity and distinction from observed station readings.

**Add surface temperatures only for a different question**: [NASA ECOSTRESS](https://science.data.nasa.gov/disasters/data-gallery/ecostress-land-surface-temperature) and Landsat thermal help locate hot roofs, pavement and cool green areas. They do not tell you the air temperature a person experienced. [Chakraborty and Lee](https://doi.org/10.1016/j.jag.2018.09.015) provides a published surface-heat-island method; [World Weather Attribution methods](https://www.worldweatherattribution.org/methods/) is a starting point for attribution. Prefer a local heat-wave definition; if missing, explicitly define a percentile, time baseline and consecutive-day rule instead of applying a universal threshold.

**Return:** date range and duration, station and daily air temperatures, quality/missingness, any separately labeled apparent-heat index and spatial surface hotspot map. Link active public guidance to the responsible local agency.

### 3. Amazon forests, changes and fires

**Choose which Amazon boundary first**: Brazil's Legal Amazon, Brazilian Amazon biome, or the transnational Amazon basin. The same polygon and period must be used when comparing numbers. For Brazilian annual deforestation use [INPE PRODES](https://data.inpe.br/biomasbr/en/prodes-annual-monitoring-of-native-vegetation-suppression/). For rapid alerts use [INPE DETER](https://data.inpe.br/biomasbr/en/deter-daily-monitoring-of-native-vegetation-suppression-and-degradation/). For regional land-cover transitions use [MapBiomas Amazonia](https://www.raisg.org/en/project/mapbiomas-amazonia/) or compatible alternatives across countries. Use [UMD forest change](https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/download.html) as a separate tree-cover loss dataset, not as the same definition.

**Add evidence for each dimension**: Sentinel-2/Sentinel-1 for dated visual inspection, [NASA FIRMS](https://firms2.modaps.eosdis.nasa.gov/api/area/) for fire detections, burned-area products for area affected, and [GEDI](https://gedi.umd.edu/data/download/) for sampled canopy structure. Read studies such as [Gatti et al. on Amazon carbon fluxes](https://www.nature.com/articles/s41586-021-03629-6) only for conclusions their geography and methods support.

**Return:** annual mapped loss under a named method, recent alerts as a separate layer, fire observations/area as separate measures, cloud/unassessed coverage and any verified local context. A tree loss pixel doesn't identify a cause or an illegal actor. Quantify change only over comparable definitions, periods and coverage.

### 4. El Niño and a region's local impacts

**Establish the basin-wide state** using the dated [NOAA CPC ENSO discussion](https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml), [WMO updates](https://public.wmo.int/publication-series/el-ninola-nina-updates), and [NOAA historical SST](https://www.ncei.noaa.gov/products/extended-reconstructed-sst). Store index name, climatology and issue date. Preserve the index used by each provider; don't mix conventional and relative indices in the same threshold. Recent anomaly, officially diagnosed phase and forecast probabilities are different fields.

**Check the local outcome** with station data, [CHIRPS](https://www.chc.ucsb.edu/data/chirps), NASA IMERG, and/or ERA5-Land depending on territory, metric and dates. Compare the proper local season and declared baseline. [Published ENSO precipitation associations](https://journals.ametsoc.org/abstract/journals/mwre/115/8/1520-0493_1987_115_1606_garspp_2_0_co_2.xml) are context, not guarantees. For example, [the 2023 Amazon basin drought attribution study](https://www.worldweatherattribution.org/climate-change-not-el-nino-main-driver-of-exceptional-drought-in-highly-vulnerable-amazon-river-basin/) distinguishes drivers for a specific event; it should not be generalized to all droughts.

**Return:** observed phase, separate future probability, measured local anomalies, historical context and whether evidence actually attributed the event. Without an applicable attribution study, say “consistent with” or “coincided with,” not “caused by.”

## How to expand beyond this atlas

- For a new country, search the national mapping agency, weather service, statistics bureau, environmental authority and city planning portal. Summarize local terms explicitly before joining data.
- For any new dataset, discover via [Copernicus catalog APIs](https://dataspace.copernicus.eu/analyse/apis/catalogue-apis), [NASA Earthdata CMR](https://cmr.earthdata.nasa.gov/search/site/docs/search/api.html), [Planetary Computer](https://planetarycomputer.microsoft.com/catalog), [AWS Open Data](https://registry.opendata.aws/), or the agency's own service. A discovery platform is not a new measurement.
- For sharper imagery, check country mapping agencies and [OpenAerialMap](https://docs.openaerialmap.org/api/api/) opportunistically. Keep Sentinel/Landsat as the regular baseline; don't promise a high-resolution live photo everywhere.
- For papers and scientific datasets, use [OpenAlex](https://help.openalex.org/api/), [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) and [DataCite](https://support.datacite.org/docs/rest-api). Search by DOI and named location and review papers' references to find primary data. Missing or paywalled full text should be flagged, not reconstructed from a search snippet.
- Put account-gated, research-only, view-only, and paid paths behind explicit filters. Dataset licenses, provider API terms, and venue-specific publication rights are different checks.

**Files:** `source-registry.csv` is spreadsheet-friendly; `source-registry.json` provides the same records for the engine. `catalog-spot-checks.csv` contains live public STAC checks across example areas. Those are checks of catalog intersection, not proof of cloud-free pixels, validated local reports, or every provider.
