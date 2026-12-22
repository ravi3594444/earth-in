# Cloudy report deadline regression (2026-12-22)

Base: feat/cloudy-geospatial-workers at 70ec4fa7f77c8e1a523679cb68f9ef0e573f634db214f3fb3d2176b53197e0d7.

**Problem:** Vercel aborts after 230 seconds. Previously the primary Earth-in process
could take 190 seconds, and the optional MNDWI worker another 45 seconds, before
any model overhead. The ADK turn had no overall deadline.

**Change:** Budget the ADK turn at 210 seconds (leaving proxy/cleanup headroom).
Reserve 20 seconds for a final answer and cap the primary process at 190 seconds
or the remaining budget minus the reserve, whichever is lower. Do not start the
optional water worker if fewer than 65 seconds remain. Preserve source evidence
and set `partial: true` on a failed/omitted MNDWI, with an explicit answer note.
If the model runs out of time after the usable satellite evidence event, generate
a deterministic, dated NDVI-only partial explanation; do not invent model
analysis. If there is no usable satellite evidence, retain the existing HTTP
503 rather than substitute example data. Physical worker locks are held by
the threads until they finish, even if the await is cancelled.

**Proof:** On the original implementation, two targeted regression tests failed:
the 15-second scripted model delay took 17.46 seconds at the HTTP boundary,
and the optional worker was called despite a simulated 185-second primary stage.
After the patch the two tests passed. Three further checks exercise missing
satellite evidence, failed optional worker, and physical worker slot isolation.
All 40 backend tests passed, including the real FastAPI-to-ADK scripted path.
Vite production build and Ruff checks on the changed Python files passed.

Reproduce from apps/cloudy:
```sh
npm ci
npm run build
cd backend
python -m pytest -q
python -m ruff check cloudy/agent.py cloudy/cli.py cloudy/web.py test_deadline.py
```

Tests inject the original dated Purnea observation, a scripted model, controlled
worker results and timings. No paid model calls, external worker calls, production
deployment or real historical hindcast occurred during this regression. The
210-second deadline is a local budget, not proof of a remote latency SLO; cancelled
blocking I/O may continue until its physical timeout. Source-level checkpointing,
durable queuing, automatic retry policy, detailed traces, and fault injection on the
deployed private backend remain separate work.
