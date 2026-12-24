# Agno + Pydantic + DeepSeek live bridge test — Dec 24, 2026
User authorized small DeepSeek API testing at 22:53 IST, using previously provided test-only AI/ML API credential. No production credentials, no secrets stored in the repository, no app deployment. The model and provider are pinned to published model ID `deepseek/deepseek-v4.1-flash-1214` on AI/ML API; public model catalog confirmed that exact ID before authenticated retry. [Provider model ID reference](https://aimlapi.com/blog/kimi-k3-2-flash-vs-deepseek-v4-1-flash-1214); [official chat API](https://docs.aimlapi.com/api-references/text-models-llm); [Pydantic compatible provider](https://pydantic.dev/docs/ai/models/compatible-apis/).

## Tested path
Actual local AgentOS HTTP authenticated run endpoint → BaseExternalAgent → Pydantic AI (2.84.0) with Harness 1.0.0 WrapUpAtLimits and DetectLoops → real AI/ML API DeepSeek V4.1 Flash 1214 → one deterministic synthetic evidence tool → Pydantic claim schema AND deterministic receipt comparison → AgentOS completed result. Fixture user only; SQLite temporary DB, no external user/farm data. Full request hop and run status tested; not live science or a model benchmark.

## Actual records
First attempt: one intended transport dispatch, zero provider HTTP responses, ModelConnectionError in 1.67s; Agno HTTP200/ERROR, no receipt. Clean environment excluded host egress proxy. Public catalog connection through configured proxy confirmed HTTP200, exact ID present. Restored only normal network/CA settings and socksio dependency; one authorized live rerun, no SDK retries. No unbounded retries.

Successful rerun:
```json
{"requests": 2, "input_tokens": 749, "output_tokens": 68, "tools": 1}
{"http": 200, "run_status": "COMPLETED", "receipt": {"verified_claim": {"ndvi": 0.313, "water_status": "unknown"}, "fixture": true, "tool_calls": 1}, "seconds": 10.28, "dispatches": [{"max_output_tokens": 768, "body_bytes": 708}, {"max_output_tokens": 768, "body_bytes": 1218}], "provider_http": [200, 200]}
```
Real tool call and final answer: 817 reported tokens total, 10.28s local end-to-end. No confirmed billing receipt, so no exact charge asserted. No provider retry, three total attempted transport dispatches across both attempts (two HTTP200 confirmed). The owner-approved cheap test was bounded: explicit provider hostname, endpoint and model, max three request dispatches per run, each at most 768 output tokens and a small request body (16KB), total token limit 5000 checked by framework, 65s overall test timeout and no SDK retries. Not a general lifetime limit. Provider failure handled without invented result.

This is one real successful run. It does not establish multi-user concurrency, actual satellite data validity, false-claim rate, deep research or browser accuracy, crash/restart, streaming or aggregate child accounting. Previously isolated offline bridge has 15 HTTP cases and two mutation kills; test list and proof in [AGNO-PYDANTIC-BRIDGE-DEC24](AGNO-PYDANTIC-BRIDGE-DEC24.md). Do not move to production until completed H01–H07 and live scenario evals. Core, adapter and runtime remain separate; owner decision D18 is layered trial, not migration approval. No more provider use without specific test need and authorization.

## Reproduction
Use isolated venv pinned below; supply authorized test credential interactively using hidden input. Never commit .env, credential, authorization headers, or real farmer prompts. Script exact SHA256 b6358104da9bfcc9300cb31b16f3833b6460018d299577aed84a4e0b8bfe30c2. Original successful execution used configured HTTPS proxy/CA, but don't hardcode network settings. No claim that requests can execute without authorized key or network.
```python
"""One authorized live test. Secret read via stdin, never persisted."""
import asyncio
import json
import secrets
import getpass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import httpx2
import jwt
from agno.agents.base import BaseExternalAgent
from agno.db.sqlite import SqliteDb
from agno.os import AgentOS, Authorization
from fastapi.testclient import TestClient
from openai import AsyncOpenAI
from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai_compatible import OpenAICompatibleProvider
from pydantic_ai.usage import UsageLimits
from pydantic_ai_harness import DetectLoops, WrapUpAtLimits

KEY = getpass.getpass("Test key: ").strip()
if not KEY:
    raise SystemExit('No test credential supplied')
MODEL = 'deepseek/deepseek-v4.1-flash-1214'
api_requests = []
api_statuses = []

async def enforce_dispatch(request):
    body = json.loads(request.content)
    if (request.url.host != 'api.aimlapi.com' or request.url.path != '/v1/chat/completions'
            or body.get('model') != MODEL or len(api_requests) >= 3):
        raise RuntimeError('dispatch refused')
    limit = body.get('max_tokens', body.get('max_completion_tokens'))
    if not isinstance(limit,int) or limit > 768 or len(request.content)>16000:
        raise RuntimeError('request budget refused')
    api_requests.append({'max_output_tokens':limit,'body_bytes':len(request.content)})

async def response_status(resp):
    api_statuses.append(resp.status_code)

class Claim(BaseModel):
    ndvi: float = Field(ge=-1, le=1)
    water_status: str

class LiveAgent(BaseExternalAgent):
    async def _arun_adapter(self, input, *, history=None, **kwargs):
        session=kwargs['session']
        if session.user_id != 'fixture-user':
            raise ValueError('scope denied')
        count=0
        async with httpx2.AsyncClient(event_hooks={'request':[enforce_dispatch], 'response':[response_status]},timeout=20) as http:
            sdk=AsyncOpenAI(api_key=KEY,base_url='https://api.aimlapi.com/v1',http_client=http,max_retries=0,timeout=20)
            provider=OpenAICompatibleProvider('aimlapi',openai_client=sdk)
            model=OpenAIChatModel(MODEL,provider=provider)
            runner=Agent(model,instructions="You are testing a synthetic area. You must call get_evidence before answering. Return JSON only with ndvi (number) and water_status (unknown when new flooding is not confirmed). Never invent evidence.",
                         capabilities=[WrapUpAtLimits(),DetectLoops(action='error')], model_settings={'max_tokens':768,'max_retries':0})
            @runner.tool_plain
            def get_evidence() -> dict:
                """Fetch the verified synthetic fixture, not a live observation."""
                nonlocal count
                count+=1
                return {'ndvi':0.313,'water_status':'unknown','source':'synthetic test fixture','observation_only':True}
            try:
                result=await asyncio.wait_for(runner.run(str(input),user_id=session.user_id,
                    usage_limits=UsageLimits(request_limit=3,total_tokens_limit=5000)),timeout=65)
                usage=result.usage
                usage=usage() if callable(usage) else usage
                print(json.dumps({'requests':usage.requests,'input_tokens':usage.input_tokens,'output_tokens':usage.output_tokens,'tools':count}),flush=True)
                raw=result.output.strip()
                if raw.startswith('```'):
                    raw=raw.strip('`').removeprefix('json').strip()
                claim=Claim.model_validate_json(raw)
                if count<1 or claim.ndvi!=0.313 or claim.water_status!='unknown':
                    raise ValueError('unsupported-or-missing-evidence')
                return json.dumps({'verified_claim':claim.model_dump(),'fixture':True,'tool_calls':count})
            except Exception as exc:
                print(json.dumps({'exception_type':type(exc).__name__,'status_code':getattr(exc,'status_code',None),'tools':count}),flush=True)
                raise RuntimeError('live-probe-error:' + type(exc).__name__) from None

with TemporaryDirectory() as temp:
    db=SqliteDb(db_file=str(Path(temp)/'live.db'))
    local_secret=secrets.token_hex(32)
    os=AgentOS(id='probe',db=db,agents=[LiveAgent(id='cloudy',name='Cloudy',db=db)],
               authorization=Authorization(verification_keys=[local_secret],algorithm='HS256',verify_audience=True),
               user_isolation=True)
    token=jwt.encode({'sub':'fixture-user','aud':'probe','exp':datetime.now(UTC)+timedelta(minutes=5),'scopes':['agents:cloudy:run']},local_secret,algorithm='HS256')
    start=monotonic()
    with TestClient(os.get_app()) as c:
        r=c.post('/agents/cloudy/runs',headers={'Authorization':'Bearer '+token},data={'message':'Get NDVI and check whether new flooding is confirmed for this synthetic fixture. Return the JSON requested.','session_id':'synthetic-live','stream':'false','background':'false'})
        data=r.json()
        try:
            receipt=json.loads(data.get('content') or '')
        except (ValueError,TypeError):
            receipt=None
        print(json.dumps({'http':r.status_code,'run_status':data.get('status'),'receipt':receipt,'seconds':round(monotonic()-start,2),'dispatches':api_requests,'provider_http':api_statuses}),flush=True)
```
```
agno==3.3.6
agnoctl==0.2.1
fastapi==0.168.4
httpcore==1.0.9
httpcore2==2.18.2
httpx==0.29.0
httpx2==2.18.2
openai==3.76.1
pydantic==2.14.4
pydantic-ai-harness==1.0.0
pydantic-ai-slim==2.84.0
PyJWT==2.15.1
socksio==1.0.0
SQLAlchemy==2.1.10
```
