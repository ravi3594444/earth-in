# Cloudy scientific validation — Kosi River Basin ground-reference qualification
23 December 2026 | **Measured labels found; no model training or accuracy claim**

## Decision

A local, openly published source now provides actual shallow-soil-water measurements, not NDVI proxies or yield alone. It is useful for qualifying a retrospective *surface soil moisture* method, but it is **not an adequate independent validation cohort** for a wheat-water-stress diagnosis or drought prediction. Continue the observation-first pilot. Add explicit radar sampling-spacing versus effective-resolution and radiometric-normalization checks to the scientific evidence contract.

## 1. Primary source and actual retrieval

Parida, Pandey, Kumar and Kumar (2022), [Surface Soil Moisture Retrieval Using Sentinel-1 SAR Data for Crop Planning in Kosi River Basin of North Bihar](https://doi.org/10.3390/agronomy12051045), Agronomy 12(5), 1045, CC BY 4.0. The publisher explicitly supplies field measurements in Table A1; the PDF downloaded from the [publisher's linked file](https://mdpi-res.com/d_attachment/agronomy/agronomy-12-01045/article_deploy/agronomy-12-01045.pdf?version=1651055966) has SHA256 `fb356a47738ef34eb2ee66364ea29f80a2d84fae644938ac728479e6c51ffaad`. The layout text repeated two identical rows; exact duplicates were removed and the resulting 54 unique identifiers were validated. Public anonymous study-site measurements were inspected only to produce aggregates; coordinates and raw labels are not redistributed in this proof. Attribution is retained in the script and report.

The reference variable is volumetric water content of the upper 0–7.6 cm soil layer, in m³/m³, measured using a FieldScout TDR-300. The article describes 15 measurements aggregated per 15 × 15 m reference plot. It reports instrument accuracy ±3 percentage points VWC; this does not eliminate spatial or timing mismatch. Neither shallow VWC nor NDVI alone establishes physiological water stress or irrigation need.

### Extracted Table A1 audit

| Local measurement date, 2021 | Bare soil | Maize | Wheat | Total |
|---|---:|---:|---:|---:|
| Feb 15 | 8 | 3 | 5 | 16 |
| Feb 16 | 8 | 3 | 5 | 16 |
| Feb 17 | 5 | 6 | 2 | 13 |
| Feb 18 | 1 | 5 | 3 | 9 |
| Total | 22 | 17 | 15 | 54 |

Field measurements span 0.023–0.540 m³/m³. Forty-five coordinate pairs show four decimal places on both axes; nine have at least one axis with three displayed decimals. Literal rounding could be approximately ±5 m versus ±50 m per axis, but displayed precision is not demonstrated GPS accuracy and may reflect omitted trailing zeros. No surveyed field polygon, plot orientation, irrigation timestamp, raw replicate values or time of day accompanies Table A1. Three crop rows lack crop height and two bare-soil rows have a numeric crop height. Do not silently repair inconsistent records.

Article consistency flags: abstract says February 2020 while the methods and complete table say February 2021; methods report 23 bare/31 vegetated but table gives 22/32; optical mission is inconsistently described. Preserve original labels, use the explicit 2021 row dates provisionally, qualify current catalog independently, and request clarification only after owner approval. The published paper's reported R² and RMSE are the authors' study results and **not Cloudy scores**.

### Spatial dependence and sample-size ceiling

Approximate local distance graph with 1 km edges, transitive connected components (a screening grouping, not proof of distinct farms): 19 groups of 54 rows; 46/54 have another sample <1 km away and 21/54 <100 m away. The 16 same-day SAR labels occupy nine groups; five wheat labels occupy only three groups. Splitting rows randomly would allow nearby/same-event leakage.

## 2. Real satellite catalog experiment

Queried public STAC APIs, fully paginated, for published coordinates' outer extent + 0.001° margin and local dates 15–18 Feb 2021 (UTC search 2021-02-14 18:30 to 2021-02-18 18:29:59). Point-in-geometry tested against each returned scene footprint, not just its bbox. Radar screen: Sentinel-1A descending orbit, VV present. Exact dates are interpreted in Asia/Kolkata. Tile/processing revisions not counted as distinct observation dates; no raster pixels were read.

| Catalog | Qualifying items | Observation date(s) | Point footprints on same label date | Previous-date candidates | Future-only candidates |
|---|---:|---|---:|---:|---:|
| Planetary Computer Sentinel-1 RTC | 1 | Feb 15 | 16 | 38 | 0 |
| Planetary Computer Sentinel-1 GRD | 1 | Feb 15 | 16 | 38 | 0 |
| Earth Search Sentinel-1 GRD | 1 | Feb 15 | 16 | 38 | 0 |
| Planetary Computer Sentinel-2 L2A | 4 | Feb 16 | 16 | 22 | 16 |
| Earth Search Sentinel-2 L2A | 8 | Feb 16 | 16 | 22 | 16 |
| Earth Search Sentinel-2 pre-C1 L2A | 0 | — | 0 | 0 | 0 |

All 54 points intersect the catalog footprint of the Feb 15 radar scene and Feb 16 optical tiles in the other listed collections. Footprint intersection is not proof of valid pixel retrieval, calibrated backscatter, cloud quality or field support. RTC and two GRD sources refer to the same original acquisition (not three independent observations). The optical catalog returns **Sentinel-2A**, not a separate confirmed Sentinel-2B acquisition. Scene-level optical cloud fractions are low but cannot substitute for field QA. Within this window there are **zero labels with both radar and optical acquired on their label date**. Sixteen Feb 15 labels would receive next-day optical evidence if a naive nearest-date join were used; 38 later radar labels are 1–3 days after radar acquisition.

### Radar product contract: a previously missed spatial caveat

Exact PC RTC item:
`S1A_IW_GRDH_1SDV_20210215T001154_20210215T001219_036593_044C80_rtc`
([public STAC item](https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-1-rtc/items/S1A_IW_GRDH_1SDV_20210215T001154_20210215T001219_036593_044C80_rtc)). Acquired about 05:42 IST on Feb 15, 2021; relative orbit 121; published item properties give projected 10 × 10 m spacing but source radar resolution **20 × 22 m** (range × azimuth). VV asset is terrain-corrected gamma-zero power. This matches ESA's [Sentinel-1 product definition](https://sentiwiki.copernicus.eu/web/s1-products), and the product guide distinguishes [gamma-zero and sigma-zero normalization](https://hyp3-docs.asf.alaska.edu/guides/rtc_product_guide/).

The 15 × 15 m TDR sampling plot is smaller than the nominal 20 × 22 m resolution footprint, even though the raster has 10 m samples. A 225 m² plot is about 51% of a nominal 440 m² resolution rectangle; this area ratio is an illustrative geometry check, not a radar point-spread-function mixing estimate or hard universal threshold. A 7 × 7 speckle filter in the published methodology also uses neighboring samples. Oversampled pixels are correlated, not independent 10 m measurements. Exact fractional overlap corrects grid weighting but cannot recover lost physical detail. The study uses sigma-zero with a modified empirical Dubois approach; the available RTC gamma-zero asset is not an interchangeable input to that formula.

**Proposed additional gate:** evidence receipts must distinguish grid spacing, source effective resolution in both axes, processing/radiometry, valid-data support, neighborhood/filter support and QA. Require a defensible homogeneous footprint around in situ sampling or abstain; this cohort supplies neither field boundaries nor homogeneity. Do not count nominal RTC 10 m cells as independent fine-scale ground truth. No clean independent support certified for any of these 54 measurements.

### Chronology

Catalog acquisition date is not exact-version availability. The PC RTC item omits created/updated metadata, and Earth Search GRD catalog entry was created in 2023 (this is not necessarily original GRD release). PC optical product-generation suffixes are 18 February and 19 April 2021; ES provides both 16 February 2021 original-generation and 2023 reprocessed product identifiers, but catalog entries date to 2022/2023. No first-availability proof of the exact assets by the historical cutoffs was established. Consequently these are **retrospective footprint candidates only**, not admitted strict-as-of evidence. Do not use the later paper's label outcomes as model inputs in a blind historical simulation.

## 3. Pre-feature split and baseline decision

Target label: measured surface VWC (m³/m³), 0–7.6 cm; not root-zone moisture, plant potential, water deficit, irrigation advice or forecast. Restrict initially to wheat, exact local radar acquisition date, then require documented timestamp, homogeneous effective-resolution support and sensor QA. A fixed east/west diagnostic split at 86.5° E (west development, east holdout) yields just 1 and 4 wheat labels from the one acquisition, respectively, before suitability gates. All five are within three 1 km groups. It cannot support a meaningful separate-site-and-season fit/test; no fitting or metrics are performed. A same-day join is still not simultaneous ground observation.

For a future eligible cohort (separate fields/sites and seasons), pre-register development-only mean VWC as the no-imagery baseline, then one calibrated VV/angle method conditioned on vegetation suitability; only afterward test a predefined moisture/vegetation feature addition on identical held-out examples. Report MAE/RMSE/bias in VWC units, coverage/abstention, stratified by crop and effective pixel support; preserve error uncertainty at site/season level. For strict historical replays, freeze exact availability and reject look-ahead. Do not borrow the original authors' fit or calculated SSM as independent labels. This paper is a promising real local reference and a **no-go for declaring validation**.

## 4. Alternative measured wheat cohort, access status

Bulgaria winter wheat archive [Zenodo 17475742](https://doi.org/10.5281/zenodo.17475742), [2026 data descriptor](https://doi.org/10.3390/data11020035), CC BY 4.0, 2016–2017 and 2017–2018. Describes measured surface gravimetric water content, crop traits and exact field/unit polygons with point sampling locations, allowing a distinct method benchmark if retrievable. Gravimetric mass percentage must not be compared directly to volumetric readings; volumetric conversion requires compatible bulk density. Attempted four specifically named small files via the publisher download links (soil measurements, schema, ESU and unit shapefiles); all returned HTTP 403. No alternate access bypass, credentials, raw archive, or analysis. No claims about actual row counts, usable observation dates, independent site transfer or sensor performance. Bulgaria could validate method behavior across seasons, not Bihar transfer.

## 5. Delivery and immediate action

GO: continue observed-condition pilot design and evidence-contract engineering, with field-suitability/uncertainty gates. NO-GO: predictive drought/irrigation/parcel-health claims or model training on these data as if independently validated. Existing data-catalog discovery remains unchanged. Kosi supports a prospective local validation protocol: georeferenced same-management areas with sufficient footprint, date/time, 0–7.6 cm VWC plus separate root-zone and physiological measurements, actual irrigation/rain logs, repeated observations in at least independent site/season cohorts. Researchers' permission and owner authorization are needed before outreach; nothing sent.

Next scientific pass: seek eligible measured multi-site/season cohorts or qualify a distinct target (e.g., observation-only land or flood evidence) with field-level ground references. Continue the 4-hour cadence; do not repeat the same access-denied queries without a legitimate new source. [Roadmap](cloudy-production-roadmap.md), [prior label qualification](cloudy-label-qualification-dec23.md), [spatial support benchmark](field-support/README.md).
