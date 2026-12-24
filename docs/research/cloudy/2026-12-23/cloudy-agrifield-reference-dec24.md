# Cloudy — AgriFieldNet ground-reference qualification
**24 Dec 2026, IST** · actual public archives, not a stress model score.

## What we can use

Radiant Earth/IDinsight's [AgriFieldNet v1.0](https://doi.org/10.34911/rdnt.wu92p1) is an accessible, independently field-surveyed crop-type reference for northern India. [The survey team](https://www.idinsight.org/project/ground-truthing-training-data-for-agricultural-machine-learning-models-in-northern-india/) documents GPS collection of field boundaries and crop classes across four states. The [public archive](https://source.coop/radiantearth/agrifieldnet-competition) states CC BY 4.0; publication 7 September 2022, with a later Source Cooperative mirror. The [dataset guide](https://radiantearth.blob.core.windows.net/mlhub/ref_agrifieldnet_competition_v1/Documentation.pdf) describes label and imagery layouts, including field IDs that can cross tile boundaries. The [competition release](https://zindi.world/competitions/agrifieldnet-india-challenge/data) describes a single cloud-free composite snapshot, not a measured temporal trajectory.

This is a useful validation reference for **crop context and raster field support**. Crop class is not plant-water potential, moisture, disease, flood damage, irrigation need, healthy percentage or yield. No direct physiological labels in this release were verified.

## Actual retrieval and reproducibility

- Anonymous [documented S3 listing API](https://docs.source.coop/data-proxy): three responses, exactly 2,330 training objects, pairing 1,165 crop label files with 1,165 field-ID files.
- Before examining pixels, fixed 28 chips by sorting all available paired chip IDs on SHA256("cloudy-agri-audit-v1:" + ID), taking the first 28. Also fixed B04/B08/B11 in the first three selected chips for radiometry metadata inspection.
- All 65 requested TIFFs downloaded successfully (56 reference label maps and 9 spectral chips), 338,619 bytes total. No complete scene downloads. All received bytes have recorded SHA256 digests.
- State grouping uses chip centers transformed to geographic coordinates and a frozen geoBoundaries gbOpen IND ADM1 simplified boundary, 2011 represented, CC BY 2.5 IN, snapshot 1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc; GeoJSON SHA c9a7c06e804b1c9693953d2be6375f26f452ba5ae799a9d407641bcd71b3f2f5. This is approximate state grouping, not exact farm/district assignment. Raw survey data, field IDs, coordinates and rasters are not redistributed.
- 28 matching pairs each 256×256, grid spacing 10 m, same projection and transform. Every nonzero field ID cell has one supported crop class, and label/field masks match exactly. All accounting assertions and four independent synthetic mask sanity tests pass. Two full executions emitted identical JSON; Ruff 0.15.6 and py_compile passed. NumPy 2.5.5, rasterio 1.4.4, pyproj 3.7.2. Rasterio generated a NumPy shape-API deprecation warning; computation and repeat checks passed.

## Actual sample findings

| Chip-center state | Chips | Unique field IDs | Wheat IDs |
|---|---:|---:|---:|
| Bihar | 6 | 24 | 3 |
| Odisha | 2 | 6 | 0 |
| Rajasthan | 7 | 22 | 10 |
| Uttar Pradesh | 13 | 87 | 53 |
| All | 28 | 139 | 66 |

Of 1,835,008 chip cells, only 5,268 (0.2871%) carry a survey crop label. The remaining **99.7129% are unlabelled**, not evidence of bare land, no crop or healthy/stressed status. There are 14 explicitly fallow-labelled field IDs. Ten crop labels appear in the sample, not all 13 published classes.

**Field support, not physical resolution:** 13 field IDs touch sampled chip borders and were excluded from the non-edge calculations. Among the remaining 126 IDs, 109 have at least one 3×3 neighborhood with the same field ID (17 do not); 118 have at least one same-ID 2×2 block in each of four possible alignment phases (8 do not). For Bihar-centered chips, the corresponding counts are 18/24 and 21/24. Median label-raster area of non-edge sampled fields is 2,900 m² overall and 2,350 m² for Bihar-centered chips. These are counts of rasterized cells, not surveyed polygon areas or the number of independent physical observations. Neighbor support is a conservative geometric indicator only; sensor effective resolution, georegistration, mixed pixels, cloud/QA and adjacency still matter. No repeated field ID happened to fall in multiple selected chips, but the published dataset explicitly allows that elsewhere. Sample selection is not area- or population-weighted; it is not representative of Bihar farms or a substitute for the earlier independent 280-polygon geometry audit.

## A second real trap: the images look usable, but radiometry is not established

All nine inspected imagery assets are uint8 with default scale 1, offset 0, nodata 0, only AREA_OR_POINT dataset tag and no band tags. These metadata do not establish true surface reflectance, acquisition/revision dates, or the source composite method's per-pixel QA. The SWIR B11 files show a 10 m *output grid*, while [ESA product specifications](https://sentiwiki.copernicus.eu/web/s2-products) and [MSI band specifications](https://sentiwiki.copernicus.eu/web/s2-mission) distinguish 10 m native red/NIR from 20 m native B11. Do not treat resampled SWIR as four independent high-resolution observations.

A display-like 8-bit composite may be suitable for a particular supervised classification experiment. It is not automatically a calibrated analytical raster. We did not calculate NDVI/MNDWI/NDMI from these byte values; default scale/offset metadata is not proof that a ratio gives true reflectance. Exact scene IDs, processing version, acquisition chronology, calibration and field observation timestamps were not found in the retrieved sample files. This release cannot serve as strict-as-of time series or validated change maps.

**Architecture implication:** give each evidence receipt a separately validated radiometric_status (calibrated_reflectance, visualization_only, unknown), native versus output grid support, acquisition/composite interval, QA and label-mask semantics. Admit these survey maps as crop_context_reference; deny the sampled composite bands to physical index tools until provenance and calibration are demonstrated. Do not fix by applying the -1000 offset without evidence: that offset belongs to specific Sentinel-2 product tiers, not arbitrary converted training composites.

## Baseline and split feasibility (no model evaluated)

For a later retrospective crop-context experiment, predeclare entire Bihar spatial clusters as a geography holdout, develop on remaining states, keep every shared field ID and neighboring chip group together. Existing split is only for crop types, and released competition test crop labels are not provided. In the small sample, Bihar-centered holdout would contain 24 IDs, including 3 wheat, while the other states contain 115. Maize and potato occur only in the Bihar-centered sample; those classes thus have no examples in this proposed development cohort. Counts demonstrate infeasibility of a meaningful full-class transfer benchmark from 28 chips; neither a random-pixel split nor majority-class test score would fix that. The full labelled training archive could support a larger crop classification study on geography groups, but another dated acquisition/label campaign is needed to establish new-season transfer. No scores, training, or API model calls. For the pilot, prefer user-confirmed crop plus deterministic calibrated observations. See [final decision memo](cloudy-scientific-pilot-decision-dec24.md).

### Sources and attribution

Radiant Earth Foundation and IDinsight, AgriFieldNet Competition Dataset v1.0 (2022), DOI 10.34911/rdnt.wu92p1, CC BY 4.0. geoBoundaries IND ADM1 gbOpen, CC BY 2.5 IN (the 2011 boundary is used only to group sample chip centers). Links above identify the source and licence; all reported sample counts and geometry tests are our own audit. No publisher raw data is republished.
