"""Enforce independent collection and lint debt gates at the reviewed baseline."""
import collections
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
QUALITY = ROOT / "tools" / "quality"


def blob_sha(path: Path) -> str:
    data = path.read_bytes()
    return hashlib.sha256(f"blob {len(data)}\0".encode() + data).hexdigest()


def collect(path: Path) -> set[str]:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q",
         *sorted(p.name for p in path.glob("test_*.py"))],
        cwd=path, check=True, capture_output=True, text=True,
    )
    return {line.strip() for line in result.stdout.splitlines()
            if line.startswith("test_") and "::" in line}


def verify_collections():
    retained = json.loads((QUALITY / "retained-tests.json").read_text())
    for group, path in [("root", ROOT), ("backend", ROOT / "apps/cloudy/backend")]:
        actual = collect(path)
        expected = set(retained[group])
        if not expected <= actual or len(actual) < len(expected):
            raise SystemExit(f"{group}: missing retained tests: {sorted(expected-actual)}")
        print(f"{group}: {len(actual)} collected; all {len(expected)} retained")


def verify_lint():
    rows = json.loads((QUALITY / "ruff-debt.json").read_text())
    baseline = collections.Counter({
        (r["file"],r["rule"],r["message"]): r["count"] for r in rows
    })
    original_blob = {r["file"]:r["baseline_blob"] for r in rows}
    result = subprocess.run(
        [sys.executable,"-m","ruff","check","--output-format","json","."],
        cwd=ROOT, capture_output=True, text=True,
    )
    if result.returncode not in (0,1):
        raise SystemExit("Ruff could not run")
    diagnostics = json.loads(result.stdout)
    actual = collections.Counter(
        (str(Path(r["filename"]).relative_to(ROOT)),r["code"],r["message"])
        for r in diagnostics
    )
    added = actual-baseline
    touched = {file for file,_,_ in actual
               if file not in original_blob or blob_sha(ROOT/file) != original_blob[file]}
    if added or touched:
        raise SystemExit(f"New lint debt: {dict(added)}; touched files with debt: {sorted(touched)}")
    subprocess.run([sys.executable,"-m","ruff","check","--select","E9,F63,F7,F82","."],cwd=ROOT,check=True)
    print(f"Lint: {sum(actual.values())} retained of {sum(baseline.values())}; no added debt")


if __name__ == "__main__":
    verify_collections()
    verify_lint()
