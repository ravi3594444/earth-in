# System design and ADRs
## Boundaries
```mermaid
flowchart LR
    UI["React/Vercel: chat, map, activity, files"]
    API["FastAPI: authenticated short commands + event read"]
    DB[("Postgres: durable user/chat/run/evidence/events")]
    OBJ[("Private object storage: immutable rasters/docs/reports")]
    Q["Worker scheduler: interactive / heavy / research lanes"]
    ADK["Google ADK coordinator: Helium"]
    GOV["Server policy + typed evidence + claim validation"]
    EARTH["Earth-in deterministic adapters"]
    SPECIAL["Bounded research: DeepSeek / optional NOCA"]
    MODELS["Qualified HF computation: deerflow / agent11"]
    WATCH["Scheduled data checks / outbox"]
    UI -->|"POST -> 202 run_id"| API
    API --> DB
    DB --> Q
    Q --> ADK
    ADK --> GOV
    GOV --> EARTH
    GOV --> SPECIAL
    EARTH --> MODELS
    EARTH --> OBJ
    SPECIAL --> GOV
    GOV --> DB
    DB --> WATCH
    DB -->|"short replay + wakeup"| API
    API -->|"SSE"| UI
```
Existing frontend on Vercel, Python backend on HF pilot, durable store external to ephemeral HF filesystem. Use object storage for large public source blocks and tenant-private derived artifacts. Start with Postgres queue, not Kafka/Redis/graph DB; introduce only when measurements require. Database is source of truth, not the model, SSE connection, local cache, browser, or worker. Vercel never waits 210 seconds for report; short request, backend work independently persisted, stream from authenticated backend or carefully bounded same-origin transport.

## Agent identity and session isolation
One personal agent identity per tenant/user; explicit main conversation and user-opened subchats. Main conversation serializes turn writes. Background runs get run-scoped child ADK sessions (not a shared main session), only narrow authorized context; their result is attached by an application writer as parent event, not injection into another active model turn. Shared mutable ADK app:/user: state not used for farm facts; use tenant-scoped application memory and versioned snapshots. ADK internal schema/version pinned separately; verify state mutation via ToolContext.state or explicit EventActions.state_delta, not raw session object. Keep provider continuation metadata intact within compatible runner, don't mix models mid-turn. On incompatible model/config revision use controlled handoff, no pretend replay of opaque state.

## State machine
accepted → queued → leased/running → waiting_on_child or waiting_on_user (commit checkpoint, release worker slot) → queued; terminal succeeded / partial / failed / cancelled. A deadline or quota may yield partial only with validated receipts; no fake success. Separate attempt and run state. Leased job has owner, unique fencing token/epoch, expires_at, heartbeat, retry count, budget; acquire using short transaction SELECT FOR UPDATE SKIP LOCKED, deterministic ordering and fairness. Lease renewal, stage event append, result commit use compare-and-set fence. No external call while transaction open. Expired attempt cannot publish even if provider returns late. Stopping cancels queued jobs, requests interruption, performs idempotent cleanup, acknowledges final stop only once effects resolved.
Pre-call ledger: operation + canonical params + area version + provider/version + run id + attempt policy, reserved cost, request id if provider supports, status planned/dispatching/completed/uncertain/failed. Exactly-once external effects cannot be guaranteed for non-idempotent provider APIs; uncertain attempts reconcile or require controlled approval, don't blindly retry. Read-only safe replay with bounded retries and duplicate cost accounting. Child wait and user wait persist next step, wake on result/input/event exactly once; no open worker coroutine holding lane. No infinite agent loops.

## Events and SSE
Persist monotonically increasing per-run sequence in same committed transaction as transitions; separate event payloads from private raw trace. Postgres LISTEN/NOTIFY optional dedicated connection/process, use only a wake signal, not truth; no data in topic payload except opaque IDs/revisions; reconnect read DB after cursor. Release ordinary DB session before yielding live stream; bounded query batches and notifications coalesced; polling fallback backoff with jitter, not per-client 500ms forever. Authorize each read and revocation, not only initial handshake. Persist terminal failure even if client disconnects. Browser and app can close without abandoning work.
Checkpoint: goal, constraints, area/version, allowed operation schemas, evidence refs, completed and unresolved steps, next action, deadline/budget/retry, model/tool config revisions, last event seq, attempt fence, pending child/input IDs. Store structured facts and selected evidence, no raw internal reasoning exposed in UI. Resume validates current policy, source freshness, area/rights, fencing and budget.

## Tools and registry
Keep 106 source/route records; search/describe/execute only eligible capability, deterministic filters and relationship hints (weather ↔ rain ↔ soil water ↔ vegetation). 13 provisional stable tool groups: context_recall, resolve_area, read_farm_log, record_farm_event, search_sources, describe_operation, query_evidence, read_evidence, delegate_research, inspect_task, request_user_input, manage_watch, create_report. API adapter keys server-only; narrow result schemas, no entire reports dumped into context. Large artifact referenced by ID, bounded pagination. Dynamic tool declarations validated before registration and parameters at server. No provider key passed to model/browser.

## NOCA ADR (research only, excluded from P0 and observation pilot)
[NVIDIA NOCA](https://github.com/NVIDIA/NOCA) Pydantic AI native planner/executor/assessor, profiles for browser/desktop/terminal, model router, evidence-linked completion, persistent per-task state and budgets, exact-action approval/reconciliation. [Official architecture](https://docs.nvidia.com/noca/docs/how-it-works/agent), [requirements](https://docs.nvidia.com/noca/docs/quickstart/requirements), [controller docs](https://docs.nvidia.com/noca/docs/how-it-works/controllers). Retain ADK for personal chat and platform state; consider NOCA browser-only specialist instead of custom browser loop, or standalone headless browser controller for ADK tools. Full NOCA needs a supported Docker/OpenShell host, one active task per sandbox, local task state; HF container alone not verified compatible. No terminal or desktop capability for public research. Browser controller is independent HTTPS/CDP, not automatically multi-tenant. Test on isolated public pages with allowlist and synthetic prompt attacks before adoption, no shared credentials, no raw private farm data. Headless Kernel remains candidate for browser instances; no new infra unless measured need. NOCA benchmarks do not establish our cost, quality or performance.

**Scope lock:** no NOCA/PydanticAI/Go/OpenShell runtime dependency during P0–T3. T4 is a separate owner-reviewed ADR, not an approved runtime. See [independent review](12-REVIEW-ADDENDUM.md).
