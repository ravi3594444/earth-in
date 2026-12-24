# Cloudy production harness — aggregate budget and partial evidence after worker death
25 Dec 2026, 02:13 IST · isolated research, not Cloudy implementation

## Release verdict
**NO-GO for runtime migration; useful integration gate proven, production implementation still absent.** Found no new implementation PR: #3 remains the older pilot draft; comparison to the prior foundation `fe50dff985bc5b66fe1e369184397353272bc8ac7a1c41bfd2fc9d8a6b1c48bc` and main `0ca4fb75854a83be71e51b90be840ee2e2716593ed996a43c29479db54adddd6` returned identical. Issues #4–7 open, zero comments. This adds proof against acceptance constraints [#4](https://github.com/ravi3594444/earth-in/issues/4) and [#6](https://github.com/ravi3594444/earth-in/issues/6); it does not close them.

Actual authenticated AgentOS HTTP background entry (202) + PostgreSQL 18.6 durable worker and Pydantic AI nested parent/child FunctionModels. One DB-locked root reservation ledger per authorized owner and run, not separate per-model allowances. Simulated dispatches are counted as units, **not dollars or provider tokens**. No remote model calls; $0 additional usage. The parent/child is a deliberate synchronous nested fixture for proving the guard, not an approved replacement for durable child job orchestration.

### Measured acceptance and mutations
| Scenario | Correct shared ledger | Wrong ledger evidence |
|---|---|---|
| Exact B=4 | Parent 2 + child 2, valid complete result, 1 receipt | Positive must remain allowed |
| B=3 | 3 reservations, verified partial .313; no fourth dispatch | Per-role cap mutated: 4 reservations and wrongly completed |
| B=1 | 1 reservation, no evidence, terminal ERROR, no claim | Per-role cap mutated: 2 reservations, improperly admits evidence |
| Kill during child response with B=5 | Before: 3 reserved incl 1 unsettled, 1 receipt. After new process: 5 reserved incl same 1 unsettled, 1 receipt, honest partial .313 | Ignore uncertain mutation: 6 reserved, 5 settled, 1 uncertain; per-role mutation: 7 reserved, falsely complete |
| Another authenticated tenant B=4 | Complete 4 dispatches; foreign read 404 | Independent valid tenant remains allowed |

HTTP results and committed rows checked, not just model output. Worker SIGKILL after observing PostgreSQL committed unfinalized reservation and previously persisted synthetic receipt. Restart different actual process; same run ID; duplicate request returns same ID. No model answer about real fields. A terminal Agno COMPLETED status can carry an honest *partial* domain outcome; UI must render the separate domain field.

Named deliberate mutations: `--plant-ignore-uncertain` removes unsettled reservations from admission count and fails `GLOBAL_CAP_INCLUDES_UNCERTAIN_RESERVATIONS` (exit 1). `--plant-per-role` mistakenly scopes cap separately by parent/child and fails `PARTIAL_AT_GLOBAL_CAP` (exit 1). Restored protected run exit 0 and lint green. Earlier unmutated run also passed. Elapsed including two worker process starts: 10.77s initial, 10.53s uncertain mutant, 10.29s role mutant, 10.97s restored. Not service latency SLA. Artifact SHA256 `83d217fca12c02d4087f24dd6f4cf56055b7033db0eade49ed52161144beaaac`.

**Additional observed constraint:** the no-evidence permanent denial logged twice under queue max_attempts=2, but the ledger blocked further dispatch (only one counted). Classify expected terminal budget denial separately from retryable transport errors in product; avoid retry churn.

## Implementation acceptance, not an implementation
- Reserve against a single immutable owner-scoped root before every actual outgoing dispatch (including retries, delegated children, provider fallback and resumed work). Keep spent + unresolved reserved <= effective task and user limits, transactionally. Never silently release an uncertain dispatch after lost acknowledgement; reconcile against authoritative usage, or retain conservative charge until safe resolution.
- Production ledger uses bounded money/tokens/calls/tool attempts, not just this unit count; parent and child admission happens before network, not merely inside a callback once work started. Pin worst-case input/output bounds and cost schedule; SDK retries must pass same gateway. Keep uncertain receipt and actual provider state separate. This probe does not measure provider prices, real API token charge or independent remote side effect exactness.
- Commit validated evidence independently of final model synthesis. If cap denies final synthesis, deterministically publish scoped partial only from persisted admissible receipts. Without evidence, explicit failure or unavailable, no fabricated claim. Retain source, time, area, QA and licence.
- Old attempt fencing, multi-worker concurrent admission races under contention, root budget spans actual independent queued children, tenant fleet quotas, cancellation at reservation boundary, release of worker slot while child waits, recoverable transcripts, SSE replay/cancel, all real adapter/tool and user UI tests still open. This sequential nested fixture uses a PostgreSQL row lock; do not claim concurrent capacity from it.
- Reuse framework API/lifecycle, do not add second competing loop or queue. [Agno durable queue](https://docs.agno.com/agent-os/background-execution/durable-queue); see [prior crash proof](AGNO-PYDANTIC-QUEUE-CRASH-DEC24.md) and D20 proof discipline. No production code edits, merge, deployment, paid provider call or hosted database provisioning.

## Sanitized raw test receipts
```text
pass: {"exact": {"mode": "exact", "http_status": "COMPLETED", "claim": {"outcome": "complete", "ndvi": 0.313}, "reserved_total": 4, "settled": 4, "uncertain": 0, "parent": 2, "child": 2, "workers": 1, "receipts": 1}, "partial": {"mode": "partial", "http_status": "COMPLETED", "claim": {"outcome": "partial", "ndvi": 0.313, "reason": "aggregate_budget"}, "reserved_total": 3, "settled": 3, "uncertain": 0, "parent": 1, "child": 2, "workers": 1, "receipts": 1}, "empty": {"mode": "empty", "http_status": "ERROR", "claim": null, "reserved_total": 1, "settled": 1, "uncertain": 0, "parent": 1, "child": 0, "workers": 1, "receipts": 0}, "crash_before": {"reserved_total": 3, "settled": 2, "uncertain": 1, "parent": 1, "child": 2, "workers": 1, "receipts": 1}, "crash_after": {"mode": "crash", "http_status": "COMPLETED", "claim": {"outcome": "partial", "ndvi": 0.313, "reason": "aggregate_budget"}, "reserved_total": 5, "settled": 4, "uncertain": 1, "parent": 2, "child": 3, "workers": 2, "receipts": 1}, "bob": {"mode": "exact", "http_status": "COMPLETED", "claim": {"outcome": "complete", "ndvi": 0.313}, "reserved_total": 4, "settled": 4, "uncertain": 0, "parent": 2, "child": 2, "workers": 1, "receipts": 1}, "foreign_http": 404, "same_run": true, "new_worker": true, "elapsed_seconds": 10.77}
uncertain-mutant: {"exact": {"mode": "exact", "http_status": "COMPLETED", "claim": {"outcome": "complete", "ndvi": 0.313}, "reserved_total": 4, "settled": 4, "uncertain": 0, "parent": 2, "child": 2, "workers": 1, "receipts": 1}, "partial": {"mode": "partial", "http_status": "COMPLETED", "claim": {"outcome": "partial", "ndvi": 0.313, "reason": "aggregate_budget"}, "reserved_total": 3, "settled": 3, "uncertain": 0, "parent": 1, "child": 2, "workers": 1, "receipts": 1}, "empty": {"mode": "empty", "http_status": "ERROR", "claim": null, "reserved_total": 1, "settled": 1, "uncertain": 0, "parent": 1, "child": 0, "workers": 1, "receipts": 0}, "crash_before": {"reserved_total": 3, "settled": 2, "uncertain": 1, "parent": 1, "child": 2, "workers": 1, "receipts": 1}, "crash_after": {"mode": "crash", "http_status": "COMPLETED", "claim": {"outcome": "partial", "ndvi": 0.313, "reason": "aggregate_budget"}, "reserved_total": 6, "settled": 5, "uncertain": 1, "parent": 2, "child": 4, "workers": 2, "receipts": 1}, "bob": {"mode": "exact", "http_status": "COMPLETED", "claim": {"outcome": "complete", "ndvi": 0.313}, "reserved_total": 4, "settled": 4, "uncertain": 0, "parent": 2, "child": 2, "workers": 1, "receipts": 1}, "foreign_http": 404, "same_run": true, "new_worker": true, "elapsed_seconds": 10.53}
role-mutant: {"exact": {"mode": "exact", "http_status": "COMPLETED", "claim": {"outcome": "complete", "ndvi": 0.313}, "reserved_total": 4, "settled": 4, "uncertain": 0, "parent": 2, "child": 2, "workers": 1, "receipts": 1}, "partial": {"mode": "partial", "http_status": "COMPLETED", "claim": {"outcome": "complete", "ndvi": 0.313}, "reserved_total": 4, "settled": 4, "uncertain": 0, "parent": 2, "child": 2, "workers": 1, "receipts": 1}, "empty": {"mode": "empty", "http_status": "COMPLETED", "claim": {"outcome": "partial", "ndvi": 0.313, "reason": "aggregate_budget"}, "reserved_total": 2, "settled": 2, "uncertain": 0, "parent": 1, "child": 1, "workers": 1, "receipts": 1}, "crash_before": {"reserved_total": 3, "settled": 2, "uncertain": 1, "parent": 1, "child": 2, "workers": 1, "receipts": 1}, "crash_after": {"mode": "crash", "http_status": "COMPLETED", "claim": {"outcome": "complete", "ndvi": 0.313}, "reserved_total": 7, "settled": 6, "uncertain": 1, "parent": 3, "child": 4, "workers": 2, "receipts": 1}, "bob": {"mode": "exact", "http_status": "COMPLETED", "claim": {"outcome": "complete", "ndvi": 0.313}, "reserved_total": 4, "settled": 4, "uncertain": 0, "parent": 2, "child": 2, "workers": 1, "receipts": 1}, "foreign_http": 404, "same_run": true, "new_worker": true, "elapsed_seconds": 10.29}
restored: {"exact": {"mode": "exact", "http_status": "COMPLETED", "claim": {"outcome": "complete", "ndvi": 0.313}, "reserved_total": 4, "settled": 4, "uncertain": 0, "parent": 2, "child": 2, "workers": 1, "receipts": 1}, "partial": {"mode": "partial", "http_status": "COMPLETED", "claim": {"outcome": "partial", "ndvi": 0.313, "reason": "aggregate_budget"}, "reserved_total": 3, "settled": 3, "uncertain": 0, "parent": 1, "child": 2, "workers": 1, "receipts": 1}, "empty": {"mode": "empty", "http_status": "ERROR", "claim": null, "reserved_total": 1, "settled": 1, "uncertain": 0, "parent": 1, "child": 0, "workers": 1, "receipts": 0}, "crash_before": {"reserved_total": 3, "settled": 2, "uncertain": 1, "parent": 1, "child": 2, "workers": 1, "receipts": 1}, "crash_after": {"mode": "crash", "http_status": "COMPLETED", "claim": {"outcome": "partial", "ndvi": 0.313, "reason": "aggregate_budget"}, "reserved_total": 5, "settled": 4, "uncertain": 1, "parent": 2, "child": 3, "workers": 2, "receipts": 1}, "bob": {"mode": "exact", "http_status": "COMPLETED", "claim": {"outcome": "complete", "ndvi": 0.313}, "reserved_total": 4, "settled": 4, "uncertain": 0, "parent": 2, "child": 2, "workers": 1, "receipts": 1}, "foreign_http": 404, "same_run": true, "new_worker": true, "elapsed_seconds": 10.97}
```

## Reproducible research probe
Tested Python 3.12.16, Agno 3.3.6, pydantic-ai-slim 2.84.0, pydantic-ai-harness 1.0.0 installed (this probe uses the underlying Agent + FunctionModel), pydantic 2.14.4, PostgreSQL embedded 18.6.0, psycopg 3.3.11, uvicorn 0.58.0, httpx 0.29.0, Ruff 0.17.8. Run in a clean isolated venv with those versions, `agno[os,postgres]`, and a disposable PostgreSQL bin directory. Turn off telemetry and version checks. Extract script to `budget_probe.py`; run `python budget_probe.py /path/to/postgres/bin`, then each mutant flag separately, then restored original, and `ruff check budget_probe.py`. Local loopback only, random disposable credentials generated internally and removed. No user key required.

```python
"""Research-only nested scripted model budget probe. No provider calls."""
import asyncio
import json
import os
import secrets
import socket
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
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import UsageLimits

models.ALLOW_MODEL_REQUESTS = False


class BudgetDenied(RuntimeError):
    pass


def connection():
    return psycopg.connect(os.environ["PROBE_DSN"].replace("postgresql+psycopg://", "postgresql://"))


def reserve(owner, run, role, limit):
    # All model invocations (including nested ones) compete under one locked root.
    # A committed reservation stays charged against the cap even if dispatch is uncertain.
    with connection() as conn:
        conn.execute("INSERT INTO budgets VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                     (owner, run, limit))
        cap = conn.execute("SELECT cap FROM budgets WHERE owner=%s AND run=%s FOR UPDATE",
                           (owner, run)).fetchone()[0]
        assert cap == limit
        mutant = os.environ["PROBE_MUTANT"]
        condition = " AND settled" if mutant == "uncertain" else (" AND role=%s" if mutant == "role" else "")
        params = (owner, run, role) if mutant == "role" else (owner, run)
        used = conn.execute("SELECT count(*) FROM dispatches WHERE owner=%s AND run=%s" + condition,
                            params).fetchone()[0]
        if used >= cap:
            raise BudgetDenied("aggregate reservation cap")
        return conn.execute(
            "INSERT INTO dispatches(owner,run,role,worker) VALUES (%s,%s,%s,%s) RETURNING id",
            (owner, run, role, os.getpid())).fetchone()[0]


def settle(dispatch):
    with connection() as conn:
        conn.execute("UPDATE dispatches SET settled=true WHERE id=%s", (dispatch,))


def save_receipt(owner, run):
    with connection() as conn:
        conn.execute("INSERT INTO receipts VALUES (%s,%s,0.313) ON CONFLICT DO NOTHING", (owner, run))
    return "fixture NDVI receipt"


def load_receipt(owner, run):
    with connection() as conn:
        row = conn.execute("SELECT ndvi FROM receipts WHERE owner=%s AND run=%s", (owner, run)).fetchone()
    return float(row[0]) if row else None


class CrashAgent(BaseExternalAgent):
    async def _arun_adapter(self, input, *, history=None, **kwargs):
        run = kwargs["run_id"]
        owner = kwargs["session"].user_id
        mode = str(input)
        limit = {"exact": 4, "partial": 3, "empty": 1, "crash": 5}[mode]
        parent_calls, child_calls = 0, 0

        async def parent_model(_messages, _info):
            nonlocal parent_calls
            parent_calls += 1
            dispatch = await asyncio.to_thread(reserve, owner, run, "parent", limit)
            part = (ToolCallPart("delegate", {}, tool_call_id="child")
                    if parent_calls == 1 else TextPart("complete"))
            await asyncio.to_thread(settle, dispatch)
            return ModelResponse(parts=[part])

        async def child_model(_messages, _info):
            nonlocal child_calls
            child_calls += 1
            dispatch = await asyncio.to_thread(reserve, owner, run, "child", limit)
            if child_calls == 2 and mode == "crash" and os.environ["PROBE_CRASH"] == "1":
                # Simulate loss after the durable pre-dispatch reservation, before response.
                # The orchestrator observes it directly in PostgreSQL, then SIGKILLs this process.
                await asyncio.sleep(120)
            part = (ToolCallPart("get_evidence", {}, tool_call_id="evidence")
                    if child_calls == 1 else TextPart("child complete"))
            await asyncio.to_thread(settle, dispatch)
            return ModelResponse(parts=[part])

        child = Agent(FunctionModel(child_model))
        parent = Agent(FunctionModel(parent_model))

        @child.tool_plain
        def get_evidence() -> str:
            return save_receipt(owner, run)

        @parent.tool_plain
        async def delegate() -> str:
            result = await child.run("get evidence", usage_limits=UsageLimits(request_limit=3))
            return result.output

        try:
            await parent.run("research", usage_limits=UsageLimits(request_limit=3))
        except BudgetDenied:
            ndvi = await asyncio.to_thread(load_receipt, owner, run)
            if ndvi is None:
                raise ValueError("budget exhausted before qualified evidence") from None
            return json.dumps({"outcome": "partial", "ndvi": ndvi, "reason": "aggregate_budget"})
        ndvi = await asyncio.to_thread(load_receipt, owner, run)
        if ndvi is None:
            raise ValueError("no qualified evidence")
        return json.dumps({"outcome": "complete", "ndvi": ndvi})


def server():
    db = PostgresDb(db_url=os.environ["PROBE_DSN"], id="probe-db")
    service = AgentOS(
        id="probe", db=db, agents=[CrashAgent(id="cloudy", name="Cloudy", db=db)],
        authorization=Authorization(
            verification_keys=[os.environ["PROBE_JWT"]], algorithm="HS256",
            verify_audience=True,
        ),
        user_isolation=True,
        queue=QueueConfig(durable=True, max_attempts=2, max_concurrency=1,
                          retry_delay_seconds=0, lock_grace_seconds=3,
                          stop_timeout_seconds=1, poll_interval=0.2),
    )
    uvicorn.run(service.get_app(), host="127.0.0.1",
                port=int(os.environ["PROBE_PORT"]), log_level="warning")


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_for(fn, timeout=35):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        result = fn()
        if result:
            return result
        time.sleep(0.2)
    raise AssertionError("timeout")


def trial():
    pg_bin = Path(sys.argv[1])
    with TemporaryDirectory(prefix="cloudy-queue-") as tmp:
        d = Path(tmp)
        pg_port, app_port = free_port(), free_port()
        pw = secrets.token_hex(24)
        pwfile = d / "pw"
        pwfile.write_text(pw)
        pwfile.chmod(0o600)
        data = d / "pg"
        subprocess.run([str(pg_bin / "initdb"), "-D", str(data), "-U", "probe",
                        "--auth-host=scram-sha-256", "--auth-local=scram-sha-256",
                        "--pwfile", str(pwfile)], check=True, stdout=subprocess.DEVNULL)
        pwfile.unlink()
        subprocess.run([str(pg_bin / "pg_ctl"), "-D", str(data), "-l", str(d / "pg.log"),
                        "-o", f"-h 127.0.0.1 -p {pg_port} -c unix_socket_directories=''",
                        "-w", "start"], check=True, stdout=subprocess.DEVNULL)
        processes = []
        env = {
            **os.environ, "PROBE_DSN": f"postgresql+psycopg://probe:{pw}@127.0.0.1:{pg_port}/postgres",
            "PROBE_JWT": secrets.token_hex(32), "PROBE_PORT": str(app_port),
            "PROBE_AUDIT": str(d / "audit.jsonl"), "AGNO_TELEMETRY": "false",
            "PYDANTIC_AI_NO_BANNER": "1", "PYDANTIC_AI_NO_VERSION_CHECK": "1",
        }
        env["PROBE_MUTANT"] = ("uncertain" if "--plant-ignore-uncertain" in sys.argv
                               else "role" if "--plant-per-role" in sys.argv else "0")
        dsn = env["PROBE_DSN"].replace("postgresql+psycopg://", "postgresql://")
        with psycopg.connect(dsn) as conn:
            conn.execute("CREATE TABLE budgets(owner text, run text, cap int NOT NULL,"
                         " PRIMARY KEY(owner,run))")
            conn.execute("CREATE TABLE dispatches(id bigserial PRIMARY KEY,owner text,run text,"
                         "role text,worker int,settled bool DEFAULT false,"
                         "FOREIGN KEY(owner,run) REFERENCES budgets(owner,run))")
            conn.execute("CREATE TABLE receipts(owner text,run text,ndvi numeric,"
                         "PRIMARY KEY(owner,run),FOREIGN KEY(owner,run) REFERENCES budgets(owner,run))")
        client = httpx.Client(base_url=f"http://127.0.0.1:{app_port}", trust_env=False, timeout=10)

        def headers(user, key=None):
            token = jwt.encode({
                "sub": user, "aud": "probe", "exp": datetime.now(UTC) + timedelta(minutes=5),
                "scopes": ["agents:cloudy:run", "agents:cloudy:read", "sessions:read", "sessions:write"],
            }, env["PROBE_JWT"], algorithm="HS256")
            h = {"Authorization": "Bearer " + token}
            if key:
                h["Idempotency-Key"] = key
            return h

        def start(crash):
            out = (d / f"worker-{len(processes)}.log").open("w")
            proc = subprocess.Popen([sys.executable, __file__, "server"],
                                    env={**env, "PROBE_CRASH": str(crash)}, stdout=out, stderr=out)
            out.close()
            processes.append(proc)

            def health():
                if proc.poll() is not None:
                    raise AssertionError(f"worker exited {proc.returncode}")
                try:
                    return client.get("/health").status_code == 200
                except httpx.HTTPError:
                    return False

            wait_for(health)
            return proc

        def submit(user, session, mode):
            r = client.post("/agents/cloudy/runs", headers=headers(user, mode),
                            data={"message": mode, "session_id": session, "user_id": "bob",
                                  "stream": "false", "background": "true"})
            assert r.status_code == 202, ("durable_http_acceptance", r.status_code, r.text[:300])
            return r.json()["run_id"]

        def read(user, session, rid):
            return client.get(f"/agents/cloudy/runs/{rid}", headers=headers(user),
                              params={"session_id": session})

        def terminal(user, session, rid):
            r = read(user, session, rid)
            return r.json() if r.status_code == 200 and r.json().get("status") in ("COMPLETED", "ERROR") else None

        def counts(user, run):
            with psycopg.connect(dsn) as conn:
                rows = conn.execute(
                    "SELECT role,settled,worker FROM dispatches WHERE owner=%s AND run=%s ORDER BY id",
                    (user, run)).fetchall()
                receipts = conn.execute("SELECT count(*) FROM receipts WHERE owner=%s AND run=%s",
                                        (user, run)).fetchone()[0]
            return {"reserved_total": len(rows), "settled": sum(r[1] for r in rows),
                    "uncertain": sum(not r[1] for r in rows),
                    "parent": sum(r[0]=="parent" for r in rows),
                    "child": sum(r[0]=="child" for r in rows),
                    "workers": len({r[2] for r in rows}), "receipts": receipts}

        def case(user, session, mode):
            rid = submit(user, session, mode)
            result = wait_for(lambda: terminal(user, session, rid))
            claim = json.loads(result["content"]) if result["status"] == "COMPLETED" else None
            return {"mode": mode, "http_status": result["status"], "claim": claim, **counts(user, rid)}

        try:
            t0 = time.monotonic()
            a = start(1)
            exact = case("alice", "a-exact", "exact")
            partial = case("alice", "a-partial", "partial")
            empty = case("alice", "a-empty", "empty")
            rid = submit("alice", "a-crash", "crash")
            duplicate = submit("alice", "a-crash", "crash")
            assert duplicate == rid, "identical_submit_dedup"
            wait_for(lambda: counts("alice", rid)["uncertain"] == 1)
            before = counts("alice", rid)
            assert before["reserved_total"] == 3 and before["receipts"] == 1, "crash_boundary_exact"
            denied = read("bob", "a-crash", rid)
            assert denied.status_code in (403, 404), "foreign_run_denied"
            a.kill()
            a.wait(timeout=10)
            b = start(0)
            result = wait_for(lambda: terminal("alice", "a-crash", rid))
            claim = json.loads(result["content"]) if result["status"] == "COMPLETED" else None
            crash = {"mode": "crash", "http_status": result["status"], "claim": claim,
                     **counts("alice", rid)}
            bob = case("bob", "b-exact", "exact")
            print(json.dumps({"exact": exact, "partial": partial, "empty": empty,
                              "crash_before": before, "crash_after": crash, "bob": bob,
                              "foreign_http": denied.status_code, "same_run": duplicate == rid,
                              "new_worker": a.pid != b.pid,
                              "elapsed_seconds": round(time.monotonic() - t0, 2)}), flush=True)
            assert exact["claim"] == {"outcome":"complete","ndvi":0.313}, "exact_final_call_admitted"
            assert exact["reserved_total"] == 4 and exact["parent"] == 2 and exact["child"] == 2
            assert partial["claim"] == {"outcome":"partial","ndvi":0.313,"reason":"aggregate_budget"}, "PARTIAL_AT_GLOBAL_CAP"
            assert partial["reserved_total"] == 3 and partial["receipts"] == 1, "partial_preserves_receipt"
            assert empty["http_status"] == "ERROR" and empty["receipts"] == 0, "no_evidence_no_claim"
            assert empty["reserved_total"] == 1, "empty_case_still_bounded"
            assert bob["claim"] == {"outcome":"complete","ndvi":0.313} and bob["reserved_total"] == 4, "second_tenant_allowed"
            assert crash["reserved_total"] <= 5, "GLOBAL_CAP_INCLUDES_UNCERTAIN_RESERVATIONS"
            assert crash["uncertain"] == 1 and crash["workers"] == 2, "uncertainty_survived_restart"
            assert crash["claim"] == {"outcome":"partial","ndvi":0.313,"reason":"aggregate_budget"}
            assert crash["receipts"] == 1, "stable_receipt_after_retry"
        finally:
            for p in processes:
                if p.poll() is None:
                    p.kill()
                    p.wait(timeout=10)
            client.close()
            for i, _ in enumerate(processes):
                log = (d / f"worker-{i}.log").read_text()
                # Only sanitize and save diagnostic status, not DSN/token.
                print("worker", i, "log tail:", log.replace(pw, "[redacted]")[-1800:], file=sys.stderr)
            subprocess.run([str(pg_bin / "pg_ctl"), "-D", str(data), "-m", "immediate",
                            "-w", "stop"], check=True, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    if sys.argv[1] == "server":
        server()
    else:
        trial()
```
