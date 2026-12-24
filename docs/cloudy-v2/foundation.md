# Cloudy v2 foundation — implementation checkpoint (2026-12-24)
Owner approved a separate implementation branch and deferred the managed
database decision. This is actual application code and a first isolated
database migration, **not** a release or new end-user experience.
Reviewed product spec:
[Cloudy production spec v1](https://github.com/ravi3594444/earth-in/tree/docs/cloudy-research-dec23/docs/research/cloudy/production-spec-v1).
The reconciled baseline uses geospatial commit
`a650988e87928cfa768a55932b98046c249a2048d1889beeb00a3dbad093d6f5`
plus the unchanged UX-only diff of
`651ecda0d5b632b0fcfb9c69971295c8f16caa02b3e19914b3ba38d685a6b994`.
Main was `0ca4fb75854a83be71e51b90be840ee2e2716593ed996a43c29479db54adddd6` at start.

## Implemented
- SQL initial migration under `apps/cloudy/backend/migrations`: 20 private
  tables and one public source descriptor table. Independent ADK schema,
  FORCE RLS, composite tenant foreign keys, non-null tenant IDs, immutable
  area versions/evidence/claims/logs, per-run attempt epoch, idempotency keys,
  terminal-event uniqueness, and exact JSON identity checks. This lays out the
  state; it does not implement worker scheduling, retention, or all per-user ACLs.
- Actual Pydantic evidence admission and deterministic claims in
  `cloudy/foundation/evidence.py`. No model-generated numbers, scope or
  observation date. For usable NDVI and water candidate metrics, require
  calibrated native grid and coverage. Strict historical cutoff uses revision
  availability, not fetch date. Native field support requires qualified adapter
  proof; proof hash shape is checked here, physical verification is T3.
  The initial source/metric allowlist is intentionally narrower than the catalog.
- Transactional `cloudy/foundation/store.py`: server-only persistence of
  admitted receipt and canonical claim, validate scoped run/area version
  digest, refuse cancelled/non-running jobs, use savepoint for atomic inserts.
  Refuse migration owner/elevated identities and mixed ADK runtime role.
  Only an authenticated internal service may call this; no new public endpoint.
- Sentinel-2 NDVI: reject reserved saturation 65535 in either raw band; require
  nonnegative calibrated vegetation bands while retaining signed physical data
  (no clipping). Existing denominator >0 already kept dual-negative inputs
  out. The old code returned ±0.969482 for saturated vectors; positive regression
  keeps exact -1/+1 and inclusive .5 threshold. Product QA and metadata remain
  required; this is not validation of every provider raster format.
- CI: retain reviewed 24 root/40 backend node IDs plus new tests, run pytest
  not unittest-only, lint ratchet with SHA256 blob identities of the reconciled
  baseline debt, strict clean files, fatal lint, actual mutation checks, frontend
  lint/node/build/Playwright container pinned by verified digest, DB matrix
  PG16/17/18 (matrix not yet run). No CI deployment workflow added.

## Local verification (synthetic, isolated)
- Red before patch: 2 saturation oracle failures out of 11; nine passed.
- Root: **35 passed**; backend: **72 passed + 1 separately passed** on actual
  disposable PostgreSQL; frontend: **11 passed**, lint/build passed. Total
  119 distinct test cases; DB suite contains multiple real assertions.
  All seven Python mutation runs failed the targeted assertions, as required.
- Actual isolated PostgreSQL **18.6**: migration/schema audits, allow and deny
  writes, FK and malformed/absent tenant context, tenant separation on reused
  connection, duplicate request and terminal event constraints, immutable
  rows, server-only publication, rejection of mismatched/cancelled run, ADK
  actual 2.17.1 session with equal timestamps and state delta in its own schema,
  no public tables, and catalog checks for nullable tenant and bad DB trigger.
- Three DDL mutants killed in fresh databases: allow-all WITH CHECK admits
  cross-tenant insert (expected insufficient privilege), remove cross-tenant
  parent FK allows unauthorized reference (expected FK violation), remove
  FORCE RLS trips catalog audit. Original migration restored/unchanged.
- Browser E2E remains unverified locally: official Playwright Chromium
  binary download was HTTP 403. CI uses verified MCR image; no claim the
  container was run here. Live Helium/DeepSeek continuation not run in this
  implementation pass, no external inference charges.
- Existing lint debt reduced 177→160 (only affected existing Python file
  cleaned); strict new/changed files clean. No arbitrary suite skip accepted.

## Reproduce
From a clean checkout with Python 3.12 and Node 24:
```sh
python -m pip install -r requirements.txt -r apps/cloudy/backend/requirements.txt -r apps/cloudy/backend/requirements-test.txt
CLOUDY_API_ONLY=1 python tools/check_cloudy_quality.py
python tools/check_cloudy_mutations.py
python -m pytest -q test_*.py
(cd apps/cloudy/backend && CLOUDY_API_ONLY=1 python -m pytest -q)
# optional local isolated PostgreSQL, not required by deployed backend
python -m pip install embedded-postgres==18.6.0
python tools/run_disposable_pg.py
python tools/check_cloudy_db_mutations.py
(cd apps/cloudy && npm ci --ignore-scripts && npm run lint && npm test && npm run build)
```
For CI use a disposable PostgreSQL database named cloudy_test, with explicit
CLOUDY_DISPOSABLE_TEST_DSN. Test setup refuses an existing app or ADK schema.
Never point this test at an existing or production database. The embedded
runner creates a fresh localhost cluster with ephemeral credentials and
stops it automatically. To apply migration outside test requires owner
review and a dedicated migration identity; create distinct NOLOGIN
NOBYPASSRLS groups cloudy_app_runtime and cloudy_adk_runtime and separate
login principals. No managed database chosen, no migration applied remotely.
No triggers on ADK session tables; use ADK's own timestamps. Do not grant the
app principal ADK schema access. Audit query must return zero violations.

## Not completed
Do not claim full Ticket 1 or production ready: typed farm geometry/version
creation, source dispatch registry/import, complete memory/farm log schemas,
per-owner/type authorization and integration into actual public API still
need implementation. Existing `/api/cloudy/ask` remains pilot-only and still
requires NDVI for live response; canonical claim gate is not yet called by
that route. T2 must implement authenticated normal chat/queued messages,
serialize conversation writers, fenced workers, event replay, input/cancel,
ledger and provider continuation. T3 must qualify actual adapters and
replace the legacy route, wire UI and run real blind/scientific tests.
Do not enable prediction, field diagnosis, rain forecasts from the LLM,
or claim flood confirmation. No production merge or deployment approved.
