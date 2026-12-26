# Cloudy production readiness verdict — 25 December 2026
**Verdict: NO-GO to ship or migrate the live product. Conditional GO to implement the candidate in an isolated Codex branch once Ravi approves an ADR.**

The purpose is to evaluate a shared personal Earth assistant, not to prove that one model can answer some questions. The current source is not the proposed AgentOS/Pydantic architecture. GitHub check: main `0ca4fb75854a83be71e51b90be840ee2e2716593ed996a43c29479db54adddd6` and foundation `fe50dff985bc5b66fe1e369184397353272bc8ac7a1c41bfd2fc9d8a6b1c48bc` unchanged. Latest PR #3 is the older pilot draft; no new implementation PR or foundation push CI run. #4–8 open. No merge, deployment, database provisioning or production code changes.

## Evidence-backed architecture recommendation
Use Agno AgentOS as the leading outer-service candidate for API/authentication, run/session IDs, queues, run transport; one Pydantic AI executor per bounded run, with Pydantic v2 contracts in pure domain core. Keep ADK as a pinned control until owner-approved ADR. Do not nest an Agno model loop and Pydantic model loop for the same run. Reuse Earth-in scientific tools and worker services. An external adapter is necessary; the product owns the budget ledger, evidence and claim validation, operation receipts, policy, main/subchat memory scope, authorization at every side-effect and checkpoint. Do not claim these are all automatic framework features.

For one service replica, PostgreSQL durable jobs plus local live stream can be sufficient for a research pilot; multiple replicas using native Agno live stream/cancel require tested shared coordination (Redis/Valkey) or another deliberately designed mechanism. This is a measured conditional infrastructure choice, not approval to provision. Production Redis version, Postgres provider/version, auth integration, storage, backup and scaling policy remain decisions.

## Readiness matrix (test tiers must stay separate)
Updated 26 Dec 2026, 23:53 IST after real dated satellite source holdout and live model evaluation; release verdict unchanged.
| Gate | Evidence to date | Product release status |
|---|---|---|
| H01 + H04 limits and honest partial | Legacy HTTP code fails #4; actual candidate scripted parent/child: exact 4 admitted, cap3 preserved partial, cap1 failed with no evidence; mutation caught | RED: implement product and test actual API/UX |
| H02 aggregate child budget | Real candidate PostgreSQL crash test: cap5 across attempts incl uncertain; mutants 6 and 7 failed. Independent queued children across two actual workers: cap2 held; no-lock mutant admitted 3, restored pass. | RED: dynamic authorized child grants, real token/cost reservation, remote dispatch reconciliation and product path |
| H03 no-progress/dedup | Existing legacy returns 5 duplicate cards for one collection; #5 open. Candidate controlled loop/wrap tests pass/stop | RED: semantic fingerprint/immutable evidence tests with legitimate changes |
| H05 crash, cancel, wait, effect safety | Real queue recovered same run but default replayed tool twice (#7); stable unique DB effect guard passed mutation/restore; uncertain reservation persisted. Waiting logical root released A's worker: ordinary chat 0.24s while B child blocked; planted wait starved chat for 8.42s; restored 0.23s. Frozen worker reclaimed; original callback resumed, fenced DB-local dispatch and publication independently; each planted fence removal leaked an effect despite native green. | RED: actual durable wake/outbox, checkpoint multi-crash/uncertain reconciliation, external idempotency/reconcile and product gate integration |
| H06 ordered progress and replay | Real 2 separate workers + shared Redis/Postgres: all 4 content chunks ordered, foreign 404, authorized remote cancel and no later effects; after Redis expiry DB fallback indexes 2–5. Both config mutations failed. Redis SIGKILL during active run: native old cursor 1 replay after fresh restart HTTP200 returned zero content, only index2 despite COMPLETED. Scoped canonical PG snapshot preserved two active and all four final events; omitted-event mutation failed, restored passed. | RED: actual product journal, canonical reset detection and frontend; stale writes, slow clients, active cancellation intent and restart races (#8) |
| H07 isolation and memory | 48 local AgentOS calls included positive/negative tenant isolation and mutation; cross-tenant resume/cancel404; scoped native checkpoint restored 51 synthetic messages after SIGKILL, one completed effect, unknown hold preserved. Dropped history duplicated effect; removed scope guard leaked parent marker into child and foreign model despite native run read404. Both mutants red. | RED: production auth, RLS and child memory/farm/season write tests. No shared per-user server |
| Model + evidence | Real DeepSeek 16/16 synthetic, 34 requests/23,745 tokens; real dated Sentinel-2 public bbox challenge 5/5, 10 requests/6,573 tokens. Jan26 clear observation catalog-created Mar4 excluded for Jan28; wrong-bbox and fabricated-cloud mutations failed. Structured evidence only, not per-farm accuracy. | RED: product integration, independent diverse real source holdouts, actual Helium/DeepSeek delegation/fallback, uncited output fails closed |
| Scientific claims | Prior calibration, native-pixel support/coverage/hindsight/mixed-pixel tests; insufficient field-level ground truth for stress prediction | RED for predictive/agronomic/commercial claims. Observation-only pilot allowed only after support and evidence gates |
| Frontend + lifecycle | Existing prototype, not live candidate; ordinary chat, persistent subchats, job reconnect/cancel and real map/area versions not verified full path | RED |
| Security/ops/capacity | Disposable PG18.6, old local Redis 6.2.14 binary used only for tests; pinned components; no deployment target load, backup/restore, credential/quota, DB16/17, CI proof | RED |
| Production ownership/ADR | Ravi conditional trial, Codex owns implementation. No migration/merge/real service changes approved | RED |

**Evidence is strong enough to stop repeating the same fixture smoke tests.** No percentage of production readiness is meaningful when mandatory gates fail; green research gates only qualify the candidate for further engineering.

## Exact Codex handoff sequence, not implementation
1. Resolve #4, #5, #6, #7, #8 in an isolated feature branch. Review D01–D21 and choose a single runtime ADR (candidate vs ADK control, rollback path). Update existing AGENTS/PRD/SPECS/HANDOFF to reference versioned runtime and proof.
2. Establish authenticated shared service, persistent main/subchat identity, migrations and least-privilege PostgreSQL role/RLS and scoped source registry. One durable run ID, one event journal, attempt generation. No global 210s Vercel proxy timeout. No per-user idle model loop.
3. Implement one persisted multi-dimensional budget and side-effect receipt ledger; pre-dispatch reservation, uncertain reconciliation, root/child allocation, stable idempotency keys, expired lease fencing. Provider retries only through budget gateway. Explicit terminal partial/no evidence.
4. Implement durable wait/child wake, evidence/claim gates before publication, bounded no-progress and distinct fresh-source handling. Persist safe progress and snapshots; connect SSE UI to actual backend; handle live reconnect and durable fallback, cancellation and stale attempts.
5. Against exact build and disposable DB, independent black-box tests with expected numerical/scoped evidence oracle, allowed + rejected path + planted mutant red + restored green. Include real process death, competing parallel workers, replay after cache loss, wrong tenant/farm/date, missing data, cancellation and SDK transport failures. Lint/types/migrations/browser tests; record pinned build ID and receipts; no fake model verification.
6. Qualification on agreed pilot hardware and managed DB: sequential & concurrency latency, queue fairness, memory/CPU, cost caps, quotas, recovery/backup/restore, TLS/auth, provider outage, security and operational drill. Only authorized test resources; no new funding/provisioning implicitly approved. 
7. Controlled observation-only pilot with real dated satellite receipts; no crop-stress/flood confirmation/prescription beyond scientific eligibility, no future report leakage. Commercial licensing and buyer corrections separate. Independent scientific validation and owner approval before wider product launch.

### Next important independent tests
Concurrent root race, waiting-root slot, stale-attempt DB-local fence and actual scoped transcript checkpoint proofs now archived; active Redis outage and canonical snapshot proof now archived; real dated evidence holdout now archived; next, durable cancellation intent and outage races if needed. Model test allowance D19 remains USD .50 total provider cap; current test 10 provider requests, 6,573 tokens, prior-rate estimate USD 0.000559–0.002627 (not billed charge). No more easy model smoke tests. Keep test-only isolated artifacts, no secrets/private farm records.

### Reproducible evidence
- [Legacy failures/H01–H07](HARNESS-FAULT-REVIEW-DEC24.md)
- [Runtime comparison and isolation](SHARED-AGENT-RUNTIMES-DEC24.md)
- [Bridge integration](AGNO-PYDANTIC-BRIDGE-DEC24.md)
- [Live DeepSeek fixture](AGNO-PYDANTIC-DEEPSEEK-LIVE-DEC24.md), [16-case evidence challenge](DEEPSEEK-EVIDENCE-CHALLENGE-DEC24.md)
- [Crash and replay guard](AGNO-PYDANTIC-QUEUE-CRASH-DEC24.md), [aggregate budget crash](AGNO-PYDANTIC-AGGREGATE-BUDGET-DEC25.md)
- [Concurrent independent queued children](AGNO-PYDANTIC-CONCURRENT-ROOT-DEC25.md), [worker slot while root waits](AGNO-PYDANTIC-WAITING-ROOT-DEC25.md)
- [Stale executor after true reclaim](AGNO-PYDANTIC-STALE-FENCE-DEC26.md), [native checkpoint recovery and scope](AGNO-PYDANTIC-SCOPED-CHECKPOINT-DEC26.md)
- [Two-replica SSE/cancel](AGNO-PYDANTIC-MULTI-REPLICA-DEC25.md), [durable SSE after buffer expiry](AGNO-PYDANTIC-DURABLE-SSE-DEC25.md), [active Redis interruption and canonical reset](AGNO-PYDANTIC-ACTIVE-REDIS-OUTAGE-DEC26.md)
- [Real dated-source holdout and live evidence gate](AGNO-PYDANTIC-REAL-DATED-HOLDOUT-DEC26.md)
- [Decision register](DECISIONS.md)

**No production GO until Codex provides an exact candidate build and all mandatory product/pilot gates are independently verified.**
