# Cloudy / Earth-in production research — December 22–23, 2026

This is the consolidated engineering and scientific research snapshot. It is not a release, production deployment or prediction certification. Original application code, CI and runtime configuration are untouched.

## Read in this order

1. [Production research report (PDF, 34 pages)](production-research-report.pdf) · [editable report and appendix (Markdown)](production-research-report.md).
2. [Architecture v2 specification](architecture-v2.md) · [diagram](architecture-v2.svg). Persistent personal agent, ADK coordinator and specialist, durable jobs and sessions, typed tool discovery, evidence and claim validation.
3. [106-record capability catalog design](capability-catalog-design.json). Includes currently limited, planned, reference-only and discovery entries. It is not 106 operational API tools.
4. [Scientific validation plan](scientific-validation-plan-v1.md). Ground truth, leakage-safe evaluation, target-specific baselines, ablations, scale strategy; [CIMMYT wheat schema audit](dataset-audits/cimmyt-schema-audit.json) and [vineyard schema audit](dataset-audits/vineyard-schema-audit.json) from publisher originals. Raw field records and private locations are not included.
5. [Fractional-pixel review](fractional-pixel-review.md). 66 offline geometry/mixed-signal cases; fractional area correct, no guarantee of clean spectral support.

6. [Historical Bihar field-support benchmark](field-support/README.md). 280 actual historical Bihar polygons (10 Purnia district; none within pilot bbox), native-grid sensitivity and documented local trial lead. Geometry only, not reportability or diagnosis.

7. [Ground reference / archive qualification](cloudy-label-qualification-dec23.md). Bihar trial/survey permissions, Bushland maize physical-label access and actual STAC date counts, predeclared retrospective split. No model scores.

8. [Production execution roadmap](cloudy-production-roadmap.md). Engineering and scientific work tracks, dependencies, acceptance criteria, staged rollout and first implementation ticket.

9. [Kosi River Basin measured ground-reference audit](cloudy-kosi-ground-reference-dec23.md). Actual 54 near-surface soil measurements and same-date STAC footprint checks; radar spacing and resolution caveat; no independent model validation.

10. [Berambadi two-axis validation audit (Dec 24)](cloudy-berambadi-split-audit-dec24.md). Published measured-soil-moisture panel and weather/date leakage finding; synthetic split negative control; raw dataset access still blocked.

11. [AgriFieldNet ground-reference audit (Dec 24)](cloudy-agrifield-reference-dec24.md). 65 real public rasters, 139 field IDs, sparse unknown labels and uncertain image radiometry; crop-context/geometry only.

12. [Scientific pilot decision memo (Dec 24)](cloudy-scientific-pilot-decision-dec24.md). Observation-only first scope after engineering gates; no-go for predictive crop stress, explicit label manifest and next validation steps.

## Reproducible evidence packs

| Pack | Actual scope |
|---|---|
| [Architecture offline proof](proofs/cloudy-architecture-offline-proof.zip) | Actual pinned ADK/FastAPI with scripted model and frozen data, negative controls, historical eligibility, schema/dispatch and memory checks |
| [Spatial readiness proof](proofs/cloudy-spatial-readiness-proof.zip) | Original geometry and tile seam failures with synthetic/mock inputs; reducer metadata loss |
| [Weather timing proof](proofs/cloudy-weather-timing-proof.zip) | Interval/day grouping, wrong-location/stale response and missing precip cases |
| [Claim publication proof](proofs/cloudy-claim-publication-proof.zip) | False scripted statement admitted alongside authentic frozen receipt, isolated reference renderer |
| [Fractional pixel proof](proofs/cloudy-fractional-pixel-proof.zip) | exactextract 0.3.0, independent geometric oracle, aligned QA mask, repeat and lint; synthetic, not a field trial |
| [Label and archive qualification proof](proofs/cloudy-label-qualification-proof.zip) | Actual public STAC catalog pages, dataset permissions audit, consistency checks; no crop diagnosis or image pixels |
| [Kosi ground-reference proof](proofs/cloudy-kosi-ground-reference-proof.zip) | Public paper table extraction, six actual STAC searches, grouped split feasibility and radar metadata validation; no raw labels or model fit |
| [Berambadi split proof](proofs/cloudy-berambadi-split-proof.zip) | Published source metadata and synthetic date-lookup shortcut, verified joint split isolation; no field labels downloaded or model validation |
| [AgriFieldNet proof](proofs/cloudy-agrifield-proof.zip) | Actual public label and spectral metadata checks, aggregate crop/field support, four test cases, full source hashes; no predictive scores |
| [Live integration proof](proofs/cloudy-live-integration-proof.zip) | One staged Purnea real Helium/ADK/Earth-in/MNDWI report, 94.334 seconds; not production availability or load |
| [Model services proof, public copy](proofs/cloudy-model-services-live-proof-public.zip) | MNDWI/SEN2SRLite/Prithvi staged service metrics; one deployment-only queue identifier redacted |

Extract proofs into a **separate experiment directory**, not the application source tree. The ZIPs retain original scripts, data fixtures and outputs; use each README and the stated versions. For the architecture discovery test, also make the catalog JSON available at the filename/location described in its README. Do not execute the live proof scripts automatically; those may require configured keys or private test services. Never commit credentials. Public benchmark summaries are not ground truth for an individual farm.

## Decisions from the review

- Freeze the production architecture before implementation. Keep existing scientific services, not new model training for its own sake.
- Start with a small set of verified capabilities; keep the full searchable catalog. Give cloud, water, soil, crop and advisory observations correct temporal and spatial support.
- Consider fractional coverage as a candidate implementation, with native pixel suitability and field validation. No universal 4–8 pixel guarantee. EXIF does not prove photo authenticity.
- Explore official IMD district advisories through a qualified adapter. Separate long-running child tasks from interactive worker capacity; cache immutable public source blocks without shared private AOI derivatives.
- Enforce numeric and semantic publication constraints, not a keyword-only guard.
- Current scientific validation: local wheat yield dataset has coarse coordinates, no direct plant-water labels; measured physiology dataset has genuine labels but is one vineyard and later processing revisions. No validated prospective drought risk claim.
- Further experiments and implementation remain pending; do not merge or deploy assumptions.

[SHA256 checksums](SHA256SUMS) for this snapshot.

## Production specification v1 (December 24)

[Complete PRD, system design, contracts, API, science, UX, security, acceptance gates, Ban/Proof/Check, test receipts and engineering handoff](../production-spec-v1/00-README.md). Test-only; actual source baseline and deliberate mutations, real local Postgres contract probes, selected NOCA upstream fixture tests. No application code or deployment changes.
