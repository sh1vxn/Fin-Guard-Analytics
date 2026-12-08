"""
Fin-Guard Analytics - Project Runner
=====================================
One place to run every part of the project. Use it from the project root:

    python run.py install    Install backend Python packages (first time)
    python run.py start      -> EVERYTHING: start DB, build it if needed, run the agent
    python run.py setup      Generate sample data + (re)build the database
    python run.py agent      Start the AI monitoring agent (backend)
    python run.py frontend   Open the web dashboard in your browser
    python run.py report     Build the Excel KPI report      -> excel/reports/
    python run.py data       Only regenerate the sample CSVs -> data/raw/

    python run.py db-start | db-stop | db-status   Control the built-in database

Settings come from .env (created from .env.example on first run).
With DB_MODE=local (default) a built-in PostgreSQL runs from data/pgdata/ -
no Docker or PostgreSQL install needed.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path

ROOT     = Path(__file__).resolve().parent
BACKEND  = ROOT / "backend"
FRONTEND = ROOT / "frontend"
ENV_FILE = ROOT / ".env"
SETUP_MARKER = ROOT / "data" / "pgdata" / ".finguard_setup_done"


def _python(*args: str) -> int:
    """Run a Python command with backend/ importable (so `import agent` works)."""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(BACKEND) + os.pathsep + env.get("PYTHONPATH", "")
    env.setdefault("PYTHONIOENCODING", "utf-8")   # emoji output on Windows consoles
    return subprocess.call([sys.executable, *args], cwd=ROOT, env=env)


def _ensure_env() -> None:
    if not ENV_FILE.exists():
        shutil.copy(ROOT / ".env.example", ENV_FILE)
        print("Created .env from .env.example (edit it to add OpenAI / Slack keys).")


def _db_mode() -> str:
    mode = os.environ.get("DB_MODE")
    if mode is None and ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("DB_MODE="):
                mode = line.split("=", 1)[1].split("#")[0].strip()
    return (mode or "local").lower()


def _ensure_db() -> int:
    """Start the built-in PostgreSQL when DB_MODE=local; no-op for external DBs."""
    _ensure_env()
    if _db_mode() == "local":
        return _python(str(BACKEND / "local_db.py"), "start")
    return 0


# ── Commands ──────────────────────────────────────────────────────────────────

def install() -> int:
    return _python("-m", "pip", "install", "-r", str(BACKEND / "requirements.txt"))


def data() -> int:
    return _python(str(BACKEND / "scripts" / "generate_sample_data.py"))


def setup() -> int:
    rc = _ensure_db() or data() or _python(str(BACKEND / "scripts" / "setup_database.py"))
    if rc == 0 and _db_mode() == "local":
        SETUP_MARKER.touch()
    return rc


def agent() -> int:
    return _ensure_db() or _python("-m", "agent.main")


def start() -> int:
    if _db_mode() == "local" and not SETUP_MARKER.exists():
        print("First run: building the database ...")
        rc = setup()
        if rc:
            return rc
    return agent()


def report() -> int:
    return _ensure_db() or _python(str(BACKEND / "scripts" / "generate_excel_report.py"))


def frontend() -> int:
    page = FRONTEND / "index.html"
    print(f"Opening {page}")
    webbrowser.open(page.as_uri())
    return 0


def db_start() -> int:
    return _ensure_db()


def db_stop() -> int:
    return _python(str(BACKEND / "local_db.py"), "stop")


def db_status() -> int:
    return _python(str(BACKEND / "local_db.py"), "status")


COMMANDS = {
    "install":   install,
    "start":     start,
    "setup":     setup,
    "agent":     agent,
    "frontend":  frontend,
    "report":    report,
    "data":      data,
    "db-start":  db_start,
    "db-stop":   db_stop,
    "db-status": db_status,
}


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(1)
    try:
        sys.exit(COMMANDS[sys.argv[1]]())
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()
