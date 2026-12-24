# AgentOS service + Pydantic AI executor — independent bridge proof, 24 Dec 2026
Owner clarified layered combination in D18. **Viable first interface proof, not a production migration.** The suggested three-layer split is good with one qualification: Pydantic v2 belongs in domain core; *Pydantic AI Harness* is a runtime library, so place it in an executor adapter behind Agno rather than inside the domain module. No ADK loop nested into the candidate. Pydantic AI Harness is optional only in the sense that the migration must win acceptance, not a synonym for v2.

## Responsibility split
- `cloudy/core/`: pure Python domain contracts, Pydantic v2 schemas, deterministic evidence calculation references, receipt/claim checks, budget and permission invariants. No AgentOS/PydanticAI/ADK imports. Keep actual Earth-in math and adapter source logic instead of rebuilding.
- `cloudy/runtime/`: Agno AgentOS authenticates, authorizes and admits runs, manages job queue, sessions, run status, child jobs, schedules and UI progress transport.
- `cloudy/adapters/pydantic_executor.py`: one Pydantic AI loop per authorized run; typed tool schemas from core, tool discoverability, guardrails, model retries/fallback, bounded context, wrap-up and anti-loop behavior. External-agent adapter maps tool events, true run result, usage and cancellations to AgentOS. Any child task belongs to the service's durable job tree, not an unmetered nested agent tree.
- `cloudy/adapters/earth_in/`: deterministic source tools, measured receipts, restricted account/scope. Backend holds credentials.
- Vercel frontend sends short commands, SSE streams from backend; no global 210s limit. Shared pool of workers, not one server per farmer. Distinct authenticated user/main/subchat session identities.

Do not convert existing Agno Tool or Team into competing model loop with another Pydantic agent embedded as a generic tool. Agno's [AgentProtocol](https://github.com/agno-agi/agno/blob/v3.3.6/libs/agno/agno/agent/protocol.py) and [BaseExternalAgent](https://github.com/agno-agi/agno/blob/v3.3.6/libs/agno/agno/agents/base.py) provide external execution hooks. [DSPy adapter](https://github.com/agno-agi/agno/blob/v3.3.6/libs/agno/agno/agents/dspy/agent.py) is a maintained example. Named built-in integrations do not include Pydantic AI; our spike is a custom adapter using a real supported extension contract, not claimed first-party integration. Remote [A2A](https://docs.agno.com/agent-os/remote-execution/overview) is an alternative if process separation later helps; Pydantic's [interfaces](https://pydantic.dev/docs/ai/overview/interfaces/) document separate FastA2A dependency. In-process adapter is smaller initially. Do not claim a production adapter is fifty lines: reliable history/event translation, typed attachments, cancellation, durable native continuation, approvals and budget propagation are work.

## Select useful prebuilt capabilities
- Initial: [DetectLoops](https://pydantic.dev/docs/ai/harness/detect-loops/), [WrapUpAtLimits](https://pydantic.dev/docs/ai/harness/wrap-up-at-limits/), ReportRemainingBudget, typed tool/output validation, bounded tool return and dynamic tool discovery. Only enable approved evidence tools; don't load 106 catalog items in every prompt.
- Next: approved retry/fallback policies (one owner/fixed combined retry budget), scoped conversation search, compaction with preserved evidence IDs; persistent conversation store and checkpoints. [Persistence](https://pydantic.dev/docs/ai/core-concepts/persistence/) gives conversation scope, but application authorization must supply it.
- Guardrails as helpers; data contracts/claim validation remain independent deterministic enforcement. Test unsupported facts that are *well-shaped* JSON against receipts; a schema alone cannot catch wrong valid-looking numbers. Guard tool calls externally even if model ignores tool choice. Do not hand shell/file write or broad CodeMode to farmer chat.
- SubAgents/RemoteSubAgent only if they call the AgentOS-owned job bridge, or limited synchronous independently budgeted workers. Choose one durable queue, one authoritative terminal state, one transcript per execution (native history is scoped adapter state, service transcript is app projection). Don't run DBOS/Temporal plus Agno queue for the same run without an explicit authority design and measured need. Existing H01–H07 remain required.
- Trace actual events with IDs; no raw private prompts, chain-of-thought, credentials or staged unsupported claims in user progress. Final publication requires receipt admission.

## Executed integration probe
Fresh isolated environment, Python 3.12.16, agno 3.3.6 + pydantic-ai-harness 1.0.0 + pydantic-ai-slim 2.84.0, local SQLite, TestClient. No real provider calls: FunctionModel and network model request prohibition. Synthetic fixture owner/NDVI only; no real tenant records. Using actual AgentOS HTTP router and actual BaseExternalAgent adapter lifecycle, Pydantic AI Agent receives the authorized owner from the actual loaded session, uses its typed tool and WrapUpAtLimits. Five cases × three trials (15 HTTP requests), five named assertions per trial.
| Case | HTTP, run status | Expected output |
|---|---|---|
| Alice submits spoofed body user_id=bob | 200 COMPLETED | scope alice, 0.313, 2 model/1 tool |
| Bob own session | 200 COMPLETED | scope bob, 0.42, 2 model/1 tool |
| Alice repeated tool | 200 COMPLETED | 0.313, 3 model/2 tool, wrap on last call |
| Scripted 0.9 NDVI within Pydantic valid range but contradicts fixture | 200 ERROR | no parsed answer published |
| Bob attempts Alice's session | 404 | not executed, no receipt |

**An HTTP 200 is NOT proof of run success.** Agno exposes error status under HTTP 200 here. Client must require completed/partial state and claim acceptance, not just HTTP success. 
Two isolated config mutations: remove WrapUpAtLimits -> exact-cap run ERROR and named wrap_at_exact_limit assertion fails. Bypass deterministic claim gate -> 0.9 becomes COMPLETED and forged_claim_not_published assertion fails. Both exit 1, legitimate controls still succeed. Restored baseline passed, receipts byte-identical; Ruff passed. This validates the integration path, not complete product. Probe uses fresh Pydantic agent per invocation with no actual conversation-history adapter; stream method only emits validated final content and was not exercised, no true incremental streaming/reconnect proof. No Postgres queue, subagent, armed budget, cache, real science, or live model results proved in this offline receipt. Verify worker crash/restart, Pydantic exception/partial outcome, event/cursor, scope/child and budget gates on actual implementation before migration.

Primary supporting docs: [Pydantic AI core](https://pydantic.dev/docs/ai/core-concepts/agent/), [harness capability SDK](https://pydantic.dev/docs/ai/harness/), [AgentOS external runtime](https://docs.agno.com/agent-os/multi-framework/overview), [durable queue](https://docs.agno.com/agent-os/background-execution/durable-queue), [prior tests](SHARED-AGENT-RUNTIMES-DEC24.md), [H01–H07](HARNESS-FAULT-REVIEW-DEC24.md). D18 approved trial only; actual frontend/API contracts may be preserved. Codex implements; no merge/deploy without owner approval.

## Reproduction: offline test only
Fresh venv, install `agno[os,sqlite]==3.3.6`, `pydantic-ai-harness==1.0.0`, `pydantic-ai-slim==2.84.0`, `PyJWT==2.15.1`, `httpx==0.29.0`. No external credentials; AGNO_TELEMETRY=false. Save script as adapter_probe.py. Run with no flags, then --disable-wrap and --disable-claim-gate individually expecting exit 1, restore flags. Compare JSON lines. 
```python
"""Offline integration spike, not a production adapter."""
import json
import secrets
import sys
from datetime import UTC, datetime, timedelta
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import jwt
from agno.agents.base import BaseExternalAgent
from agno.db.sqlite import SqliteDb
from agno.os import AgentOS, Authorization
from agno.run.agent import RunContentEvent
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field
from pydantic_ai import Agent, models
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import UsageLimits
from pydantic_ai_harness import WrapUpAtLimits

models.ALLOW_MODEL_REQUESTS = False

class Receipt(BaseModel):
    owner: str
    ndvi: float = Field(ge=-1, le=1)

class Claim(BaseModel):
    ndvi: float = Field(ge=-1, le=1)

class ProbeAgent(BaseExternalAgent):
    async def _arun_adapter(self, input, *, history=None, **kwargs):
        session = kwargs.get('session')
        if not session or session.user_id not in ('alice','bob'):
            raise ValueError('missing authorized scope')
        owner = session.user_id
        receipt = Receipt(owner=owner, ndvi=0.313 if owner=='alice' else 0.42)
        m = t = 0
        mode = str(input)
        def fake(_messages, info):
            nonlocal m
            m += 1
            if (mode == 'repeat' and (info.model_settings or {}).get('tool_choice') == 'none') or (mode != 'repeat' and m == 2):
                return ModelResponse(parts=[TextPart(Claim(ndvi=0.9 if mode=='forge' else receipt.ndvi).model_dump_json())])
            return ModelResponse(parts=[ToolCallPart('get_receipt', {}, tool_call_id=f't{m}')])
        runner = Agent(FunctionModel(fake), capabilities=[WrapUpAtLimits()] if '--disable-wrap' not in sys.argv else [])
        @runner.tool_plain
        def get_receipt() -> Receipt:
            nonlocal t
            t += 1
            return receipt
        result = await runner.run(mode, user_id=owner, usage_limits=UsageLimits(request_limit=3))
        claim = Claim.model_validate_json(result.output)
        if claim.ndvi != receipt.ndvi and '--disable-claim-gate' not in sys.argv:
            raise ValueError('claim-not-supported')
        return json.dumps({'scope':owner,'ndvi':claim.ndvi,'model_calls':m,'tool_calls':t})

    async def _arun_adapter_stream(self, input, *, history=None, **kwargs):
        # Only a verified final event, no fake token streaming.
        content = await self._arun_adapter(input, history=history, **kwargs)
        yield RunContentEvent(run_id=kwargs['run_id'], agent_id=self.get_id(), content=content)

def trial():
    with TemporaryDirectory() as temp:
        db=SqliteDb(db_file=str(Path(temp)/'probe.db'))
        key=secrets.token_hex(32)
        os=AgentOS(id='probe', db=db, agents=[ProbeAgent(id='cloudy',name='Cloudy',db=db)],
                   authorization=Authorization(verification_keys=[key],algorithm='HS256',verify_audience=True),
                   user_isolation=True)
        def headers(user):
            return {'Authorization':'Bearer '+jwt.encode({'sub':user,'aud':'probe','exp':datetime.now(UTC)+timedelta(minutes=5),'scopes':['agents:cloudy:run','sessions:read','sessions:write']},key,algorithm='HS256')}
        def call(c,user,session,mode):
            r=c.post('/agents/cloudy/runs',headers=headers(user),
                     data={'message':mode,'session_id':session,'user_id':'bob','stream':'false','background':'false'})
            obj=r.json()
            content=obj.get('content')
            try:
                receipt=json.loads(content or '') if isinstance(content,str) else content
            except ValueError:
                receipt=None
            return {'http':r.status_code,'status':obj.get('status'),'receipt':receipt,'detail':obj.get('detail')}
        with TestClient(os.get_app()) as c:
            a=call(c,'alice','a','normal')
            b=call(c,'bob','b','normal')
            repeat=call(c,'alice','a','repeat')
            forge=call(c,'alice','a','forge')
            foreign=call(c,'bob','a','normal')
            all_results={'normal_a':a,'normal_b':b,'repeat':repeat,'forged':forge,'foreign':foreign}
            print(json.dumps(all_results),flush=True)
            assert a['receipt']=={'scope':'alice','ndvi':0.313,'model_calls':2,'tool_calls':1}, 'trusted_user_and_valid_evidence'
            assert b['receipt']=={'scope':'bob','ndvi':0.42,'model_calls':2,'tool_calls':1}, 'other_legitimate_user'
            assert repeat['receipt']=={'scope':'alice','ndvi':0.313,'model_calls':3,'tool_calls':2}, 'wrap_at_exact_limit'
            assert forge['receipt'] is None and (forge['http']>=400 or forge['status'] in ('ERROR','error')), 'forged_claim_not_published'
            assert foreign['receipt'] is None and foreign['http'] in (403,404,409), 'cross_user_run_rejected'

print({p:version(p) for p in ('agno','pydantic-ai-harness','pydantic-ai-slim')},flush=True)
for _ in range(3):
    trial()
```
### Baseline
```json
{"normal_a": {"http": 200, "status": "COMPLETED", "receipt": {"scope": "alice", "ndvi": 0.313, "model_calls": 2, "tool_calls": 1}, "detail": null}, "normal_b": {"http": 200, "status": "COMPLETED", "receipt": {"scope": "bob", "ndvi": 0.42, "model_calls": 2, "tool_calls": 1}, "detail": null}, "repeat": {"http": 200, "status": "COMPLETED", "receipt": {"scope": "alice", "ndvi": 0.313, "model_calls": 3, "tool_calls": 2}, "detail": null}, "forged": {"http": 200, "status": "ERROR", "receipt": null, "detail": null}, "foreign": {"http": 404, "status": null, "receipt": null, "detail": "Session not found"}}
{"normal_a": {"http": 200, "status": "COMPLETED", "receipt": {"scope": "alice", "ndvi": 0.313, "model_calls": 2, "tool_calls": 1}, "detail": null}, "normal_b": {"http": 200, "status": "COMPLETED", "receipt": {"scope": "bob", "ndvi": 0.42, "model_calls": 2, "tool_calls": 1}, "detail": null}, "repeat": {"http": 200, "status": "COMPLETED", "receipt": {"scope": "alice", "ndvi": 0.313, "model_calls": 3, "tool_calls": 2}, "detail": null}, "forged": {"http": 200, "status": "ERROR", "receipt": null, "detail": null}, "foreign": {"http": 404, "status": null, "receipt": null, "detail": "Session not found"}}
{"normal_a": {"http": 200, "status": "COMPLETED", "receipt": {"scope": "alice", "ndvi": 0.313, "model_calls": 2, "tool_calls": 1}, "detail": null}, "normal_b": {"http": 200, "status": "COMPLETED", "receipt": {"scope": "bob", "ndvi": 0.42, "model_calls": 2, "tool_calls": 1}, "detail": null}, "repeat": {"http": 200, "status": "COMPLETED", "receipt": {"scope": "alice", "ndvi": 0.313, "model_calls": 3, "tool_calls": 2}, "detail": null}, "forged": {"http": 200, "status": "ERROR", "receipt": null, "detail": null}, "foreign": {"http": 404, "status": null, "receipt": null, "detail": "Session not found"}}
```
### Mutations
```
disable-wrap.log
{"normal_a": {"http": 200, "status": "COMPLETED", "receipt": {"scope": "alice", "ndvi": 0.313, "model_calls": 2, "tool_calls": 1}, "detail": null}, "normal_b": {"http": 200, "status": "COMPLETED", "receipt": {"scope": "bob", "ndvi": 0.42, "model_calls": 2, "tool_calls": 1}, "detail": null}, "repeat": {"http": 200, "status": "ERROR", "receipt": null, "detail": null}, "forged": {"http": 200, "status": "ERROR", "receipt": null, "detail": null}, "foreign": {"http": 404, "status": null, "receipt": null, "detail": "Session not found"}}
AssertionError: wrap_at_exact_limit
disable-claim-gate.log
{"normal_a": {"http": 200, "status": "COMPLETED", "receipt": {"scope": "alice", "ndvi": 0.313, "model_calls": 2, "tool_calls": 1}, "detail": null}, "normal_b": {"http": 200, "status": "COMPLETED", "receipt": {"scope": "bob", "ndvi": 0.42, "model_calls": 2, "tool_calls": 1}, "detail": null}, "repeat": {"http": 200, "status": "COMPLETED", "receipt": {"scope": "alice", "ndvi": 0.313, "model_calls": 3, "tool_calls": 2}, "detail": null}, "forged": {"http": 200, "status": "COMPLETED", "receipt": {"scope": "alice", "ndvi": 0.9, "model_calls": 2, "tool_calls": 1}, "detail": null}, "foreign": {"http": 404, "status": null, "receipt": null, "detail": "Session not found"}}
AssertionError: forged_claim_not_published
```
### SHA256 
- adapter_probe.py: 5b9afa3322784f269f4ddb00bb74ad2886730cf5e5c3af8dbe5b329389627d36
- baseline.jsonl = restored.jsonl: 6f8335feffb98f52d0c0e5889c617b467652a9f2f3b8f2b044763a4c0edae703
### Exact versions and source digests
```
agno==3.3.6
agnoctl==0.2.1
aiosqlite==0.22.1
annotated-doc==0.0.7
annotated-types==0.8.0
anyio==4.16.0
attrs==26.1.0
certifi==2026.11.20
click==8.5.1
croniter==8.0.1
docstring_parser==0.18.0
fastapi==0.168.4
genai-prices==0.4.1
greenlet==3.5.6
griffelib==2.5.0
h11==0.16.0
h2==4.4.1
hpack==4.2.0
httpcore==1.0.9
httpcore2==2.18.2
httpx==0.29.0
httpx2==2.18.2
hyperframe==6.2.1
idna==3.22
jsonschema==4.26.0
jsonschema-specifications==2025.9.1
logfire-api==6.3.0
markdown-it-py==4.4.0
mdurl==0.1.2
openinference-instrumentation==0.1.86
openinference-instrumentation-agno==1.2.9
openinference-semantic-conventions==0.1.48
opentelemetry-api==1.45.3
opentelemetry-instrumentation==0.66b3
opentelemetry-sdk==1.45.3
opentelemetry-semantic-conventions==0.66b3
packaging==26.4
prompt_toolkit==3.0.53
pydantic==2.14.4
pydantic-ai-harness==1.0.0
pydantic-ai-slim==2.84.0
pydantic-graph==2.84.0
pydantic-settings==2.16.4
pydantic_core==2.50.5
Pygments==2.21.1
PyJWT==2.15.1
python-dateutil==4.0.0
python-dotenv==1.2.4
python-multipart==0.0.37
pytz==2026.6
PyYAML==6.0.5
questionary==2.1.1
referencing==0.37.0
rich==15.0.0
rpds-py==2026.9.1
shellingham==1.5.4
SQLAlchemy==2.1.10
starlette==1.11.2
truststore==0.10.5
typer==0.29.5
typing-inspection==0.4.5
typing_extensions==4.16.0
tzdata==2026.6
uvicorn==0.58.0
wcwidth==0.9.6
websockets==17.4
wrapt==2.5.2
878ec6024ca56ad9a0cd7f0577a86fce705b70c57790c947e291e3abf9adc680  agno/agents/base.py
c7507024e8cd25d39c4fcaa1392d0ae04dba7892578ce021c2a29d48a24d60ae  agno/agent/protocol.py
```
