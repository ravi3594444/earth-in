# Native pixel support on historical Bihar field polygons (23 December 2026)

**Geometry-only test, not a drought or crop diagnosis.** This follows the synthetic fractional-overlap test. No live scene QA, accuracy labels, or farmer records are used. Source mirror contains 10,013 valid, unique-ID historical polygons (determination date 2016-09-30), versus the approximately 10,000 described in the original publication. The original Zenodo API was 403; the publisher-documented converted public GeoParquet works. The mirror cannot be asserted byte-identical to the original archive.

- Source: Wang, Waldner & Lobell (2022), [10,000 Crop Field Boundaries across India](https://doi.org/10.5281/zenodo.7315090); [paper](https://www.mdpi.com/2072-4292/14/22/5738); [Kerner Lab converted dataset, CC BY 4.0](https://source.coop/kerner-lab/fields-of-the-world-india), [data file](https://data.source.coop/kerner-lab/fields-of-the-world-india/boundaries_india_2016.parquet). Annotation is historical image interpretation, and smallest/ambiguous fields may be underrepresented. Do not treat it as a current cadastral survey or probability sample.
- Spatial filters: geoBoundaries gbOpen IND ADM1/ADM2 simplified geometry revisions snapshot `1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc`, [Bihar state boundary](https://www.geoboundaries.org/api/current/gbOpen/IND/ADM1/) (CC BY 2.5 India), [Purnia district boundary](https://www.geoboundaries.org/api/current/gbOpen/IND/ADM2/) (ODbL 1.0). Exact input hashes in JSON; no boundary dataset redistributed. 280 Bihar fields fully inside simplified state boundary, 10 inside Purnia district, **zero** intersect Purnea pilot bbox `[87.46168,25.75880,87.48142,25.77666]`. Purnia is a tiny subset of Bihar, not a separate or representative cohort.
- Each polygon is projected to its centroid's UTM zone; intersections and full cells calculated with Shapely on commensurate 10 m and 20 m grids, using multiples of native grid size. Grid translation sensitivity uses 16 hypothetical shifts of 0, 0.25, 0.5, 0.75 pixel in each axis. 1.5 m erosion is illustrative only, not a validated uncertainty/no-mixing margin. Each intersection sum checked against exact projected polygon area; no raster or scene data. Real Sentinel tile grids, projection near zone boundaries, point-spread effects, masks and historical boundary changes must be verified separately.

## Results

| Cohort | Native size | >=1 complete cell, standard | >=3 complete cells, standard | >=3 at every tested phase | >=3 standard with 1.5m inset |
|---|---:|---:|---:|---:|---:|
| Bihar (280) | 10m | 241 | 154 | 125 | 124 |
| Bihar (280) | 20m | 55 | 15 | 7 | 8 |
| Purnia (10) | 10m | 10 | 7 | 6 | 7 |
| Purnia (10) | 20m | 4 | 1 | 0 | 0 |

Bihar median projected field area 963.68 m² (149 under 1000). At 20 m, 109 fields have enough area for 3 cells, but only 15 actually contain three cells on this grid; 163 contain zero fully contained cells at **every** one of 16 phases. For 10 m, 15 have no fully contained cell at any tested phase. For Bihar, the median proportion of parcel area covered by entirely contained standard-grid cells is 33.2% at 10 m and zero at 20 m. All counts are geometric eligibility only: actual reportability has further QA and independent validation requirements. Never select grid translations to increase apparent support. The 3-cell gate is hypothetical, not a recommended hard threshold. A 2026 separate Bihar 8k-field study ([§2.2](https://doi.org/10.1016/j.srs.2026.100425)) reported 82.68% below 1000 m²; this mirror's 53.2% is a different sample, which reinforces why one cannot generalize the pass rate.

**Design consequence:** store native resolution, partial overlap and interior area/count independently per band; avoid treating partial-pixel precision as sensor resolution. Where field-level support fails, explain this and offer regional context and ask for ground observations. Never substitute an enhanced 2.5 m preview as independent measurements. Before selecting a gate, test date-matched real scene masks and independent measurements. The old 2016 polygons alone do not establish current field shape or historical physical water stress. No field-level forecast release yet.

## Local independent-label lead (not a data agreement)

Bihar Agricultural University's [2024 Q4 research bulletin, PDF page 4](https://bausabour.ac.in/album/File225_05_202501_41_00PIMG1.pdf#page=4) documents a rice–wheat conservation-tillage and irrigation experiment at IRS Madhepura, sown 24 December 2024. Rainfed and moisture-depletion/wilting-triggered regimes are described. This is a high-priority lead to ask for one anonymous block map and plot dimensions, treatments/replicates, dated actual irrigations/rain, measured moisture with method/depth, and dated observed wilting if recorded. Raw records, exact geometry, plot size, and availability remain unverified. Small research trials may be useful for photo/physiology evaluation but unresolved by Sentinel; first check contiguous treatment area. [IRS station description](https://bausabour.ac.in/research-units.aspx?units=5). KVK Jalalgarh/Purnea is an alternative lead for a prospective paired cohort. No outreach made or implied.

## Reproduce

Fetch the three public inputs using the URLs in the source notes and exact metadata snapshots below. Hashes must match `geometry-support.json`; otherwise create a new revision. Requires Python 3.12 and pinned dependencies in `requirements.txt`. Run `python geometry_support.py` twice and compare JSON. Outputs contain aggregate counts, not raw parcel coordinates.

```sh
curl -fL https://data.source.coop/kerner-lab/fields-of-the-world-india/boundaries_india_2016.parquet -o india.parquet
for level in ADM1 ADM2; do
  curl -fL "https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/IND/$level/geoBoundaries-IND-${level}_simplified.geojson" -o "$level.geojson"
done
python geometry_support.py
```
