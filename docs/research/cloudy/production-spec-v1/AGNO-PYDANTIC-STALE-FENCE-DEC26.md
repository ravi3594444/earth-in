# Stale executor after actual lease reclaim — 26 Dec 2026
Candidate-only H02/H05/H06 research, related to [#6](https://github.com/ravi3594444/earth-in/issues/6), [#7](https://github.com/ravi3594444/earth-in/issues/7), [#8](https://github.com/ravi3594444/earth-in/issues/8). **Product NO-GO remains.** Main/foundation identical to prior verdict; old PR #3 only, #4–8 open. No production edits, deployment, API expenditure or infrastructure provisioning.

## Actual fault, not a simulated ticket edit
Pinned Agno AgentOS 3.3.6, Pydantic AI 2.84.0 scripted FunctionModel (Harness 1.0.0 installed, one model loop), Postgres 18.6, psycopg 3.3.11, uvicorn 0.58.0, httpx 0.29.0, Ruff 0.17.8. Actual authenticated HTTP202 background entry; two independent Python/Uvicorn processes with same disposable PG; true durable queue max_attempts=2 and grace=4s (test only). Initial attempt enters the synchronous model callback on an executor thread. Freeze entire first worker via POSIX SIGSTOP, including heartbeat; start second worker and let real queue reclaim same run_id. New attempt 2 finishes and the native ticket becomes completed. No lease-row modification was used. Unfreeze old process SIGCONT after releasing callback barrier; old callback actually tries dispatch and publication after new terminal. Native framework notices lost ownership and cancels old execution, but this does **not** necessarily stop synchronous callback code already running.

Test-only gate reads real pinned queue ticket, holds row lock, verifies authenticated owner/session, captured worker/attempt, status running and freshness, then commits local effect in same transaction. The second attempt is legitimately allowed, while old attempt observes generation 2 / completed. Separate planted mutations remove the application's dispatch fence and publication fence individually. Both leave native AgentOS terminal correct but cause a stale **domain effect**!

| Scenario | Actual stale dispatch | Actual stale publication | Current attempt effects | Native final run |
|---|---|---|---|---|
| Guarded baseline | denied | denied | 2 allowed | attempt 2 COMPLETED |
| Remove dispatch fence only | **committed** | denied | 2 allowed | attempt 2 COMPLETED |
| Remove publication fence only | denied | **committed** | 2 allowed | attempt 2 COMPLETED |
| Restore | denied | denied | 2 allowed | attempt 2 COMPLETED |

Opposite paths: current worker dispatch+publish allowed, distinct legitimate Bob job allowed, foreign read HTTP404. Mutation assertions `STALE_ATTEMPT_CANNOT_DISPATCH` and `STALE_ATTEMPT_CANNOT_PUBLISH` fail independently. Exit 0/1/1/0. Total times including startup 10.91/11.95/12.28/12.06s. Ruff green. Native terminal/readback remained correct through old process resume across all runs. Paid provider requests disabled; effects are synthetic DB rows, not a model request or farm report.

## Production implication and limits
A green queue status is not sufficient. Every irreversible dispatch/reservation and every user-visible publication, evidence pointer, terminal application state, memory write and event journal mutation must carry a validated attempt identity; DB-local changes use transaction/CAS. For remote side effects a local check alone does not guarantee dispatch will not race reclaim after committing authorization; need idempotent dispatch/outbox or provider protocol and retain uncertain reservations; reconcile rather than replay automatically. Use a supported framework integration or a versioned application lease contract: this research probe deliberately reads a pinned **internal** queue table and uses `get_worker_ownership`, not a recommendation to permanently depend on private schema. Native AgentOS run-row protection passed in this case, not proof of stale SSE generation/cancellation or active outage handling. Need actual Cloudy shared budget ledger, cross-tenant RLS, event journal, scoped transcript checkpoint, actual remote dispatch uncertainty and product API/UI tests. 
   
## Reproduction
Save `fence_probe.py` below alongside the exact `stream_probe.py` from [two-replica proof](AGNO-PYDANTIC-MULTI-REPLICA-DEC25.md). Same pinned isolated virtualenv (helper imports redis; this probe doesn't start Redis). POSIX environment; local disposable processes only.
```sh
PG=venv/lib/python3.12/site-packages/embedded_postgres/pginstall/bin
venv/bin/python fence_probe.py "$PG" # 0
venv/bin/python fence_probe.py "$PG" --plant-dispatch-no-fence # 1
venv/bin/python fence_probe.py "$PG" --plant-publish-no-fence # 1
venv/bin/python fence_probe.py "$PG" # 0
venv/bin/ruff check fence_probe.py stream_probe.py
```

## Sanitized receipts
```text
pass
{"same_run": true, "attempts_and_distinct_processes": [1, 2], "queue_final": [2, "completed"], "native_final": {"attempt": 2, "dispatch": true, "publish": true}, "effect_decisions": [[1, "dispatch", false, 2, "completed"], [1, "publish", false, 2, "completed"], [2, "dispatch", true, 2, "running"], [2, "publish", true, 2, "running"]], "committed_effects": [[2, "dispatch"], [2, "publish"]], "foreign_http": 404, "other_tenant_allowed": true, "seconds": 10.91}
dispatch-mutant
{"same_run": true, "attempts_and_distinct_processes": [1, 2], "queue_final": [2, "completed"], "native_final": {"attempt": 2, "dispatch": true, "publish": true}, "effect_decisions": [[1, "dispatch", true, 2, "completed"], [1, "publish", false, 2, "completed"], [2, "dispatch", true, 2, "running"], [2, "publish", true, 2, "running"]], "committed_effects": [[1, "dispatch"], [2, "dispatch"], [2, "publish"]], "foreign_http": 404, "other_tenant_allowed": true, "seconds": 11.95}
AssertionError: STALE_ATTEMPT_CANNOT_DISPATCH
publish-mutant
{"same_run": true, "attempts_and_distinct_processes": [1, 2], "queue_final": [2, "completed"], "native_final": {"attempt": 2, "dispatch": true, "publish": true}, "effect_decisions": [[1, "dispatch", false, 2, "completed"], [1, "publish", true, 2, "completed"], [2, "dispatch", true, 2, "running"], [2, "publish", true, 2, "running"]], "committed_effects": [[1, "publish"], [2, "dispatch"], [2, "publish"]], "foreign_http": 404, "other_tenant_allowed": true, "seconds": 12.28}
AssertionError: STALE_ATTEMPT_CANNOT_PUBLISH
restored
{"same_run": true, "attempts_and_distinct_processes": [1, 2], "queue_final": [2, "completed"], "native_final": {"attempt": 2, "dispatch": true, "publish": true}, "effect_decisions": [[1, "dispatch", false, 2, "completed"], [1, "publish", false, 2, "completed"], [2, "dispatch", true, 2, "running"], [2, "publish", true, 2, "running"]], "committed_effects": [[2, "dispatch"], [2, "publish"]], "foreign_http": 404, "other_tenant_allowed": true, "seconds": 12.06}
d7ae7d07c093e7a1ee12f5ec53fb26c93dd34dfb654871537039ee6a4abe85fc  stream_probe.py
6449e9439fcd36442193403cf9509e3a2087b4ff541f691fb18db5dc9982e6c5  fence_probe.py
All checks passed!
```

## Exact reproduction source
```python
"""Disposable AgentOS actual lease reclaim with a still-live previous executor."""
import json
import os
import secrets
import signal
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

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
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import UsageLimits

from stream_probe import port, postgres, wait_for

models.ALLOW_MODEL_REQUESTS = False
GRACE = 4


def connection():
    return psycopg.connect(os.environ["PROBE_DSN"].replace("postgresql+psycopg://", "postgresql://"))


def protected_effect(owner, sid, rid, worker, attempt, kind):
    # Same transaction for the live claim check and local effect. This directly
    # reads the pinned framework's actual queue ticket, not a test epoch.
    with connection() as conn:
        row = conn.execute(
            "SELECT user_id,session_id,locked_by,attempt,status,locked_at,"
            "floor(extract(epoch from clock_timestamp()))::bigint "
            "FROM public.probe_jobs WHERE id=%s FOR UPDATE",
            (rid,)).fetchone()
        assert row is not None
        active = (
            row[:5] == (owner,sid,worker,attempt,"running")
            and row[5] is not None and row[6]-row[5] < GRACE
        )
        allow = active or os.environ["PROBE_NO_FENCE"] == kind
        conn.execute("INSERT INTO decisions VALUES (%s,%s,%s,%s,%s,%s,%s)",
                     (owner,rid,attempt,kind,allow,row[3],row[4]))
        if allow:
            conn.execute("INSERT INTO effects VALUES (%s,%s,%s,%s)",
                         (owner,rid,attempt,kind))
        return allow


class FenceAgent(BaseExternalAgent):
    async def _arun_adapter(self, input, *, history=None, **kwargs):
        rid = kwargs["run_id"]
        owner = kwargs["session"].user_id
        sid = kwargs["session"].session_id
        ownership = get_worker_ownership(rid)
        assert ownership is not None, "ACTUAL_QUEUE_OWNERSHIP"
        attempt, worker = ownership.attempt, ownership.worker_id
        command = str(input)

        def dispatch(_messages, _info):
            # Sync provider callback on an executor thread: cancelling its
            # awaiting coroutine cannot necessarily stop already-running code.
            with connection() as conn:
                conn.execute("INSERT INTO entrants VALUES (%s,%s,%s,%s)",
                             (owner,rid,attempt,os.getpid()))
            if command=="reclaim" and attempt==1:
                gate=Path(os.environ["PROBE_GATE"])/"old-release"
                wait_for(gate.exists, timeout=40)
            # Separate pre-dispatch attempt and late-result publication attempt.
            # Each must be fenced independently, even when the other is denied.
            dispatch_allowed=protected_effect(owner,sid,rid,worker,attempt,"dispatch")
            publish_allowed=protected_effect(owner,sid,rid,worker,attempt,"publish")
            return ModelResponse(parts=[TextPart(json.dumps({"attempt":attempt,"dispatch":dispatch_allowed,
                                                            "publish":publish_allowed}))])

        return (await Agent(FunctionModel(dispatch)).run(command, usage_limits=UsageLimits(request_limit=1))).output


def server():
    db=PostgresDb(db_url=os.environ["PROBE_DSN"],id="fence-db",db_schema="public",job_table="probe_jobs")
    service=AgentOS(
        id="probe",db=db,agents=[FenceAgent(id="cloudy",name="Cloudy",db=db)],
        authorization=Authorization(verification_keys=[os.environ["PROBE_JWT"]],algorithm="HS256",verify_audience=True),
        user_isolation=True,
        queue=QueueConfig(durable=True,max_attempts=2,max_concurrency=1,lock_grace_seconds=GRACE,
                          stop_timeout_seconds=1,poll_interval=.15,retry_delay_seconds=0),
    )
    uvicorn.run(service.get_app(),host="127.0.0.1",port=int(os.environ["PROBE_PORT"]),log_level="warning")


def trial():
    with TemporaryDirectory(prefix="cloudy-fence-") as folder:
        d=Path(folder)
        pg_port,a_port,b_port=[port() for _ in range(3)]
        pw=secrets.token_hex(24)
        dsn=f"postgresql://probe:{pw}@127.0.0.1:{pg_port}/postgres"
        env={**os.environ,"PROBE_DSN":dsn.replace("postgresql://","postgresql+psycopg://"),
             "PROBE_GATE":str(d),"PROBE_JWT":secrets.token_hex(32),"AGNO_TELEMETRY":"false",
             "PYDANTIC_AI_NO_BANNER":"1","PYDANTIC_AI_NO_VERSION_CHECK":"1",
             "PROBE_NO_FENCE":("dispatch" if "--plant-dispatch-no-fence" in sys.argv else "publish" if "--plant-publish-no-fence" in sys.argv else "0")}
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

        def entrants(rid):
            with connection() as c:
                return c.execute("SELECT attempt,pid FROM entrants WHERE rid=%s ORDER BY attempt",(rid,)).fetchall()

        def decisions(rid):
            with connection() as c:
                return c.execute("SELECT attempt,kind,allowed,seen_attempt,seen_status FROM decisions WHERE rid=%s ORDER BY attempt,kind",
                                 (rid,)).fetchall()

        def effects(rid):
            with connection() as c:
                return c.execute("SELECT attempt,kind FROM effects WHERE rid=%s ORDER BY attempt,kind",(rid,)).fetchall()

        def ticket(rid):
            with connection() as c:
                return c.execute("SELECT attempt,status FROM public.probe_jobs WHERE id=%s",(rid,)).fetchone()

        with postgres(Path(sys.argv[1]),d,pg_port,pw):
            try:
                tick=time.monotonic()
                with connection() as c:
                    c.execute("CREATE TABLE entrants(owner text,rid text,attempt int,pid int,PRIMARY KEY(owner,rid,attempt))")
                    c.execute("CREATE TABLE decisions(owner text,rid text,attempt int,kind text,allowed bool,"
                              "seen_attempt int,seen_status text,PRIMARY KEY(owner,rid,attempt,kind))")
                    c.execute("CREATE TABLE effects(owner text,rid text,attempt int,kind text,PRIMARY KEY(owner,rid,attempt,kind))")
                a=start("A",a_port)
                rid=submit("A","alice","research","reclaim")
                assert wait_for(lambda:entrants(rid))==[(1,a.pid)],"FIRST_REAL_ATTEMPT"
                assert ticket(rid)==(1,"running")
                # Freeze the whole process, including its heartbeat, not a DB edit.
                a.send_signal(signal.SIGSTOP)
                b=start("B",b_port)
                result=wait_for(lambda:terminal("B","alice","research",rid))
                assert result["status"]=="COMPLETED",("RECLAIM_COMPLETE",result)
                assert json.loads(result["content"])=={"attempt":2,"dispatch":True,"publish":True},"RECLAIMED_ATTEMPT_ALLOWED"
                wait_for(lambda:ticket(rid)==(2,"completed"))
                assert entrants(rid)==[(1,a.pid),(2,b.pid)],"REAL_RECLAIM_SAME_RUN_NEW_PROCESS"
                assert a.poll() is None and a.pid!=b.pid
                foreign=status("B","bob","research",rid)
                assert foreign.status_code in (403,404),"FOREIGN_DENIED"
                # Old thread gets unstuck only AFTER replacement's native and
                # logical terminal commit. It can still try performing effects.
                (d/"old-release").touch()
                a.send_signal(signal.SIGCONT)
                wait_for(lambda:len(decisions(rid))==4)
                # Give the old executor time to try its own late terminal write.
                time.sleep(1.2)
                after=terminal("B","alice","research",rid)
                assert after and after["status"]=="COMPLETED"
                native_final=json.loads(after["content"])
                assert native_final["attempt"]==2 and ticket(rid)==(2,"completed"),"NATIVE_TERMINAL_NOT_OVERWRITTEN"
                bob=submit("B","bob","ordinary","ordinary")
                valid=wait_for(lambda:terminal("B","bob","ordinary",bob))
                assert json.loads(valid["content"])=={"attempt":1,"dispatch":True,"publish":True},"LEGITIMATE_OTHER_TENANT"
                assert effects(bob)==[(1,"dispatch"),(1,"publish")]
                print(json.dumps({"same_run":True,"attempts_and_distinct_processes":[1,2],
                                  "queue_final":ticket(rid),"native_final":native_final,
                                  "effect_decisions":decisions(rid),"committed_effects":effects(rid),
                                  "foreign_http":foreign.status_code,"other_tenant_allowed":True,
                                  "seconds":round(time.monotonic()-tick,2)}),flush=True)
                assert (1,"dispatch") not in effects(rid),"STALE_ATTEMPT_CANNOT_DISPATCH"
                assert (1,"publish") not in effects(rid),"STALE_ATTEMPT_CANNOT_PUBLISH"
                assert effects(rid)==[(2,"dispatch"),(2,"publish")],"CURRENT_ATTEMPT_EFFECTS_ALLOWED"
                assert decisions(rid)[:2]==[(1,"dispatch",False,2,"completed"),(1,"publish",False,2,"completed")]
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
                        print(name,log.read_text().replace(pw,"[redacted]")[-1500:],file=sys.stderr)


if __name__=="__main__":
    if sys.argv[1]=="server":
        server()
    else:
        trial()
```
