# Shared multi-user agent runtimes — 24 December 2026
**Research-only evaluation, not a runtime migration.** Owner rejected Hermes as Cloudy's shared production backend (D16). Clarification: a separate VM per user is not mandatory, but Hermes' security boundary requires actual OS/container separation if users do not trust each other. Cloudy must reuse a shared pool of workers and store separately authorized persistent farmer sessions. Model quality is not guaranteed by harness choice.

## Ranked shortlist for the clarified requirement
| Project / verified release | Reuse | Fit for Cloudy |
|---|---|---|
| Agno AgentOS 3.3.6 (Dec 23) | Python/FastAPI multi-user runtime, JWT/RBAC, authenticated session ownership, agent/team tools, memory, durable Postgres queue, approval/resume, telemetry, scheduled work | **First shared-service challenger.** Existing Python Earth-in adapters can remain unchanged. Test all claims below before ADR. |
| Mastra (Dec 18 latest grouped release) | TypeScript service/agents, resource/thread memory, persistent workflows, resumable streams, background jobs and auth/FGA | Strong shared-service alternative; new TS runtime and storage/coordination adapters. Auth checks on HTTP and direct SDK are distinct. |
| Pydantic AI Harness 1.0.0 (Dec 23) | Composable Python runtime: loop handling, typed tools, memory, subagents, checkpoints, compaction; separate durable execution engine | Strong customizable library if ready-made AgentOS doesn't meet reliability gates. Prior offline proof in HARNESS-SHORTLIST-DEC24.md. |
| Pi / Pi Durable 1.11.0 (Dec 21) | JS durable task runtime, committed transcript, child tasks, state, recovery, compaction and client reconnect | Very promising architecture, but publisher marks the durable API experimental. Need host-side tenancy, storage/worker system and permission policy; no built-in Postgres backend in pinned storage table. Do not adopt unstable runtime blindly. |
| OpenHands app 1.60.0 (Dec 24), SDK 1.73.1 (Dec 18) | Software agent, tool plugins, event persistence, containerized remote workspace, agent-server auth | Good on-demand technical/research execution worker if required; coding-centric, not necessary for every farmer chat. Enterprise controls are not assumed free/open in SDK. |
| Hermes 1.1.0 (Dec 23) | Personal memory, skills, delegation and job API, SSE status, queued turns/steer/stop | Rejected as shared production core (D16). Reference for interaction and safety; do not use profiles as tenant boundary. |
| OpenClaw 2026.12.20 stable, Dec 24 beta available | Personal agent, messaging, schedules/browser, plugin mechanisms | Its stated trust model is individual/trusted team; not shared service for unrelated farmers. |
| DeerFlow / Letta Code / NVIDIA NOCA | Research, stateful memory, isolated computer execution | Reference or optional specialist. DeerFlow requires LangGraph (owner excludes); Letta V1 server retired, current app server separate Node runtime. NOCA optional specialist only. |

Primary sources: [Agno release 3.3.6](https://github.com/agno-agi/agno/releases/tag/v3.3.6) and [PyPI](https://pypi.org/project/agno/3.3.6/) (Apache 2.0); [AgentOS](https://docs.agno.com/agent-os/overview), [user isolation](https://docs.agno.com/guide/isolate-user-data), [multi-framework](https://docs.agno.com/agent-os/multi-framework/overview). [Mastra releases](https://github.com/mastra-ai/mastra/releases), [durable agents](https://mastra.ai/docs/harness/durable-agents), [resumable streams](https://mastra.ai/docs/agents/resumable-streams), [memory](https://mastra.ai/docs/memory/overview), [FGA](https://mastra.ai/docs/auth/fga). [Pi v1.11.0 release](https://github.com/earendil-works/pi/releases/tag/v1.11.0), [pinned durable package](https://github.com/earendil-works/pi/blob/v1.11.0/packages/durable/README.md), [Pi sample cloud app](https://github.com/earendil-works/pi-durable-cloudflare) (demo open access, not secure product). [OpenHands app](https://github.com/OpenHands/OpenHands/releases/tag/v1.60.0), [SDK](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.73.1), [remote conversation](https://docs.openhands.dev/sdk/arch/conversation), [persistent events](https://docs.openhands.dev/sdk/guides/convo-persistence), [server JWT](https://docs.openhands.dev/sdk/guides/agent-server/public-key-auth), [container workspaces](https://docs.openhands.dev/sdk/guides/agent-server/docker-sandbox). [Hermes v1.1.0](https://github.com/NousResearch/hermes-agent/releases/tag/v1.1.0), [security §2.6](https://github.com/NousResearch/hermes-agent/blob/v1.1.0/SECURITY.md), [native run API](https://github.com/NousResearch/hermes-agent/blob/v1.1.0/apps/docs/content/en/user-guide/features/api-server.md). [OpenClaw trust](https://docs.openclaw.ai/gateway/security/trust-model), [releases](https://github.com/openclaw/openclaw/releases). See prior shortlist for ADK, Pydantic, DBOS, NOCA, Letta and DeerFlow sources.

## Concrete implications
Hermes' native run endpoint, idempotent submission and progress API are useful examples. Its documented restarted canonical run can become unknown, require a resolution step, and block following session work; unconsumed SSE buffers expire after five minutes. Do not confuse disconnect handling with transparent crash recovery. Pi Durable's retry/restart accounting and child state are promising; API stability, durable storage under multiple writers and global reservation must be verified. OpenHands remote worker can be isolated by workspace rather than requiring a whole desktop per farmer, but do not put its general-purpose shell in everyday agricultural chat.

Agno AgentOS can reduce custom state engineering: [durable queue](https://docs.agno.com/agent-os/background-execution/durable-queue) records accepted work, leases it, serializes per-session work, offers retries and uses Postgres fencing for run writes. [Cross-replica coordination](https://docs.agno.com/agent-os/background-execution/multi-replica) needs Redis/Valkey or equivalent for seamless cross-replica live events/cancellation; Postgres stores durable records and queue. This conflicts with the prior no-default-Redis preference only if a chosen deployment truly requires multi-replica streaming; still an open architecture decision. The default queue attempt count is one; a crash fails unless configured for retry. Eligible tool-batch checkpoints can avoid some reruns, but no external exactly-once guarantee. Model and job retries multiply (two job attempts times three provider attempts can equal six); [tool-call limit](https://docs.agno.com/tools/tool-call-limit) is not aggregate across a team or human continuation. Therefore keep Cloudy run/global budget reservations, idempotent Earth-in calls, scoped tools, event dedup, claims gates, and scoped domain memory. Never trust a supplied user_id or expose raw Agno endpoints without explicit gateway/server policy. [Custom authorization](https://docs.agno.com/agent-os/security/authorization/custom-authorization) is not a filter for arbitrary external SQL, tools or files.

## Independent actual API test (Agno 3.3.6)
Package installed in isolated Python 3.12.16 venv, local FastAPI TestClient and fresh SQLite DB each trial. No network server, actual LLM calls, real user data, or API secrets. Test JWTs are generated at runtime; telemetry disabled. Used current Authorization type, user_isolation enabled, issuer/audience signed verification. No model runs. 16 HTTP calls per trial; three trials (48 calls) and 8 named assertions per trial, plus opposite configuration mutation and restored retest.
- Legitimate Alice/Bob session creation 201, list each own session only, direct own read 200.
- Alice supplied Bob as owner; API used Alice verified subject.
- Foreign direct read 404. Reusing another user's session ID 409: don't expose user-selected IDs, generate opaque server-side IDs and authorize mapping; cannot claim no existence leak for arbitrary raw session IDs.
- Anonymous/wrong audience 401, missing JWT sub 403. Older docs warn about missing subject; this exact pinned behavior rejects it. Keep strict issuer checks regardless.
- Foreign delete returns idempotent 204, identical to missing session, **Alice still sees her row**. Bob with read-only scope gets 403 on own delete; Bob with delete scope deletes own row (204, subsequent 404).
- Disabling `user_isolation` in disposable config made both lists expose both fake rows; Bob saw Alice's row and deleted it. Missing subject now saw both. Named `list_tenant_isolation` assertion fails (exit 1). Restoration exit 0, three JSON receipts byte-identical to baseline; Ruff passed.
- Initial setup failed because default model package was absent; installed dependency, no model used. Initial own delete wrongly expected success without delete scope; corrected permission and explicitly tested that denied path. Initial cross-delete status oracle wrongly required 403/404, corrected to check actual row retained and indistinguishable from nonexistent deletion. These are setup/oracle corrections, not product vulnerabilities.

Baseline confirms the API isolation gates tested, not Postgres RLS, multi-replica recovery, scoped memory retrieval, tool isolation, provider support, cost or accuracy. The actual farm evidence and H01–H07 remain release gates.

## Strong harness without inventing facts
Use one maintained runtime, not multiple nested generic loops. Separate agent identity/state from worker allocation. Delegate via restricted tenant/run-specific tools; do not give a general shell or raw database access by default. Keep deterministic Earth-in computation and authoritative receipt store separate. Tool calls carry observation date, area version, units, coverage, native pixel support, validity/license, data-vs-prediction; report rendering admits only backed claims. An agent must distinguish missing/partial/inapplicable data, ask for clarification if necessary, and never write unsupported certainty. If model gets stuck on a tool or cap, return verified partial evidence, not generic error or fabricated answer. A harness can reduce loop/runtime errors; it cannot make a model's answer scientifically correct.

**Proposed comparative gate:** Agno vs ADK vs Pydantic Harness on identical scripted cases H01–H07, plus 10 concurrent authenticated users, private scoped sessions, cross-user memory and tools, paused child and different subchat, worker death after receipt and during provider dispatch, retry caps, replay and cancellation across 2 replicas. Measure request count, tool calls, elapsed p50/p95, duplicates, late/invalid evidence, false-positive denials, claim support. For scientific accuracy use independent ground truth and cutoff-safe replay; forbidden evidence intentionally inserted, model refusal/partial measured. Later run approved low-cost same models on exact same prompts and tool contracts, not developer marketing scores. No production deployment or paid model calls authorized. No migration selected yet; user wants tested prebuilt runtime plus narrowly custom science/tenant controls.

## Reproducible offline test
In a new venv install `agno[os,sqlite]==3.3.6`, `openai==3.76.1`, `PyJWT==2.15.1`, `httpx==0.29.0` (full freeze below). Set AGNO_TELEMETRY=false with no provider credentials. Save script as probe.py, run normally, then `--disable-isolation` (expect nonzero), restore normal. Extract JSON lines; compare byte-for-byte. Test only; not application implementation.

```python
"""Independent local AgentOS API boundary probe; no model runs."""
import json
import secrets
import sys
from datetime import UTC, datetime, timedelta
from importlib.metadata import version
from tempfile import TemporaryDirectory
from pathlib import Path

import jwt
from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.os import AgentOS, Authorization
from fastapi.testclient import TestClient

def trial(isolation):
    with TemporaryDirectory() as temp:
        key = secrets.token_hex(32)
        ident = 'cloudy-probe'
        db = SqliteDb(db_file=str(Path(temp) / 'test.db'))
        os = AgentOS(id=ident, agents=[Agent(id='cloudy', db=db)], db=db,
                     user_isolation=isolation,
                     authorization=Authorization(verification_keys=[key], algorithm='HS256',
                       verify_audience=True, issuer='cloudy-probe-issuer'))
        def auth(sub, **override):
            claims = {'iss': 'cloudy-probe-issuer', 'aud': ident, 'exp': datetime.now(UTC)+timedelta(minutes=5),
                      'scopes': ['sessions:read','sessions:write','sessions:delete']}
            if sub is not None:
                claims['sub'] = sub
            claims.update(override)
            return {'Authorization': 'Bearer ' + jwt.encode(claims, key, algorithm='HS256')}
        with TestClient(os.get_app()) as c:
            alice, bob = auth('alice'),auth('bob')
            a = c.post('/sessions?type=agent', json={'session_id':'farm-a','agent_id':'cloudy','user_id':'bob'}, headers=alice)
            b = c.post('/sessions?type=agent', json={'session_id':'farm-b','agent_id':'cloudy'}, headers=bob)
            al = c.get('/sessions?type=agent', headers=alice)
            bl = c.get('/sessions?type=agent', headers=bob)
            own = c.get('/sessions/farm-a?type=agent', headers=alice)
            foreign = c.get('/sessions/farm-a?type=agent', headers=bob)
            anonymous = c.get('/sessions?type=agent')
            no_sub = c.get('/sessions?type=agent', headers=auth(None))
            wrong_aud = c.get('/sessions?type=agent', headers=auth('alice',aud='bad'))
            collision = c.post('/sessions?type=agent', json={'session_id':'farm-a','agent_id':'cloudy'},headers=bob)
            cross_delete = c.delete('/sessions/farm-a?type=agent', headers=bob)
            missing_delete = c.delete('/sessions/nonexistent?type=agent', headers=bob)
            still_own = c.get('/sessions/farm-a?type=agent', headers=alice)
            no_delete_scope = c.delete('/sessions/farm-b?type=agent', headers=auth('bob',scopes=['sessions:read']))
            own_delete = c.delete('/sessions/farm-b?type=agent', headers=bob)
            removed = c.get('/sessions/farm-b?type=agent', headers=bob)
            def ids(resp):
                return sorted(r['session_id'] for r in resp.json().get('data', [])) if resp.status_code==200 else []
            result={'create_a':a.status_code, 'create_b':b.status_code,
                    'owner_a':a.json().get('user_id'), 'a_visible':ids(al),'b_visible':ids(bl),
                    'own':own.status_code,'foreign':foreign.status_code,'anonymous':anonymous.status_code,
                    'missing_sub':no_sub.status_code,'missing_sub_visible':ids(no_sub),
                    'wrong_aud':wrong_aud.status_code, 'collision':collision.status_code,
                    'cross_delete':cross_delete.status_code,'missing_delete':missing_delete.status_code, 'still_own':still_own.status_code,
                    'no_delete_scope':no_delete_scope.status_code,'own_delete':own_delete.status_code, 'removed':removed.status_code}
            print(json.dumps(result), flush=True)
            assert a.status_code==201 and b.status_code==201, 'create_allowed'
            assert a.json().get('user_id')=='alice', 'verified_owner_override'
            assert ids(al)==['farm-a'] and ids(bl)==['farm-b'], 'list_tenant_isolation'
            assert own.status_code==200 and foreign.status_code==404, 'direct_tenant_isolation'
            assert anonymous.status_code in (401,403) and wrong_aud.status_code in (401,403) and no_sub.status_code in (401,403), 'token_rejection'
            assert collision.status_code in (403,404,409,422), 'collision_denied'
            assert cross_delete.status_code==missing_delete.status_code and still_own.status_code==200 and still_own.json().get('user_id')=='alice', 'cross_delete_no_effect_or_existence_leak'
            assert no_delete_scope.status_code==403 and own_delete.status_code in (200,204) and removed.status_code==404, 'own_delete_allowed_only_with_scope'
            return result

print('agno',version('agno'), flush=True)
for _ in range(3):
    trial('--disable-isolation' not in sys.argv)
```

### Baseline (3 identical receipts)
```json
{"create_a": 201, "create_b": 201, "owner_a": "alice", "a_visible": ["farm-a"], "b_visible": ["farm-b"], "own": 200, "foreign": 404, "anonymous": 401, "missing_sub": 403, "missing_sub_visible": [], "wrong_aud": 401, "collision": 409, "cross_delete": 204, "missing_delete": 204, "still_own": 200, "no_delete_scope": 403, "own_delete": 204, "removed": 404}
{"create_a": 201, "create_b": 201, "owner_a": "alice", "a_visible": ["farm-a"], "b_visible": ["farm-b"], "own": 200, "foreign": 404, "anonymous": 401, "missing_sub": 403, "missing_sub_visible": [], "wrong_aud": 401, "collision": 409, "cross_delete": 204, "missing_delete": 204, "still_own": 200, "no_delete_scope": 403, "own_delete": 204, "removed": 404}
{"create_a": 201, "create_b": 201, "owner_a": "alice", "a_visible": ["farm-a"], "b_visible": ["farm-b"], "own": 200, "foreign": 404, "anonymous": 401, "missing_sub": 403, "missing_sub_visible": [], "wrong_aud": 401, "collision": 409, "cross_delete": 204, "missing_delete": 204, "still_own": 200, "no_delete_scope": 403, "own_delete": 204, "removed": 404}
```
### Mutation
```
{"create_a": 201, "create_b": 201, "owner_a": "alice", "a_visible": ["farm-a", "farm-b"], "b_visible": ["farm-a", "farm-b"], "own": 200, "foreign": 200, "anonymous": 401, "missing_sub": 200, "missing_sub_visible": ["farm-a", "farm-b"], "wrong_aud": 401, "collision": 409, "cross_delete": 204, "missing_delete": 204, "still_own": 404, "no_delete_scope": 403, "own_delete": 204, "removed": 404}
AssertionError: list_tenant_isolation
```
### SHA256
- probe.py: 2ef3151670274b881a3545ec630b5d25a31973995ea043b30e03312f912c0892
- baseline.jsonl = restored.jsonl: e24c128be78da8feeba8d7dae1786c2b63bafd3b1dcbcf8007417ed527b05dd4

### Package freeze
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
greenlet==3.5.6
h11==0.16.0
h2==4.4.1
hpack==4.2.0
httpcore==1.0.9
httpcore2==2.18.2
httpx==0.29.0
httpx2==2.18.2
hyperframe==6.2.1
idna==3.22
jiter==0.21.0
jsonschema==4.26.0
jsonschema-specifications==2025.9.1
markdown-it-py==4.4.0
mdurl==0.1.2
openai==3.76.1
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
sniffio==1.3.1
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
```
