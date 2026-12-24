# Cloudy runtime reliability — harness design & evaluation
2026-12-24. Design addendum for Codex, not code or release proof.
Read [DECISIONS.md](DECISIONS.md), [architecture](02-ARCHITECTURE.md),
[data contracts](03-DATA-CONTRACTS.md), [API/SSE](04-API-EVENTS.md),
[acceptance](08-TEST-PLAN.md), [quality rules](11-QUALITY-RULES.md).
The product should feel simple even when the underlying task is complicated.

## 1. What we reuse and what we own
**Verified local current state:** exact implementation checkpoint
fe50dff985bc5b66fe1e369184397353272bc8ac7a1c41bfd2fc9d8a6b1c48bc.
Existing cli.py uses an in-memory runner, six model calls and a 210-second
deadline expressly tied to a 230-second Vercel proxy. It creates a fresh
session per call with a public-demo user. Pinned ADK 2.17.1 supports
RunConfig.max_llm_calls (observed default 500; explicit 4 accepted),
tool_thread_pool_config and custom_metadata. This is only interface inspection,
not a live model or runtime test. Existing TimeoutError partial report
and worker slot guards are useful but not durable. The former 210-second cap
must be removed as a *global research-lifetime policy*; keep bounded
individual operations and application-level budgets.

| Layer | Responsibility |
|---|---|
| Google ADK | LLM/tool loop, agent execution/callbacks, sessions/events. Use pinned supported features, prove live protocol continuation before enabling. |
| Pydantic | Strict versioned runtime/domain contracts: tool args, receipts, checkpoints, budget snapshots, claim shape. Reject invalid structure at boundary. |
| Cloudy runtime controller | Task lifecycle, app auth/tenant ACL, durable queue, leases, global multi-dimensional budget, scheduler fairness, tool dispatcher, progress/loop gate, retry/reconcile, checkpoint, validated outcome publication. |
| Earth-in | Data and deterministic computations with correct spatial/temporal provenance. |
| Optional specialist worker | DeepSeek and bounded browser later; NOCA design patterns worth borrowing. No alternate main runtime or second persistent task orchestrator initially. |

ADK limit is per invocation, not a durable cost/step limit across
independent restarted runs or nested runner sessions. Set a positive
per-invocation cap derived from remaining reservation. An outer persisted
budget prevents repeated attempts from resetting it. Do not assume built-in
ADK streaming or session history equals a durable user-visible task.

## 2. Full end-to-end lifecycle (normal and long work)
1. User message accepted and atomically stored with queue/run/event records.
   Identity from authenticated backend, not untrusted model/tool inputs.
   Response contains run/cursor quickly; don't hold proxy for report.
2. Context builder: consented relevant user profile/farm version/current
   season, confirmed recent messages, bounded retrieved evidence references.
   User message may be simple chat, observation, or research. Model may
   choose tools within policy, not fixed keyword routing. Ambiguous
   farm/crop: ask one useful question only if truly needed.
3. Worker locks queued run briefly, reserves attempt epoch/lease, releases
   DB transaction. Existing run-scoped checkpoint and immutable task policy
   loaded. Main chat writer serialized; research child session isolated.
4. ADK invocation may discover/query tool; dispatcher validates arguments,
   permissions, source status, budget and schema before every operation.
   Logical operation ID plus attempt and reservation make accounting
   recoverable. Read-only discovery conditional on needs; no secrets passed
   to model. Tools return compact typed data or artifact/evidence pointers.
5. Tool completion committed with actual usage, evidence reference, typed
   error and progress event. New evidence can lead to additional exploration;
   identical failed action cannot continue forever. On user/child/provider
   wait, persist checkpoint and yield worker. Parent not polled by model.
6. Completion assessor compares requested questions to admitted evidence,
   checks scope/date/units/claim type, conflicting evidence, required missing
   information. Model's final message alone is not success. Render verified
   facts and useful limitations; partial is valid output, not fake success.
7. Atomically commit terminal outcome + canonical message/event, one per run.
   UI sees actual progress from journal, can reconnect and replay; genuine
   failure with next action if nothing was usable. Save memory only when
   policy permits, e.g. confirmed farm fact, not speculative diagnosis.
8. Event-driven wakes for follow-up/research/watch. User can chat while
   research is active. No continuous LLM activity while idle.

## 3. Distinct state machines rather than nested boolean flags
```text
queued -> running -> succeeded | partial | failed
              |---> waiting_input -> queued
              |---> waiting_child -> queued
              |---> retry_scheduled -> queued
              |---> reconcile_required -> queued | partial | failed
any nonterminal -> cancel_requested -> cancelled (or terminal already committed)
```
Terminal immutable. Transition is actual persisted transaction guarded by
tenant, run, attempt epoch and state. Exact allowed transition table in code
and tests; audit records transition reason. Stale lease cannot publish, append
progress or spend new budget. Lease expiry creates a new attempt only after
old owner declared abandoned/reconciled. Do not claim external work stopped
merely because cancellation was sent; mark uncertain as appropriate.
User-input and child waits release worker and use durable wake event with
dedup. Waiting is not crash recovery and not a new reset budget. Deadlines
persist through retries; separate active work and overall age so user wait
does not hold a physical execution slot. Parent cancellation cascades to
eligible child tasks; independently authorized watches remain separate.

## 4. Budget policy — versioned, measured, not the old 210s cap
At run acceptance snapshot policy revision: task class/deadline,
allowed capabilities, max model invocations, prompt/output token and cost
reservation, max tool operations, retries/replans/delegations/depth,
per-tool timeout, concurrency and artifact size, user-input expiry.
Budget caps are finite positive values validated by backend. A live model
cost ceiling is selected from owner-authorized cost policy; do not invent
dollar budgets or spend automatically.
- Ordinary chat, focused evidence question, multi-source research and
  scheduled watch are different classes. Start with smaller per-class
  budgets and test a matrix; increase only with measured benefit and user
  policy. A long research run can span many resumable worker slices. No
  universal 210 seconds. Stage deadlines and retry windows limit *operations*.
- Outer run ledger tracks reserved and actual usage across parent, children,
  all attempts and resumes. Reservation atomic to prevent parallel overspend;
  child must obtain allocation from parent, not copy entire budget.
  Actual accounting reconciles reservation; uncertain charge does not
  magically become zero. Never reset consumed cost when retrying/restarting.
- Before provider dispatch verify remaining time/steps/allowance, choose
  per-attempt ADK positive call cap, small model output cap and context
  window. Record operation in-flight before external action, use provider
  idempotency where documented. Stop before exceeding hard limit, report
  partial or ask user for additional approved work.
- The model cannot set or raise its own budget, silently switch to unsupported
  provider or escape by launching a new subtask. Provider caps and daily
  quotas are further independent controls.
- Wait states release slot but retain original budget and policy. No model
  calls spent on status polling. Replan only if expected gain merits cost.

No performance/capacity assertion until measured on actual HF CPU and
approved managed database. Initial experiment: compare concise, focused
and research task policies with fixed scripted scenarios, then capped live
provider subset. Measure completion, quality, cost, partial rate and latency,
not just maximum steps.

## 5. Failure taxonomy and bounded recovery
| Failure | Runtime behavior |
|---|---|
| Invalid args / schema | Reject before provider; one bounded schema-correction opportunity, show available operation contract. No silent coercion |
| Unauthorized or wrong tenant/area | No retry; normalize forbidden/missing reads and writes, audit safe code. Never test other tenants |
| Unsupported coverage / source license / missing evidence | Explicit unavailable with reason; consider another eligible source with matching scope/date; otherwise partial/ask user |
| Provider 401/403 | Stop route; mark credential/permission unavailable, no guess or loop; don't reveal details to user |
| 429, temporary 5xx/network | Honor Retry-After, bounded jittered backoff, source-specific circuit breaker, scheduled retry without busy worker. Retry only safe/idempotent work within remaining budget |
| Deadline or hung tool | Cancel when supported, bound response and mark timeout; isolate potentially blocking subprocess/thread, don't start a second physical worker while first still runs |
| Provider accepted but response lost | Mark uncertain; reconcile request ID or authorized manual decision, never blind repeat a possible spend/effect |
| Model malformed/tool loop/LLM limit | Persist available receipts and controlled partial/failure, no generic fake report; adapt boundedly to structured error. No raw exception in UI |
| Worker killed / container restart | Lease expires, recover committed checkpoint + ledger, verify current task policy. Reconcile in-flight first; no duplicate terminal writes |
| Database outage | Fail closed acceptance if not persisted. Existing runs resume after DB returns; no ephemeral fake acknowledgement |
| Frontend disconnect | Backend run independent; client's reconnect reads journal after last committed event with dedup. No cancellation unless specifically requested |
| Budget exhausted | Terminal partial or failed according to evidence; not successful completion just because limit reached |

Track tool health by operation/source, not global blanket outage. Circuit
breaker recovery is measured on safe probe; stale health doesn't forbid
unrelated route. NOCA documents useful patterns for recovery of interrupted
actions and budget carry-over; use as design reference, not runtime dependency.

## 6. Repeated tool and no-progress detector
Normalize operation ID, validated args (area version/digest, time window,
dataset, requested metric), source/version, intended purpose. Compute safe
canonical fingerprint inside backend; don't use raw prompts as telemetry.
Persist recent operation outcomes and retry accounting.
- A new useful source/area/date or actual new evidence permits further work.
- Same fingerprint + same error/no new information repeatedly: reuse cached
  eligible result, respect retry schedule or stop with explicit no-progress.
- Changed plan must state which required question/evidence gap it addresses.
  Failed corrections and replans consume budget; no restart-to-clear limit.
- Use both hard global caps and bounded "no new evidence / no state advance"
  threshold; do not block a legitimate repeat after source refresh or different
  authorized input. Version policy and test opposite path.
- If contradictions exist, seek qualified independent evidence within budget.
  If still unresolved, present disagreement/unknown. Do not choose a confident
  story solely because model is fluent.

ADK callbacks can help with instrumentation and validation but for safety
the dispatcher and append/commit service enforce the authoritative checks.
Call counters are not enough: a single tool call may take minutes, spend
money or block the event loop.

## 7. Context and memory without long-history collapse
Use layered context: current question + short conversation tail, verified
user/season/area context, active run goal and checkpoint, relevant
evidence/operation summaries. Full conversation and artifacts stay durable
outside the prompt. Summary is a derivative with IDs, version and uncertainty,
not a new ground truth. Raw evidence images/document pages addressed by
private IDs; fetch only relevant fragments with scope and budget checks.
No provider keys or internal reasoning in user-visible traces. Retrieval
respects tenant, purpose, deletion, source version and cutoff.
Preserve provider message/function-call signature continuity within its own
session; do not arbitrarily trim or switch model mid tool-call. Use measured
compaction and safe conversation boundary with handoff when needed; only
verified facts remembered. Child returns structured result plus artifact
IDs, not giant raw transcript. Future model invocation loads only what it
needs, not every catalog record. Token accounting includes input/context and
reasoning/output as available, and flags unknown provider usage.

## 8. Scheduling, isolation and visible progress
Fair bounded lanes: interactive chat receives reserved capacity separate
from heavy research/CPU inference. Per-tenant and total concurrency caps,
queue aging, task priorities, no indefinite starvation. No DB lock while
waiting remote provider or SSE. Atomic short per-run event writer: sequence
allocated under lock with attempt fence; lower seq commits before higher
seq visible. Durable event log truth. A dedicated LISTEN connection can
wake readers; read/release pool immediately, reconnect/replay gap; notification
loss cannot lose committed event. Special attention to pool exhaustion,
multiple sessions and process crashes.
UI surface simple human states: queued → researching weather / checking
imagery / verifying evidence → answer ready / partial / needs input.
Research activity detail optional; no fake progress percentages, raw
chain-of-thought or hidden token spend. User sees concise error and action,
retry/cancel appropriate; model trace and sanitized event/cost audit for
operators. Prompt/precise location redacted in telemetry; private evidence
access rights apply even during troubleshooting.

## 9. Build through repeated trials, not a perfect harness claim
Codex builds one small control-plane slice first. Bul independent reviewer.
Use scripted models/provider faults + real disposable Postgres before live
cost. Same task suite across each run, freeze test IDs and input fixtures.
Then live capped provider tasks and actual browser; compare against
scripted to identify whether defect is runtime or model/provider.
- **A:** ordinary chat with no farm, valid user, multi-turn storage and reload,
  separate research child; no forced NDVI. Tenant/user A/B opposite-path.
- **B:** duplicate accepted commands, malformed args, invalid tool selection,
  no data, repeated error; bounded recovery does not loop. New legitimate
  input/observation still succeeds; remove dedup or cap mutant must fail.
- **C:** tool/model timeout, rate limit, uncertain dispatch, hard budget,
  repeated replans, child allocation and restart; ledger invariant conserved.
  Fake provider charged once; stale lease cannot append or terminal commit.
  Mutate budget-reset, missing reservation or lease check; named assertions red.
- **D:** kill worker/network mid task; wait then resume input/child; no occupied
  worker while waiting. Delay event 42/43 commit, disconnect/reconnect; exact
  ordered IDs once. Mutate ordering/fence/terminal uniqueness; actual test red.
- **E:** long history/tool signatures, memory expired/foreign scope, crop season,
  context size, source cutoff/version, malicious retrieved page. Relevant fact
  still accessible; mutation leaking excluded context fails.
- **F:** concurrent ordinary chats plus large reports, resource exhaustion,
  queue fairness, cancellation and partial/unknown claims. Capacity sweep
  using actual server size. Compare p50/p95/p99 and oldest queue age, cost,
  tokens, no-progress rate, completion/partial/failed, retry/duplicate effect,
  recovered runs, memory/pool utilization, event lag. No invented targets met.
- **G:** live model continuation, actual browser reload/cancel, real data blind
  historical evidence, managed DB target after decision. Separate scripted
  results from live quality; no universal "perfect" or predictive accuracy.

**Acceptance receipts:** exact SHA, named positive/opposite-path assertions,
deliberate mutations in isolated copy, original restored digest, test command,
seed/scenario/source version, actual cost/latency and type of run; no
syntax/import failure counted as killed mutant. Repeat trials after each change.
Separate runtime failure from provider/schema failure and science/evidence error.
Do not erase failures or change oracle to match output. Block release for
critical security, budget, duplicate-effect, lost-event or unsupported-claim
failure. Remaining live/DB/browser gates openly recorded. Implementation
still pending beyond foundation.

## References (primary, reviewed Dec 24)
- [Google ADK RunConfig code](https://github.com/google/adk-python/blob/main/src/google/adk/agents/run_config.py) and [RunConfig guide](https://github.com/google/adk-docs/blob/main/docs/runtime/runconfig.md): positive call limit, runtime settings; actual pinned version inspected separately.
- [NOCA limits/retries/audit](https://docs.nvidia.com/noca/docs/how-it-works/agent/limits-retries-and-audit),
  [state and recovery](https://docs.nvidia.com/noca/docs/how-it-works/agent/state-and-recovery),
  [planning/completion](https://docs.nvidia.com/noca/docs/how-it-works/agent/planning-and-completion).
  Patterns only; not Cloudy performance proof or approved dependency.
- [PostgreSQL SELECT/locking](https://www.postgresql.org/docs/16/sql-select.html),
  [LISTEN](https://www.postgresql.org/docs/16/sql-listen.html),
  [NOTIFY](https://www.postgresql.org/docs/16/sql-notify.html): queue claims,
  commit-based wakeups; durable table replay stays authoritative.

## Evening review addendum (Dec 24, 20:19 IST)
[HARNESS-FAULT-REVIEW-DEC24.md](HARNESS-FAULT-REVIEW-DEC24.md) contains
exact legacy HTTP loop/cap/duplicate-evidence reproduction, two isolated
mutant kills and pinned ADK AgentTool nested-cap proof. A cap of two can
permit two parent plus two child model calls (3/3 framework trials);
use one persisted global ledger, app-owned durable child jobs with scoped
sessions, and deterministic partial outcome when cap is hit after evidence.
No application changes or live inference. H01–H07 explicitly extend 2A
acceptance tests; new runtime not yet implemented.
