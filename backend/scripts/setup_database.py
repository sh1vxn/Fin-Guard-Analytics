"""
Fin-Guard Analytics – One-shot Database Setup
==============================================
Builds the whole warehouse from scratch:
  1. Star schema + staging tables   (sql/01_schema)
  2. Loads data/raw/*.csv into staging (COPY)
  3. ETL staging -> warehouse        (sql/02_etl)
  4. KPI views                       (sql/04_kpis)
  5. Investigation functions         (sql/05_anomaly)

Run (after generating data):  python run.py setup
"""

from __future__ import annotations

import sys
from pathlib import Path

import psycopg2

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
from agent.config import settings, PROJECT_ROOT, DATA_DIR  # noqa: E402

ROOT    = PROJECT_ROOT
SQL_DIR = BACKEND / "sql"
RAW_DIR = DATA_DIR / "raw"

SCHEMA_FILES = [
    SQL_DIR / "01_schema" / "create_star_schema.sql",
    SQL_DIR / "01_schema" / "create_staging_tables.sql",
]
POST_LOAD_FILES = [
    SQL_DIR / "02_etl" / "load_and_transform.sql",
    SQL_DIR / "04_kpis" / "create_kpi_views.sql",
    SQL_DIR / "05_anomaly" / "anomaly_detection.sql",
]
# CSV file -> staging table (CSV header columns must match table columns)
CSV_TABLES = {
    "loan_products.csv": "staging.raw_loan_products",
    "customers.csv":     "staging.raw_customers",
    "loans.csv":         "staging.raw_loans",
    "transactions.csv":  "staging.raw_transactions",
}


def run_sql_file(cur, path: Path) -> None:
    print(f"  -> {path.relative_to(ROOT)}")
    cur.execute(path.read_text(encoding="utf-8"))


def load_csv(cur, csv_path: Path, table: str) -> None:
    with open(csv_path, encoding="utf-8") as f:
        header = f.readline().strip()
        f.seek(0)
        cur.execute(f"TRUNCATE {table};")
        cur.copy_expert(
            f"COPY {table} ({header}) FROM STDIN WITH (FORMAT csv, HEADER true)", f
        )
    cur.execute(f"UPDATE {table} SET _source_file = %s WHERE _source_file IS NULL", (csv_path.name,))
    cur.execute(f"SELECT COUNT(*) FROM {table}")
    print(f"  -> {csv_path.name:<18} => {table} ({cur.fetchone()[0]:,} rows)")


def main() -> None:
    missing = [n for n in CSV_TABLES if not (RAW_DIR / n).exists()]
    if missing:
        sys.exit(f"Missing CSVs in data/raw: {missing}\nRun: python run.py data")

    print(f"Connecting to {settings.db_host}:{settings.db_port}/{settings.db_name} as {settings.db_user}")
    conn = psycopg2.connect(
        host=settings.db_host, port=settings.db_port, dbname=settings.db_name,
        user=settings.db_user, password=settings.db_password,
    )
    conn.autocommit = True
    with conn.cursor() as cur:
        print("[1/3] Creating schemas & tables (fresh build)")
        # Rebuild from scratch so re-runs never mix old and new data.
        # Only this project's schemas are touched.
        cur.execute("DROP SCHEMA IF EXISTS reporting, warehouse, staging CASCADE")
        for f in SCHEMA_FILES:
            run_sql_file(cur, f)
        print("[2/3] Loading CSVs into staging")
        for name, table in CSV_TABLES.items():
            load_csv(cur, RAW_DIR / name, table)
        print("[3/3] ETL, KPI views, investigation functions")
        for f in POST_LOAD_FILES:
            run_sql_file(cur, f)
        cur.execute("SELECT * FROM reporting.vw_kpi_snapshot")
        cols = [d[0] for d in cur.description]
        print("\nKPI snapshot:")
        for c, v in zip(cols, cur.fetchone()):
            print(f"  {c:<28} {v}")
    conn.close()
    print("\nDatabase ready.")


if __name__ == "__main__":
    main()
