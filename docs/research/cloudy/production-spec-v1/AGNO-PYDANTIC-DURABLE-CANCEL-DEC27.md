# Durable cancellation intent during Redis outage — 27 Dec 2026

**Candidate-only test; production remains NO-GO pending exact Cloudy implementation.** Related [#7 effect safety](https://github.com/ravi3594444/earth-in/issues/7) and [#8 cross-replica progress/cancel](https://github.com/ravi3594444/earth-in/issues/8). No product implementation, merge, deployment, hosted service changes or paid model calls.

Pinned actual Agno AgentOS 3.3.6 external adapter, Pydantic AI 2.84.0 scripted FunctionModel, PostgreSQL 18.6, Redis 6.2.14 via disposable redislite 6.2.912183, redis-py 8.2.1, psycopg 3.3.11, uvicorn 0.58.0, httpx 0.29.0, Ruff0.17.8. Two separate authenticated loopback server workers with native durable queues; A executes research; B handles its cancellation. The test-only scoped PostgreSQL cancel endpoint is a proposed product contract probe, not an existing Cloudy route.

## Observed results

| Trial | Native call/terminal | Product cancellation intent, local effect and terminal | Verdict |
|---|---|---|---|
| Native-only control | Actual native cancellation POST from B, Redis SIGKILL while A is held in a model response: HTTP500. Restart fresh Redis, release A: native COMPLETED | No durable cancel accepted; two effects and final COMPLETED | Native error is **not** cancellation acceptance. UI must not claim stopped. |
| Durable intent, effect race | HTTP202 via scoped test route while Redis dead; fresh Redis key missing; late model returns tool call | CANCEL_REQUESTED persisted in PG, one earlier effect remains, no new effect; one CANCELLED terminal | Pass |
| Durable intent, publication race | Same durable accepted cancellation and Redis restart; late model returns final | One existing effect, no final publication; one CANCELLED terminal | Pass |
| Planted missing effect guard | HTTP202, native terminal CANCELLED | Extra source-2 DB effect still commits after accepted cancellation even though terminal says CANCELLED | Red: `NO_POST_CANCEL_COMMITTED_EFFECT` |
| Planted missing publication guard | HTTP202, native terminal COMPLETED | One effect, but late final publication overwrites CANCEL_REQUESTED; later cancel returns409 | Red: `NO_POST_CANCEL_FINAL_PUBLICATION` |
| Restore | Native-only HTTP500 again; protected both native CANCELLED | Both guarded races preserve one effect, one cancel intent, one CANCELLED terminal; repeat cancel idempotent | Pass |

In every protected trial, legitimate Bob ordinary run completed with two effects on B; cancel after its completion rejected409, no intent recorded. Foreign tenant and wrong session cancel to A's research both 404, anonymous401, no intent. Accepted cancel while Redis definitely dead returned202 CANCEL_REQUESTED only after transaction commit; duplicate accepted202 without new intent; after replacement Redis there was no native cancellation key and durable intent remained. A's in-flight **scripted** model result returned after acceptance. Guards require scoped row lock before DB-local effect or final publication. Neither remote provider abort nor remote effect idempotency is proven. Baseline 37.96s, restored 36.37s incl two workers and three Redis restarts, not production latency. Mutation failure at 31.79s /39.67s. Exit sequence 0/1/1/0, Ruff green; artifact SHA256 `4d39239ae7f0b96a6b92ae2c45a0f449159f124b5404deee512eaa97e93daf19`.

Native route failure repeated in every valid final trial: local Redis connection refused and exception-handler traceback included TypeError comparing None to integer, while cancellation checks logged fail-open. Documented pinned runtime behavior under this test, not proof of deployed incident or an upstream issue filing. Earlier setup run passed guarded cases but accidentally sent native session_id as form field and got HTTP400; excluded from final proof after correction to documented query parameter. Native HTTP500 did not acknowledge a stop. The local test route deliberately persists product intent before any best-effort wake/cancel notification, independent of native Redis availability.

## Required product design
Separate durable cancellation intent/acceptance from transport delivery, model abort and logical terminal state. An authenticated requester gets CANCEL_REQUESTED/202 only after authoritative DB commit; report CANCELLED only when executor/reconciler reaches a terminal receipt. Repeated request is idempotent. Lock/fence dispatch, tool side effect, publication against cancellation and current generation; if already dispatched, retain uncertain spend/effect and reconcile, never pretend rollback. Preserve committed evidence with cancelled status, but don't publish a new completed report. Native notifications/Redis may accelerate stop, not authorize effects or act as durable state. Test real product cancellation while Redis is down, after volatile restart, while child is waiting and across worker death; cancel-before-start, stale generation, remote idempotency, provider request/response settlement, durable retry and SSE client state remain implementation gates. No production acceptance on these synthetic DB-local proofs.

### Reproduce
Exact pinned packages above. Shared helpers `stream_probe.py` from [two-replica proof](AGNO-PYDANTIC-MULTI-REPLICA-DEC25.md). Extract script below. Run `python durable_cancel_probe.py /path/to/pg/bin /path/to/redis-server`; append separately `--plant-effect-guard` and `--plant-publication-guard` (must fail named assertion); restore normal invocation; Ruff check. All database/process resources temporary loopback, generated random credentials only.

### Raw sanitized outcomes
```text
pass
{"stage": "native_only", "cancel_http": 500, "native_terminal": "COMPLETED", "logical": {"status": "COMPLETED", "steps": [1, 2], "workers": [38, 38], "intent_count": 0, "terminal": ["COMPLETED"]}}
{"stage": "effect", "redis_was_dead_at_accept": true, "redis_key_lost": true, "http_accepted": 202, "foreign": 404, "wrong": 404, "anonymous": 401, "pending": {"status": "CANCEL_REQUESTED", "steps": [1], "workers": [38], "intent_count": 1, "terminal": []}, "native_terminal": "CANCELLED", "final": {"status": "CANCELLED", "steps": [1], "workers": [38], "intent_count": 1, "terminal": ["CANCELLED"]}, "repeat_http": 202, "seconds": 29.58}
{"stage": "publication", "redis_was_dead_at_accept": true, "redis_key_lost": true, "http_accepted": 202, "foreign": 404, "wrong": 404, "anonymous": 401, "pending": {"status": "CANCEL_REQUESTED", "steps": [1], "workers": [38], "intent_count": 1, "terminal": []}, "native_terminal": "CANCELLED", "final": {"status": "CANCELLED", "steps": [1], "workers": [38], "intent_count": 1, "terminal": ["CANCELLED"]}, "repeat_http": 202, "seconds": 37.96}
{"ordinary_positive": true, "seconds": 37.96}

effect
{"stage": "native_only", "cancel_http": 500, "native_terminal": "COMPLETED", "logical": {"status": "COMPLETED", "steps": [1, 2], "workers": [147, 147], "intent_count": 0, "terminal": ["COMPLETED"]}}
{"stage": "effect", "redis_was_dead_at_accept": true, "redis_key_lost": true, "http_accepted": 202, "foreign": 404, "wrong": 404, "anonymous": 401, "pending": {"status": "CANCEL_REQUESTED", "steps": [1], "workers": [147], "intent_count": 1, "terminal": []}, "native_terminal": "CANCELLED", "final": {"status": "CANCELLED", "steps": [1, 2], "workers": [147, 147], "intent_count": 1, "terminal": ["CANCELLED"]}, "repeat_http": 202, "seconds": 31.79}
AssertionError: NO_POST_CANCEL_COMMITTED_EFFECT

publish
{"stage": "native_only", "cancel_http": 500, "native_terminal": "COMPLETED", "logical": {"status": "COMPLETED", "steps": [1, 2], "workers": [236, 236], "intent_count": 0, "terminal": ["COMPLETED"]}}
{"stage": "effect", "redis_was_dead_at_accept": true, "redis_key_lost": true, "http_accepted": 202, "foreign": 404, "wrong": 404, "anonymous": 401, "pending": {"status": "CANCEL_REQUESTED", "steps": [1], "workers": [236], "intent_count": 1, "terminal": []}, "native_terminal": "CANCELLED", "final": {"status": "CANCELLED", "steps": [1], "workers": [236], "intent_count": 1, "terminal": ["CANCELLED"]}, "repeat_http": 202, "seconds": 31.2}
{"stage": "publication", "redis_was_dead_at_accept": true, "redis_key_lost": true, "http_accepted": 202, "foreign": 404, "wrong": 404, "anonymous": 401, "pending": {"status": "CANCEL_REQUESTED", "steps": [1], "workers": [236], "intent_count": 1, "terminal": []}, "native_terminal": "COMPLETED", "final": {"status": "COMPLETED", "steps": [1], "workers": [236], "intent_count": 1, "terminal": ["COMPLETED"]}, "repeat_http": 409, "seconds": 39.67}
AssertionError: NO_POST_CANCEL_FINAL_PUBLICATION

restored
{"stage": "native_only", "cancel_http": 500, "native_terminal": "COMPLETED", "logical": {"status": "COMPLETED", "steps": [1, 2], "workers": [343, 343], "intent_count": 0, "terminal": ["COMPLETED"]}}
{"stage": "effect", "redis_was_dead_at_accept": true, "redis_key_lost": true, "http_accepted": 202, "foreign": 404, "wrong": 404, "anonymous": 401, "pending": {"status": "CANCEL_REQUESTED", "steps": [1], "workers": [343], "intent_count": 1, "terminal": []}, "native_terminal": "CANCELLED", "final": {"status": "CANCELLED", "steps": [1], "workers": [343], "intent_count": 1, "terminal": ["CANCELLED"]}, "repeat_http": 202, "seconds": 27.66}
{"stage": "publication", "redis_was_dead_at_accept": true, "redis_key_lost": true, "http_accepted": 202, "foreign": 404, "wrong": 404, "anonymous": 401, "pending": {"status": "CANCEL_REQUESTED", "steps": [1], "workers": [343], "intent_count": 1, "terminal": []}, "native_terminal": "CANCELLED", "final": {"status": "CANCELLED", "steps": [1], "workers": [343], "intent_count": 1, "terminal": ["CANCELLED"]}, "repeat_http": 202, "seconds": 36.37}
{"ordinary_positive": true, "seconds": 36.37}
```

### durable_cancel_probe.py
```python
"""Candidate-only durable cancellation with actual AgentOS workers and Redis loss."""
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
from agno.exceptions import RunCancelledException
from agno.job_queue.config import QueueConfig
from agno.os import AgentOS, Authorization
from agno.run.cancel import araise_if_cancelled
from fastapi import HTTPException, Request
from pydantic_ai import Agent, models
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import UsageLimits

from stream_probe import port, postgres, wait_for

models.ALLOW_MODEL_REQUESTS = False


def connection():
    return psycopg.connect(os.environ["PROBE_DSN"].replace("postgresql+psycopg://", "postgresql://"))


def scoped_state(c, rid, owner, sid):
    row = c.execute("SELECT status FROM logical_runs WHERE rid=%s AND owner=%s AND sid=%s FOR UPDATE",
                    (rid,owner,sid)).fetchone()
    if row is None:
        raise RuntimeError("missing scoped run")
    return row[0]


def mark_cancelled(rid, owner, sid):
    with connection() as c:
        state = scoped_state(c,rid,owner,sid)
        if state == "CANCEL_REQUESTED":
            c.execute("UPDATE logical_runs SET status='CANCELLED' WHERE rid=%s",(rid,))
            c.execute("INSERT INTO terminals VALUES (%s,'CANCELLED')",(rid,))


class DurableCancelAgent(BaseExternalAgent):
    async def _arun_adapter(self, input, *, history=None, **kwargs):
        rid = kwargs["run_id"]
        owner = kwargs["session"].user_id
        sid = kwargs["session"].session_id
        mode = str(input)
        gate = Path(os.environ["PROBE_GATE"])
        calls = 0
        mutant = os.environ["PROBE_MUTANT"]
        with connection() as c:
            c.execute("INSERT INTO logical_runs VALUES (%s,%s,%s,'RUNNING')",(rid,owner,sid))

        async def fake(_messages, _info):
            nonlocal calls
            calls += 1
            await araise_if_cancelled(rid)
            if calls == 1:
                return ModelResponse(parts=[ToolCallPart("source",{"step":1},tool_call_id="source-1")])
            if calls == 2:
                if mode != "ordinary":
                    # Dispatch has already begun. Simulate its completion AFTER
                    # cancellation was persisted, regardless of provider abort.
                    (gate/f"{rid}-inflight").touch()
                    while not (gate/f"{rid}-release").exists():
                        await asyncio.sleep(.05)
                if mode in ("effect","native","ordinary"):
                    return ModelResponse(parts=[ToolCallPart("source",{"step":2},tool_call_id="source-2")])
            return ModelResponse(parts=[TextPart("verified final")])

        agent = Agent(FunctionModel(fake))

        @agent.tool_plain
        async def source(step: int) -> str:
            await araise_if_cancelled(rid)
            with connection() as c:
                state = scoped_state(c,rid,owner,sid)
                # Scope+cancel predicate and local operation must be atomic
                # relative to the cancel request's lock.
                if state != "RUNNING" and mutant != "effect":
                    raise RunCancelledException()
                c.execute("INSERT INTO effects VALUES (%s,%s,%s,%s)",(rid,step,owner,os.getpid()))
            return f"observed fixture {step}"

        try:
            result = await agent.run(mode,usage_limits=UsageLimits(request_limit=4))
            # Independent publication guard. A provider result can land after
            # cancel; native transport status alone is not the domain outcome.
            with connection() as c:
                state = scoped_state(c,rid,owner,sid)
                if state != "RUNNING" and mutant != "publish":
                    raise RunCancelledException()
                c.execute("UPDATE logical_runs SET status='COMPLETED' WHERE rid=%s",(rid,))
                c.execute("INSERT INTO terminals VALUES (%s,'COMPLETED')",(rid,))
            return result.output
        except RunCancelledException:
            mark_cancelled(rid,owner,sid)
            raise


def server():
    db=PostgresDb(db_url=os.environ["PROBE_DSN"],id="cancel-db")
    service=AgentOS(id="probe",db=db,agents=[DurableCancelAgent(id="cloudy",name="Cloudy",db=db)],
        authorization=Authorization(verification_keys=[os.environ["PROBE_JWT"]],algorithm="HS256",verify_audience=True),
        user_isolation=True,queue=QueueConfig(durable=True,max_attempts=1,max_concurrency=1,
            lock_grace_seconds=40,stop_timeout_seconds=1,poll_interval=.2,
            redis=os.environ["PROBE_REDIS"],deployment_id=os.environ["PROBE_REPLICA"]))
    app=service.get_app()

    @app.post("/probe/cancel/{rid}",status_code=202)
    def durable_cancel(rid: str, session_id: str, request: Request):
        owner=getattr(request.state,"user_id",None)
        if owner is None:
            raise HTTPException(401)
        with connection() as c:
            row=c.execute("SELECT status FROM logical_runs WHERE rid=%s AND owner=%s AND sid=%s FOR UPDATE",
                          (rid,owner,session_id)).fetchone()
            if row is None:
                raise HTTPException(404)
            state=row[0]
            if state == "COMPLETED":
                raise HTTPException(409,"already completed")
            if state in ("CANCEL_REQUESTED","CANCELLED"):
                return {"accepted":True,"already_requested":True,"state":state}
            assert state=="RUNNING"
            c.execute("INSERT INTO cancel_intents VALUES (%s,%s,%s)",(rid,owner,session_id))
            c.execute("UPDATE logical_runs SET status='CANCEL_REQUESTED' WHERE rid=%s",(rid,))
        return {"accepted":True,"already_requested":False,"state":"CANCEL_REQUESTED"}

    uvicorn.run(app,host="127.0.0.1",port=int(os.environ["PROBE_PORT"]),log_level="warning")

def trial():
    pg_bin,redis_bin=Path(sys.argv[1]),Path(sys.argv[2])
    with TemporaryDirectory(prefix="cloudy-durable-cancel-") as tmp:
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
             "PYDANTIC_AI_NO_VERSION_CHECK":"1","PROBE_MUTANT":"effect" if "--plant-effect-guard" in sys.argv else "publish" if "--plant-publication-guard" in sys.argv else "0"}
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

        def submit(owner,sid,mode,replica="A"):
            response=clients[replica].post("/agents/cloudy/runs",headers=headers(owner),
                data={"message":mode,"session_id":sid,"background":"true","stream":"false"})
            assert response.status_code==202,("queue_acceptance",response.status_code,response.text[:200])
            return response.json()["run_id"]

        def native_status(rid,sid,owner="alice"):
            r=clients["B"].get(f"/agents/cloudy/runs/{rid}",headers=headers(owner),params={"session_id":sid})
            return r.json() if r.status_code==200 else {}

        def terminal(rid,sid,owner="alice"):
            item=native_status(rid,sid,owner)
            return item if item.get("status") in ("COMPLETED","CANCELLED","ERROR") else None

        def authoritative(rid):
            with psycopg.connect(dsn) as c:
                row=c.execute("SELECT status FROM logical_runs WHERE rid=%s",(rid,)).fetchone()
                effects=c.execute("SELECT step,worker FROM effects WHERE rid=%s ORDER BY step",(rid,)).fetchall()
                intents=c.execute("SELECT count(*) FROM cancel_intents WHERE rid=%s",(rid,)).fetchone()[0]
                terminals=c.execute("SELECT status FROM terminals WHERE rid=%s",(rid,)).fetchall()
                return {"status":row[0] if row else None,"steps":[x[0] for x in effects],
                        "workers":[x[1] for x in effects],"intent_count":intents,
                        "terminal":[x[0] for x in terminals]}

        def cancel(rid,sid,owner="alice"):
            return clients["B"].post(f"/probe/cancel/{rid}",headers=headers(owner),params={"session_id":sid})

        def dead(rp):
            rp.kill()
            rp.wait(timeout=5)
            assert not ping(),"ACTUAL_REDIS_DEATH"

        with postgres(pg_bin,d,pg_port,password):
            try:
                tick=time.monotonic()
                with psycopg.connect(dsn) as c:
                    c.execute("CREATE TABLE logical_runs(rid text PRIMARY KEY,owner text,sid text,status text)")
                    c.execute("CREATE TABLE effects(rid text,step int,owner text,worker int,PRIMARY KEY(rid,step))")
                    c.execute("CREATE TABLE cancel_intents(rid text PRIMARY KEY,owner text,sid text)")
                    c.execute("CREATE TABLE terminals(rid text PRIMARY KEY,status text)")
                rp=redis_start()
                a=start("A",port_a)
                b=start("B",port_b)
                ordinary=submit("bob","ordinary","ordinary","B")
                expected=wait_for(lambda:terminal(ordinary,"ordinary","bob"),timeout=30)
                assert expected["status"]=="COMPLETED"
                control=authoritative(ordinary)
                assert control=={"status":"COMPLETED","steps":[1,2],"workers":[b.pid,b.pid],
                                 "intent_count":0,"terminal":["COMPLETED"]},"LEGITIMATE_RUN_ALLOWED"
                assert cancel(ordinary,"ordinary","bob").status_code==409,"CANCEL_AFTER_COMPLETION_NO_EFFECT"

                # Native-only comparison: request cancellation when shared
                # Redis is dead, then recover the Redis service and callback.
                rid=submit("alice","native","native")
                wait_for((d/f"{rid}-inflight").exists)
                assert authoritative(rid)["steps"]==[1] and authoritative(rid)["workers"]==[a.pid]
                dead(rp)
                try:
                    n=clients["B"].post(f"/agents/cloudy/runs/{rid}/cancel",headers=headers("alice"),
                                        params={"session_id":"native"},timeout=45)
                    native_http=n.status_code
                except httpx.TimeoutException:
                    native_http="timeout"
                rp=redis_start()
                (d/f"{rid}-release").touch()
                outcome=wait_for(lambda:terminal(rid,"native"),timeout=60)
                native_control=authoritative(rid)
                print(json.dumps({"stage":"native_only","cancel_http":native_http,"native_terminal":outcome["status"],
                                  "logical":native_control}),flush=True)

                # Each branch independently models an in-flight response
                # after a durable, authenticated user's cancellation intent.
                for mode in ("effect","publication"):
                    rid=submit("alice",mode,mode)
                    wait_for((d/f"{rid}-inflight").exists)
                    assert authoritative(rid)["steps"]==[1] and authoritative(rid)["workers"]==[a.pid]
                    dead(rp)
                    foreign=cancel(rid,mode,"bob")
                    wrong=cancel(rid,"wrong","alice")
                    anonymous=clients["B"].post(f"/probe/cancel/{rid}",params={"session_id":mode})
                    assert foreign.status_code==404 and wrong.status_code==404 and anonymous.status_code in (401,403)
                    assert authoritative(rid)["intent_count"]==0
                    accepted=cancel(rid,mode)
                    duplicate=cancel(rid,mode)
                    assert accepted.status_code==202 and duplicate.status_code==202
                    assert accepted.json()=={"accepted":True,"already_requested":False,"state":"CANCEL_REQUESTED"}
                    assert duplicate.json()=={"accepted":True,"already_requested":True,"state":"CANCEL_REQUESTED"}
                    assert not ping()
                    pending=authoritative(rid)
                    assert pending["status"]=="CANCEL_REQUESTED" and pending["intent_count"]==1
                    # Redis replacement has lost the cancellation state;
                    # authoritative PostgreSQL survives independently.
                    old_pid=rp.pid
                    rp=redis_start()
                    assert rp.pid!=old_pid and rpc.get(f"agno:run:cancellation:{rid}") is None
                    assert authoritative(rid)==pending
                    (d/f"{rid}-release").touch()
                    final_native=wait_for(lambda rid=rid,mode=mode:terminal(rid,mode),timeout=45)
                    final=authoritative(rid)
                    repeated=cancel(rid,mode)
                    print(json.dumps({"stage":mode,"redis_was_dead_at_accept":True,"redis_key_lost":True,
                                      "http_accepted":accepted.status_code,"foreign":foreign.status_code,"wrong":wrong.status_code,
                                      "anonymous":anonymous.status_code,"pending":pending,"native_terminal":final_native["status"],
                                      "final":final,"repeat_http":repeated.status_code,
                                      "seconds":round(time.monotonic()-tick,2)}),flush=True)
                    assert final["steps"]==[1],"NO_POST_CANCEL_COMMITTED_EFFECT"
                    assert final["status"]=="CANCELLED" and final["terminal"]==["CANCELLED"],"NO_POST_CANCEL_FINAL_PUBLICATION"
                    assert final["intent_count"]==1 and repeated.status_code==202 and repeated.json()["already_requested"],"DURABLE_CANCEL_IDEMPOTENT"
                print(json.dumps({"ordinary_positive":True,"seconds":round(time.monotonic()-tick,2)}),flush=True)
            finally:
                for proc in reversed(procs):
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait(timeout=5)
                for client in clients.values():
                    client.close()
                for name in ("A","B"):
                    log=d/f"worker-{name}.log"
                    if log.exists():
                        print(name,log.read_text().replace(password,"[redacted]").replace(rpass,"[redacted]")[-2000:],file=sys.stderr)


if __name__=="__main__":
    if sys.argv[1]=="server":
        server()
    else:
        trial()
```
