# Cloudy scientific validation — Berambadi and two-axis leakage
**24 December 2026, IST** · research only · follow-up to the Kosi field support audit.

## Decision

Add a **joint spatial and chronological holdout** as a mandatory release test for any newly fitted field-level scientific estimator. A held-out field is not independent if the same weather observation, acquisition event, regional conditions or date-specific target information appears in training. This is particularly relevant to Cloudy's plan to combine radar, weather, crop and soil evidence. Adding weather is scientifically reasonable; it must prove incremental value on unseen periods instead of being credited for recognizing shared dates.

Observation-only pilot remains the first viable target after platform/quality gates. Do not enable a shallow soil-moisture estimator, current crop-water-stress diagnosis, irrigation timing prescription or prospective drought prediction as a validated product feature from these findings.

## Evidence actually obtained

Two independent repository metadata routes and the full peer-reviewed paper were successfully retrieved. The dataset archives were **not** accessible to this environment; no raw label rows, coordinates, field outlines or feature values were obtained. No attempted circumvention.

| Source | Label and coverage | Access / qualification |
|---|---|---|
| [Rao et al., Berambadi V2](https://doi.org/10.17632/3s653996jf.2) | Publisher describes 677 matched near-surface (0–5 cm) Hydra Probe/SAR records, five soil textures, C- and L-band, LAI and land-cover context. | Mendeley public metadata HTTP 200. V1 is CC BY 4.0; V2 lists MIT. Publisher file hash and exact size in manifest. V2 file download HTTP 403. No raw values verified. |
| [Rao, expanded panel and code](https://doi.org/10.5281/zenodo.22089705) | Publisher DataCite record lists 827 complete observations, 68 plot IDs, 22 dates, weather and HH/HV; measured VWC in vol. %. The associated paper places them in Karnataka, 2018–2023. | CC BY 4.0; metadata HTTP 200; Zenodo API HTTP 403. Plot coordinates and crop labels are described, not inspected; no verified plot polygon, location precision, farm independence, exact sensor per scene, timestamps or native support. |
| [Rao, Nordic Machine Intelligence paper](https://doi.org/10.5617/nmi.13381) | Same 827-observation panel. Full 445,573-byte PDF downloaded HTTP 200 and inspected. | Actual published evaluation; not our rerun. The data overlap the 677-observation study, so do not count as an independent external cohort. |
| [SMAPVEX16 Manitoba](https://registry.opendata.aws/nasa-smapvex16-manitoba/) | Actual soil probe/core, station, crop/LAI, soils, roughness and weather measurements (2016). | CC BY 4.0, but Earthdata authenticated access and temporary S3 credentials required. Not downloaded or requested. Could serve as method-transfer research, not an Indian validation cohort. |
| [Berambadi hydrothermal decade](https://doi.org/10.1038/s41597-026-08681-3) | 15-minute in situ measurements across 2016–2025, at 5/50 cm and later 15 cm depths. | [Publisher's dataset](https://zenodo.org/records/22115379) is an interesting temporal reference. One monitored station is not many farms. Point depth differs from area-averaged 0–5 cm label. Metadata/paper only; no label download in this pass. |

The source manifest records hashes, dates and access statuses without publishing individual farm data. Mendeley data file is 123,431 bytes per publisher; the received error body was rejected, not opened as valid XLSX. Do not mistake licence permission for successful access. Publication in 2026 does not establish the precise time each historical input became available.

## Published finding: extra context can inflate apparent skill

From the paper's Tables 5 and 7 (Random Forest, target is near-surface soil moisture measured in vol. %, not plant physiology):

- Hold out plots, while allowing the same sampling dates: mean across five texture classes R² changes from 0.269 (radar only) to 0.608 (radar + atmospheric variables).
- Hold out dates instead: pooled R² changes from 0.267 to 0.117 after adding those variables. Mean class-level incremental skill is negative (-0.086 R²).
- Loamy sand has only seven distinct observation dates; estimates for this subgroup are especially uncertain.
- The shared daily weather features can act as a date fingerprint. This illustrates a concrete failure mode, not a universal conclusion that weather is harmful. Plot/date CV separately is not proof of generalization to a new farm at a new time.

The paper explicitly says that its published analysis did not jointly split plot and date because of small test sets. The DataCite deposited-code description mentions a two-axis check in a supplementary script; the inaccessible archive prevents checking whether it actually runs or what result it gives. We make no claim about its score. Paper results are the authors' results and must not be sold as Cloudy's.

## Independent synthetic negative control (actual executable test)

Before running, fixed: 68 synthetic plot IDs x 22 ordered dates; a fixed hash selects 14 holdout plots; the last seven dates are reserved; training uses the remaining 54 plots and 15 dates. A synthetic date effect plus plot noise creates a panel where memorizing the date can produce artificially high scores. A date-lookup baseline uses **training labels only** and falls back to the development mean for unknown dates. No actual crop or weather signal; no learned scientific model.

| Evaluation | Test rows | Shared plots/dates | Shortcut R² | MAE (synthetic percentage points) |
|---|---:|---:|---:|---:|
| New plots, known dates | 210 | 0 / 15 | 0.963199 | 0.990786 |
| Known plots, new dates | 378 | 54 / 0 | -0.547056 | 9.352240 |
| New plots, new dates | 98 | 0 / 0 | -0.542417 | 9.462894 |

The final held-out cell is worse than the optimistic plot-only test; its shortcut is exactly the development-mean baseline because no date is known. The split assertions passed and independent repeated run generated byte-identical JSON. This test is deliberately constructed to expose the metric trap, not to reproduce the Berambadi field result or quantify our product accuracy.

## Preregistered next real-data experiment (not yet run)

1. Get the actual versioned archive through authorized publisher access; verify file hashes, licence, unit conversion, target depth, plot identities, geometry/precision, scene IDs, polarization, calibration, footprint and timestamps. Do not combine C-band VV/VH and L-band HH/HV as interchangeable values. Do not substitute a raster's nominal pixel spacing for effective independent support. Keep input sources/label stores separate.
2. Freeze row eligibility based on geometry, acquisition matching, missingness and label reliability before modeling. Allow retrospective paired estimation only until exact vintage availability is proved. Any duplicate plot/date needs predeclared aggregation or a finer documented measurement ID.
3. Choose the stable hash of the plot/independent spatial group ID with prefix 'cloudy-v1:' to select a 20% holdout, and reserve the final 30% of distinct acquisition dates (ceiling). Fit only on the intersection of development geography and earlier dates. Spatially adjacent plots belonging to the same farm or cluster must be grouped together, which may reduce group count. Inspect actual group/date counts without outcomes before freezing. If the joint held-out intersection or independent groups are too sparse, mark the estimate inconclusive; do not relax the holdout for a better score.
4. Keep the new-plot/known-date and known-plot/new-date cells as diagnostic-only tests; the joint new-group/new-date cell is the main transfer challenge. Hyperparameter fitting and feature selection must occur wholly in development with grouped inner splits. No future observations, weather reanalysis revision or realized irrigation totals may leak into prospective features.
5. Compare (a) training mean (b) regularized linear radar-only model (c) same with weather (d) eligible soil/crop covariates. Fit conversions, imputation and scaling only on development; compare same cases, then report total coverage. Report MAE/RMSE, bias in VWC percentage points, R², ablation and grouped uncertainty, with explicit group/date counts and acquisition/time support. Never use plot/date ID as outcome shortcut for production.
6. Require external region/season evaluation and prospective evidence before enabling field-level product claims. Karnataka's measured shallow moisture is not Bihar wheat ground truth, root-zone water availability, plant stress or an irrigation decision. A future local prospective cohort should log calibrated probe moisture by depth and date, precise field boundaries, crop/phenology, independent physiological or agronomic observations, irrigation and confounders. No farmer contact was made.

## Implementation acceptance criterion (future engineering ticket)

- Include a split-audit record: dataset/version, field and spatial-cluster ID, acquisition/time group, season, available-as-of receipt, label version and distinct sample key. Reject split overlap on the prohibited dimensions; include explicit counts for every cohort and exclusion.
- Run the negative control before any feature fusion benchmark; demonstrate that the evaluation cannot award the date-lookup shortcut credit for unseen times.
- Keep the observation-only product scope independent from research estimates; preserve the source catalogue and the current architecture. No production changes, training, paid API, contact, or merge in this research pass.

Reproduce the synthetic proof with Python 3.10+:
```sh
python split_check.py > actual.json
cmp actual.json synthetic-result.json
```

See the accompanying proof archive for the aggregate source manifest, executable script and result. Original publisher files are not redistributed.
