# DECISIONS.md — Cloudy project decision register
Owner: Ravi / Alex. Last updated 2026-12-26 (owner product scope clarification).
This is a living engineering decision log, not a new implementation branch.
Keep it versioned and read it before changing architecture. Record new
decisions with date, rationale, consequences and superseded decision where
applicable. Do not silently revive older design assumptions. Owner-confirmed
direction is distinguished from proposed policy; unresolved choices stay open.

## Accepted product and architecture decisions

| ID / date | Decision | Why / consequences |
|---|---|---|
| D01 / Dec 18–24 | Cloudy is a personal always-available Earth assistant for farmers, not a fixed Purnea satellite report. One main chat, explicit subchats, user-authorized farm memories and research. | Ordinary chat works without a farm or NDVI. Global area discovery, capability-dependent evidence; first controlled observation pilot Bihar/eastern India. |
| D02 / Dec 18–24 | Use Google ADK as the primary agent framework. Helium as intended lead, DeepSeek as bounded specialist for research/technical work. | Preserve provider adapters and test actual model IDs/signature continuation. No LangGraph. No claim of model quality from fixture tests. |
| D03 / Dec 18–24 | Use Pydantic as typed validation layer across tools, storage contracts, receipts and outputs. | It complements ADK. PydanticAI is a competing runtime framework, not an additional required main loop. |
| D04 / Dec 22–24 | Backend owns durable jobs and agent control; Vercel hosts the frontend. SSE journal replay for progress, WebSocket only if real two-way need emerges. | **The old 210-second report limit is a legacy Vercel-proxy workaround, not the Cloudy agent lifetime.** No long-running proxy request. Return accepted run ID quickly; closing the app/disconnecting must not terminate research. Task-specific configurable budgets, not 210 seconds for every task. Supersedes legacy timeout behavior in cli.py. |
| D05 / Dec 22–24 | PostgreSQL durable application state and isolated ADK session storage; separate app/ADK principals, tenant composite keys, FORCE RLS. Managed database provider deferred by owner on Dec 24. | Do not provision DB without later decision. PG16-compatible SQL recommended until matrix verified. No giant in-memory user state, duplicate DB layer or default need for Redis/Kafka. |
| D06 / Dec 22–24 | Call sources by capabilities; searchable catalog, load on demand. Separate typed adapters with credentials held only by backend. | 106 discovery records, not 106 activated live sources. Agent sees need-specific evidence, not raw firehose; source status/license/availability explicit. |
| D07 / Dec 22–24 | Earth-in computes deterministic measurements, Cloudy interprets qualified evidence. | Observation-only pilot; no disease, crop stress, yield, confirmed flood from optical candidate, fertilizer/irrigation prescription or prediction until independent validation. Native support and exact area version, no universal 0.25ha threshold. |
| D08 / Dec 22 | SEN2SRLite is visual preview enhancement only; Prithvi complements MNDWI for water candidates. | No synthetic sharper pixel as physical observation. Actual Sentinel-1/baseline corroboration before claiming newly flooded area. Keep existing HF workers, no new service/resource spending without approval. |
| D09 / Dec 22 | Google Maps JS + Places API New for production map/navigation/search only; never a source of scientific measurements. Production key restricted to domain/APIs. | Map drawing and place lookup separate from satellite pipeline. Commercial source licenses checked; no GEE/Open-Meteo non-commercial free tier in commercial core. |
| D10 / Dec 22–24 | Always-on means event-driven, not a model continuously thinking. | Incoming message, scheduled user-authorized watch or meaningful job event wakes the runner. No idle model-token loop or polling every few seconds for a child. |
| D11 / Dec 24 | Design before build; owner B/P/C quality rules, positive AND negative tests, named failing assertion, isolated mutation proof, lint. | No green-by-removing-tests, fake live result, unverified rollout, or mutation on live data. Research-only branch has archived receipts. |
| D12 / Dec 24 | Owner approved T0–T3 work with ADK main. NOCA is not initial Cloudy dependency; study its planning/recovery/audit and evaluate isolated specialist later. | No second overlapping harness, no NOCA/OpenShell/PydanticAI production dependency without later ADR and live comparison. |
| D13 / Dec 24 16:04 | Approved initial implementation on separate branch; choose database later. | Foundation head fe50dff985bc5b66fe1e369184397353272bc8ac7a1c41bfd2fc9d8a6b1c48bc, 119 cases passed, 10 local critical mutation kills. Main unchanged. |
| D14 / Dec 24 17:35–17:42 | Codex owns further implementation, including the entire UI and backend. Bul owns research, design, acceptance and independent validation, no implementation edits/pushes. | Single strong owner on shared core, routine metadata/docs/isolated adapters can be separated after contracts mature. No merges or production changes without owner approval. |
| D15 / Dec 24 17:45–17:50 | Design the *Cloudy-specific harness* around ADK before runner implementation, and refine with repeated trials. Reuse tested framework features; don't write a generic second agent loop. | Add durable policy, budget/deadline enforcement across restarts/children, permission/loop detection, progress, checkpoints, uncertainty/recovery, evidence publication, and quality evaluation. Harness needs repeatable evidence/fault trials, not a one-shot green test or claim of perfection. |

| D16 / Dec 24 22:19 | Reject Hermes as Cloudy's shared multi-user production harness. A personal agent must be a session/state identity on shared, authenticated infrastructure, not a long-lived per-farmer desktop/server. | Hermes documents profiles as a shared OS trust boundary; separate OS users/containers would be necessary for unrelated users. Evaluate shared-service runtimes (Agno AgentOS, Mastra, Pi Durable, Pydantic Harness, current ADK); no framework migration approved. Keep isolated specialist workers optional. |

| D17 / Dec 24 22:49 | Owner approved trial of Agno AgentOS plus Pydantic. Evaluate Agno's native agent/runtime with common Pydantic typed evidence contracts, and Pydantic AI Harness as a competing execution engine (or separately bounded worker only if explicitly justified). | Do not nest two redundant agent loops or assume native PydanticAI-in-AgentOS availability. No production framework replacement yet. Existing ADK control remains; select after matched fault, scope, recovery, cost and scientific evidence gates. |

| D18 / Dec 24 22:50 | Owner clarified the proposed layered trial: Agno AgentOS for service/API, queue, sessions, child-job orchestration and streaming; Pydantic AI Harness for the core model/tool loop and reusable safety/context capabilities; Pydantic schemas for scientific contracts. | Supersedes D17's side-by-side interpretation, not the production ADR. Prove the external-agent adapter against pinned packages, avoid duplicate loops/queues/memory authorities, and gate migration on fault and isolation tests. ADK remains control; no implementation changes until Codex follows approved spec. |

| D19 / Dec 24 23:02 | Owner permits ongoing DeepSeek V4.1 Flash 1214 test-only calls using the already-limited AI/ML API credential, total provider ceiling USD 0.50, not per-test. | Use bounded, meaningful evaluation without repeatedly asking; track provider responses, token counts and conservative cost estimates, stop if cap/credit/rate error; do not claim actual charges absent billing receipt or add funds. No production data/keys or deploy authorization. Keep credential out of repository and logs. |

| D20 / Dec 24 23:08 | Owner reaffirmed that a successful DeepSeek benchmark is not production acceptance; use the capped allowance for meaningful distinct trials and follow opposite-path, deliberate-break, lint and real-app proof discipline. | Require named deterministic assertions: legitimate path passes, prohibited path fails; plant a bug, demonstrate failure, restore and rerun; maintain a release gate matrix and record actual runtime evidence, not model self-report. Queue crash proof in [AGNO-PYDANTIC-QUEUE-CRASH-DEC24.md](AGNO-PYDANTIC-QUEUE-CRASH-DEC24.md) and issue #7 blocks migration until durable effects, budgets and checkpoints pass product tests. |

| D21 / Dec 26 | **Owner-confirmed scope clarification:** Cloudy is a personal, always-available Earth and geospatial intelligence assistant for any area, not a farm-only product. Agriculture remains an important use case; construction and infrastructure, built-up change, heat, forest, water and other area intelligence are first-class intended domains. | Expands the narrower audience framing in D01, without changing the first controlled observation-only farm pilot or releasing later domains. Keep the same chat + map experience, area geometry/version, capability-based source discovery, qualified evidence and tenant-scoped memories. Do not require a farm or NDVI to start ordinary chat or area research. For each additional domain independently qualify source availability, licenses, spatial/temporal support, deterministic measurement, uncertainty, real dated holdout and product acceptance; observation-only status and claim exclusions in D07 still apply. No automatic construction-progress, structural safety, regulatory compliance, flood confirmation, heat-risk prediction or other consequential production claims without the corresponding independent validation and owner release approval. Future data/UX work must not hard-code farm terminology or farm-only schemas into the universal area contract. |\n\n## Decisions still open / not silently decided
- Target managed PostgreSQL provider/version, pool mode, credentials, backup,
  auth provider and production network/security topology. No unrelated
  database reuse. Actual PG16/17 validation still pending.
- Measured task policies (deadline, model calls, tokens, cost, tool attempts,
  queue and concurrency). Use versioned class-specific settings; derive
  exact values from pilot tests and owner-approved budget. Don't infer
  authorization to spend because a model is available.
- Live Helium/DeepSeek provider contract results and model fallback behavior,
  browser worker selection and actual reliability. NOCA optional later.
- Actual scientific field-support thresholds, farmer labels and independent
  predictive evaluation. Native geometry/QA determines eligibility.
- Product launch and pricing for B2B; observation-only farmer pilot first.
- Frontend design refinement by Codex after backend/runtime contracts, not
  a new UI rewrite at this stage.

## Rule for subsequent changes
Append a decision record: date, decision source (owner or proposed), options,
selected choice, why, implications, affected specs/tests, superseded ID
(if any), status (proposed/accepted/superseded). Do not edit away history
to make a later choice appear original. AGENTS.md/HANDOFF.md should reference
this register. See [RUNTIME-RELIABILITY.md](RUNTIME-RELIABILITY.md) for the
specific new harness design gate; it is a proposed implementation spec,
not proof that the runtime is built.
