"""Launch an isolated temporary PostgreSQL 18.6 test cluster (dev only)."""

import os
import secrets
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from embedded_postgres._commands import POSTGRES_BIN_PATH

bin_dir = Path(POSTGRES_BIN_PATH)
backend = (
    Path(sys.argv[1]).resolve()
    if len(sys.argv) > 1
    else Path(__file__).resolve().parents[1]
) / "apps/cloudy/backend"
with tempfile.TemporaryDirectory(prefix="cloudy-test-") as tmp:
    d = Path(tmp)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    pw = secrets.token_hex(24)
    pwfile = d / "pw"
    pwfile.write_text(pw)
    pwfile.chmod(0o600)
    data = d / "pg"
    subprocess.run(
        [
            str(bin_dir / "initdb"),
            "-D",
            str(data),
            "-U",
            "cloudy_test_admin",
            "--auth-host=scram-sha-256",
            "--auth-local=scram-sha-256",
            "--pwfile",
            str(pwfile),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    pwfile.unlink()
    subprocess.run(
        [
            str(bin_dir / "pg_ctl"),
            "-D",
            str(data),
            "-l",
            str(d / "pg.log"),
            "-o",
            f"-h 127.0.0.1 -p {port} -c unix_socket_directories=''",
            "-w",
            "start",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    try:
        env = dict(os.environ, PGPASSWORD=pw)
        subprocess.run(
            [
                str(bin_dir / "createdb"),
                "-h",
                "127.0.0.1",
                "-p",
                str(port),
                "-U",
                "cloudy_test_admin",
                "cloudy_test",
            ],
            env=env,
            check=True,
        )
        env["CLOUDY_DISPOSABLE_TEST_DSN"] = (
            f"postgresql://cloudy_test_admin:{pw}@127.0.0.1:{port}/cloudy_test"
        )
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "test_foundation_database.py"],
            cwd=backend,
            env=env,
        )
        code = result.returncode
    finally:
        subprocess.run(
            [str(bin_dir / "pg_ctl"), "-D", str(data), "-m", "immediate", "-w", "stop"],
            check=True,
            stdout=subprocess.DEVNULL,
        )
sys.exit(code)
