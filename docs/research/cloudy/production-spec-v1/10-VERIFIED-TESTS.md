# Pre-build test receipts — 24 December 2026
This is a test and specification pass, **not production implementation**. Exact main 0ca4fb75854a83be71e51b90be840ee2e2716593ed996a43c29479db54adddd6; pinned staged geo backend a650988e87928cfa768a55932b98046c249a2048d1889beeb00a3dbad093d6f5; applied UI-only changes from draft UX branch 651ecda0d5b632b0fcfb9c69971295c8f16caa02b3e19914b3ba38d685a6b994 in isolated candidate. No app source modifications beyond that existing staging diff, no commit of candidate. All mutations were performed on temporary copies and verified restored. No credential access, paid API calls, deployment or external outreach.

## Baseline execution
| Suite | Result | What it proves |
|---|---:|---|
| Earth-in root unittest | 24 passed | actual local calculation/adapter tests with synthetic/mock/provider fixtures |
| Cloudy backend pytest | 40 passed | actual pinned staged backend; fixture/model stand-in tests |
| Cloudy backend prior CI unittest | 38 passed | *misses two pytest-style soil coverage tests*. Replace discovery in new CI; passing unittest is insufficient |
| React/Node tests | 11 passed | client API, evidence, proxy and lint guard unit tests |
| Frontend ESLint / Vite | pass / build pass | existing UX branch compiles; dependency module-directive warnings, not production load proof |
| Python fatal lint E9/F63/F7/F82 | pass | critical syntax/undefined names |
| Python default full Ruff | FAIL: 177 violations | existing style/import debt: E701 122, E702 46, F401 5, E401 4. Track and clean deliberately; strict full lint for new/modified modules |
| New lint negative control | 3/3 expected | valid snippet accepted; invented undefined symbol F821 and syntax error rejected |
| 7 research proof replays | all exited 0 | actual candidate code still exhibits known defects, separate reference gates pass; not 7 production green checks |
| New independent threshold oracle | 1 passed | equality at NDVI .5 must count as green |
| Playwright desktop/mobile | BLOCKED (6 launch failures; not functional verdict) | missing playwright browser binary, system wrapper missing executable, official Chromium download HTTP403. Frontend e2e not run to assertion, must run in browser-capable CI |
| NVIDIA NOCA v0.0.2 | 24 tests +24 subtests passed | exact upstream commit 0807956d52a0da2664259973ceb5d1e9122dd00f, selected upstream Pydantic AI contract/ledger/execution persistence/tool schema tests using FunctionModel/mock controller; no real browser/model or OpenShell deployment verified |

Pinned Python 3.12.16, Node 24.24.0, google-adk 2.17.1, google-genai 3.12.0, sqlalchemy 2.1.10, asyncpg 0.31.0 (explicit dependency required; ADK db extra alone did not install asyncpg here), aiosqlite 0.22.1, PostgreSQL 18.6 temporary server, Ruff 0.15.6. Candidate backend libs retained. Separate NOCA venv, pydantic-ai-slim[openai,mcp] 2.54.0.
## Deliberately break code: actual proof
Each selected baseline passed, then one altered source in temporary copies was tested. 10/11 original targeted mutants killed by assertion. One survived. Independent boundary oracle added, same mutant now killed and restored original passed. Do not count this as 100% overall repo coverage.

| Mutation | Expected check | Result |
|---|---|---|
| Remove red offset from NDVI | numeric offset/masks | killed |
| Reverse available-by cutoff | contemporary and future evidence cases | killed |
| Disable cross-site origin check | cross-site request denied | killed |
| Disable selected-area guard | wrong farm/area rejected | killed |
| Replace live request with saved demo | unconfigured live must fail without sample | killed |
| Admit inconsistent modeled-soil coverage | both valid 33% and impossible 100% tested | killed |
| Replace unknown water cells -1 with 0 | unknown never dry | killed |
| Ignore sensor product type | incorrect L1C rejected | killed |
| Remove proxy access-code validation | unauthorized cannot reach backend | killed |
| Follow proxy redirects instead of reject | token sent only to expected fixed endpoint | killed |
| Exclude NDVI equal to green threshold | original area tests **survived** | test gap; independent oracle below corrected test strength |

Independent oracle: raw red=1000, NIR=3000, calibrated 0-offset, NDVI exactly (3000−1000)/(3000+1000)=0.5. A green threshold of 0.5 is inclusive, expected one green cell. Original function passes, strict > mutant returns zero and specific assertion fails. Test source saved; no production code changed. This implements owner-requested opposite-path + planted-bug proof. The other mutations are against deliberately isolated existing source, not attack attempts on deployed systems.

## Real DB reference contract/failure probes
Actual ADK DatabaseSessionService + SQLAlchemy/asyncpg on local isolated PostgreSQL 18.6. Unix socket was unavailable, supported local-only TCP with random ephemeral credentials succeeded; no live database. Two separate worker process turns returned count 1 then 2 and 4 then 8 persisted events; temp state did not persist. Three concurrent **independent** sessions each saved 1, four separate persisted sessions correct. SQLite comparison also passed; not a substitute for Postgres. Scripted model only (no provider signature test).

Deliberately raced same ADK session with two fresh processes retrieving same history then append: one commit; one StaleSessionError; persisted count and events 1. This is decisive reason to isolate background sessions and serialize main conversation writes; don't claim the SDK is globally corrupt, this test shows contention. No application writer implemented yet.

RLS reference SQL: tenant A reads [1], tenant B reads [2], absent scoped tenant reads [], forced RLS table owner reads [1]. Planted no-FORCE mutation allowed owner to read [1,2]. Planted session-scoped set_config(..., false) leaked previous tenant scope to next pooled read ([1]). Rollback/SET LOCAL and reset restored isolation. These verify actual Postgres semantics on synthetic tables, not Cloudy's missing production schema.

Queue reference SQL: 3 independent connections claim 20 jobs with SKIP LOCKED, exactly 20 unique; stale epoch update changed 0 rows and current epoch 1 row; planted missing fence let stale update change 1 row; duplicate request insert suppressed; committed event replay 1,2,3 in new connection. Queue and SSE app not implemented; this is small reference probe, not deployment/load test.

## Existing critical failures still reproducible
All seven previous proof scripts rerun, with actual current candidate imports where applicable (weather richer adapter from its pinned proof, not current root): wrong-area/future evidence admitted in earlier internal replay, paper cache returns first result for distinct query, ordinary greeting without evidence HTTP503, narrow strip support/mosaic/reducer loss, stale wrong-location weather and incorrect local day/missing rain, false scripted answer HTTP200 claims NDVI .900 and flood while receipt .313. Reference dispatch rejects five malformed/unauthorized calls, budget rejects repeat; isolated claim renderer 2 successes/9 failures; not installed in actual app. No scientific accuracy score.

## What remains before owner reviews a production implementation
- Live Helium/DeepSeek two-turn tool/schema and continuation test with authorized budget/key in environment (no configured test key accessible during this pass); no live model claim.
- Real Playwright UI with supported browser binary, no browser pass fabricated. NOCA actual controller and sandbox integration, benchmark latency/cost/policy and browser target isolation; selected upstream tests only.
- Implement new actual tenant schema, queue/fencing, SSE, typed claim/evidence/normal chat after full specification approval; cannot pass tests for missing product functionality now. Run true application concurrency, idempotency, load, restart/restore, auth and build/CI checks on staging before launch.
- Actual blind live model replays and prospective independent scientific data. Observation pilot after gates; no stress prediction or field-ready claim.
- Owner-approved Ban/Proof/Check rules and lint are in [quality rules](11-QUALITY-RULES.md), example [receipt](test-receipt.example.json), [test plan](08-TEST-PLAN.md) and [traceability](requirements-matrix.csv).
