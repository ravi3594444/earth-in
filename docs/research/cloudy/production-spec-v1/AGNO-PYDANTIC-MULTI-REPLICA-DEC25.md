# Cloudy two-replica progress stream and cancellation proof — 25 Dec 2026
**Candidate runtime gate passes in an isolated local test; no production migration or deployment.** Agno AgentOS 3.3.6, Pydantic AI 2.84.0, scripted FunctionModel with three real synthetic PostgreSQL tool effects and final response, Harness 1.0.0 installed (not used as extra loop), PostgreSQL 18.6, Redis server 6.2.14 via redislite 6.2.912183, redis-py 8.2.1, psycopg 3.3.11, uvicorn 0.58.0, httpx 0.29.0, Ruff 0.17.8. Redis 6.2.14 is solely an isolated test binary, not a production version recommendation. No external provider or paid calls, no real farm data.

Actual two independent HTTP server processes with common JWT configuration, shared Postgres durable queue/session store and Redis live stream/cancellation. Worker affinity makes A the producer, B the independent receiver. Same user can resume across replicas; the other test user cannot. Three effects are committed before corresponding content events, so evidence is independently observed in DB. All routes are actual AgentOS API; test-only event mapping uses Pydantic nested task and cancellation gates, not Cloudy product code.

| Scenario | Baseline / restored | Deliberately broken |
|---|---|---|
| Disconnect after source-1 on A, progress source-2 while away, reconnect through B and release source-3 | Four content chunks exactly once, ordered indexes 0–5, one completion event; all 3 effects from A | Remove shared Redis on B; only source-1 received, named assertion fails |
| Foreign user's resume through B | HTTP404 | correctly denied |
| Foreign user's cancel through B | HTTP404; original run still active | correctly denied |
| Authorized cancel through B while A waits prior to next model/tool dispatch | HTTP200, then CANCELLED and one terminal cancellation event; only first committed effect remains | not a separate cancellation mutant |
| Positive restoration | Same outcomes; lint green | exit sequence 0/1/0 |

Observed cross-replica resume 0.14s first, 0.37s restored in local synthetic test; cancellation terminal plus catch-up tail 0.24/0.25s. Startup-inclusive run 18.29/18.68s. These are not production network latency measurements. Mutant returned a stream without missed/live content after 0.02s despite HTTP200, so merely checking the status is inadequate. Named `CROSS_REPLICA_NO_MISSING_OR_DUPLICATE_CONTENT` assertion goes red. SHA256 `d7ae7d07c093e7a1ee12f5ec53fb26c93dd34dfb654871537039ee6a4abe85fc`. No runtime implementation edits, no prod Redis/DB provisioning, and no new API expenditure.

## Architecture consequence
[Agno's multi-replica documentation](https://docs.agno.com/agent-os/background-execution/multi-replica) and [reconnect protocol](https://docs.agno.com/agent-os/operations/reconnect) match the observed behavior. For this candidate, shared Redis/Valkey is justified if Cloudy uses native live multi-replica SSE and cancel instead of same-replica affinity. PostgreSQL remains authoritative for durable jobs, admitted evidence and state; ephemeral coordination must not replace durable application evidence. Do not add Redis to the single-replica MVP merely by habit. Ensure all replica configs match and validate real reconnect after expiry/restart, buffer outage, fencing, slow clients, cancellation of in-flight external calls and client idempotent rendering. Test cancel before every effect; terminal status is not proof of reversing external work. This proof stops at adapter/queue/transport on scripted fixture; it does not prove machine crash during live SSE, real model output streaming, external provider abort, security of a production network, production scale or UI.

### Sanitized raw receipts
```text
stream-pass
{"stage": "resume", "contents": ["source-1", "source-2", "source-3", "final"], "indexes": [0, 1, 2, 3, 4, 5], "resume_from": 1, "reconnected_replica": "B", "owner_worker": "A", "foreign_resume_http": 404, "replica_processes_distinct": true, "seconds": 0.14}
{"stage": "cancel", "foreign_http": 404, "owner_http": 200, "status": "CANCELLED", "committed_effect_steps": [1], "tail_event_types": ["subscribed", "RunCancelled"], "seconds_to_terminal_and_tail": 0.24, "total_seconds": 18.29}
stream-mutant
{"stage": "resume", "contents": ["source-1"], "indexes": [0, 1], "resume_from": 1, "reconnected_replica": "B", "owner_worker": "A", "foreign_resume_http": 404, "replica_processes_distinct": true, "seconds": 0.02}
stream-restored
{"stage": "resume", "contents": ["source-1", "source-2", "source-3", "final"], "indexes": [0, 1, 2, 3, 4, 5], "resume_from": 1, "reconnected_replica": "B", "owner_worker": "A", "foreign_resume_http": 404, "replica_processes_distinct": true, "seconds": 0.37}
{"stage": "cancel", "foreign_http": 404, "owner_http": 200, "status": "CANCELLED", "committed_effect_steps": [1], "tail_event_types": ["catch_up", "RunCancelled", "subscribed"], "seconds_to_terminal_and_tail": 0.25, "total_seconds": 18.68}
```

### Reproduction
Create a disposable venv with pinned runtime dependencies above (`agno[os,postgres]`, `pydantic-ai-slim`, `pydantic-ai-harness`, `psycopg[binary]`, Redis client, Ruff). Supply local PostgreSQL bin directory and a local Redis server binary. Extract script to `stream_probe.py`; run `python stream_probe.py /path/to/postgres/bin /path/to/redis-server`, then append `--plant-local-buffer`, then restore original invocation. Ruff check. Both servers, DB, Redis and credentials are disposable local loopback. 
```python
"""Isolated real two-replica AgentOS SSE/cancel test. Scripted model, no provider."""
import asyncio
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
import jwt
import psycopg
import redis
import uvicorn
from agno.agents.base import BaseExternalAgent
from agno.db.postgres import PostgresDb
from agno.job_queue.config import QueueConfig
from agno.os import AgentOS, Authorization
from agno.run.agent import RunContentEvent
from agno.run.cancel import araise_if_cancelled
from pydantic_ai import Agent, models
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import UsageLimits

models.ALLOW_MODEL_REQUESTS = False


def connection():
    return psycopg.connect(os.environ["PROBE_DSN"].replace("postgresql+psycopg://", "postgresql://"))


class StreamAgent(BaseExternalAgent):
    async def _arun_adapter_stream(self, input, *, history=None, **kwargs):
        rid = kwargs["run_id"]
        owner = kwargs["session"].user_id
        gate = Path(os.environ["PROBE_GATE"])
        model_calls = 0
        phases = asyncio.Queue()

        async def fake(_messages, _info):
            nonlocal model_calls
            model_calls += 1
            if 2 <= model_calls <= 3:
                while not (gate / f"{rid}-{model_calls}").exists():
                    # Test barrier: hold next dispatch until client reconnect/cancel.
                    await asyncio.sleep(0.05)
            await araise_if_cancelled(rid)
            if model_calls <= 3:
                return ModelResponse(parts=[ToolCallPart("source", {"step":model_calls},
                                                        tool_call_id=f"source-{model_calls}")])
            return ModelResponse(parts=[TextPart("final")])

        agent = Agent(FunctionModel(fake))

        @agent.tool_plain
        async def source(step: int) -> str:
            await araise_if_cancelled(rid)
            def commit():
                with connection() as conn:
                    conn.execute("INSERT INTO effects VALUES (%s,%s,%s,%s)",
                                 (owner, rid, step, os.getpid()))
            await asyncio.to_thread(commit)
            await phases.put(f"source-{step}")
            return f"verified fixture {step}"

        async def run():
            try:
                result = await agent.run(str(input), usage_limits=UsageLimits(request_limit=4))
                await phases.put(result.output)
            finally:
                await phases.put(None)

        task = asyncio.create_task(run())
        try:
            while True:
                phase = await phases.get()
                if phase is None:
                    await task
                    break
                yield RunContentEvent(run_id=rid, agent_id=self.get_id(),
                                       session_id=kwargs["session"].session_id,
                                       content=phase)
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)


def server():
    db = PostgresDb(db_url=os.environ["PROBE_DSN"], id="probe-db")
    # Planted fault: lose shared stream/cancel coordination on replica B only.
    shared = None if os.environ["PROBE_LOCAL"] == "1" and os.environ["PROBE_REPLICA"] == "B" else os.environ["PROBE_REDIS"]
    service = AgentOS(
        id="probe", db=db, agents=[StreamAgent(id="cloudy",name="Cloudy",db=db,
                                              store_events=True, events_to_skip=[])],
        authorization=Authorization(verification_keys=[os.environ["PROBE_JWT"]],
                                    algorithm="HS256",verify_audience=True),
        user_isolation=True,
        queue=QueueConfig(durable=True,max_attempts=1,max_concurrency=1,
                          lock_grace_seconds=9,stop_timeout_seconds=1,poll_interval=0.2,
                          redis=shared,deployment_id=os.environ["PROBE_REPLICA"]),
    )
    uvicorn.run(service.get_app(),host="127.0.0.1",port=int(os.environ["PROBE_PORT"]),log_level="warning")


def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1",0))
        return s.getsockname()[1]


def wait_for(fn, timeout=25):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        value=fn()
        if value:
            return value
        time.sleep(.1)
    raise AssertionError("wait timeout")


def frames(response):
    data=[]
    for line in response.iter_lines():
        if line.startswith("data:"):
            data.append(line[5:].strip())
        elif not line and data:
            yield json.loads("\n".join(data))
            data=[]


@contextmanager
def postgres(bin_path, folder, pg_port, password):
    pwfile=folder/"pw"
    pwfile.write_text(password)
    pwfile.chmod(0o600)
    data=folder/"pg"
    subprocess.run([str(bin_path/"initdb"),"-D",str(data),"-U","probe",
                    "--auth-host=scram-sha-256","--auth-local=scram-sha-256",
                    "--pwfile",str(pwfile)],check=True,stdout=subprocess.DEVNULL)
    pwfile.unlink()
    subprocess.run([str(bin_path/"pg_ctl"),"-D",str(data),"-l",str(folder/"pg.log"),
                    "-o",f"-h 127.0.0.1 -p {pg_port} -c unix_socket_directories=''",
                    "-w","start"],check=True,stdout=subprocess.DEVNULL)
    try:
        yield
    finally:
        subprocess.run([str(bin_path/"pg_ctl"),"-D",str(data),"-m","immediate","-w","stop"],
                       check=True,stdout=subprocess.DEVNULL)


def trial():
    pg_bin, redis_bin=Path(sys.argv[1]),Path(sys.argv[2])
    with TemporaryDirectory(prefix="cloudy-sse-") as tmp:
        d=Path(tmp)
        pg_port, redis_port, port_a,port_b=[port() for _ in range(4)]
        password=secrets.token_hex(24)
        redis_password=secrets.token_hex(24)
        rcfg=d/"redis.conf"
        rcfg.write_text(f"bind 127.0.0.1\nport {redis_port}\nprotected-mode yes\nrequirepass {redis_password}\nsave \"\"\nappendonly no\ndir {d}\n")
        rcfg.chmod(0o600)
        rpc=redis.Redis(host="127.0.0.1",port=redis_port,password=redis_password,socket_timeout=2)
        procs=[]
        dsn=f"postgresql://probe:{password}@127.0.0.1:{pg_port}/postgres"
        env={**os.environ,"PROBE_DSN":dsn.replace("postgresql://","postgresql+psycopg://"),
             "PROBE_REDIS":f"redis://:{redis_password}@127.0.0.1:{redis_port}/0",
             "PROBE_GATE":str(d),"PROBE_JWT":secrets.token_hex(32),
             "AGNO_TELEMETRY":"false","PYDANTIC_AI_NO_BANNER":"1","PYDANTIC_AI_NO_VERSION_CHECK":"1",
             "PROBE_LOCAL":"1" if "--plant-local-buffer" in sys.argv else "0"}
        clients={name:httpx.Client(base_url=f"http://127.0.0.1:{p}",trust_env=False,
                                  timeout=httpx.Timeout(12,connect=3)) for name,p in [("A",port_a),("B",port_b)]}

        def headers(user):
            return {"Authorization":"Bearer "+jwt.encode({"sub":user,"aud":"probe",
                    "exp":datetime.now(UTC)+timedelta(minutes=5),
                    "scopes":["agents:cloudy:run","agents:cloudy:read","sessions:read","sessions:write"]},
                    env["PROBE_JWT"], algorithm="HS256")}

        def start(name,p):
            out=(d/f"worker-{name}.log").open("w")
            proc=subprocess.Popen([sys.executable,__file__,"server"],env={**env,"PROBE_REPLICA":name,"PROBE_PORT":str(p)},
                                  stdout=out,stderr=out)
            out.close()
            procs.append(proc)
            def health():
                if proc.poll() is not None:
                    raise AssertionError(f"worker {name} exited")
                try:
                    return clients[name].get("/health").status_code==200
                except httpx.HTTPError:
                    return False
            wait_for(health)
            return proc

        def effect_rows(rid):
            with psycopg.connect(dsn) as conn:
                return conn.execute("SELECT step,worker FROM effects WHERE rid=%s ORDER BY step",(rid,)).fetchall()

        def first(session):
            with clients["A"].stream("POST","/agents/cloudy/runs",headers=headers("alice"),
                    data={"message":"research","session_id":session,"stream":"true","background":"true"}) as res:
                assert res.status_code==200,("initial_stream",res.status_code,res.read())
                seen=[]
                for e in frames(res):
                    seen.append(e)
                    if e.get("content")=="source-1":
                        assert "event_index" in e, "indexed_source_event"
                        return e["run_id"],seen
                raise AssertionError("first source missing")

        def open_gate(rid,step):
            (d/f"{rid}-{step}").touch()

        def resume(client,user,rid,sid,cursor):
            return clients[client].stream("POST",f"/agents/cloudy/runs/{rid}/resume",headers=headers(user),
                                         data={"session_id":sid,"last_event_index":str(cursor)})

        def status(client,user,rid,sid):
            r=clients[client].get(f"/agents/cloudy/runs/{rid}",headers=headers(user),params={"session_id":sid})
            return r.json() if r.status_code==200 else {}

        def terminal(client,user,rid,sid):
            result=status(client,user,rid,sid)
            return result if result.get("status") in ("COMPLETED","CANCELLED","ERROR") else None

        with postgres(pg_bin,d,pg_port,password):
            try:
                t0=time.monotonic()
                with psycopg.connect(dsn) as conn:
                    conn.execute("CREATE TABLE effects(owner text,rid text,step int,worker int,PRIMARY KEY(owner,rid,step))")
                log=(d/"redis.log").open("w")
                rp=subprocess.Popen([str(redis_bin),str(rcfg)],stdout=log,stderr=log)
                log.close()
                procs.append(rp)
                def ping():
                    try:
                        return rpc.ping()
                    except redis.RedisError:
                        return False
                wait_for(ping)
                a=start("A",port_a)
                b=start("B",port_b)
                rid,seen=first("resume-case")
                cursor=seen[-1]["event_index"]
                assert effect_rows(rid)==[(1,a.pid)], "actual_producer_a"
                with resume("B","bob",rid,"resume-case",cursor) as denied:
                    assert denied.status_code in (403,404), "foreign_resume_denied"
                    foreign_resume=denied.status_code
                open_gate(rid,2)
                wait_for(lambda:len(effect_rows(rid))==2)
                catch=[]
                started=time.monotonic()
                try:
                    with resume("B","alice",rid,"resume-case",cursor) as resumed:
                        assert resumed.status_code==200,("resume_status",resumed.status_code)
                        for e in frames(resumed):
                            catch.append(e)
                            if e.get("content")=="source-2":
                                open_gate(rid,3)
                except httpx.ReadTimeout:
                    pass
                content=[e["content"] for e in seen+catch if e.get("event")=="RunContent"]
                indexes=[e["event_index"] for e in seen+catch if "event_index" in e]
                print(json.dumps({"stage":"resume","contents":content,"indexes":indexes,
                                  "resume_from":cursor,"reconnected_replica":"B","owner_worker":"A",
                                  "foreign_resume_http":foreign_resume,"replica_processes_distinct":a.pid!=b.pid,
                                  "seconds":round(time.monotonic()-started,2)}),flush=True)
                assert content==["source-1","source-2","source-3","final"], "CROSS_REPLICA_NO_MISSING_OR_DUPLICATE_CONTENT"
                assert indexes==sorted(set(indexes)), "monotone_unique_event_index"
                assert sum(e.get("event")=="RunCompleted" for e in seen+catch)==1, "one_terminal_event"
                assert wait_for(lambda:terminal("B","alice",rid,"resume-case"))["status"]=="COMPLETED"
                assert effect_rows(rid)==[(1,a.pid),(2,a.pid),(3,a.pid)], "no_duplicate_tool_work"

                cid,cseen=first("cancel-case")
                foreign=clients["B"].post(f"/agents/cloudy/runs/{cid}/cancel",headers=headers("bob"),
                                          params={"session_id":"cancel-case"})
                assert foreign.status_code in (403,404), "foreign_cancel_denied"
                assert not terminal("B","alice",cid,"cancel-case"), "foreign_cancel_did_not_stop"
                tick=time.monotonic()
                allowed=clients["B"].post(f"/agents/cloudy/runs/{cid}/cancel",headers=headers("alice"),
                                           params={"session_id":"cancel-case"})
                assert allowed.status_code==200,("authorized_cancel",allowed.status_code,allowed.text)
                open_gate(cid,2)
                open_gate(cid,3)
                cancelled=wait_for(lambda:terminal("B","alice",cid,"cancel-case"))
                tail=[]
                with resume("B","alice",cid,"cancel-case",cseen[-1]["event_index"]) as resumed:
                    assert resumed.status_code==200
                    tail=list(frames(resumed))
                print(json.dumps({"stage":"cancel","foreign_http":foreign.status_code,"owner_http":allowed.status_code,
                                  "status":cancelled["status"],"committed_effect_steps":[r[0] for r in effect_rows(cid)],
                                  "tail_event_types":[e.get("event") for e in tail],
                                  "seconds_to_terminal_and_tail":round(time.monotonic()-tick,2),
                                  "total_seconds":round(time.monotonic()-t0,2)}),flush=True)
                assert cancelled["status"]=="CANCELLED", "CROSS_REPLICA_CANCEL_TERMINAL"
                assert effect_rows(cid)==[(1,a.pid)], "no_post_cancel_tool_effects"
                assert sum(e.get("event")=="RunCancelled" for e in tail)==1, "one_cancel_terminal_event"
                assert not any(e.get("content") in ("source-2","source-3","final") for e in tail)
            finally:
                for p in reversed(procs):
                    if p.poll() is None:
                        p.kill()
                        p.wait(timeout=10)
                for client in clients.values():
                    client.close()
                rpc.close()
                for name in ("A","B"):
                    f=d/f"worker-{name}.log"
                    if f.exists():
                        print(name,f.read_text().replace(password,"[redacted]").replace(redis_password,"[redacted]")[-2300:],file=sys.stderr)


if __name__=="__main__":
    if sys.argv[1]=="server":
        server()
    else:
        trial()
```
