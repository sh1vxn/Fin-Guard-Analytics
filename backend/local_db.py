"""
Fin-Guard Analytics - Built-in Local PostgreSQL
================================================
Runs a real PostgreSQL 16 server from the `pgserver` pip package, so the
project works without Docker or a separate PostgreSQL install.

  * Database files live in  data/pgdata/   (git-ignored)
  * User / password / port / db name come from .env (DB_USER, DB_PASSWORD, ...)
  * Used automatically by run.py when DB_MODE=local (the default)

Usage (normally via run.py):
    python run.py db-start | db-stop | db-status
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent.config import settings, DATA_DIR  # noqa: E402

PGDATA = DATA_DIR / "pgdata"
LOGFILE = DATA_DIR / "pgdata.log"


def _bin(name: str) -> str:
    try:
        from pgserver._commands import POSTGRES_BIN_PATH
    except ImportError:
        sys.exit(
            "The built-in database needs the 'pgserver' package, which supports "
            "Python 3.9-3.12.\n"
            f"You are on Python {sys.version_info.major}.{sys.version_info.minor}. Either:\n"
            "  - create the venv with Python 3.11/3.12 and run: python run.py install\n"
            "  - or set DB_MODE=external in .env and use Docker / your own PostgreSQL."
        )
    exe = POSTGRES_BIN_PATH / (name + (".exe" if sys.platform == "win32" else ""))
    return str(exe)


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True)


def is_running() -> bool:
    if not PGDATA.exists():
        return False
    return _run(_bin("pg_ctl"), "-D", str(PGDATA), "status").returncode == 0


def _init_cluster() -> None:
    print(f"[db] Creating local PostgreSQL cluster in {PGDATA} ...")
    PGDATA.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".pw") as pw:
        pw.write(settings.db_password)
    try:
        res = _run(
            _bin("initdb"), "-D", str(PGDATA), "-U", settings.db_user,
            f"--pwfile={pw.name}", "-A", "scram-sha-256", "-E", "UTF8",
        )
    finally:
        Path(pw.name).unlink(missing_ok=True)
    if res.returncode != 0:
        sys.exit(f"[db] initdb failed:\n{res.stderr}")


def _ensure_database() -> None:
    import psycopg2

    conn = psycopg2.connect(
        host="localhost", port=settings.db_port, dbname="postgres",
        user=settings.db_user, password=settings.db_password,
    )
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (settings.db_name,))
        if cur.fetchone() is None:
            cur.execute(f'CREATE DATABASE "{settings.db_name}"')
            print(f"[db] Created database {settings.db_name}")
    conn.close()


def start() -> None:
    if settings.db_host not in ("localhost", "127.0.0.1"):
        sys.exit("[db] DB_MODE=local needs DB_HOST=localhost in .env")
    if not (PGDATA / "PG_VERSION").exists():
        _init_cluster()
    if is_running():
        print(f"[db] Local PostgreSQL already running on port {settings.db_port}")
    else:
        # Don't capture output here: the server process inherits the pipes and
        # keeps them open, so capturing would block forever (notably on Windows).
        # The server writes its own log to LOGFILE instead.
        rc = subprocess.call(
            [_bin("pg_ctl"), "-D", str(PGDATA), "-l", str(LOGFILE),
             "-o", f"-p {settings.db_port} -c listen_addresses=localhost",
             "-w", "start"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        if rc != 0:
            sys.exit(
                f"[db] Could not start PostgreSQL on port {settings.db_port}.\n"
                f"Is the port already in use? Change DB_PORT in .env. See log: {LOGFILE}"
            )
        print(f"[db] Local PostgreSQL started on localhost:{settings.db_port}")
    # wait until it accepts connections, then make sure our database exists
    for _ in range(30):
        if _run(_bin("pg_isready"), "-h", "localhost", "-p", str(settings.db_port)).returncode == 0:
            break
        time.sleep(0.5)
    _ensure_database()


def stop() -> None:
    if not is_running():
        print("[db] Local PostgreSQL is not running")
        return
    _run(_bin("pg_ctl"), "-D", str(PGDATA), "-m", "fast", "-w", "stop")
    print("[db] Local PostgreSQL stopped")


def status() -> None:
    state = "running" if is_running() else "stopped"
    print(f"[db] Local PostgreSQL is {state}  (data: {PGDATA}, port: {settings.db_port})")


if __name__ == "__main__":
    {"start": start, "stop": stop, "status": status}.get(
        sys.argv[1] if len(sys.argv) > 1 else "status", status
    )()
