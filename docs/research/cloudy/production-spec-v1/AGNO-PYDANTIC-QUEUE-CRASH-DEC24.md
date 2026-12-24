# Cloudy production harness — actual queue crash and replay gate
24 December 2026 · experimental, not production implementation · [P0 issue #7](https://github.com/ravi3594444/earth-in/issues/7)

## Verdict
**NO-GO for production migration.** AgentOS's durable job acceptance and recovery are promising, but a Pydantic external adapter re-executes an already-completed tool after worker death. This is documented at-least-once behavior, not an upstream defect. A successful model call, 200/202, or terminal COMPLETED is not proof of safe effects.

Actual local API + PostgreSQL 18.6 + Agno 3.3.6 + Pydantic AI 2.84.0 with Harness 1.0.0 installed, FunctionModel (scripted, no paid model requests). psycopg 3.3.11, uvicorn 0.58.0, httpx 0.29.0. Test uses a fresh temporary DB and two fresh worker processes, actual SIGKILL after a committed synthetic effect, not a mocked crash. Worker config durable=true, max_attempts=2, lock_grace_seconds=3, max_concurrency=1. Short grace is for test only. Not the deployed Cloudy app.

| Scenario | HTTP/recovery | Actual committed effects (Alice/Bob) | Verdict |
|---|---|---|---|
| Unguarded adapter | 202, same run COMPLETED after kill | 2 invocations with committed file effects for Alice | Red: EXACTLY_ONCE_TOOL_EFFECT |
| Stable operation key, transactional database probe | 202, same run COMPLETED | 1 / 1 | Green |
| Planted bug: attempt/PID-specific key | 202, same run COMPLETED | 2 / 1 | Red: EXACTLY_ONCE_COMMITTED_EFFECT |
| Restore same guarded code | 202, same run COMPLETED | 1 / 1 | Green |

Every run: duplicate identical submit maps to same run; foreign user read 404; legitimate second tenant independently accepted and completed. Tool execution itself replayed twice even with guard, so this does not prove model cost is exactly-once or external tools resume automatically. Two successful control runs (13.44s, 14.31s elapsed incl process startup), mutant 13.97s, unguarded 12.97s. Ruff check passed for both probes. Protected/plant/restored exit 0/1/0, unguarded exit 1. Test artifact SHA256 stable: guarded 172bcfabee3fca2366fbeb4c5ec792bc7e374a9bf5ac3b618bb1a905fbb7dff9; unguarded 9d996ccc1706d1aa4629c417db33c18bf14034cac84e829414813b7873d6343d.

## Production acceptance and Ban/Proof/Check discipline
Read [Lauren Tan's primary conference talk](https://ai.engineer/code/2026/talks/lauren-tan), [pstack's real-artifact verification guidance](https://github.com/cursor/plugins/blob/main/pstack/skills/principle-prove-it-works/SKILL.md), and [Agno durable queue contract](https://docs.agno.com/agent-os/background-execution/durable-queue). Adopt the principle of making recurring mistakes mechanically impossible or detectable rather than relying on prose.

- Ban unmediated provider/side-effect calls from model tools; enforce a narrow tool gateway with stable operation identity and authenticated owner scope. Static import/boundary checks must reject wrong-layer imports and direct provider calls; runtime validation remains mandatory.
- Proof: execute the actual app entry point with a genuine worker crash, network interruption, concurrent valid users, stale attempts, missing evidence, tool refusal, and reconnect. Each guard must admit legitimate behavior and reject the unsafe opposite. Assert DB state, published answer and event sequence, not only HTTP status.
- Check: each specific assertion must go red on a deliberately damaged guard. Restore original, rerun, confirm lint and result. Keep exact artifact hash, runtime versions, test command, raw receipt, limitations and explicit failure. No hiding errors behind retries.
- Stable effect identity: tenant/session/run plus canonical authorized operation/input. Store DB-local effect/receipt in same transaction. For external services, provider idempotency or reconciliation/uncertain status; never claim distributed exactly-once from a local unique row. The probe only demonstrates a synthetic transaction/unique key, not a completed product receipt implementation.
- Separate hard global budget reservation/finalization, evidence dedup and partial result on budget exhaustion; provider request might have been charged even if its response was lost. Budget cannot reset when child or queue attempt restarts.
- Agno logs explicitly warn streams and cancels are replica-local without shared coordination. Cross-replica live resume/cancel, stale writer fencing, queue fairness, checkpointed Pydantic transcript, external receipt reconciliation, and actual Cloudy UI end-to-end remain untested and release-blocking.
- Maintain the prior 16 live DeepSeek evidence cases as model smoke results only. Hold out real dated multi-source satellite evidence; assess unstructured answers, prompt injection, unseen cases and historical cutoff separately. Do not repeat easy prompts or conflate synthetic evidence correctness with field accuracy. User's total capped $0.50 test allowance remains unchanged; no charges in this experiment.

### Raw sanitized outcome JSON
```jsonl
{"queue_accept_http": 202, "duplicate_same_run": true, "foreign_read_http": 404, "recovered_status": "COMPLETED", "recovered_same_run": true, "worker_changed": true, "original_tool_executions": 2, "tool_reexecuted_after_kill": true, "second_tenant_independent": true, "elapsed_seconds": 12.97}
{"queue_accept_http": 202, "duplicate_same_run": true, "foreign_read_http": 404, "recovered_status": "COMPLETED", "recovered_same_run": true, "worker_changed": true, "original_tool_executions": 2, "tool_reexecuted_after_kill": true, "alice_committed_effects": 1, "bob_committed_effects": 1, "second_tenant_independent": true, "elapsed_seconds": 13.44}
{"queue_accept_http": 202, "duplicate_same_run": true, "foreign_read_http": 404, "recovered_status": "COMPLETED", "recovered_same_run": true, "worker_changed": true, "original_tool_executions": 2, "tool_reexecuted_after_kill": true, "alice_committed_effects": 2, "bob_committed_effects": 1, "second_tenant_independent": true, "elapsed_seconds": 13.97}
{"queue_accept_http": 202, "duplicate_same_run": true, "foreign_read_http": 404, "recovered_status": "COMPLETED", "recovered_same_run": true, "worker_changed": true, "original_tool_executions": 2, "tool_reexecuted_after_kill": true, "alice_committed_effects": 1, "bob_committed_effects": 1, "second_tenant_independent": true, "elapsed_seconds": 14.31}
```

### Reproducible guarded research probe (not implementation)
Install the exact pins above with compatible AgentOS dependencies and a disposable local PostgreSQL distribution; provide its bin directory. Run with `AGNO_TELEMETRY=false` and `PYDANTIC_AI_NO_VERSION_CHECK=1`, then `python queue_replay_gate_probe.py /path/to/postgres/bin`, then append `--plant-attempt-key` (must exit 1), then original command (must exit 0). Run Ruff on the probe. Random synthetic credentials and local-only DB created/destroyed each trial. No production endpoints, secrets, or farm records required. The unguarded test is the same crash setup with a plain fsync append as effect instead of unique DB insert and asserts one invocation; it intentionally fails because two occurred.

```python
"""Disposable AgentOS/Pydantic queue crash probe; no provider or production access."""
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


class CrashAgent(BaseExternalAgent):
    async def _arun_adapter(self, input, *, history=None, **kwargs):
        run_id = kwargs["run_id"]
        owner = kwargs["session"].user_id
        audit = Path(os.environ["PROBE_AUDIT"])
        calls = 0

        async def fake(_messages, _info):
            nonlocal calls
            calls += 1
            if calls == 1:
                return ModelResponse(parts=[ToolCallPart("fetch", {}, tool_call_id="evidence")])
            if os.environ["PROBE_CRASH"] == "1":
                await asyncio.sleep(120)
            return ModelResponse(parts=[TextPart(f"verified synthetic evidence for {owner}")])

        runner = Agent(FunctionModel(fake))

        @runner.tool_plain
        def fetch() -> str:
            # Synthetic DB-local effect and receipt are committed atomically.
            # A wrong attempt-scoped operation key is the planted bug.
            dsn = os.environ["PROBE_DSN"].replace("postgresql+psycopg://", "postgresql://")
            op = "fetch" if os.environ["PROBE_MUTANT"] == "0" else f"fetch:{os.getpid()}"
            with psycopg.connect(dsn) as conn:
                conn.execute(
                    "INSERT INTO probe_effects(owner_id, run_id, operation) VALUES (%s,%s,%s)"
                    " ON CONFLICT DO NOTHING", (owner, run_id, op),
                )
            with audit.open("a") as f:
                f.write(json.dumps({"run": run_id, "owner": owner, "worker": os.getpid()}) + "\n")
                f.flush()
                os.fsync(f.fileno())
            return "synthetic evidence"

        result = await runner.run(str(input), usage_limits=UsageLimits(request_limit=3))
        return result.output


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
        audit = d / "audit.jsonl"
        first_run = []
        env["PROBE_MUTANT"] = "1" if "--plant-attempt-key" in sys.argv else "0"
        dsn = env["PROBE_DSN"].replace("postgresql+psycopg://", "postgresql://")
        with psycopg.connect(dsn) as conn:
            conn.execute("CREATE TABLE probe_effects(owner_id text, run_id text, operation text,"
                         " PRIMARY KEY(owner_id,run_id,operation))")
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

        def submit(user, session, key):
            r = client.post("/agents/cloudy/runs", headers=headers(user, key),
                            data={"message": "research", "session_id": session, "user_id": "bob",
                                  "stream": "false", "background": "true"})
            assert r.status_code == 202, ("durable_http_acceptance", r.status_code, r.text[:300])
            return r.json()["run_id"]

        def read(user, rid):
            return client.get(f"/agents/cloudy/runs/{rid}", headers=headers(user),
                              params={"session_id": "session-a" if rid == first_run[0] else "session-b"})

        def audit_rows():
            return [json.loads(line) for line in audit.read_text().splitlines()] if audit.exists() else []

        def completed(user, rid):
            r = read(user, rid)
            return r.json() if r.status_code == 200 and r.json().get("status") == "COMPLETED" else None

        try:
            t0 = time.monotonic()
            a = start(1)
            rid = submit("alice", "session-a", "retry-key")
            first_run.append(rid)
            duplicate = submit("alice", "session-a", "retry-key")
            assert duplicate == rid, "identical_submit_dedup"
            wait_for(lambda: audit_rows())
            denied = read("bob", rid)
            assert denied.status_code in (403, 404), "foreign_run_denied"
            a.kill()
            a.wait(timeout=10)
            b = start(0)
            result = wait_for(lambda: completed("alice", rid))
            repeats = [x for x in audit_rows() if x["run"] == rid]
            assert result["content"] == "verified synthetic evidence for alice", "valid_recover"
            bob_id = submit("bob", "session-b", "retry-key")
            assert bob_id != rid, "idempotency_is_tenant_scoped"
            bob = wait_for(lambda: completed("bob", bob_id))
            assert bob["content"] == "verified synthetic evidence for bob", "legitimate_second_tenant"
            with psycopg.connect(dsn) as conn:
                actual = conn.execute(
                    "SELECT owner_id,run_id,count(*) FROM probe_effects GROUP BY owner_id,run_id"
                ).fetchall()
            counts = {(owner, run): count for owner, run, count in actual}
            effect_a = counts.get(("alice", rid), 0)
            effect_b = counts.get(("bob", bob_id), 0)
            print(json.dumps({
                "queue_accept_http": 202, "duplicate_same_run": duplicate == rid,
                "foreign_read_http": denied.status_code, "recovered_status": result["status"],
                "recovered_same_run": True, "worker_changed": a.pid != b.pid,
                "original_tool_executions": len(repeats),
                "tool_reexecuted_after_kill": len(repeats) > 1,
                "alice_committed_effects": effect_a,
                "bob_committed_effects": effect_b,
                "second_tenant_independent": bob_id != rid,
                "elapsed_seconds": round(time.monotonic() - t0, 2),
            }), flush=True)
            assert len(repeats) == 2, "fault_injected_and_retry_executed"
            assert effect_b == 1, "legitimate_effect_not_blocked"
            assert effect_a == 1, "EXACTLY_ONCE_COMMITTED_EFFECT: attempt-scoped key duplicates work"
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
