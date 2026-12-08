"""
Fin-Guard Analytics - Project Runner
=====================================
One place to run every part of the project. Use it from the project root:

    python run.py install    Install backend Python packages
    python run.py data       Generate sample CSV data        -> data/raw/
    python run.py setup      Generate data + build the PostgreSQL warehouse
    python run.py agent      Start the AI monitoring agent (backend)
    python run.py report     Build the Excel KPI report      -> excel/reports/
    python run.py frontend   Open the web dashboard in your browser

Database settings come from .env (copy .env.example to .env first).
"""

from __future__ import annotations

import os
import subprocess
import sys
import webbrowser
from pathlib import Path

ROOT     = Path(__file__).resolve().parent
BACKEND  = ROOT / "backend"
FRONTEND = ROOT / "frontend"


def _python(*args: str) -> int:
    """Run a Python command with backend/ importable (so `import agent` works)."""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(BACKEND) + os.pathsep + env.get("PYTHONPATH", "")
    env.setdefault("PYTHONIOENCODING", "utf-8")   # emoji output on Windows consoles
    return subprocess.call([sys.executable, *args], cwd=ROOT, env=env)


def install() -> int:
    return _python("-m", "pip", "install", "-r", str(BACKEND / "requirements.txt"))


def data() -> int:
    return _python(str(BACKEND / "scripts" / "generate_sample_data.py"))


def setup() -> int:
    if not (ROOT / ".env").exists():
        print("No .env found - copy .env.example to .env and set DB_PASSWORD first.")
        return 1
    return data() or _python(str(BACKEND / "scripts" / "setup_database.py"))


def agent() -> int:
    return _python("-m", "agent.main")


def report() -> int:
    return _python(str(BACKEND / "scripts" / "generate_excel_report.py"))


def frontend() -> int:
    page = FRONTEND / "index.html"
    print(f"Opening {page}")
    webbrowser.open(page.as_uri())
    return 0


COMMANDS = {
    "install":  install,
    "data":     data,
    "setup":    setup,
    "agent":    agent,
    "report":   report,
    "frontend": frontend,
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
