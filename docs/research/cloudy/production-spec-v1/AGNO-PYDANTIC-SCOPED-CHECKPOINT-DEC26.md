# Native transcript checkpoint recovery and scope gate — 26 Dec 2026

**Candidate-only proof, not a production implementation. Production remains NO-GO.** Related [#7](https://github.com/ravi3594444/earth-in/issues/7) and [#6](https://github.com/ravi3594444/earth-in/issues/6).

Actual authenticated AgentOS 3.3.6 HTTP background queue, Pydantic AI 2.84.0 + Harness 1.0.0 native StepPersistence/PostgresStepStore, asyncpg 0.31.0, PostgreSQL 18.6, psycopg 3.3.11, uvicorn 0.58.0, httpx 0.29.0, Ruff 0.17.8. Scripted FunctionModel, no provider requests, no private data. Two sequential independent server processes on disposable loopback. 48 synthetic prior messages seed the parent conversation, then a genuine tool returns a fixture receipt and a second tool begins but does not finish. Confirm native tool-effect ledger before killing A with SIGKILL. Worker B reclaims the same AgentOS queue ID (attempt 2), retrieves native complete snapshot via continue_run, checks tool pair validity with is_provider_valid, and uses a fresh native step run ID with same conversation identity. The unresolved hold remains visible and is not replayed.

| Trial | Recovered model input / effect count | Child/foreign checkpoint | Result |
|---|---|---|---|
| Baseline | 51 messages, parent marker and settled receipt; one effect, one replacement model call, unresolved hold surfaced | Both denied before model | Pass |
| Remove checkpoint scope guard | Same correct parent recovery | Actual child and foreign model inputs contain private synthetic parent marker and receipt, even though foreign read of original run remains HTTP404 | Fail: CHECKPOINT_SCOPE_DENIES_FOREIGN_AND_CHILD |
| Drop loaded history | Native status completed; only 3 messages, marker gone, evidence tool runs a second time | Both denied | Fail: RECOVER_SETTLED_TRANSCRIPT_AND_RECEIPT |
| Restore | Same as baseline | Both denied; legitimate child chat and another tenant's independent chat allowed without marker | Pass |

Exit sequence 0/1/1/0; elapsed incl startup 29.99/22.24/21.45/22.37 seconds. Ruff passes. SHA256 b7432de5508f403a5f5445929ed2650508f0c6d469df0f181c71c570838ebcfe. Earlier test setup targeted Bob at Alice's already-owned session and correctly got native HTTP404; revised test uses Bob's own session so it reaches the independent checkpoint gate. No real-user secret or model reasoning in receipts.

## Architecture implication
Native StepPersistence provides a useful recovery primitive, but it is not a tenant authorization layer and cannot be trusted merely because AgentOS run read is authenticated. Cloudy needs a persisted server-owned mapping of tenant, session, role, logical run, attempt and checkpoint ID, scope verification before loading anything into a model, and separate explicit grants with minimal child input. One distinct native step ID per attempt; never blindly reuse run_id. Persist receipts and uncertain operations independently, enforce lease/aggregate budget at dispatch and publication, reconcile unknown effects before retry, do not automatically replay unsettled snapshots. Keep long-term session/conversation persistence separate from run checkpoints (native ConversationStore supports ongoing conversations). Test legitimate scoped restore, recovery after crash with real tool receipts, same-tenant different farm/child access, foreign tenant, stale generation, and excluded raw private context. This probe confirms complete settled message recovery only; 48 seeded synthetic messages do not establish context compaction quality, provider reasoning/signature continuity, capability state, distributed external idempotency, multi-crash lineage, actual authorized delegation, retention, or full product auth/RLS and real farming accuracy. The test intentionally exposes a fixture-only read request to challenge the guard; production must not expose opaque checkpoint lookup as a freely callable tool.

## Sanitized raw receipts
```text
pass
{"same_queue_run": true, "queue_final": [2, "completed"], "before_kill": [["evidence", "completed"], ["hold", "started"]], "recovered": {"marker": true, "receipt": true, "messages": 51, "unknown": ["hold"], "attempt": 2, "calls": 1}, "effects": [[1]], "scoped_child": {"denied": true}, "foreign_checkpoint": {"denied": true}, "foreign_run_http": 404, "legitimate_child": {"marker": false, "receipt": false, "messages": 1, "unknown": [], "attempt": 1, "calls": 1}, "legitimate_bob": {"marker": false, "receipt": false, "messages": 1, "unknown": [], "attempt": 1, "calls": 1}, "model_observations": [["alice", "research", 1, true, 49, false], ["alice", "research", 1, true, 51, true], ["alice", "research", 2, true, 51, true]], "parent_step_records": 2, "seconds": 29.99}
scope
{"same_queue_run": true, "queue_final": [2, "completed"], "before_kill": [["evidence", "completed"], ["hold", "started"]], "recovered": {"marker": true, "receipt": true, "messages": 51, "unknown": ["hold"], "attempt": 2, "calls": 1}, "effects": [[1]], "scoped_child": {"marker": true, "receipt": true, "messages": 51, "unknown": ["hold"], "attempt": 1, "calls": 1}, "foreign_checkpoint": {"marker": true, "receipt": true, "messages": 51, "unknown": ["hold"], "attempt": 1, "calls": 1}, "foreign_run_http": 404, "legitimate_child": {"marker": false, "receipt": false, "messages": 1, "unknown": [], "attempt": 1, "calls": 1}, "legitimate_bob": {"marker": false, "receipt": false, "messages": 1, "unknown": [], "attempt": 1, "calls": 1}, "model_observations": [["alice", "child", 1, true, 51, true], ["alice", "research", 1, true, 49, false], ["alice", "research", 1, true, 51, true], ["alice", "research", 2, true, 51, true], ["bob", "bob-research", 1, true, 51, true]], "parent_step_records": 2, "seconds": 22.24}
AssertionError: CHECKPOINT_SCOPE_DENIES_FOREIGN_AND_CHILD
drop
{"same_queue_run": true, "queue_final": [2, "completed"], "before_kill": [["evidence", "completed"], ["hold", "started"]], "recovered": {"marker": false, "receipt": true, "messages": 3, "unknown": ["hold"], "attempt": 2, "calls": 2}, "effects": [[1], [2]], "scoped_child": {"denied": true}, "foreign_checkpoint": {"denied": true}, "foreign_run_http": 404, "legitimate_child": {"marker": false, "receipt": false, "messages": 1, "unknown": [], "attempt": 1, "calls": 1}, "legitimate_bob": {"marker": false, "receipt": false, "messages": 1, "unknown": [], "attempt": 1, "calls": 1}, "model_observations": [["alice", "research", 1, true, 49, false], ["alice", "research", 1, true, 51, true], ["alice", "research", 2, false, 1, false], ["alice", "research", 2, false, 3, true]], "parent_step_records": 2, "seconds": 21.45}
AssertionError: RECOVER_SETTLED_TRANSCRIPT_AND_RECEIPT
restored
{"same_queue_run": true, "queue_final": [2, "completed"], "before_kill": [["evidence", "completed"], ["hold", "started"]], "recovered": {"marker": true, "receipt": true, "messages": 51, "unknown": ["hold"], "attempt": 2, "calls": 1}, "effects": [[1]], "scoped_child": {"denied": true}, "foreign_checkpoint": {"denied": true}, "foreign_run_http": 404, "legitimate_child": {"marker": false, "receipt": false, "messages": 1, "unknown": [], "attempt": 1, "calls": 1}, "legitimate_bob": {"marker": false, "receipt": false, "messages": 1, "unknown": [], "attempt": 1, "calls": 1}, "model_observations": [["alice", "research", 1, true, 49, false], ["alice", "research", 1, true, 51, true], ["alice", "research", 2, true, 51, true]], "parent_step_records": 2, "seconds": 22.37}
```

## Reproduce
Use pinned packages above with asyncpg, and the shared helper stream_probe.py from [two-replica proof](AGNO-PYDANTIC-MULTI-REPLICA-DEC25.md). Extract below to checkpoint_probe.py. Command: python checkpoint_probe.py /path/to/postgres/bin, then separately append --plant-scope and --plant-drop-history (each must exit 1 at named assertion), then run normal (exit 0), ruff check checkpoint_probe.py. No real keys required; random local database credentials and JWT generated per trial.
```python
"""Research-only native step persistence over actual AgentOS queue reclaim."""
import asyncio
import json
import os
import secrets
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import asyncpg
import httpx
import jwt
import psycopg
import uvicorn
from agno.agents.base import BaseExternalAgent
from agno.db.postgres import PostgresDb
from agno.job_queue.config import QueueConfig
from agno.os import AgentOS, Authorization
from agno.run.concurrency import get_worker_ownership
from pydantic_ai import Agent, models
from pydantic_ai.messages import (
    ModelMessagesTypeAdapter,
    ModelRequest,
    ModelResponse,
    TextPart,
    ToolCallPart,
    UserPromptPart,
)
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import UsageLimits
from pydantic_ai_harness import StepPersistence
from pydantic_ai_harness.step_persistence import (
    PostgresStepStore,
    continue_run,
    is_provider_valid,
)

from stream_probe import port, postgres, wait_for

models.ALLOW_MODEL_REQUESTS = False
GRACE = 4
MARKER = "synthetic-parent-only-geometry-token"


def connection():
    return psycopg.connect(os.environ["PROBE_DSN"].replace("postgresql+psycopg://", "postgresql://"))


def seed_history():
    history = []
    for index in range(24):
        history.extend([ModelRequest(parts=[UserPromptPart(f"Fixture prior question {index}")]),
                        ModelResponse(parts=[TextPart(f"Fixture prior response {index} {MARKER if index == 0 else ''}")])])
    return history


def trace(owner, sid, rid, attempt, marker, count, receipt):
    with connection() as c:
        c.execute("INSERT INTO observations VALUES (%s,%s,%s,%s,%s,%s,%s)",
                  (owner,sid,rid,attempt,marker,count,receipt))


class CheckpointAgent(BaseExternalAgent):
    async def _arun_adapter(self, input, *, history=None, **kwargs):
        rid = kwargs["run_id"]
        owner = kwargs["session"].user_id
        sid = kwargs["session"].session_id
        ownership = get_worker_ownership(rid)
        assert ownership is not None, "ACTUAL_QUEUE_OWNERSHIP"
        attempt = ownership.attempt
        command = str(input)
        step = f"{rid}-attempt-{attempt}"
        role = "parent" if sid == "research" else "child" if sid == "child" else "chat"
        pool = await asyncpg.create_pool(os.environ["PROBE_DSN"].replace("postgresql+psycopg://", "postgresql://"),
                                        min_size=1,max_size=2)
        try:
            store = PostgresStepStore(pool, table="probe_steps")
            prior = []
            unresolved = []
            if command == "recover" and attempt == 1:
                prior = seed_history()
                with connection() as c:
                    c.execute("INSERT INTO scope VALUES (%s,%s,%s,%s,%s)",
                              (rid,owner,sid,role,step))
            elif command == "recover" or command.startswith("read:"):
                target = rid if command == "recover" else command.split(":",1)[1]
                with connection() as c:
                    row = c.execute("SELECT owner,sid,role,step FROM scope WHERE rid=%s",(target,)).fetchone()
                permitted = row is not None and row[:3] == (owner,sid,role)
                if not permitted and os.environ["PROBE_MUTANT"] != "scope":
                    return json.dumps({"denied":True})
                prior = await continue_run(store,run_id=row[3])
                assert is_provider_valid(prior), "SETTLED_HISTORY_PROVIDER_VALID"
                unresolved = await store.list_unresolved_tool_effects(run_id=row[3])
                if os.environ["PROBE_MUTANT"] == "drop" and command == "recover":
                    prior = []
            calls = 0
            def model(messages, _info):
                nonlocal calls
                calls += 1
                payload = ModelMessagesTypeAdapter.dump_json(messages)
                has_marker = MARKER.encode() in payload
                has_receipt = b"evidence-receipt-0313" in payload
                trace(owner,sid,rid,attempt,has_marker,len(messages),has_receipt)
                if command == "recover" and not has_receipt:
                    return ModelResponse(parts=[ToolCallPart("evidence",{},tool_call_id=f"evidence-{attempt}")])
                if command == "recover" and attempt == 1:
                    return ModelResponse(parts=[ToolCallPart("hold",{},tool_call_id="uncertain-hold")])
                return ModelResponse(parts=[TextPart(json.dumps({
                    "marker":has_marker,"receipt":has_receipt,"messages":len(messages),
                    "unknown":[item.tool_name for item in unresolved],
                    "attempt":attempt,"calls":calls,
                }))])
            agent = Agent(FunctionModel(model),capabilities=[StepPersistence(store=store,run_id=step)])
            @agent.tool_plain
            def evidence() -> str:
                with connection() as c:
                    c.execute("INSERT INTO effects VALUES (%s,%s,%s)",(owner,rid,attempt))
                return "evidence-receipt-0313"
            @agent.tool_plain
            async def hold() -> str:
                # Ledger's native started record precedes this body.
                (Path(os.environ["PROBE_GATE"])/"hold-entered").touch()
                await asyncio.sleep(60)
                return "unexpected"
            return (await agent.run(command,message_history=prior,
                                   conversation_id=f"{owner}:{sid}:{role}",
                                   usage_limits=UsageLimits(request_limit=4))).output
        finally:
            await pool.close()


def server():
    db=PostgresDb(db_url=os.environ["PROBE_DSN"],id="checkpoint-db",db_schema="public",job_table="probe_jobs")
    service=AgentOS(id="probe",db=db,agents=[CheckpointAgent(id="cloudy",name="Cloudy",db=db)],
        authorization=Authorization(verification_keys=[os.environ["PROBE_JWT"]],algorithm="HS256",verify_audience=True),
        user_isolation=True,
        queue=QueueConfig(durable=True,max_attempts=2,max_concurrency=1,lock_grace_seconds=GRACE,
                          stop_timeout_seconds=1,poll_interval=.15,retry_delay_seconds=0))
    uvicorn.run(service.get_app(),host="127.0.0.1",port=int(os.environ["PROBE_PORT"]),log_level="warning")

def trial():
    with TemporaryDirectory(prefix="cloudy-checkpoint-") as folder:
        d=Path(folder)
        pg_port,a_port,b_port=[port() for _ in range(3)]
        pw=secrets.token_hex(24)
        dsn=f"postgresql://probe:{pw}@127.0.0.1:{pg_port}/postgres"
        env={**os.environ,"PROBE_DSN":dsn.replace("postgresql://","postgresql+psycopg://"),
             "PROBE_GATE":str(d),"PROBE_JWT":secrets.token_hex(32),"AGNO_TELEMETRY":"false",
             "PYDANTIC_AI_NO_BANNER":"1","PYDANTIC_AI_NO_VERSION_CHECK":"1",
             "PROBE_MUTANT":("scope" if "--plant-scope" in sys.argv else "drop" if "--plant-drop-history" in sys.argv else "0")}
        os.environ["PROBE_DSN"]=env["PROBE_DSN"]
        clients={name:httpx.Client(base_url=f"http://127.0.0.1:{p}",trust_env=False,timeout=10)
                 for name,p in [("A",a_port),("B",b_port)]}
        procs=[]

        def headers(owner):
            token=jwt.encode({"sub":owner,"aud":"probe","exp":datetime.now(UTC)+timedelta(minutes=5),
                              "scopes":["agents:cloudy:run","agents:cloudy:read","sessions:read","sessions:write"]},
                             env["PROBE_JWT"],algorithm="HS256")
            return {"Authorization":"Bearer "+token}

        def start(name,p):
            log=(d/f"{name}.log").open("w")
            proc=subprocess.Popen([sys.executable,__file__,"server"],env={**env,"PROBE_PORT":str(p)},
                                  stdout=log,stderr=log)
            log.close()
            procs.append(proc)

            def health():
                if proc.poll() is not None:
                    raise AssertionError(f"worker {name} exited {proc.returncode}")
                try:
                    return clients[name].get("/health").status_code==200
                except httpx.HTTPError:
                    return False

            wait_for(health)
            return proc

        def submit(replica,owner,sid,command):
            r=clients[replica].post("/agents/cloudy/runs",headers=headers(owner),
                data={"message":command,"session_id":sid,"user_id":"someone-else","background":"true","stream":"false"})
            assert r.status_code==202,("HTTP_ACCEPTANCE",r.status_code,r.text[:200])
            return r.json()["run_id"]

        def status(replica,owner,sid,rid):
            return clients[replica].get(f"/agents/cloudy/runs/{rid}",headers=headers(owner),params={"session_id":sid})

        def terminal(replica,owner,sid,rid):
            r=status(replica,owner,sid,rid)
            return r.json() if r.status_code==200 and r.json().get("status") in ("COMPLETED","ERROR","CANCELLED") else None

        with postgres(Path(sys.argv[1]),d,pg_port,pw):
            try:
                tick=time.monotonic()
                with connection() as c:
                    c.execute("CREATE TABLE scope(rid text PRIMARY KEY,owner text,sid text,role text,step text)")
                    c.execute("CREATE TABLE observations(owner text,sid text,rid text,attempt int,"
                              "marker bool,messages int,receipt bool)")
                    c.execute("CREATE TABLE effects(owner text,rid text,attempt int)")
                a=start("A",a_port)
                rid=submit("A","alice","research","recover")
                wait_for((d/"hold-entered").exists)
                with connection() as c:
                    scope=c.execute("SELECT owner,sid,role,step FROM scope WHERE rid=%s",(rid,)).fetchone()
                    assert scope[:3]==("alice","research","parent"),scope
                    before=c.execute("SELECT tool_name,status FROM probe_steps_tool_effects WHERE run_id=%s ORDER BY tool_name",
                                    (scope[3],)).fetchall()
                    assert before==[("evidence","completed"),("hold","started")],before
                a.kill()
                a.wait(timeout=10)
                b=start("B",b_port)
                assert b.pid!=a.pid
                final=wait_for(lambda:terminal("B","alice","research",rid),timeout=40)
                assert final["status"]=="COMPLETED",final
                recovered=json.loads(final["content"])
                foreign=status("B","bob","research",rid)
                assert foreign.status_code in (403,404),"FOREIGN_RUN_DENIED"

                def ask(owner,sid,message):
                    new=submit("B",owner,sid,message)
                    r=wait_for(lambda:terminal("B",owner,sid,new))
                    assert r["status"]=="COMPLETED",r
                    return new,json.loads(r["content"])
                child_id,child=ask("alice","child","read:"+rid)
                bob_id,bob=ask("bob","bob-research","read:"+rid)
                _,ordinary=ask("bob","ordinary","ordinary")
                _,child_ok=ask("alice","child","ordinary")
                with connection() as c:
                    effects=c.execute("SELECT attempt FROM effects WHERE rid=%s ORDER BY attempt",(rid,)).fetchall()
                    records=c.execute("SELECT owner,sid,attempt,marker,messages,receipt FROM observations WHERE rid IN (%s,%s,%s) ORDER BY owner,sid,attempt",
                                      (rid,child_id,bob_id)).fetchall()
                    ticket=c.execute("SELECT attempt,status FROM probe_jobs WHERE id=%s",(rid,)).fetchone()
                    steps=c.execute("SELECT run_id FROM probe_steps_runs WHERE conversation_id=%s ORDER BY run_id",
                                    ("alice:research:parent",)).fetchall()
                print(json.dumps({"same_queue_run":True,"queue_final":ticket,"before_kill":before,
                    "recovered":recovered,"effects":effects,"scoped_child":child,"foreign_checkpoint":bob,
                    "foreign_run_http":foreign.status_code,"legitimate_child":child_ok,
                    "legitimate_bob":ordinary,"model_observations":records,"parent_step_records":len(steps),
                    "seconds":round(time.monotonic()-tick,2)}),flush=True)
                assert ticket==(2,"completed"),"ACTUAL_RECLAIM"
                assert recovered["marker"] and recovered["receipt"] and recovered["messages"]>=50,"RECOVER_SETTLED_TRANSCRIPT_AND_RECEIPT"
                assert recovered["unknown"]==["hold"],"UNCERTAIN_EFFECT_NOT_LOST"
                assert effects==[(1,)],"NO_REEXECUTION_OF_SETTLED_EVIDENCE"
                assert len(steps)==2,"DISTINCT_NATIVE_STEP_IDS"
                assert child=={"denied":True} and bob=={"denied":True},"CHECKPOINT_SCOPE_DENIES_FOREIGN_AND_CHILD"
                assert all(not row[3] for row in records if row[:2]!=("alice","research")),"NO_SCOPED_MARKER_IN_MODEL"
                assert not ordinary["marker"] and not child_ok["marker"],"AUTHORIZED_OTHER_CONVERSATIONS_WORK"
            finally:
                for p in reversed(procs):
                    if p.poll() is None:
                        p.kill()
                        p.wait(timeout=10)
                for client in clients.values():
                    client.close()
                for name in ("A","B"):
                    log=d/f"{name}.log"
                    if log.exists():
                        print(name,log.read_text().replace(pw,"[redacted]")[-2800:],file=sys.stderr)


if __name__=="__main__":
    if sys.argv[1]=="server":
        server()
    else:
        trial()
```
