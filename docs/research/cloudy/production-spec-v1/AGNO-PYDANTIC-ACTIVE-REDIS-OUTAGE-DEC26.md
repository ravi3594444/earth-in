# Active Redis interruption and canonical snapshot recovery — 26 Dec 2026

**Isolated candidate proof; production remains NO-GO.** Related [issue #8](https://github.com/ravi3594444/earth-in/issues/8). Neither production software nor data changed.

Pinned Agno AgentOS 3.3.6 external adapter plus Pydantic AI 2.84.0 scripted FunctionModel, PostgreSQL 18.6, Redis 6.2.14 (disposable redislite 6.2.912183 binary; not production recommendation), redis-py 8.2.1, psycopg 3.3.11, uvicorn 0.58.0, httpx 0.29.0, Ruff 0.17.8. Actual two separate loopback AgentOS HTTP worker processes, native durable queue, shared Redis live stream, native JWT middleware. PostgreSQL owns synthetic fixture effects and canonical snapshots in a test-only route, not an implemented Cloudy feature. No provider requests, no paid tokens, no private data.

## Results

1. Worker A starts one actual background streaming run. An initial SSE client receives source-1 at native cursor 1 and disconnects. Worker B's authorized canonical route reads revision 1, RUNNING, exactly source-1. Foreign tenant/wrong session return 404, anonymous 401.
2. SIGKILL the Redis server process while the run remains active; Redis ping fails. With Redis **still down**, release the second actual Pydantic tool, observe its committed local effect, and independently read worker B's canonical snapshot. Revision 2 is RUNNING with both source-1 and source-2. Source-3 remains gated until restart. Redis is not required to read authoritative state.
3. After the second phase has actually yielded back through the adapter, restart Redis (volatile configuration, no persistence; new PID; old run counter absent). Release source-3. All three effects have exactly one row, from worker A. Native run status becomes COMPLETED.
4. Native Redis rebuilt indexes [0,1,2]; original cursor 1 submitted to **actual native** cross-replica /resume returns HTTP200, only index 2 with **zero RunContent**. Actual missed content is unrecovered by that native resume path. Both baseline and restored trials measured the same behavior. This differs from the terminal-buffer expiry case: partial replacement Redis data with reset indexes exists, but a prior cursor still applies.
5. The independent canonical snapshot at revision 4, COMPLETED, has ordered source-1, source-2, source-3, final, with one terminal flag. Its explicit reset action replaces local progress rather than appending. A toy client reducer verifies identical repeated resets and ignores an older revision. This is not actual frontend/browser acceptance.
6. Planted bug skips the second canonical journal write while the associated local effect still commits and revision advances. The HTTP200 active snapshot reports revision 2 with only source-1, even though independent DB observation shows effects 1 and 2. Named assertion ACTIVE_SNAPSHOT_CONTAINS_ALL_COMMITTED_EVENTS turns red. The mutant stops at this assertion during the active run; its completion was not tested.

| Scenario | Active/outage and after restart | Result |
|---|---|---|
| Baseline | Revision 2 has both effects; final revision 4 complete; native old cursor loses all content | Canonical gate pass |
| Drop second journal write | Effects [1,2]; revision 2 contains source-1 only | Fail at intended named assertion |
| Restore | Complete canonical snapshot; native old cursor again zero RunContent | Canonical gate pass |

Exit 0/1/0; baseline/restored elapsed including process startup 29.32/45.76s, not production latency. Lint clean. Probe SHA256 ca805df4d52ed2c31546f36d820ce1362628c1e4bd26ca8b0aec74ccae8910e4. Helper stream_probe.py SHA256 d7ae7d07c093e7a1ee12f5ec53fb26c93dd34dfb654871537039ee6a4abe85fc.

## Architectural consequence

Cloudy must own authoritative typed, safe, scoped, monotone durable progress and domain terminal state. Treat Redis as optional ephemeral transport, never authoritative cursor numbering. Commit admitted evidence and its safe progress in one local transaction, with canonical revision or distinct epoch. After cache-generation loss, missing/gapped events or stale cursor, explicitly fetch an authorized canonical reset snapshot/revision and replace the view, then continue using authoritative cursors rather than silently append/replay native SSE. Reject stale snapshots and validate event completeness independently. Do not serve arbitrary raw model text or reasoning. Local row/effect transaction here does not prove external tools are atomic, and synthetic final content is not qualified scientific evidence.

The actual framework cancellation manager logged Redis fault, failing open while the second tool progressed. This matches documented coordination behavior; **not a passing cancellation-during-outage test**. Durable product-owned cancellation intent must be checked at dispatch and publication, with remote in-flight requests reconciled separately. Authorization of snapshot route was exercised with actual JWT middleware and explicit owner/session check, not a full tenant RLS proof. No automatic outage detector, active SSE tail failover/reconnect protocol implementation, real frontend, backup/restore, load or slow-client testing was performed. Keep H06 RED for production and #8 open until the exact product implements and independently proves these contracts. Native cursor behavior is a tested constraint, not an upstream defect claim.

## Raw sanitized receipts
```text
pass
{"stage": "active_outage", "redis_dead": true, "original_native_cursor": 1, "canonical_before": {"reset": true, "revision": 1, "status": "RUNNING", "events": [{"seq": 1, "content": "source-1", "terminal": false}]}, "active_snapshot": {"reset": true, "revision": 2, "status": "RUNNING", "events": [{"seq": 1, "content": "source-1", "terminal": false}, {"seq": 2, "content": "source-2", "terminal": false}]}, "effects_during_outage": [1, 2], "foreign_http": 404, "anonymous_http": 401, "wrong_session_http": 404}
{"stage": "reset_recovery", "redis_restarted": true, "distinct_workers": true, "native_terminal": "COMPLETED", "native_counter_after_restart": "3", "native_rebuilt_indexes": [0, 1, 2], "native_old_cursor_replay": [], "native_old_cursor_indexes": [2], "snapshot": {"reset": true, "revision": 4, "status": "COMPLETED", "events": [{"seq": 1, "content": "source-1", "terminal": false}, {"seq": 2, "content": "source-2", "terminal": false}, {"seq": 3, "content": "source-3", "terminal": false}, {"seq": 4, "content": "final", "terminal": true}]}, "effects": [1, 2, 3], "elapsed_seconds": 29.32}
mutant
{"stage": "active_outage", "redis_dead": true, "original_native_cursor": 1, "canonical_before": {"reset": true, "revision": 1, "status": "RUNNING", "events": [{"seq": 1, "content": "source-1", "terminal": false}]}, "active_snapshot": {"reset": true, "revision": 2, "status": "RUNNING", "events": [{"seq": 1, "content": "source-1", "terminal": false}]}, "effects_during_outage": [1, 2], "foreign_http": 404, "anonymous_http": 401, "wrong_session_http": 404}
AssertionError: ACTIVE_SNAPSHOT_CONTAINS_ALL_COMMITTED_EVENTS
restored
{"stage": "active_outage", "redis_dead": true, "original_native_cursor": 1, "canonical_before": {"reset": true, "revision": 1, "status": "RUNNING", "events": [{"seq": 1, "content": "source-1", "terminal": false}]}, "active_snapshot": {"reset": true, "revision": 2, "status": "RUNNING", "events": [{"seq": 1, "content": "source-1", "terminal": false}, {"seq": 2, "content": "source-2", "terminal": false}]}, "effects_during_outage": [1, 2], "foreign_http": 404, "anonymous_http": 401, "wrong_session_http": 404}
{"stage": "reset_recovery", "redis_restarted": true, "distinct_workers": true, "native_terminal": "COMPLETED", "native_counter_after_restart": "3", "native_rebuilt_indexes": [0, 1, 2], "native_old_cursor_replay": [], "native_old_cursor_indexes": [2], "snapshot": {"reset": true, "revision": 4, "status": "COMPLETED", "events": [{"seq": 1, "content": "source-1", "terminal": false}, {"seq": 2, "content": "source-2", "terminal": false}, {"seq": 3, "content": "source-3", "terminal": false}, {"seq": 4, "content": "final", "terminal": true}]}, "effects": [1, 2, 3], "elapsed_seconds": 45.76}
```

## Reproduction
Use the pinned dependencies and shared helper functions from [two-replica proof](AGNO-PYDANTIC-MULTI-REPLICA-DEC25.md). Extract below into active_outage_probe.py. Run `python active_outage_probe.py /path/to/postgres/bin /path/to/redis-server`, repeat with `--plant-missing-event` (must exit 1 at named assertion), then repeat original (exit 0); run `ruff check active_outage_probe.py`. Disposable local processes, random credentials, no provider keys. Actual PG effects and HTTP snapshot responses are independently observed.

```python
"""Actual two-replica Redis outage + PG canonical snapshot research probe."""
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
from fastapi import HTTPException, Request
from pydantic_ai import Agent, models
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import UsageLimits

from stream_probe import frames, port, postgres, wait_for

models.ALLOW_MODEL_REQUESTS = False


def connection():
    return psycopg.connect(os.environ["PROBE_DSN"].replace("postgresql+psycopg://", "postgresql://"))


class SnapshotAgent(BaseExternalAgent):
    async def _arun_adapter_stream(self, input, *, history=None, **kwargs):
        rid = kwargs["run_id"]
        owner = kwargs["session"].user_id
        sid = kwargs["session"].session_id
        gate = Path(os.environ["PROBE_GATE"])
        calls = 0
        phases = asyncio.Queue()
        with connection() as c:
            c.execute("INSERT INTO runs VALUES (%s,%s,%s,0,'RUNNING')",(rid,owner,sid))

        async def fake(_messages, _info):
            nonlocal calls
            calls += 1
            if 2 <= calls <= 3:
                while not (gate/f"{rid}-release-{calls}").exists():
                    await asyncio.sleep(.05)
            await araise_if_cancelled(rid)
            if calls <= 3:
                return ModelResponse(parts=[ToolCallPart("source",{"step":calls},tool_call_id=f"source-{calls}")])
            return ModelResponse(parts=[TextPart("final")])

        agent = Agent(FunctionModel(fake))

        @agent.tool_plain
        async def source(step: int) -> str:
            await araise_if_cancelled(rid)
            # The canonical journal and effect commit in one local transaction.
            # Mutant skips the second journal event but still commits the effect.
            with connection() as c:
                c.execute("INSERT INTO effects VALUES (%s,%s,%s,%s)",(owner,rid,step,os.getpid()))
                if not (os.environ["PROBE_MUTANT"]=="1" and step==2):
                    c.execute("INSERT INTO journal VALUES (%s,%s,%s,%s)",(rid,step,f"source-{step}",False))
                c.execute("UPDATE runs SET revision=%s WHERE rid=%s",(step,rid))
            await phases.put(f"source-{step}")
            return f"verified fixture {step}"

        async def run():
            try:
                result = await agent.run(str(input),usage_limits=UsageLimits(request_limit=4))
                with connection() as c:
                    c.execute("INSERT INTO journal VALUES (%s,4,%s,true)",(rid,result.output))
                    c.execute("UPDATE runs SET revision=4,status='COMPLETED' WHERE rid=%s",(rid,))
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
                yield RunContentEvent(run_id=rid,agent_id=self.get_id(),session_id=sid,content=phase)
                (gate/f"{rid}-yielded-{phase}").touch()
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task,return_exceptions=True)


def server():
    db = PostgresDb(db_url=os.environ["PROBE_DSN"],id="probe-db")
    service = AgentOS(id="probe",db=db,
        agents=[SnapshotAgent(id="cloudy",name="Cloudy",db=db,store_events=True,events_to_skip=[])],
        authorization=Authorization(verification_keys=[os.environ["PROBE_JWT"]],algorithm="HS256",verify_audience=True),
        user_isolation=True,
        queue=QueueConfig(durable=True,max_attempts=1,max_concurrency=1,lock_grace_seconds=20,
            stop_timeout_seconds=1,poll_interval=.2,redis=os.environ["PROBE_REDIS"],
            deployment_id=os.environ["PROBE_REPLICA"]))
    app=service.get_app()

    @app.get("/probe/snapshot/{rid}")
    def snapshot(rid: str, session_id: str, request: Request):
        owner=getattr(request.state,"user_id",None)
        if owner is None:
            raise HTTPException(401)
        # One transaction snapshot, exact authenticated owner and session.
        with connection() as c:
            c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            row=c.execute("SELECT revision,status FROM runs WHERE rid=%s AND owner=%s AND sid=%s",
                          (rid,owner,session_id)).fetchone()
            if row is None:
                raise HTTPException(404)
            events=c.execute("SELECT seq,content,terminal FROM journal WHERE rid=%s ORDER BY seq",(rid,)).fetchall()
        return {"reset":True,"revision":row[0],"status":row[1],
                "events":[{"seq":a,"content":b,"terminal":t} for a,b,t in events]}

    uvicorn.run(app,host="127.0.0.1",port=int(os.environ["PROBE_PORT"]),log_level="warning")


def trial():
    pg_bin,redis_bin=Path(sys.argv[1]),Path(sys.argv[2])
    with TemporaryDirectory(prefix="cloudy-active-outage-") as tmp:
        d=Path(tmp)
        pg_port,redis_port,port_a,port_b=[port() for _ in range(4)]
        password=secrets.token_hex(24)
        rpass=secrets.token_hex(24)
        rcfg=d/"redis.conf"
        rcfg.write_text(f'bind 127.0.0.1\nport {redis_port}\nprotected-mode yes\nrequirepass {rpass}\nsave ""\nappendonly no\ndir {d}\n')
        rcfg.chmod(0o600)
        dsn=f"postgresql://probe:{password}@127.0.0.1:{pg_port}/postgres"
        env={**os.environ,"PROBE_DSN":dsn.replace("postgresql://","postgresql+psycopg://"),
             "PROBE_REDIS":f"redis://:{rpass}@127.0.0.1:{redis_port}/0","PROBE_GATE":str(d),
             "PROBE_JWT":secrets.token_hex(32),"AGNO_TELEMETRY":"false","PYDANTIC_AI_NO_BANNER":"1",
             "PYDANTIC_AI_NO_VERSION_CHECK":"1","PROBE_MUTANT":"1" if "--plant-missing-event" in sys.argv else "0"}
        rpc=redis.Redis(host="127.0.0.1",port=redis_port,password=rpass,socket_timeout=1)
        procs=[]
        clients={n:httpx.Client(base_url=f"http://127.0.0.1:{p}",trust_env=False,timeout=httpx.Timeout(12,connect=3))
                 for n,p in [("A",port_a),("B",port_b)]}

        def headers(owner):
            return {"Authorization":"Bearer "+jwt.encode({"sub":owner,"aud":"probe",
                "exp":datetime.now(UTC)+timedelta(minutes=5),
                "scopes":["agents:cloudy:run","agents:cloudy:read","sessions:read","sessions:write"]},
                env["PROBE_JWT"],algorithm="HS256")}

        def ping():
            try:
                return rpc.ping()
            except redis.RedisError:
                return False

        def redis_start():
            with (d/"redis.log").open("a") as log:
                p=subprocess.Popen([str(redis_bin),str(rcfg)],stdout=log,stderr=log)
            procs.append(p)
            wait_for(ping)
            return p

        def start(name,p):
            with (d/f"worker-{name}.log").open("w") as log:
                proc=subprocess.Popen([sys.executable,__file__,"server"],env={**env,"PROBE_REPLICA":name,
                    "PROBE_PORT":str(p)},stdout=log,stderr=log)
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

        def snap(rid,owner="alice",sid="outage"):
            return clients["B"].get(f"/probe/snapshot/{rid}",headers=headers(owner),params={"session_id":sid})

        def effects(rid):
            with psycopg.connect(dsn) as c:
                return c.execute("SELECT step,worker FROM effects WHERE rid=%s ORDER BY step",(rid,)).fetchall()

        def status(rid):
            r=clients["B"].get(f"/agents/cloudy/runs/{rid}",headers=headers("alice"),params={"session_id":"outage"})
            return r.json() if r.status_code==200 else {}

        def release(rid,step):
            (d/f"{rid}-release-{step}").touch()

        with postgres(pg_bin,d,pg_port,password):
            try:
                tick=time.monotonic()
                with psycopg.connect(dsn) as c:
                    c.execute("CREATE TABLE runs(rid text PRIMARY KEY, owner text,sid text,revision integer,status text)")
                    c.execute("CREATE TABLE effects(owner text,rid text,step int,worker int,PRIMARY KEY(owner,rid,step))")
                    c.execute("CREATE TABLE journal(rid text,seq int,content text,terminal boolean,PRIMARY KEY(rid,seq))")
                rp=redis_start()
                a=start("A",port_a)
                b=start("B",port_b)
                with clients["A"].stream("POST","/agents/cloudy/runs",headers=headers("alice"),
                        data={"message":"research","session_id":"outage","stream":"true","background":"true"}) as response:
                    assert response.status_code==200
                    for event in frames(response):
                        if event.get("content")=="source-1":
                            rid,cursor=event["run_id"],event["event_index"]
                            break
                    else:
                        raise AssertionError("first source missing")
                assert effects(rid)==[(1,a.pid)]
                s1=snap(rid)
                assert s1.status_code==200,("snapshot_http",s1.status_code,s1.text)
                assert s1.json()=={"reset":True,"revision":1,"status":"RUNNING",
                                   "events":[{"seq":1,"content":"source-1","terminal":False}]}
                assert snap(rid,"bob").status_code==404
                assert snap(rid,sid="wrong").status_code==404
                anonymous=clients["B"].get(f"/probe/snapshot/{rid}",params={"session_id":"outage"})
                assert anonymous.status_code in (401,403)
                assert rpc.get(f"agno:os:events:{rid}:idx") is not None
                # Actual process death while the run is active. No persistence.
                rp.kill()
                rp.wait(timeout=5)
                assert ping() is False
                release(rid,2)
                wait_for(lambda:effects(rid)==[(1,a.pid),(2,a.pid)])
                mid=snap(rid)
                assert mid.status_code==200
                assert not ping()
                assert not (d/f"{rid}-release-3").exists()
                print(json.dumps({"stage":"active_outage","redis_dead":True,"original_native_cursor":cursor,
                                  "canonical_before":s1.json(),"active_snapshot":mid.json(),
                                  "effects_during_outage":[x[0] for x in effects(rid)],
                                  "foreign_http":snap(rid,"bob").status_code,"anonymous_http":anonymous.status_code,
                                  "wrong_session_http":snap(rid,sid="wrong").status_code}),flush=True)
                assert mid.json()=={"reset":True,"revision":2,"status":"RUNNING",
                                    "events":[{"seq":1,"content":"source-1","terminal":False},
                                              {"seq":2,"content":"source-2","terminal":False}]}, "ACTIVE_SNAPSHOT_CONTAINS_ALL_COMMITTED_EVENTS"
                # Let framework attempt buffering while host remains unavailable.
                wait_for(lambda:(d/f"{rid}-yielded-source-2").exists(),timeout=60)
                assert not ping()
                rp2=redis_start()
                assert rp2.pid!=rp.pid
                assert rpc.get(f"agno:os:events:{rid}:idx") is None, "volatile_counter_lost"
                release(rid,3)
                native=wait_for(lambda:(v if (v:=status(rid)).get("status") in ("COMPLETED","ERROR","CANCELLED") else None),timeout=60)
                final=snap(rid)
                assert final.status_code==200
                final=final.json()
                rows=effects(rid)
                assert native["status"]=="COMPLETED",native
                assert rows==[(1,a.pid),(2,a.pid),(3,a.pid)]
                assert final=={"reset":True,"revision":4,"status":"COMPLETED",
                   "events":[{"seq":i,"content":f"source-{i}" if i<4 else "final","terminal":i==4} for i in range(1,5)]}, "FINAL_SNAPSHOT_COMPLETE_UNIQUE"
                # Native Redis uses a volatile counter. Inspect its actual rebuilt
                # buffer and the original cursor resume through the real API.
                wait_for(lambda:rpc.get(f"agno:os:events:{rid}:status")==b"COMPLETED")
                native_entries=rpc.xrange(f"agno:os:events:{rid}:1:events")
                native_indexes=[int(entry[b"idx"]) for _,entry in native_entries if b"idx" in entry]
                replay=[]
                with clients["B"].stream("POST",f"/agents/cloudy/runs/{rid}/resume",
                        headers=headers("alice"),data={"session_id":"outage","last_event_index":str(cursor)}) as resp:
                    assert resp.status_code==200
                    replay=list(frames(resp))
                # Test-only reducer: a canonical snapshot replaces the whole view;
                # a stale snapshot cannot roll it back. No real browser implied.
                def apply_snapshot(previous,incoming):
                    assert incoming["reset"]
                    return incoming if incoming["revision"]>=previous["revision"] else previous
                view=apply_snapshot(s1.json(),mid.json())
                view=apply_snapshot(view,final)
                view=apply_snapshot(view,mid.json())
                view=apply_snapshot(view,final)
                assert view==final
                assert [v["content"] for v in view["events"]]==["source-1","source-2","source-3","final"]
                print(json.dumps({"stage":"reset_recovery","redis_restarted":True,"distinct_workers":a.pid!=b.pid,
                                  "native_terminal":native["status"],"native_counter_after_restart":
                                     rpc.get(f"agno:os:events:{rid}:idx").decode() if rpc.get(f"agno:os:events:{rid}:idx") else None,
                                  "native_rebuilt_indexes":native_indexes,
                                  "native_old_cursor_replay":[e.get("content") for e in replay if e.get("event")=="RunContent"],
                                  "native_old_cursor_indexes":[e["event_index"] for e in replay if "event_index" in e],
                                  "snapshot":final,"effects":[x[0] for x in rows],
                                  "elapsed_seconds":round(time.monotonic()-tick,2)}),flush=True)
            finally:
                for p in reversed(procs):
                    if p.poll() is None:
                        p.kill()
                        p.wait(timeout=10)
                for c in clients.values():
                    c.close()
                rpc.close()
                for n in ("A","B"):
                    log=d/f"worker-{n}.log"
                    if log.exists():
                        print(n,log.read_text().replace(password,"[redacted]").replace(rpass,"[redacted]")[-1800:],file=sys.stderr)


if __name__=="__main__":
    if sys.argv[1]=="server":
        server()
    else:
        trial()
```
