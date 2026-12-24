"""Critical mutants must be killed by an assertion, not failed collection."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BACKEND = "apps/cloudy/backend"
EVIDENCE = f"{BACKEND}/cloudy/foundation/evidence.py"
MUTANTS = [
    ("saturated DN accepted", "area_data.py",
     "& (red!=65535) & (nir!=65535)", "",
     ".", "test_optical_admission.py"),
    ("strict threshold", "area_data.py", "values>=green", "values>green",
     ".", "test_optical_admission.py"),
    ("cross tenant receipt", EVIDENCE,
     "receipt.tenant_id != ctx.tenant_id", "False",
     BACKEND, "test_foundation_evidence.py"),
    ("unknown historical availability accepted", EVIDENCE,
     "receipt.available_at is None or receipt.available_at > cutoff",
     "receipt.available_at is not None and receipt.available_at > cutoff",
     BACKEND, "test_foundation_evidence.py"),
    ("commercial license ignored", EVIDENCE,
     "ctx.commercial and receipt.license_class != \"commercial_ok\"",
     "False", BACKEND, "test_foundation_evidence.py"),
    ("invented numeric claim", EVIDENCE,
     "scope=receipt.scope, value=receipt.value, unit=receipt.unit,",
     "scope=receipt.scope, value=0.9, unit=receipt.unit,",
     BACKEND, "test_foundation_evidence.py"),
    ("native support ignored", EVIDENCE,
     'ctx.scope == "field" and not receipt.native_support_verified',
     "False", BACKEND, "test_foundation_evidence.py"),
]


def main():
    for name, file, old, new, cwd, test in MUTANTS:
        with tempfile.TemporaryDirectory(prefix="cloudy-mutant-") as directory:
            copy = Path(directory) / "repo"
            shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(
                ".git","node_modules","dist","__pycache__",".pytest_cache",".ruff_cache",
            ))
            target = copy / file
            initial = target.read_text()
            if initial.count(old) != 1:
                raise SystemExit(f"Mutation target changed: {name}")
            target.write_text(initial.replace(old,new,1))
            proc = subprocess.run(
                [sys.executable,"-m","pytest","-q",test],cwd=copy/cwd,
                env=dict(os.environ,CLOUDY_API_ONLY="1"),
                capture_output=True,text=True,timeout=120,
            )
            if proc.returncode != 1 or "FAILED " not in proc.stdout or "ERROR collecting" in proc.stdout:
                raise SystemExit(f"Mutant survived or invalid: {name}\n{proc.stdout[-1000:]}\n{proc.stderr[-500:]}")
            failure = next(line for line in proc.stdout.splitlines() if line.startswith("FAILED "))
            print(f"KILLED {name}: {failure}")
    print(f"{len(MUTANTS)}/{len(MUTANTS)} critical mutants killed")


if __name__ == "__main__":
    main()
