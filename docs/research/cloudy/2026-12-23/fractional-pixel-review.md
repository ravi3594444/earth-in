# Cloudy fractional-pixel gate — offline evidence (23 Dec 2026)

**Recommendation: adopt fractional coverage as a candidate for native raster summaries, but never equate geometric overlap with field-scale spectral validity.** This does not patch Earth-in or certify a crop model.

## What was tested
- actual exactextract 0.3.0, with independent Shapely intersection area as an oracle, at explicit native 10m and 20m pixel grids;
- 64 same-area 0.25ha rectangle cases (4 shapes × 8 horizontal origins × 2 native scales), plus 2 irregular triangle cases;
- synthetic red/NIR endmembers with the same sum of reflectance, so the simple mixed-pixel NDVI construction has a known 0.20 parcel / 0.80 surrounding signal. A pixel is area-mixed between those values. Real imagery also has sensor response and spectral heterogeneity, which this fixture intentionally does not model;
- valid-area computation where a 20m QA mask is repeated on an aligned 10m reflectance raster; a fully masked array yields no measurement;
- re-ran the four earlier regression checks on the pinned actual original Earth-in/Cloudy functions; outputs match the earlier results byte-for-byte. The new benchmark comparison uses rasterio's center-selection on a bounded synthetic grid, not a claim of pixel-for-pixel equivalence of every production projection;
- Ruff clean; a second complete run matches the first for every numeric result except timings.

## Results
All 66 geometry cases match independent known polygon area within 0.001 m² in this fixture. Rectangles with true area 2500m² always return 2500m² rounded.

| Shape, grid | Center selected cells (8 alignments) | Complete native cells | Complete native cells inside 5m buffer | Fractional mean NDVI |
|---|---:|---:|---:|---:|
| 10×250m, 20m | 0–13 | 0 | 0 | 0.506–0.629 |
| 10×250m, 10m | 25 | 0 | 0 | 0.308–0.452 |
| 25×100m, 10m | 20–30 | 10–20 | 0–8 | 0.279–0.289 |
| 50×50m, 10m | 25 | 20 | 9 | 0.222–0.250 |

Truth in the fixture is 0.20 in all cases. With a 10×250m field at 20m resolution, center selection fails to find any pixels in 4/8 alignments; fractional weighting is geometrically correct for all eight but all its support is mixed. At 10m, even 25 center samples do not imply 25 unmixed measurements. With the 5×500m field, the center method misses 4/8 at 10m and 6/8 at 20m. In the 20m triangle mixed-signal case, truth 0.20, center mean 0.30 and fractional mean 0.26. Fractional weighting improves the triangle but is not a universal accuracy improvement; for example, the 10×250m 10m result can be *more* contaminated than center selection.

The aligned 20m QA mask scenario returns only 1500m² of the 2500m² as assessable (60%). Remaining 40% is unknown not zero. Mean of the valid synthetic pixels is 0.20; all invalid means no observation. These numbers do not imply 10m independent cloud-mask information. A 5m inward buffer is a sensitivity experiment, not validated geolocation uncertainty or a universal threshold.

Timing is illustrative CPU-only local in-memory work on 900 50m square AOIs and a 128×128 raster. The batched fractional method and a simple repeated full-grid center implementation are not optimized head-to-head equivalents; see results.json for measured medians. Do not extrapolate to remote COG/HF end-to-end performance.

## Recommended spatial admission contract

1. Validate polygon CRS, closed rings, topology, AOI version and precision; use normalized true area in an appropriate equal-area/metric CRS. Reject invalid or out-of-footprint geometries, handle holes/multipolygons and antimeridian explicitly. Cache public native source blocks by immutable revision; never share private clips.
2. Compute each valid native cell's area intersected by AOI, retaining fractional total area, valid area, cloud/no-data/water exclusion, native support and core-versus-edge support. Do not substitute finer resampling or upscaler output for observations. Keep reflectance grid vs QA grid distinct; map valid QA by actual alignment and conservatively handle misalignment and cloud edges. Calibrate red/NIR before calculating NDVI; define weighted NDVI as weighted per-cell NDVI, not NDVI of averaged reflectance, and distinguish both.
3. Assess the actual area, not just coverage percentage: native full cell count, partial/edge contributions, AOI shape/width, geolocation sensitivity across plausible displacements, clear-core counts, typical sensor footprint and clustered pixel support. Report nominal support only; do not claim statistically independent samples.
4. For reporting legitimate parcel estimates, set target-specific evidence requirements based on matched field data, not universal 4–8 pixel counts. An AOI with zero intact native support and strong synthetic edge bias must not be reported as reliable parcel health; downgrade to regional context or insufficient evidence, request location-matched farmer observations. A square with good full-cell support is a candidate for measurement, not proof of drought or crop disease.
5. Compare same-acquisition mosaics on common valid native supports before temporal changes. Recipe/geometry/quality differences must be versioned. Add regression fixtures for clouds, seams, holes, projection/antimeridian, and invalid topology before integration.
6. Phone photo gate: capture time asserted by user vs EXIF metadata present vs independently trusted device provenance must remain separate. EXIF alone is not verification, quality rejection cannot prove biological diagnosis. Evidence quality and farmer report confirmation precede model interpretation.

## Reproduce
Python 3.12; exactextract==0.3.0, shapely==2.1.2, numpy, rasterio. `python check.py` writes results.json (66 cases, summary and local timings); lint with `ruff check check.py`. All data are generated in memory; no credentials or network request needed. Reference library documentation: https://isciences.github.io/exactextract/operations.html and https://isciences.github.io/exactextract/index.html.

No production changes. This is an offline research addendum to the existing Cloudy v2 spatial-readiness proof and scientific-validation sprint. Real-world calibration across field sizes, shapes, crops, sensor acquisitions and independently measured outcomes is still needed.
