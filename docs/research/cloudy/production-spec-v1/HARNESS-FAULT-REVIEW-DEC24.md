# Independent Cloudy harness review — Dec 24 evening
Status: **two concrete issues reproduced in legacy app and one ADK framework
constraint measured; future durable runtime remains unbuilt.**
Codex owns implementation; Bul review/acceptance only. No production changes.
Read [DECISIONS](DECISIONS.md) and [RUNTIME-RELIABILITY](RUNTIME-RELIABILITY.md).

## Exact source and CI check
20:19 IST scheduled review: foundation branch still exactly
`fe50dff985bc5b66fe1e369184397353272bc8ac7a1c41bfd2fc9d8a6b1c48bc`.
Local tree matched `7fb6b9a1e670866a7498a868a5f15d5cffd30799905805581a99be5a0ed28892`.
GitHub compare zero ahead/behind, 11 branch names observed, no new Codex
PR; latest PR #3 remains earlier pilot UX draft. No GitHub Actions
push/pull-request runs for foundation head. Main unchanged, managed DB
undecided, no live model testing. Do not report CI green or durable API built.

## Actual legacy HTTP loop/cap reproduction
Independent scripted-model test drove existing FastAPI `/api/cloudy/ask`
→ actual `run_turn` → pinned ADK 2.17.1 → existing `get_area_evidence`.
Only the external collector used a mocked saved Purnea fixture, no external
calls or actual prices; fixed expected numeric text .313 from saved data.
Each scenario repeated three times. The first setup using 15s did not permit
collection due to the legacy final reserve; retained and fixed test setup to
60s. This is not a proposed global limit and did not wait out a timeout.

| Scenario | HTTP (3/3) | Model calls | Physical collection | Report evidence cards | Outcome |
|---|---:|---:|---:|---:|---|
| One evidence request, final answer on model call 2 | 200 | 2 | 1 | 1 | .313 in answer, partial false |
| Same tool requested 5 times, final answer on call 6 | 200 | 6 | 1 | 5 | .313 returned; duplicate identical evidence |
| Same tool repeatedly, no final answer | 503 | 6 | 1 | 0 | ADK LlmCallsLimitExceededError; previously collected evidence discarded by HTTP response |

Existing temp-result caching already prevented repeat *physical* collection
within one invocation. It did not detect lack of progress or deduplicate
evidence returned by repeated tool responses, and the six allowed model calls
still ran. The budget-exhausted error escaped `run_turn` (which catches
TimeoutError only) and got normalized into generic 503 by web.py. Although
the legacy app does not invent an answer, it fails to expose the usable
previous evidence in a controlled partial outcome. This is a real code path
test with stand-in model, not a claim actual Helium behaves this way.

**T2A action:** do not simply remove the local ADK cap. Keep finite positive
per-invocation budget, add outer persisted run-global budget, a terminal
classifier including model-limit error, deterministic partial rendering from
admitted receipts and evidence-ID dedup. If no usable evidence, fail
truthfully; valid normal completion exactly at remaining limit succeeds.
The old 210s Vercel workaround remains superseded (D04).

## Two deliberate isolated legacy mutations
Test rerun against fresh disposable copies, not application branch:
- Change max_llm_calls from 6 to 5. Normal two-call control stays 200;
  exact-six legitimate path gives 503 and only five calls, named assertion
  in replay_cap.py (exact_limit 200 and six calls) fails. 3/3 mutated.
- Remove current invocation evidence cache guard. Exact-limit path still
  200, but makes five physical collection calls; assertion collector_calls==1
  fails. 3/3 mutated. This shows HTTP 200 alone misses a cost/resource defect.
Both subprocesses exit 1 with AssertionError, not syntax/import failure.
Original tree unchanged and scripts pass Ruff. These are legacy test proofs,
not coverage of new runtime implementation.

## Actual ADK nested-run budget contract
Used installed pinned library source plus independent scripted parent and
child AgentTool; no Cloudy application changes or live LLM:
- RunConfig(max_llm_calls=2) for parent: parent takes two model calls,
  child takes two, total **four** invocations; parent returns success.
  Repeated 3/3. Cap 1 case: parent 1, child 1, total 2,
  LlmCallsLimitExceededError before child can finish.
- Read actual AgentTool implementation: creates an in-memory nested
  session per tool call, forwards the parent's settings but has its own
  invocation counter. It also receives parent state/memory service and
  forwards child state deltas; nested in-memory session is discarded.
  Pending long-running input cannot be resumed via that wrapper. Its
  output is not a durable child job or proof of memory isolation.
- Pinned library source hashes in proof. General [ADK runtime config](https://github.com/google/adk-docs/blob/main/docs/runtime/runconfig.md)
  and [AgentTool source](https://github.com/google/adk-python/blob/main/src/google/adk/tools/agent_tool.py)
  support design, but exact installed version was inspected and executed independently.

**T2A design consequence:** long-running research/DeepSeek specialists use
explicit app-owned child runs with isolated persistent ADK sessions, scope
and preallocated parent allowance, not direct nested AgentTool as the durable
task boundary. Short synchronous AgentTool usage is optional only within
outer accounting and tested state rules. Child can't copy parent's entire
budget, or write parent farm memory blindly. Parent's actual conversation
writer commits admitted child result once. Do not build another model loop;
ADK remains the per-invocation executor while Cloudy owns the global run.

## Concrete new acceptance tests for Codex implementation
Use exact tests with disposable Postgres and scripted provider before paid
model integration. Retain old root/backend tests, attach requirements to PR.

| ID | Expected legitimate path | Opposite / mutation |
|---|---|---|
| H01 exact limit | run with budget B=2, one tool then final, 2 calls admitted and terminal succeeded | request third call; ledger rejects dispatch, if receipt available terminal partial, if none terminal failed. Mutant permits B+1 or denies Bth, fails named call-count/outcome assertion |
| H02 cross-child global cap | parent B=4, reserve 2 for child and 2 for parent; exactly 4 calls, all counted including final; unused reserved return only when reconciled | B=2 cannot run parent2+child2, or after resume allocate full again. Mutant copy parent cap to child yields four, must fail ledger spent+reserved<=B |
| H03 no-progress and dedup | repeated eligible immutable query can reuse one receipt, display one evidence ID; new legitimate date/area version or refresh may request new source | repeated exact call/error no new evidence triggers bounded alternative or partial. Mutant remove fingerprint/receipt dedup; assert one collector and one rendered receipt, bounded call count, not just HTTP200 |
| H04 honest partial | cap/timeout after validated receipt still provides exact supported value and explicit incomplete reason; valid completion exactly at boundary still succeeds | no eligible receipt → failed, no invented NDVI; mutate terminal classifier to return success on exhaustion or drop supported evidence, fail |
| H05 resume / wait | child waiting for input persists run/checkpoint and releases slot; main chat accepted and completes; resume uses same new attempt with remaining budget | kill between dispatch and response: uncertain reservation remains; stale attempt cannot publish. Mutant resets usage or leaves slot occupied, fail |
| H06 event commit sequence | lock run for event42; writer43 cannot commit first; disconnect/reconnect correctly yields both once and one terminal | old lease tries 43, cancelled run tries final; must fail. Mutate remove serialize/fence; specific missing42/ordering/duplicate terminal assertion red |
| H07 scoped state | allowed child context contains only scoped run/receipt and confirmed memory; final writes through actor-authorized main writer | nested state delta edits another farm or season, unconfirmed memory update, cross-tenant session/receipt, normalized 404/no write. Mutate allow direct state propagation into persistent memory |

For B accounting, reserve before dispatch in one short DB transaction and
enforce sum of actual consumed + outstanding reservations <= run budget,
including uncertain in-flight reservations. Release unused only on known
outcome. Pre-admit finalization allowance or deterministic partial without
another charged model call. Costs/tokens/LLM calls/tool attempts tracked as
separate dimensions. Model calls on new ADK invocations do not reset
the run-global ledger. Exact runtime quota values are **not** chosen here.
Owner-approved design to be tested, not yet implemented.

## Evidence and reproducibility
[Proof ZIP](cloudy-harness-review-dec24.zip) contains sanitized JSON receipts,
three scripts, pinned package/source hashes, setup-failure record and checksums.
Nine actual app requests, four framework-only calls sequences, two mutation
experiments; these are neither live model evaluations nor a production pass.
No new Codex implementation, managed DB/real browser CI remain outstanding.
