# Waiting research must release the chat worker — 25 Dec 2026
Candidate-only research for H05 / [#6](https://github.com/ravi3594444/earth-in/issues/6), [#7](https://github.com/ravi3594444/earth-in/issues/7). **Product NO-GO remains:** main/foundation unchanged, no new implementation PR, issues #4–8 open. No production-code changes or deployment.

## Actual execution
Agno AgentOS 3.3.6, Pydantic AI 2.84.0 scripted FunctionModel (Harness 1.0.0 installed, no second model loop), Postgres 18.6, psycopg 3.3.11, uvicorn 0.58.0, httpx 0.29.0, Ruff 0.17.8. Two separate processes A/B, each with durable queue max concurrency 1 and distinct deployment affinity. Actual authenticated HTTP202 runs, one disposable Postgres. No Redis for this polling-only probe; shared SSE/cancel requirements unchanged. Paid model requests disabled. No live farm measurements: .313 is a synthetic fixture.

Root creates persistent logical WAITING state and an authorized child session, then exits its executor phase. A separate child HTTP job on B is held at a deterministic barrier before receipt. While B remains occupied, submit ordinary chat for the same user to A. In correct mode, A handles chat and another tenant's chat while the root is still WAITING; premature continuation returns waiting, not a final claim. Mutation keeps A's one worker occupied in an await-loop until child completes. In **both** variants releasing child eventually allows ordinary chat and a final result, so a test that only verifies eventual success would miss the bug.

| Observed condition | Baseline | Planted blocking wait | Restored |
|---|---:|---:|---:|
| Ordinary reply before held child released | 0.24s | None after 8.42s | 0.23s |
| Parent phase transport terminal | yes | no | yes |
| Logical phase and final publications before release | WAITING / 0 | WAITING / 0 | WAITING / 0 |
| Foreign run read | 404 | 404 | 404 |
| Final validated fixture after release | .313 / 1 publication | .313 / 1 | .313 / 1 |
| Repeated continuation | already_done | already_done | already_done |
| Foreign continuation | denied | denied | denied |

Correct and restored additionally check premature continuation returned WAITING and another legitimate tenant's ordinary chat completed while child held. Mutation fails named assertion `WAITING_ROOT_RELEASES_WORKER_FOR_CHAT` after cleanup and eventual success, rather than a generic network error. Exit 0/1/0. Total startup-inclusive elapsed 14.17/30.66/16.52s, Ruff green. Local timings are not target service SLA. Test uses a deliberately short 8s observation window, not a product research duration cap.

## Important architecture distinction
This is an **application-level logical root with separately queued executor phases**, not native Agno suspension/resumption of an in-flight Pydantic model call. AgentOS marks the initial phase COMPLETED while the product's durable state is WAITING; exposing that transport terminal as a finished research report is wrong. The harness offers queued execution; Cloudy must own the logical run/state machine, durable child grant, wake/continuation scheduling and final publication. This fixture explicitly submits child and continuation over HTTP; a production outbox/atomic wake with crash recovery, actual scoped transcript and budget checkpoints, cancellation, stale-attempt fence, same-session message ownership and fairness under load remain unproven. Do not hold a scarce worker or Vercel request open while a long child runs. No global 210-second cap. Only an authorized continuation with a committed qualified receipt can publish; the single DB-local publication via unique root key is not proof of exactly-once remote operations.

## Reproduction
Save `wait_probe.py` below next to `stream_probe.py` from [the multi-replica proof](AGNO-PYDANTIC-MULTI-REPLICA-DEC25.md), exact helper SHA256 shown below. Same pinned isolated virtualenv; helper imports redis though this test does not start Redis.
```sh
PG=venv/lib/python3.12/site-packages/embedded_postgres/pginstall/bin
venv/bin/python wait_probe.py "$PG" # 0
venv/bin/python wait_probe.py "$PG" --plant-blocking-parent # 1
venv/bin/python wait_probe.py "$PG" # 0
venv/bin/ruff check wait_probe.py stream_probe.py
```
## Sanitized receipts
```text
pass
{"stage": "while_child_blocked", "main_reply": {"outcome": "chat", "text": "ordinary reply"}, "main_wait_seconds": 0.24, "parent_transport_done": true, "logical_phase": "WAITING", "publications": 0, "child_on_independent_process": true, "foreign_read_http": 404, "early_resume_checked": true}
{"stage": "after_release", "final_ndvi": 0.313, "final_publications": 1, "duplicate_continuation": "already_done", "ordinary_chat_eventual": "chat", "foreign_continuation": "denied", "logical_phase": "DONE", "total_seconds": 14.17}
mutant
{"stage": "while_child_blocked", "main_reply": null, "main_wait_seconds": 8.42, "parent_transport_done": false, "logical_phase": "WAITING", "publications": 0, "child_on_independent_process": true, "foreign_read_http": 404, "early_resume_checked": false}
{"stage": "after_release", "final_ndvi": 0.313, "final_publications": 1, "duplicate_continuation": "already_done", "ordinary_chat_eventual": "chat", "foreign_continuation": "denied", "logical_phase": "DONE", "total_seconds": 30.66}
restored
{"stage": "while_child_blocked", "main_reply": {"outcome": "chat", "text": "ordinary reply"}, "main_wait_seconds": 0.23, "parent_transport_done": true, "logical_phase": "WAITING", "publications": 0, "child_on_independent_process": true, "foreign_read_http": 404, "early_resume_checked": true}
{"stage": "after_release", "final_ndvi": 0.313, "final_publications": 1, "duplicate_continuation": "already_done", "ordinary_chat_eventual": "chat", "foreign_continuation": "denied", "logical_phase": "DONE", "total_seconds": 16.52}
AssertionError: WAITING_ROOT_RELEASES_WORKER_FOR_CHAT
d7ae7d07c093e7a1ee12f5ec53fb26c93dd34dfb654871537039ee6a4abe85fc  stream_probe.py
d495ad1b414210cb278a646592b6568bd5b3b75d3e8074ddeccca3f7463be78c  wait_probe.py
All checks passed!
```

## Exact reproduction source
```python
"""Isolated AgentOS worker-slot and durable logical continuation experiment."""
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
import uvicorn
from agno.agents.base import BaseExternalAgent
from agno.db.postgres import PostgresDb
from agno.job_queue.config import QueueConfig
from agno.os import AgentOS, Authorization
from pydantic_ai import Agent, models
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import UsageLimits

from stream_probe import port, postgres, wait_for

models.ALLOW_MODEL_REQUESTS = False


def connection():
    return psycopg.connect(os.environ["PROBE_DSN"].replace("postgresql+psycopg://", "postgresql://"))


def root_state(owner, root):
    with connection() as conn:
        return conn.execute("SELECT phase,ndvi,final_run FROM roots WHERE owner=%s AND root=%s",
                            (owner, root)).fetchone()


async def scripted(text):
    def fake(_messages, _info):
        return ModelResponse(parts=[TextPart(text)])
    return (await Agent(FunctionModel(fake)).run("fixture", usage_limits=UsageLimits(request_limit=1))).output


class WaitAgent(BaseExternalAgent):
    async def _arun_adapter(self, input, *, history=None, **kwargs):
        owner = kwargs["session"].user_id
        sid = kwargs["session"].session_id
        rid = kwargs["run_id"]
        command = str(input)
        if command == "start":
            await scripted("plan: gather source")
            with connection() as conn:
                conn.execute("INSERT INTO roots VALUES (%s,%s,%s,%s,'WAITING',NULL,NULL)",
                             (owner, rid, sid, f"child-{rid}"))
            if os.environ["PROBE_BLOCK"] == "1":
                # Plant bug: keep A's only queue worker occupied by a wait.
                while root_state(owner, rid)[0] == "WAITING":
                    await asyncio.sleep(.08)
            return json.dumps({"outcome": "waiting", "root": rid})
        if command == "ordinary":
            answer = await scripted("ordinary reply")
            with connection() as conn:
                conn.execute("INSERT INTO chats VALUES (%s,%s,%s,%s)",
                             (owner, sid, rid, os.getpid()))
            return json.dumps({"outcome": "chat", "text": answer})
        if command.startswith("child:"):
            root = command.removeprefix("child:")
            with connection() as conn:
                grant = conn.execute("SELECT child_session FROM roots WHERE owner=%s AND root=%s AND phase='WAITING'",
                                     (owner, root)).fetchone()
                if grant is None or grant[0] != sid:
                    return json.dumps({"outcome": "denied"})
                conn.execute("INSERT INTO child_started VALUES (%s,%s,%s,%s)", (owner, root, rid, os.getpid()))
            while not (Path(os.environ["PROBE_GATE"])/"release-child").exists():
                await asyncio.sleep(.05)
            await scripted("source receipt")
            with connection() as conn:
                conn.execute("UPDATE roots SET phase='READY',ndvi=.313 WHERE owner=%s AND root=%s AND phase='WAITING'",
                             (owner, root))
            return json.dumps({"outcome": "child_done", "root": root})
        if command.startswith("resume:"):
            root = command.removeprefix("resume:")
            with connection() as conn:
                row = conn.execute(
                    "SELECT phase,ndvi,final_run FROM roots WHERE owner=%s AND root=%s AND parent_session=%s FOR UPDATE",
                    (owner, root, sid)).fetchone()
                if row is None:
                    return json.dumps({"outcome": "denied"})
                if row[0] == "WAITING":
                    return json.dumps({"outcome": "waiting", "root": root})
                if row[0] == "DONE":
                    return json.dumps({"outcome": "already_done", "root": root, "ndvi": float(row[1])})
                assert row[0] == "READY" and row[1] is not None
                conn.execute("INSERT INTO publications VALUES (%s,%s,%s,%s)",
                             (owner, root, rid, row[1]))
                conn.execute("UPDATE roots SET phase='DONE',final_run=%s WHERE owner=%s AND root=%s",
                             (rid, owner, root))
            return json.dumps({"outcome": "final", "root": root, "ndvi": float(row[1])})
        return json.dumps({"outcome": "denied"})


def server():
    db = PostgresDb(db_url=os.environ["PROBE_DSN"], id="wait-db")
    service = AgentOS(
        id="probe", db=db, agents=[WaitAgent(id="cloudy", name="Cloudy", db=db)],
        authorization=Authorization(verification_keys=[os.environ["PROBE_JWT"]],
                                    algorithm="HS256", verify_audience=True),
        user_isolation=True,
        queue=QueueConfig(durable=True, max_attempts=1, max_concurrency=1,
                          lock_grace_seconds=60, stop_timeout_seconds=1, poll_interval=.15,
                          deployment_id=os.environ["PROBE_REPLICA"]),
    )
    uvicorn.run(service.get_app(), host="127.0.0.1", port=int(os.environ["PROBE_PORT"]),
                log_level="warning")


def trial():
    with TemporaryDirectory(prefix="cloudy-wait-") as folder:
        d = Path(folder)
        pg_port, a_port, b_port = [port() for _ in range(3)]
        password = secrets.token_hex(24)
        dsn = f"postgresql://probe:{password}@127.0.0.1:{pg_port}/postgres"
        env = {
            **os.environ, "PROBE_DSN": dsn.replace("postgresql://", "postgresql+psycopg://"),
            "PROBE_JWT": secrets.token_hex(32), "AGNO_TELEMETRY": "false",
            "PYDANTIC_AI_NO_BANNER": "1", "PYDANTIC_AI_NO_VERSION_CHECK": "1",
            "PROBE_GATE": str(d), "PROBE_BLOCK": "1" if "--plant-blocking-parent" in sys.argv else "0",
        }
        os.environ["PROBE_DSN"] = env["PROBE_DSN"]
        clients = {name: httpx.Client(base_url=f"http://127.0.0.1:{p}", trust_env=False, timeout=10)
                   for name, p in [("A", a_port), ("B", b_port)]}
        procs = []

        def headers(owner):
            token = jwt.encode({"sub": owner, "aud": "probe",
                                "exp": datetime.now(UTC)+timedelta(minutes=5),
                                "scopes": ["agents:cloudy:run", "agents:cloudy:read",
                                           "sessions:read", "sessions:write"]},
                               env["PROBE_JWT"], algorithm="HS256")
            return {"Authorization": "Bearer "+token}

        def start(name, p):
            log = (d/f"{name}.log").open("w")
            proc = subprocess.Popen([sys.executable, __file__, "server"],
                                    env={**env, "PROBE_REPLICA": name, "PROBE_PORT": str(p)},
                                    stdout=log, stderr=log)
            log.close()
            procs.append(proc)

            def health():
                if proc.poll() is not None:
                    raise AssertionError(f"worker {name} exited {proc.returncode}")
                try:
                    return clients[name].get("/health").status_code == 200
                except httpx.HTTPError:
                    return False

            wait_for(health)
            return proc

        def submit(replica, owner, session, command):
            res = clients[replica].post("/agents/cloudy/runs", headers=headers(owner),
                data={"message": command, "session_id": session,
                      "user_id": "someone-else", "background": "true", "stream": "false"})
            assert res.status_code == 202, ("HTTP_ACCEPTANCE", res.status_code, res.text[:200])
            return res.json()["run_id"]

        def status(replica, owner, session, run):
            return clients[replica].get(f"/agents/cloudy/runs/{run}", headers=headers(owner),
                                        params={"session_id": session})

        def terminal(replica, owner, session, run):
            r = status(replica, owner, session, run)
            if r.status_code == 200 and r.json().get("status") in ("COMPLETED", "ERROR"):
                assert r.json()["status"] == "COMPLETED", ("UNEXPECTED_ERROR", r.json())
                return json.loads(r.json()["content"])
            return None

        def wait_optional(fn, seconds):
            end = time.monotonic()+seconds
            while time.monotonic() < end:
                v = fn()
                if v is not None:
                    return v
                time.sleep(.1)
            return None

        def child_started(root):
            with connection() as conn:
                return conn.execute("SELECT worker FROM child_started WHERE owner='alice' AND root=%s",
                                    (root,)).fetchone()

        def published(root):
            with connection() as conn:
                return conn.execute("SELECT count(*) FROM publications WHERE owner='alice' AND root=%s",
                                    (root,)).fetchone()[0]

        with postgres(Path(sys.argv[1]), d, pg_port, password):
            try:
                tick = time.monotonic()
                with connection() as conn:
                    conn.execute("CREATE TABLE roots(owner text,root text,parent_session text,child_session text,"
                                 "phase text,ndvi numeric,final_run text,PRIMARY KEY(owner,root))")
                    conn.execute("CREATE TABLE child_started(owner text,root text,run text,worker int,"
                                 "PRIMARY KEY(owner,root))")
                    conn.execute("CREATE TABLE chats(owner text,session text,run text,worker int,"
                                 "PRIMARY KEY(owner,run))")
                    conn.execute("CREATE TABLE publications(owner text,root text,run text,ndvi numeric,"
                                 "PRIMARY KEY(owner,root))")
                a,b = start("A",a_port),start("B",b_port)
                assert a.pid != b.pid
                root = submit("A","alice","research","start")
                wait_for(lambda: root_state("alice",root))
                child_sid=f"child-{root}"
                child = submit("B","alice",child_sid,f"child:{root}")
                assert wait_for(lambda:child_started(root)) == (b.pid,), "ACTUAL_CHILD_ON_B"
                assert root_state("alice",root) == ("WAITING",None,None), "NO_PREMATURE_FINAL"
                foreign = status("B","bob",child_sid,child)
                assert foreign.status_code in (403,404)
                chat_tick=time.monotonic()
                chat = submit("A","alice","main","ordinary")
                answer = wait_optional(lambda:terminal("A","alice","main",chat),8)
                elapsed=round(time.monotonic()-chat_tick,2)
                parent_while_waiting=terminal("A","alice","research",root)
                assert root_state("alice",root) == ("WAITING",None,None) and not published(root)
                if answer is not None:
                    early = submit("A","alice","research",f"resume:{root}")
                    pending = wait_for(lambda:terminal("A","alice","research",early))
                    assert pending == {"outcome":"waiting","root":root}, "EARLY_RESUME_STILL_WAITING"
                    assert not published(root)
                    bob_chat = submit("A","bob","bob-main","ordinary")
                    bob = wait_for(lambda:terminal("A","bob","bob-main",bob_chat))
                    assert bob["outcome"] == "chat", "OTHER_TENANT_CHAT_ALLOWED"
                    assert root_state("alice",root)[0] == "WAITING"
                print(json.dumps({"stage":"while_child_blocked","main_reply": answer,
                                  "main_wait_seconds":elapsed,"parent_transport_done":parent_while_waiting is not None,
                                  "logical_phase":root_state("alice",root)[0],"publications":published(root),
                                  "child_on_independent_process":True,"foreign_read_http":foreign.status_code,
                                  "early_resume_checked":answer is not None}),flush=True)
                (d/"release-child").touch()
                assert wait_for(lambda:terminal("B","alice",child_sid,child))["outcome"] == "child_done"
                assert wait_for(lambda:terminal("A","alice","research",root))["outcome"] == "waiting"
                eventual=wait_for(lambda:terminal("A","alice","main",chat))
                assert eventual["outcome"]=="chat", "EVENTUAL_CHAT_WORKS"
                bad=submit("A","bob","bob-research",f"resume:{root}")
                assert wait_for(lambda:terminal("A","bob","bob-research",bad))["outcome"]=="denied", "FOREIGN_CONTINUATION_DENIED"
                follow=submit("A","alice","research",f"resume:{root}")
                final=wait_for(lambda:terminal("A","alice","research",follow))
                retry=submit("A","alice","research",f"resume:{root}")
                again=wait_for(lambda:terminal("A","alice","research",retry))
                assert final=={"outcome":"final","root":root,"ndvi":.313}
                assert again["outcome"]=="already_done" and published(root)==1, "ONE_FINAL_PUBLICATION"
                assert root_state("alice",root)[0]=="DONE"
                print(json.dumps({"stage":"after_release","final_ndvi":final["ndvi"],
                                  "final_publications":published(root),"duplicate_continuation":again["outcome"],
                                  "ordinary_chat_eventual":eventual["outcome"],"foreign_continuation":"denied",
                                  "logical_phase":"DONE","total_seconds":round(time.monotonic()-tick,2)}),flush=True)
                assert answer and answer["outcome"]=="chat" and parent_while_waiting, "WAITING_ROOT_RELEASES_WORKER_FOR_CHAT"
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
                        print(name,log.read_text().replace(password,"[redacted]")[-1200:],file=sys.stderr)


if __name__ == "__main__":
    if sys.argv[1] == "server":
        server()
    else:
        trial()
```
