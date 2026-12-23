# Cloudy | From research to production
**Execution roadmap — 23 Dec 2026 | Proposed gates, not a release commitment**

**Decision:** Ship a narrow, trustworthy personal Earth assistant first. Preserve the 106-record discovery catalog and existing scientific services, but activate only verified operations. Separate scientific inference from conversation so a new model, weather source or raster method can be upgraded without rebuilding the app. Do not make drought-risk predictions simply because we have many sources.

## 1. Where we stand now
| Layer | Verified | Still missing |
|---|---|---|
| Data | Staged Purnea NDVI .313347 at 100% usable coverage; optical water candidates 8/9,690; weather returned; soil only 21/63 cells mapped before coverage fix | Global arbitrary-polygon calls, source-specific health, exact revision admission, real field QA |
| ML services | MNDWI, SEN2SRLite, Prithvi service calls worked in staging; limited comparative flood benchmark | Independent validation, native-grid support; preview enhancement never numerical input |
| Agent | One real Helium→ADK→Earth-in experiment, 94.3s total | Normal chat path, durable state, typed operations, selective evidence, claim checks, separate workers |
| Scientific research | 66 synthetic fractional geometry cases; 280 historical Bihar fields evaluated; 154/280 had >=3 full 10m cells, only 15/280 at 20m on standard grid | Precise field labels; suitability calibration; held-out site/season performance |
| App | React frontend and Python backend pilot; existing live deployment is separate from design | Auth/ownership, reconnectable SSE, offline recovery, stable load and cost, mobile accessibility |

The reproducible tests established that ordinary chat can fail with 503, a different paper query can inherit the first query's answer, historical results can contain the wrong area/future evidence, and incorrect numeric claims can pass despite a valid citation. Fix those before expanding the feature surface. See [architecture review](architecture-v2.md), [field support](field-support/README.md), [label report](cloudy-label-qualification-dec23.md), [scientific plan](scientific-validation-plan-v1.md).

## 2. End-state picture

```text
Farmer phone/web  →  Vercel UI (map, chat, subchats, activity)
      ↑                           │ short authenticated commands
      │ SSE after last_seq        ▼
      └────────── FastAPI control plane ─── PostgreSQL (durable state)
                            │              + private artifact storage
                     durable job queue
                    /        |         \
         interactive     research       scheduled wakes
                     Google ADK + Helium
                    /                  \
          Earth-in typed tools        DeepSeek task worker
          selective catalog           public research/browser
                    \                  /
                    evidence admission → scientific methods
                                  ↓
                         evidence ledger / IDs
                                  ↓
                      Helium structured synthesis
                                  ↓
                        claim publication gate
                                  ↓
                      save result + events → app
```

One user, one agent identity; each named conversation has its own ADK session, with only authorized shared personal/farm memory. The model is invoked on events, not perpetually. HF deer/deerflow/agent11 remain useful test infrastructure. For production, persistent Postgres and private object storage must survive container restart; HF free CPU workers are not assumed always available. A reliable container host becomes a separate capacity decision. No need for Kafka, a second agent framework, or a dedicated vector DB at this scale.

## 3. Implementation order (dependency-driven, no calendar promise)

**Track A — engineering reliability; Track B — scientific qualification.** Run them in parallel against frozen fixtures and authorized field data. Tracks converge at a closed observation pilot. Responsibility labels describe roles, not hired people.

| Work package | Deliverable / implementation | Acceptance gate (proposed) | Dependencies |
|---|---|---|---|
| P0. Freeze baseline (engineering) | Pin main and chosen staging branches; inventory existing working adapters; separate config/secret handling; create integration branch and CI | Build, lint, test and artifact verification reproducible; each of the four demonstrated defects has a failing regression test before fix; no secret values in logs/artifacts | existing repo |
| P1. Durable chat (backend) | Auth-derived tenant and user identities; ADK DatabaseSessionService; conversation/run/event tables, external object storage; ordinary chat vs research; idempotent 202 submit; fenced worker leases, cancellation, retries, checkpoints; SSE resume | 100 repeated submit/reconnect cases: no duplicate user-visible results; kill worker at each boundary and recover; 0 cross-tenant accesses incl. artifact and SSE; greeting runs zero satellite calls | P0 |
| P2. Evidence-first tools (data + agent) | Stable 13 tool schemas per architecture; discover catalog, describe typed operation, execute narrow operation, read receipt; first six operations: area resolution, optical vegetation, radar/water, weather current/forecast/history, soil, paper discovery+fetch as sub-operation. Keep public-source cache scoped by revision/window/parameters; private derivatives isolated | wrong area, post-cutoff revision, no license, malformed unit, stale weather, partial coverage, cache collision all refused or labeled unknown; records distinguish detection vs confirmed event; all numeric published claims exactly match receipts within declared rounding | P0/P1 |
| P3. Personal agent (agent + UI) | Helium lead, bounded DeepSeek specialist, real progress events, follow-up scheduling, user-confirmed logs, edit/delete memory; no-browser default when APIs answer | four normal conversations including subchat retain owned context; heterogeneous queries route without forced NDVI; faulted provider shows honest partial/failed status; no busy-loop or unconstrained delegation; browser content cannot grant tools/permissions | P1/P2 |
| S1. Spatial/time suitability (science) | Native-grid fractional overlap, mixed/edge/core support, cloud/snow/nodata, mosaic seam checks, calibrated DN, harmonization and source availability; local-day weather bucket logic | reproduce published 66 geometry cases; audit 280 historical polygons for support (not a universal threshold); independent raster/mask reference checks; unsupported narrow fields abstain; time-zone and cutoff fixtures pass | P0 |
| S2. Measured-label qualification (science) | First target: measured **current water status**, not future drought. Obtain licensed, spatially precise dated observations paired with exact sensor support/crop and field boundary; pre-register split and exclusions; baseline then one feature addition | independent sites/seasons held out; report MAE/RMSE/bias, errors by crop/size and coverage/abstention; no data leakage; no performance claim from single-site retrospective labels. If adequate labels unavailable, observation-only pilot remains the allowed scope | S1, permission/access |
| P4. Closed observation pilot (product + QA) | One restricted user group, map drawing, real chat/research and evidence cards, source dated/units/coverage, monitoring and correction; crop/pest/irrigation logs user-supplied | 30 curated conversations (routine, ambiguity, cloud, wrong region, stale, no data, photo, restart), 100% critical numeric/source assertions, zero severe leakage/authorization failures; pilot reviewers confirm text explains limitations; reports persist offline | P1–P3, S1 |
| P5. Operational readiness (infra + QA) | Measure queue load, retries, cost, backups and recovery; private service authentication, quotas and alerts; define supported crops/geographies/requests; rollback plan | staging test at proposed 10 active users/2 simultaneous heavy jobs, p95 command acknowledgment <1s (not report completion), first real status event <2s after accepted work when warm; report p50/p95 and dollars/job from real measurements; no OOM; restore drill succeeds; 0 critical security issues | P4 |
| P6. Controlled release | feature flags, approved staging→production promotion; limited pilot cohort; measure usage, error rate, latency, coverage and costs; wider audience only after measured capacity | owner approves release; rollback rehearsal; monitor error/security budget; prediction features separately gated by S2 and independent prospective evaluation | P5; S2 only for predictions |

**P0–P4 are the next build sequence.** Start with a clean staging baseline, not the already-running production app. A proposed observational pilot does not require proving a future drought model. Any statement that an individual parcel is stressed or a specific treatment is needed must be qualified separately; no automatic fertilizer/pesticide recommendations based only on remote sensing.

## 4. Request lifecycle and failure behavior

1. Authenticate, validate area ID/version and intent. Create message, run and first event atomically; return 202 + run ID. Ordinary conversational reply does not require a satellite job.
2. Use the ADK runner with a persistent scoped session; choose an operation from the registry. Check provider permissions, purpose, area/time, cost budget, and rate limits before calls. A specialist receives a bounded question and relevant refs, not the entire chat or private keys.
3. Scientific worker returns immutable versioned receipts plus artifacts. For unavailable or unsuitable data, return typed missing/partial status, never fabricate zeros. Historical receipts have acquisition, publication/processing, issue/valid times; admissibility must be demonstrated for the exact revision.
4. Calculate aggregate and uncertainty with explicit native support. Forecasts originate from weather providers, not LLM. Optical water is a candidate, not a flood event. Upgraded images are visual only.
5. Helium proposes structured claims that reference evidence IDs. Server validates units/value/area/time/claim type, distinguishes observation, hypothesis and forecast, and refuses unsupported conclusions. Render factual values from receipts rather than free-form numerical text. Retain evidence of the exact published report.
6. Commit message + event, then deliver SSE. On disconnect the app resumes after the last event ID; on worker crash the durable lease and checkpoint allow safe retry; user can cancel. Never represent raw private reasoning as progress. Spend is reserved before provider work and reconciled after. External calls are at-least-once unless provider idempotency is available; uncertain state is reconciled rather than blindly retried.

## 5. First release scope and explicit no-go
**Go, after gates:** normal chat; selected area and dated vegetation/water/weather observations with coverage; evidence-linked summaries; user logs; on-demand research and permission-aware monitoring, initially limited to approved pilot users and areas. Needs an actual end-to-end staging replay on a mobile device and two test identities.

**No-go, until independently validated:** crop-specific causal diagnoses, 14/21-day predictions, confirmed new flooding from MNDWI alone, treating 2.5m enhanced previews as measurements, precise small-field inference without clean support, lender/EUDR compliance certification, automated input prescriptions. Do not open broad registration or claim unlimited usage on free servers.

## 6. Initial implementation ticket
Create a clean staging integration branch and make ordinary chat and long research separate tasks. Add explicit run/event schema, DB-backed ADK sessions, POST message with idempotency key, cancel and SSE catch-up. Reproduce existing ordinary-chat 503, duplicate submit, restart and authorization failures before patching. Use the pinned SDK database extra and compatible async driver; pin migrations and prove two-tenant isolation against real PostgreSQL. Keep provider calls scripted in CI and run a small separately budgeted live test only in approved staging. No main merge, production deploy, new paid infrastructure or buyer outreach from this plan alone.

## 7. Reference contracts
- [ADK session service](https://adk.dev/sessions/session/index): persistent session support; app-level run and evidence ledger still required.
- [PostgreSQL SELECT](https://www.postgresql.org/docs/current/sql-select.html): SKIP LOCKED for queue selection; use a durable lease and fence, not a long transaction around a network call.
- [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): test using actual non-owner runtime role; RLS is defense in depth.
- [MDN SSE](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events): event IDs and reconnect semantics; persist event sequence and authorize reconnects.

The 4-hour validation cadence continues independently. Any future label evidence changes the scientific release gate, not the UI or chat architecture. All dates and thresholds here are proposed planning criteria except explicitly reported experiments. Do not conflate staged results with production readiness.
