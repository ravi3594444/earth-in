# Cloudy harness shortlist and independent probe — 24 Dec 2026
**Status: research/recommendation only.** No runtime switch approved. Preserve D02, D03, D04, D14 and D15 and the current foundation until the owner chooses. Codex owns implementation. No deployment or provider spend.

## Recommendation
The newly stable **Pydantic AI Harness** deserves a formal challenger test. It is not Pydantic data validation alone, nor an additional library to attach to ADK's model loop. It is a composable runtime on Pydantic AI. If it wins, use one framework, not ADK plus another full loop. The existing ADK implementation remains the control. Consider DBOS for the durable execution layer if it demonstrably reduces custom orchestration, without creating a second source of workflow truth.

Cloudy needs independent user/area/season memory, a durable main chat and subchats with specialist runs, lazy access to 106 descriptors, typed Earth-in evidence, bounded budget/recovery, progress streaming, and no idle LLM calls. Neither framework makes scientific measurements true or establishes user/tenant authorization.

## Maintenance and fit (observed 24 Dec, publisher documentation)
| Candidate | Actual recent release evidence | Relevant capability / recommendation |
|---|---|---|
| Pydantic AI Harness | 1.0.0 shipped Dec 23; core 2.84.0 Dec 22; MIT, Python >=3.11 | Strongest premade challenger: context/tool discovery, loop handling, memory, delegation, budgets, persistence, durable engine integration, tracing. New major harness release so pin and test. |
| Google ADK | Python 2.17.1 Dec 17; Apache-2.0 | Strong control: existing Gemini integration, workflow runtime, structured Task API, model tools, sessions, confirmations, traces/evals. Prior AgentTool issue is specific to that wrapper, not proof Task API fails. Test Task API and resumable sessions before replacing. |
| Microsoft Agent Framework | Python 1.29.0 Dec 18 | Budget middleware and checkpointed orchestration; durable extension supports hosted and self-hosted workers. Strong alternate, more integration/hosting surface than current Python setup. |
| DBOS Transact | 3.9.0 Dec 18; MIT | Postgres-native Python queues, retry, durable steps, workflow recovery and scheduling. Durable engine, not a complete agent harness. Good candidate for either primary agent. |
| NVIDIA NOCA | v0.0.1 Dec 16, 0.0.2 verified prior review; Apache-2.0 NVIDIA agent | Isolated computer/browser/terminal agent, task log, recovery. Very new; optional browser specialist, not tenant application core. |
| Hermes Agent | Releases/canaries active Dec 24 | Personal-agent behaviors and plugin reference; actual packaged app/host rather than focused embeddable scientific backend. Do not import all its tools. |
| Letta Code | Current source is letta-code; older V1 server archived | Stateful personal-agent and scheduled memory reference; Node/App Server adds second runtime and persistent filesystem, not best fit for current Python service. |
| DeerFlow | 2.2 production-oriented release; active repo | Long-running research and multi-owner ideas relevant. Uses LangGraph, excluded by owner's decision. Do not confuse existing HF Space named deerflow with adopting framework. |

Primary sources (current snapshots, not independent performance benchmarks):
- [Harness PyPI](https://pypi.org/project/pydantic-ai-harness/1.0.0/), [core releases](https://github.com/pydantic/pydantic-ai/releases), [official harness documentation](https://pydantic.dev/docs/ai/harness/); provenance commit 8876392c1b3e1273c4b419e5977ad89dcd98826d, released sdist SHA-256 8e3b25830d853d69981f1672802c4faea499275b7b9f7b04bdb18d7a9e4ddd33, wheel SHA-256 0d72357f0fb3be306de58aca3c9fd45720672e862366142f7944efc8e50c4136 (publisher metadata; wheel not separately hashed by this probe).
- [ADK PyPI](https://pypi.org/project/google-adk/2.17.1/), [Python API](https://adk.dev/api-reference/python/google-adk.html)
- [Microsoft releases](https://github.com/microsoft/agent-framework/releases), [durable extension](https://learn.microsoft.com/en-us/agent-framework/user-guide/agents/agent-types/durable-agent/features)
- [DBOS PyPI](https://pypi.org/project/dbos/3.9.0/), [workflow recovery](https://docs.dbos.dev/production/workflow-recovery), [queues](https://docs.dbos.dev/python/tutorials/queue-tutorial)
- [NOCA](https://github.com/NVIDIA/NOCA), [release](https://github.com/NVIDIA/NOCA/releases)
- [Hermes releases](https://github.com/NousResearch/hermes-agent/releases), [Letta current repo redirect](https://github.com/letta-ai/letta), [Letta Code](https://github.com/letta-ai/letta-code), [DeerFlow architecture](https://github.com/bytedance/deer-flow/blob/main/docs/ARCHITECTURE.md)

## Useful ready-made primitives and boundaries
The Pydantic candidate can supply DetectLoops, WrapUpAtLimits, ReportRemainingBudget, model/tool error retry policies, SubAgents/RemoteSubAgent, deferred capability and Tool Search, memory and conversation search, StepPersistence, compact history and bounded tool result handling, OpenTelemetry. Do not enable Coder/Shell/CodeMode or broad write permissions by default. Choose narrowly typed farmer tools; Earth-in stays deterministic.

Critical documented limits:
- [Wrap-up](https://pydantic.dev/docs/ai/harness/wrap-up-at-limits/) changes last model request to favor final output; cannot guarantee truthful partial result or prevent a provider that ignores tool choice. See actual probe below.
- [DetectLoops](https://pydantic.dev/docs/ai/harness/detect-loops/) detects repetitive calls/results; doesn't replace scientific query fingerprint/receipt dedup or per-tool admission.
- [StepPersistence](https://pydantic.dev/docs/ai/harness/step-persistence/) is chat/step snapshotting rather than recovery within an in-flight operation; use a durable engine for recovery. Postgres store does not by itself provide Cloudy's tenant ACL.
- [Production guide](https://pydantic.dev/docs/ai/production/) documents SpendLimits as checking after responses and allowing concurrent overshoot. [Subagents](https://pydantic.dev/docs/ai/harness/subagents/) describes per-child limits in concurrent Temporal workflows; [durable context](https://pydantic.dev/docs/ai/harness/temporal/) explicitly explains lost delegate usage in activity/replay cases. Maintain Cloudy global reservation ledger (spent+reserved<=B), reconcile uncertainty, enforce scopes BEFORE tool dispatch. No guarantee exactly once external calls: [DBOS recovery](https://docs.dbos.dev/production/workflow-recovery) documents that steps can repeat; idempotency/fences still needed.
- [Durable engine compatibility](https://pydantic.dev/docs/ai/capabilities/durable_execution/overview/) and [retry policies](https://pydantic.dev/docs/ai/core-concepts/retries/) vary by engine. Use one durability engine, bounded retries, test actual crash/reconnect/upgrade. DBOS core is lightweight; distributed recovery and any commercial operational additions require separate evaluation.
- Existing ADK issues [#4](https://github.com/ravi3594444/earth-in/issues/4), [#5](https://github.com/ravi3594444/earth-in/issues/5), [#6](https://github.com/ravi3594444/earth-in/issues/6) remain tracked whichever framework is selected. Neither alternative fixes those automatically.

## Actual independent package probe
Fresh Python 3.12.16 environment, pinned harness 1.0.0 / slim 2.84.0, no API keys in environment and external model requests disabled. FunctionModel scripted fixture used; no live LLM, no actual Cloudy application, no persistent DB, no browser, no scientific test. Three identical repetitions per scenario: 18 exact assertions passed. 
| Scenario | Model calls | Tool executions | Observed result |
|---|---:|---:|---|
| Normal | 2 | 1 | success |
| Bare core repeats, cap 4 | 4 | 4 | UsageLimitExceeded |
| WrapUpAtLimits, compliant model | 4 | 3 | success on final reserved call |
| WrapUpAtLimits, model ignores tool_choice | 4 | 4 | UsageLimitExceeded, fourth tool ran |
| DetectLoops, identical args, error configured | 3 | 3 | LoopDetectedError |
| DetectLoops, distinct valid args | 5 | 4 | success; not incorrectly blocked |

The "stubborn" result is a scripted protocol-violation test, not an accusation that Helium or DeepSeek ignores tool choice. It shows why a framework hint is not a backend enforcement boundary. Need persisted deterministic partial on exception and explicit tool authorization on all paths. For wrap regression, removed WrapUpAtLimits in isolated test configuration: assertion `assert_expected_outcome:wrap` turned red and exit=1 (4 model and 4 tool calls, UsageLimitExceeded). Restored baseline exit=0, proof JSON byte-identical; Ruff passed. Same-agent evidence is not release proof; independent verification still required. 

## Decision gate for Codex (not authorization to implement a migration)
Compare (A) existing ADK using current Task API/resumability plus candidate durable workflow, (B) Pydantic Harness 1.0.0 with one durable engine, initially DBOS. Use same tool contracts, test fixture, hard budgets, independent metrics, policy. Keep backend HTTP/job/event/storage and Earth-in interface unchanged. Before live model or DB host choice, demonstrate H01–H07 from [HARNESS-FAULT-REVIEW](HARNESS-FAULT-REVIEW-DEC24.md) with fresh DB and fault injections. Test 3+ repetitions under 1 and simultaneous 10 users, plus kill/restart during provider request, after receipt commit, and while child waits. Compare measured request/tool counts, unique receipts, missed/duplicate event IDs, uncertain spend, time to first event and final, memory RSS, retry times and isolation. Use local scripted providers first, live same-model/same-prompt tests only after spend approval. Report distribution and raw counts, not marketing benchmarks or fake pass percentages. Gate on zero admitted cross-tenant, over-budget or fabricated evidence, exact-once *publication*, restored checksums and both success/failure paths. Only after this can an ADR change D02/D03. Separate 210s old Vercel workaround from run budget. No codebase rewrite yet.

## Reproducibility appendix
Install the isolated pinned packages, then save the following test as probe.py. Run `python probe.py > proof.json`; run `python probe.py --remove-wrap > mutant.json` (expected exit 1); repeat normal run and compare JSON. Environment without provider credentials. This is an evaluation script, not product code.

```python
"""Offline test of the published harness, separate from Cloudy code."""
import json
import sys
from importlib.metadata import version
from pydantic_ai import Agent
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.usage import UsageLimits
from pydantic_ai_harness import DetectLoops, WrapUpAtLimits
from pydantic_ai import models

models.ALLOW_MODEL_REQUESTS = False

def run(kind):
    model_calls = 0
    tool_calls = 0
    choices = []
    def script(_messages, info):
        nonlocal model_calls
        model_calls += 1
        choice = (info.model_settings or {}).get('tool_choice')
        choices.append(str(choice))
        if ((kind == 'normal' and model_calls == 2)
                or (kind == 'wrap' and choice == 'none')
                or (kind == 'distinct' and model_calls == 5)):
            return ModelResponse(parts=[TextPart('Fixture NDVI 0.313; report incomplete.')])
        area = f'fixture/{model_calls}' if kind == 'distinct' else 'fixture'
        return ModelResponse(parts=[ToolCallPart('evidence', {'area': area}, tool_call_id=f't{model_calls}')])
    caps = []
    if kind in ('wrap', 'stubborn') and '--remove-wrap' not in sys.argv:
        caps.append(WrapUpAtLimits())
    if kind in ('detect', 'distinct'):
        caps.append(DetectLoops(repeated_call_threshold=3, repeated_result_threshold=None, action='error'))
    agent = Agent(FunctionModel(script), capabilities=caps)
    @agent.tool_plain
    def evidence(area: str) -> dict:
        nonlocal tool_calls
        tool_calls += 1
        return {'area': area, 'ndvi': 0.313}
    try:
        res = agent.run_sync('Use the fixture.', usage_limits=UsageLimits(request_limit=8 if kind in ('detect', 'distinct') else 4))
        result = {'outcome': 'success', 'answer': res.output}
    except Exception as exc:
        result = {'outcome': type(exc).__name__}
    return {'scenario': kind, 'model_calls': model_calls, 'tool_calls': tool_calls,
            'tool_choices': choices, **result}

results = [run(s) for s in ('normal', 'bare', 'wrap', 'stubborn', 'detect', 'distinct') for _ in range(3)]
print(json.dumps({'packages': {p: version(p) for p in ('pydantic-ai-harness', 'pydantic-ai-slim')}, 'results': results}, indent=2))

expected = {'normal': (2, 1, 'success'), 'bare': (4, 4, 'UsageLimitExceeded'),
            'wrap': (4, 3, 'success'), 'stubborn': (4, 4, 'UsageLimitExceeded'),
            'detect': (3, 3, 'LoopDetectedError'), 'distinct': (5, 4, 'success')}
for r in results:
    case = r['scenario']
    assert (r['model_calls'], r['tool_calls'], r['outcome']) == expected[case], f'assert_expected_outcome:{case}: {r}'
```

### Receipts (SHA256)
```
998e9072ad583c23fcb52eb7be6372e4a8cba7b0865e821b44cc4bb818c5577d  probe.py
e8771e120b5a3c4eb85ebc80df1afeff12c4f4a87701be3ee71e1417171794b2  proof.json
e8771e120b5a3c4eb85ebc80df1afeff12c4f4a87701be3ee71e1417171794b2  restored.json
1bca1bd17e989caba9971294793a7ca344cf166fb7891b137c4985bee31c466a  mutant.json
5b264bc728a14bb036bc019f1fbc0978bd24f47221a4dba6abc757f31566876e  mutant.err
```

### Actual full baseline results
```json
{
  "packages": {
    "pydantic-ai-harness": "1.0.0",
    "pydantic-ai-slim": "2.84.0"
  },
  "results": [
    {
      "scenario": "normal",
      "model_calls": 2,
      "tool_calls": 1,
      "tool_choices": [
        "None",
        "None"
      ],
      "outcome": "success",
      "answer": "Fixture NDVI 0.313; report incomplete."
    },
    {
      "scenario": "normal",
      "model_calls": 2,
      "tool_calls": 1,
      "tool_choices": [
        "None",
        "None"
      ],
      "outcome": "success",
      "answer": "Fixture NDVI 0.313; report incomplete."
    },
    {
      "scenario": "normal",
      "model_calls": 2,
      "tool_calls": 1,
      "tool_choices": [
        "None",
        "None"
      ],
      "outcome": "success",
      "answer": "Fixture NDVI 0.313; report incomplete."
    },
    {
      "scenario": "bare",
      "model_calls": 4,
      "tool_calls": 4,
      "tool_choices": [
        "None",
        "None",
        "None",
        "None"
      ],
      "outcome": "UsageLimitExceeded"
    },
    {
      "scenario": "bare",
      "model_calls": 4,
      "tool_calls": 4,
      "tool_choices": [
        "None",
        "None",
        "None",
        "None"
      ],
      "outcome": "UsageLimitExceeded"
    },
    {
      "scenario": "bare",
      "model_calls": 4,
      "tool_calls": 4,
      "tool_choices": [
        "None",
        "None",
        "None",
        "None"
      ],
      "outcome": "UsageLimitExceeded"
    },
    {
      "scenario": "wrap",
      "model_calls": 4,
      "tool_calls": 3,
      "tool_choices": [
        "None",
        "None",
        "None",
        "none"
      ],
      "outcome": "success",
      "answer": "Fixture NDVI 0.313; report incomplete."
    },
    {
      "scenario": "wrap",
      "model_calls": 4,
      "tool_calls": 3,
      "tool_choices": [
        "None",
        "None",
        "None",
        "none"
      ],
      "outcome": "success",
      "answer": "Fixture NDVI 0.313; report incomplete."
    },
    {
      "scenario": "wrap",
      "model_calls": 4,
      "tool_calls": 3,
      "tool_choices": [
        "None",
        "None",
        "None",
        "none"
      ],
      "outcome": "success",
      "answer": "Fixture NDVI 0.313; report incomplete."
    },
    {
      "scenario": "stubborn",
      "model_calls": 4,
      "tool_calls": 4,
      "tool_choices": [
        "None",
        "None",
        "None",
        "none"
      ],
      "outcome": "UsageLimitExceeded"
    },
    {
      "scenario": "stubborn",
      "model_calls": 4,
      "tool_calls": 4,
      "tool_choices": [
        "None",
        "None",
        "None",
        "none"
      ],
      "outcome": "UsageLimitExceeded"
    },
    {
      "scenario": "stubborn",
      "model_calls": 4,
      "tool_calls": 4,
      "tool_choices": [
        "None",
        "None",
        "None",
        "none"
      ],
      "outcome": "UsageLimitExceeded"
    },
    {
      "scenario": "detect",
      "model_calls": 3,
      "tool_calls": 3,
      "tool_choices": [
        "None",
        "None",
        "None"
      ],
      "outcome": "LoopDetectedError"
    },
    {
      "scenario": "detect",
      "model_calls": 3,
      "tool_calls": 3,
      "tool_choices": [
        "None",
        "None",
        "None"
      ],
      "outcome": "LoopDetectedError"
    },
    {
      "scenario": "detect",
      "model_calls": 3,
      "tool_calls": 3,
      "tool_choices": [
        "None",
        "None",
        "None"
      ],
      "outcome": "LoopDetectedError"
    },
    {
      "scenario": "distinct",
      "model_calls": 5,
      "tool_calls": 4,
      "tool_choices": [
        "None",
        "None",
        "None",
        "None",
        "None"
      ],
      "outcome": "success",
      "answer": "Fixture NDVI 0.313; report incomplete."
    },
    {
      "scenario": "distinct",
      "model_calls": 5,
      "tool_calls": 4,
      "tool_choices": [
        "None",
        "None",
        "None",
        "None",
        "None"
      ],
      "outcome": "success",
      "answer": "Fixture NDVI 0.313; report incomplete."
    },
    {
      "scenario": "distinct",
      "model_calls": 5,
      "tool_calls": 4,
      "tool_choices": [
        "None",
        "None",
        "None",
        "None",
        "None"
      ],
      "outcome": "success",
      "answer": "Fixture NDVI 0.313; report incomplete."
    }
  ]
}
```

### Exact package freeze
```
annotated-types==0.8.0
anyio==4.16.0
genai-prices==0.4.1
griffelib==2.5.0
h11==0.16.0
httpcore2==2.18.2
httpx2==2.18.2
idna==3.22
logfire-api==6.3.0
opentelemetry-api==1.46.2
pydantic==2.14.4
pydantic-ai-harness==1.0.0
pydantic-ai-slim==2.84.0
pydantic-graph==2.84.0
pydantic_core==2.50.5
truststore==0.10.5
typing-inspection==0.4.5
typing_extensions==4.16.0
```
