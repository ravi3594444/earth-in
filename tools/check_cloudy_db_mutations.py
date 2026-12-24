"""Apply three DDL mutants in fresh disposable clusters; never a managed DB."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent
source = root.parent
sql = Path("apps/cloudy/backend/migrations/001_initial_cloudy_v2.sql")
mutants = [
    (
        "RLS write bypass",
        "WITH CHECK (tenant_id=cloudy_app.current_tenant())",
        "WITH CHECK (true)",
    ),
    (
        "cross tenant parent FK missing",
        "    FOREIGN KEY (tenant_id,parent_id) REFERENCES cloudy_app.conversation(tenant_id,id),\n",
        "",
    ),
    (
        "force RLS removed",
        "ALTER TABLE cloudy_app.%I FORCE ROW LEVEL SECURITY",
        "ALTER TABLE cloudy_app.%I NO FORCE ROW LEVEL SECURITY",
    ),
]
receipts = []
for name, old, new in mutants:
    with tempfile.TemporaryDirectory() as d:
        copy = Path(d) / "candidate"
        shutil.copytree(
            source,
            copy,
            ignore=shutil.ignore_patterns(
                ".git",
                "node_modules",
                "dist",
                "__pycache__",
                ".ruff_cache",
                ".pytest_cache",
            ),
        )
        p = copy / sql
        s = p.read_text()
        assert s.count(old) == 1
        p.write_text(s.replace(old, new, 1))
        r = subprocess.run(
            [sys.executable, str(root / "run_disposable_pg.py"), str(copy)],
            capture_output=True,
            text=True,
            timeout=90,
        )
        assert r.returncode == 1 and "FAILED test_foundation_database.py" in r.stdout, (
            name,
            r.stdout[-1500:],
            r.stderr[-1000:],
        )
        reason = next(
            (x.strip() for x in r.stdout.splitlines() if x.startswith("E ")), None
        )
        assert reason is not None and (
            "DID NOT RAISE" in reason or "assert" in reason
        ), (name, reason, r.stdout[-1500:])
        receipts.append({"mutation": name, "result": "killed", "assertion": reason})
        print(name, reason, flush=True)
print(json.dumps(receipts, indent=2))
