# Concurrent independent queued children — 25 Dec 2026
Research-only extension of [aggregate budget crash proof](AGNO-PYDANTIC-AGGREGATE-BUDGET-DEC25.md). **Product remains NO-GO**; [#6](https://github.com/ravi3594444/earth-in/issues/6) remains open. Main and foundation branches compare identical to the previous verdict; open PR #3 remains the older pilot draft, issues #4–8 remain open. This tests a separate candidate gate, not Cloudy's deployed code.

## What was actually exercised
Pinned Agno 3.3.6 AgentOS + Pydantic AI 2.84.0 (Harness 1.0.0 installed, no additional loop), Postgres 18.6, psycopg 3.3.11, uvicorn 0.58.0, httpx 0.29.0, Ruff 0.17.8. Two actual separate loopback HTTP processes, durable background workers with deployment affinity A/B and max concurrency one each, one disposable Postgres. Actual JWT authorization and HTTP 202 queue admission; parent run completes its first simulated dispatch, then two *independent* child run IDs/sessions are queued through separate replicas. Both child workers must reach a committed database barrier before competing for the root allowance. Every dispatch produces a committed synthetic effect only after a reservation. Model requests are disabled; all numbers are dispatch units, not tokens or dollars. No new API expenditure.

Test-only server-side membership grants bind owner/session to a root and role; root/cap declared in the message and forged form user_id are ignored. Separate Bob root with the same root name remains independently allowed; a Bob token cannot read Alice's child and a session with no grant cannot dispatch. The child-grant registry is intentionally pre-seeded for this experiment, not a claim that dynamic product delegation, session permission lifecycle, fairness or PG RLS is implemented. No Redis: status polling only, not a reversal of the shared SSE/cancel coordination requirement.

| Test | Baseline & restoration | Mutant |
|---|---|---|
| Root cap 3, one parent + two children | 3 reservations / effects, both children allowed | same |
| Root cap 2, one parent + two concurrent children | 2 reservations / effects, one child denied | **3 reservations / effects, both allowed** |
| Different tenant, same root name, cap 3 | 3, both children allowed | same |
| Foreign read; no grant | HTTP 404; no unauthorized effect | same |

Mutation intentionally removes SELECT FOR UPDATE and synchronizes the two child reads before INSERT to force the bad interleaving. Test fails on the named invariant `CONCURRENT_ROOT_CAP_NEVER_OVERSHOOTS`, not a timeout or HTTP error. Correct variant locks the single server-granted root row through count/reserve commit; the second transaction observes the first reservation. Actual distinct process arrivals verified. All ten queue submissions per trial were accepted, including the unregistered job that produced a domain denial; transport success alone does not prove authorized dispatch. Pass/mutant/restored exit 0/1/0; 21.76/29.28/25.97 seconds including startup; Ruff green. No production modifications or new infrastructure.

## Codex implications
Root budget caps must be atomically shared across independent workers, sessions and child run IDs. A per-run or per-agent limiter, or ordinary unlocked database count + insert, cannot enforce a global cap. Bind child membership to server-authenticated tenant and authorized root, not model tool arguments; reserve before model/provider dispatch; account for unsettled reservations across restarts (previous proof). The product must still demonstrate dynamic child creation, releasing waiting parent worker slot, stale lease fencing, immutable evidence receipts, cost/token reservation and uncertainty accounting, legitimate concurrent chats, load/fairness and actual Cloudy HTTP/UI semantics. Synthetic call units and DB-local effects do not prove remote side effects or billed spend. No change to the production verdict or choice-of-runtime ADR.

## Reproduction
Save `concurrent_probe.py` below alongside `stream_probe.py` from [the multi-replica receipt](AGNO-PYDANTIC-MULTI-REPLICA-DEC25.md) (extract its full Python source; SHA-256 d7ae7d07c093e7a1ee12f5ec53fb26c93dd34dfb654871537039ee6a4abe85fc). Use the same pinned isolated virtualenv and PostgreSQL binary from the prior receipt; the helper imports redis even though this test does not launch Redis. Run:
```sh
PG=venv/lib/python3.12/site-packages/embedded_postgres/pginstall/bin
venv/bin/python concurrent_probe.py "$PG" # exit 0
venv/bin/python concurrent_probe.py "$PG" --plant-no-lock # exit 1, named assertion
venv/bin/python concurrent_probe.py "$PG" # exit 0
venv/bin/ruff check concurrent_probe.py stream_probe.py
```

## Sanitized receipts
```text
pass
{"owner": "alice", "root": "exact", "cap": 3, "reservations": 3, "effects": 3, "child_outcomes": ["allowed", "allowed"], "distinct_child_workers_at_barrier": 2, "post_read_race_workers": 0, "distinct_runs": 3, "http_accepts": 3}
{"owner": "alice", "root": "shared", "cap": 2, "reservations": 2, "effects": 2, "child_outcomes": ["allowed", "denied"], "distinct_child_workers_at_barrier": 2, "post_read_race_workers": 0, "distinct_runs": 3, "http_accepts": 3}
{"owner": "bob", "root": "shared", "cap": 3, "reservations": 3, "effects": 3, "child_outcomes": ["allowed", "allowed"], "distinct_child_workers_at_barrier": 2, "post_read_race_workers": 0, "distinct_runs": 3, "http_accepts": 3}
{"foreign_read_http": 404, "unregistered_effect": 0, "seconds": 21.76}
mutant
{"owner": "alice", "root": "exact", "cap": 3, "reservations": 3, "effects": 3, "child_outcomes": ["allowed", "allowed"], "distinct_child_workers_at_barrier": 2, "post_read_race_workers": 2, "distinct_runs": 3, "http_accepts": 3}
{"owner": "alice", "root": "shared", "cap": 2, "reservations": 3, "effects": 3, "child_outcomes": ["allowed", "allowed"], "distinct_child_workers_at_barrier": 2, "post_read_race_workers": 2, "distinct_runs": 3, "http_accepts": 3}
{"owner": "bob", "root": "shared", "cap": 3, "reservations": 3, "effects": 3, "child_outcomes": ["allowed", "allowed"], "distinct_child_workers_at_barrier": 2, "post_read_race_workers": 2, "distinct_runs": 3, "http_accepts": 3}
{"foreign_read_http": 404, "unregistered_effect": 0, "seconds": 29.28}
restored
{"owner": "alice", "root": "exact", "cap": 3, "reservations": 3, "effects": 3, "child_outcomes": ["allowed", "allowed"], "distinct_child_workers_at_barrier": 2, "post_read_race_workers": 0, "distinct_runs": 3, "http_accepts": 3}
{"owner": "alice", "root": "shared", "cap": 2, "reservations": 2, "effects": 2, "child_outcomes": ["allowed", "denied"], "distinct_child_workers_at_barrier": 2, "post_read_race_workers": 0, "distinct_runs": 3, "http_accepts": 3}
{"owner": "bob", "root": "shared", "cap": 3, "reservations": 3, "effects": 3, "child_outcomes": ["allowed", "allowed"], "distinct_child_workers_at_barrier": 2, "post_read_race_workers": 0, "distinct_runs": 3, "http_accepts": 3}
{"foreign_read_http": 404, "unregistered_effect": 0, "seconds": 25.97}
AssertionError: CONCURRENT_ROOT_CAP_NEVER_OVERSHOOTS
d7ae7d07c093e7a1ee12f5ec53fb26c93dd34dfb654871537039ee6a4abe85fc  stream_probe.py
e18df54a0de09965ced950d2a11e542d459f2166cf05fc56062e6715fc858819  concurrent_probe.py
All checks passed!
```

## Exact reproduction source
```python
"""Research-only independent queued child admission race; no model API."""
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


class BudgetDenied(RuntimeError):
    pass


def connection():
    return psycopg.connect(os.environ["PROBE_DSN"].replace("postgresql+psycopg://", "postgresql://"))


def barrier(owner, root, run, phase):
    with connection() as conn:
        conn.execute("INSERT INTO arrival VALUES (%s,%s,%s,%s,%s)",
                     (owner, root, run, phase, os.getpid()))

    def both():
        with connection() as conn:
            count = conn.execute(
                "SELECT count(DISTINCT worker) FROM arrival WHERE owner=%s AND root=%s AND phase=%s",
                (owner, root, phase)).fetchone()[0]
            return count == 2

    wait_for(both, timeout=15)


def reserve(owner, session, run):
    with connection() as conn:
        member = conn.execute("SELECT root,role FROM members WHERE owner=%s AND session=%s",
                              (owner, session)).fetchone()
    if member is None:
        raise BudgetDenied("not an authorized root member")
    root, role = member
    if role == "child":
        barrier(owner, root, run, "before")
    mutant = os.environ["PROBE_MUTANT"] == "1"
    with connection() as conn:
        # Only the server-registered root grant controls cap and scope.
        lock = "" if mutant else " FOR UPDATE"
        cap = conn.execute("SELECT cap FROM budgets WHERE owner=%s AND root=%s"+lock,
                           (owner, root)).fetchone()[0]
        used = conn.execute("SELECT count(*) FROM reservations WHERE owner=%s AND root=%s",
                            (owner, root)).fetchone()[0]
        if mutant and role == "child":
            # Deliberate interleaving: both read the same pre-dispatch count.
            # Only the broken non-locking branch uses this second barrier.
            barrier(owner, root, run, "after_read")
        if used >= cap:
            raise BudgetDenied("root budget exhausted")
        conn.execute("INSERT INTO reservations VALUES (%s,%s,%s,%s,%s)",
                     (owner, root, run, role, os.getpid()))
    return root


class RaceAgent(BaseExternalAgent):
    async def _arun_adapter(self, input, *, history=None, **kwargs):
        session = kwargs["session"].session_id
        owner = kwargs["session"].user_id
        run = kwargs["run_id"]

        async def dispatch(_messages, _info):
            # Actual paid dispatch would occur only after a durable reservation.
            root = await asyncio.to_thread(reserve, owner, session, run)
            with connection() as conn:
                conn.execute("INSERT INTO effects VALUES (%s,%s,%s)", (owner, root, run))
            return ModelResponse(parts=[TextPart("authorized fixture result")])

        agent = Agent(FunctionModel(dispatch))
        try:
            result = await agent.run(str(input), usage_limits=UsageLimits(request_limit=1))
        except BudgetDenied as e:
            return json.dumps({"outcome": "denied", "reason": str(e)})
        return json.dumps({"outcome": "allowed", "content": result.output})


def server():
    db = PostgresDb(db_url=os.environ["PROBE_DSN"], id="race-db")
    service = AgentOS(
        id="probe", db=db, agents=[RaceAgent(id="cloudy", name="Cloudy", db=db)],
        authorization=Authorization(verification_keys=[os.environ["PROBE_JWT"]],
                                    algorithm="HS256", verify_audience=True),
        user_isolation=True,
        queue=QueueConfig(durable=True, max_attempts=1, max_concurrency=1,
                          lock_grace_seconds=30, stop_timeout_seconds=1, poll_interval=.15,
                          deployment_id=os.environ["PROBE_REPLICA"]),
    )
    uvicorn.run(service.get_app(), host="127.0.0.1", port=int(os.environ["PROBE_PORT"]),
                log_level="warning")


def trial():
    with TemporaryDirectory(prefix="cloudy-root-race-") as folder:
        d = Path(folder)
        pg_port, a_port, b_port = [port() for _ in range(3)]
        password = secrets.token_hex(24)
        dsn = f"postgresql://probe:{password}@127.0.0.1:{pg_port}/postgres"
        env = {
            **os.environ, "PROBE_DSN": dsn.replace("postgresql://", "postgresql+psycopg://"),
            "PROBE_JWT": secrets.token_hex(32), "AGNO_TELEMETRY": "false",
            "PYDANTIC_AI_NO_BANNER": "1", "PYDANTIC_AI_NO_VERSION_CHECK": "1",
            "PROBE_MUTANT": "1" if "--plant-no-lock" in sys.argv else "0",
        }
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

        def submit(replica, owner, session):
            res = clients[replica].post("/agents/cloudy/runs", headers=headers(owner),
                data={"message": "root=forged; cap=999", "session_id": session,
                      "user_id": "someone-else", "background": "true", "stream": "false"})
            assert res.status_code == 202, ("HTTP_ACCEPTANCE", res.status_code, res.text[:200])
            return res.json()["run_id"]

        def status(replica, owner, session, run):
            return clients[replica].get(f"/agents/cloudy/runs/{run}", headers=headers(owner),
                                        params={"session_id": session})

        def terminal(replica, owner, session, run):
            r = status(replica, owner, session, run)
            if r.status_code == 200 and r.json().get("status") in ("COMPLETED", "ERROR"):
                return r.json()
            return None

        def register(owner, root, prefix, cap):
            with psycopg.connect(dsn) as conn:
                conn.execute("INSERT INTO budgets VALUES (%s,%s,%s)", (owner, root, cap))
                for i, role in enumerate(("parent", "child", "child")):
                    conn.execute("INSERT INTO members VALUES (%s,%s,%s,%s)",
                                 (owner, f"{prefix}-{i}", root, role))

        def inspect(owner, root):
            with psycopg.connect(dsn) as conn:
                rows = conn.execute(
                    "SELECT run,role,worker FROM reservations WHERE owner=%s AND root=%s",
                    (owner, root)).fetchall()
                effects = conn.execute("SELECT run FROM effects WHERE owner=%s AND root=%s",
                                       (owner, root)).fetchall()
                arrivals = conn.execute(
                    "SELECT phase,count(DISTINCT worker) FROM arrival WHERE owner=%s AND root=%s GROUP BY phase",
                    (owner, root)).fetchall()
            return rows, effects, dict(arrivals)

        def case(owner, root, prefix, cap):
            register(owner, root, prefix, cap)
            parent = submit("A", owner, prefix+"-0")
            p_result = wait_for(lambda: terminal("A", owner, prefix+"-0", parent))
            assert json.loads(p_result["content"])["outcome"] == "allowed", "PARENT_ALLOWED"
            ra = submit("A", owner, prefix+"-1")
            rb = submit("B", owner, prefix+"-2")
            assert len({parent, ra, rb}) == 3, "DISTINCT_QUEUED_RUNS"
            r1 = wait_for(lambda: terminal("A", owner, prefix+"-1", ra))
            r2 = wait_for(lambda: terminal("B", owner, prefix+"-2", rb))
            results = [json.loads(r["content"])["outcome"] for r in (r1, r2)]
            rows, effects, arrivals = inspect(owner, root)
            assert arrivals["before"] == 2, "INDEPENDENT_WORKERS_REACHED_RACE"
            assert {r[0] for r in rows} == {e[0] for e in effects}, "EFFECT_REQUIRES_RESERVATION"
            record = {"owner": owner, "root": root, "cap": cap, "reservations": len(rows),
                      "effects": len(effects), "child_outcomes": sorted(results),
                      "distinct_child_workers_at_barrier": arrivals["before"],
                      "post_read_race_workers": arrivals.get("after_read", 0),
                      "distinct_runs": 3, "http_accepts": 3}
            print(json.dumps(record), flush=True)
            return record, (ra, prefix+"-1")

        with postgres(Path(sys.argv[1]), d, pg_port, password):
            try:
                tick = time.monotonic()
                with psycopg.connect(dsn) as conn:
                    conn.execute("CREATE TABLE budgets(owner text,root text,cap int,PRIMARY KEY(owner,root))")
                    conn.execute("CREATE TABLE members(owner text,session text,root text,role text,"
                                 "PRIMARY KEY(owner,session),FOREIGN KEY(owner,root) REFERENCES budgets)")
                    conn.execute("CREATE TABLE reservations(owner text,root text,run text,role text,worker int,"
                                 "PRIMARY KEY(owner,root,run),FOREIGN KEY(owner,root) REFERENCES budgets)")
                    conn.execute("CREATE TABLE effects(owner text,root text,run text,PRIMARY KEY(owner,root,run),"
                                 "FOREIGN KEY(owner,root,run) REFERENCES reservations)")
                    conn.execute("CREATE TABLE arrival(owner text,root text,run text,phase text,worker int,"
                                 "PRIMARY KEY(owner,root,run,phase))")
                a, b = start("A", a_port), start("B", b_port)
                assert a.pid != b.pid
                exact, _ = case("alice", "exact", "ae", 3)
                race, (run, sid) = case("alice", "shared", "ar", 2)
                # Another tenant has the same root name, independent grant.
                bob, _ = case("bob", "shared", "br", 3)
                denied = status("B", "bob", sid, run)
                assert denied.status_code in (403, 404), "FOREIGN_RUN_DENIED"
                orphan = submit("B", "bob", "unregistered")
                result = wait_for(lambda: terminal("B", "bob", "unregistered", orphan))
                assert json.loads(result["content"])["outcome"] == "denied", "UNREGISTERED_ROOT_DENIED"
                with psycopg.connect(dsn) as conn:
                    unauthorized_effect = conn.execute("SELECT count(*) FROM effects WHERE run=%s",
                                                       (orphan,)).fetchone()[0]
                assert unauthorized_effect == 0, "NO_UNAUTHORIZED_EFFECT"
                print(json.dumps({"foreign_read_http": denied.status_code, "unregistered_effect": unauthorized_effect,
                                  "seconds": round(time.monotonic()-tick, 2)}), flush=True)
                assert exact["reservations"] == 3 and exact["child_outcomes"] == ["allowed","allowed"], "EXACT_CAP_ADMITS_BOTH"
                assert bob["reservations"] == 3 and bob["child_outcomes"] == ["allowed","allowed"], "INDEPENDENT_TENANT_ALLOWED"
                assert race["reservations"] == 2 and race["effects"] == 2 and race["child_outcomes"] == ["allowed","denied"], "CONCURRENT_ROOT_CAP_NEVER_OVERSHOOTS"
            finally:
                for p in reversed(procs):
                    if p.poll() is None:
                        p.kill()
                        p.wait(timeout=10)
                for client in clients.values():
                    client.close()
                for name in ("A", "B"):
                    log = d/f"{name}.log"
                    if log.exists():
                        print(name, log.read_text().replace(password, "[redacted]")[-1200:], file=sys.stderr)


if __name__ == "__main__":
    if sys.argv[1] == "server":
        server()
    else:
        trial()
```
