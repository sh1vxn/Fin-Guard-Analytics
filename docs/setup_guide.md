# Fin-Guard Analytics – Setup Guide

## Prerequisites

| Tool | Version | Download |
|------|---------|---------|
| Docker Desktop | Latest | Optional – only for `DB_MODE=external` |
| Python | 3.11 or 3.12 | https://python.org |
| PostgreSQL client (psql) | ≥ 15 | Optional – only for the manual path |
| Power BI Desktop | Latest | Microsoft Store |
| Git | Latest | https://git-scm.com |

---

## Fastest path: built-in database (no Docker)

```bash
py -3.11 -m venv .venv          # macOS/Linux: python3.11 -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
python run.py install
python run.py start              # creates .env, builds the DB, opens the live dashboard, runs the agent
```

The built-in PostgreSQL 16 server stores its files in `data/pgdata/` and listens on
`localhost:5433` (`DB_PORT` in `.env`). Stop it with `python run.py db-stop`.

The steps below are the **Docker / external PostgreSQL** path (`DB_MODE=external` in `.env`).

---

## Step 1: Configure Secrets

`docker compose` reads `.env`, so create it first:

```bash
cp .env.example .env
```

Edit `.env` and set:
- `DB_MODE=external` and `DB_PORT=5432`
- `DB_PASSWORD` – any password for the local database (required)
- `OPENAI_API_KEY` – from https://platform.openai.com (optional; without it the agent reports raw SQL findings)
- `SLACK_WEBHOOK_URL` – from https://api.slack.com/apps → Incoming Webhooks (optional)

---

## Step 2: Start Infrastructure

```bash
# Start PostgreSQL + pgAdmin
docker compose up -d

# Verify containers are running
docker ps
```

- **PostgreSQL**: `localhost:5432`
- **pgAdmin**: http://localhost:5050 (credentials from `PGADMIN_EMAIL` / `PGADMIN_PASSWORD` in `.env`)

---

## Step 3: Install Python Dependencies

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
python run.py install
```

---

## Step 4: Generate Data & Build the Warehouse

```bash
# Generates synthetic CSVs (5K customers, 12K loans, 60K transactions) → data/raw/
# then builds: schema → load CSVs into staging → ETL → KPI views → investigation functions
python run.py setup
```

`python run.py setup` is safe to re-run. It prints the current KPI snapshot when it finishes.

<details>
<summary>Manual alternative with psql</summary>

```bash
psql -h localhost -U fingard -d fingard_db -f backend/sql/01_schema/create_star_schema.sql
psql -h localhost -U fingard -d fingard_db -f backend/sql/01_schema/create_staging_tables.sql
psql -h localhost -U fingard -d fingard_db -c "\COPY staging.raw_loan_products (product_code,product_name,category,sub_category,interest_rate_min,interest_rate_max,min_tenure_months,max_tenure_months,is_secured,collateral_type) FROM 'data/raw/loan_products.csv' CSV HEADER"
psql -h localhost -U fingard -d fingard_db -c "\COPY staging.raw_customers (customer_id,first_name,last_name,date_of_birth,gender,email,phone,employment_status,annual_income,credit_score,city,state,country) FROM 'data/raw/customers.csv' CSV HEADER"
psql -h localhost -U fingard -d fingard_db -c "\COPY staging.raw_loans (loan_id,customer_id,product_code,issue_date,maturity_date,principal_amount,interest_rate,tenure_months,loan_status,days_past_due,outstanding_balance) FROM 'data/raw/loans.csv' CSV HEADER"
psql -h localhost -U fingard -d fingard_db -c "\COPY staging.raw_transactions (transaction_id,customer_id,loan_id,transaction_date,transaction_type,amount,currency,fee_amount,city,state,country) FROM 'data/raw/transactions.csv' CSV HEADER"
psql -h localhost -U fingard -d fingard_db -f backend/sql/02_etl/load_and_transform.sql
psql -h localhost -U fingard -d fingard_db -f backend/sql/04_kpis/create_kpi_views.sql
psql -h localhost -U fingard -d fingard_db -f backend/sql/05_anomaly/anomaly_detection.sql
```
</details>

---

## Step 5: Run the AI Agent

```bash
python run.py agent
```

The agent will:
1. Poll `reporting.vw_kpi_snapshot` every 5 minutes
2. Display a Rich terminal dashboard
3. Log to `data/processed/agent.log`
4. Fire Slack alerts if thresholds are breached

---

## Step 6: Generate Excel Report

```bash
python run.py report
# Output: excel/reports/FinGuard_Report_<date>.xlsx
```

---

## Step 7: View the Web Dashboard

Run `python run.py frontend` and open http://localhost:8000 (it opens automatically).

`backend/api.py` serves the page and live JSON from the KPI views:

| Endpoint | Returns |
|---|---|
| `/api/dashboard?days=90` | All KPIs, charts, regional table, agent activity |
| `/api/investigate?kpi=default` | Root-cause rows (`default`, `par30`, `anomaly`, `npl`) + AI summary if `OPENAI_API_KEY` is set |
| `/api/health` | `{"ok": true}` |

Opening `frontend/index.html` directly as a file shows built-in demo data instead (navbar: **DEMO DATA**).

---

## Step 8: Connect Power BI

1. In Power BI Desktop: **Get Data** → **PostgreSQL database**
2. Server: `localhost`, database: `fingard_db`
3. Credentials: `DB_USER` / `DB_PASSWORD` from your `.env`
4. Load the `reporting.vw_*` views (see `powerbi/README.md`)

---

## Useful SQL Commands

```sql
-- Check ETL run log
SELECT * FROM staging.etl_run_log ORDER BY run_ts DESC LIMIT 10;

-- Live KPI snapshot
SELECT * FROM reporting.vw_kpi_snapshot;

-- Refresh materialized cache
CALL reporting.refresh_kpi_cache();

-- Top defaulting segments
SELECT * FROM reporting.fn_investigate_default_spike();

-- Anomaly investigation
SELECT * FROM reporting.fn_investigate_anomaly_spike();
```

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Docker not starting | Ensure Docker Desktop is running |
| psql connection refused | Check `DB_HOST=localhost` in .env |
| OpenAI 401 error | Verify `OPENAI_API_KEY` in .env |
| Slack alert not delivered | Check webhook URL format & channel name |
| ETL errors | Check `staging.etl_run_log` for failure messages |
| `ModuleNotFoundError: agent` | Run commands from the project root |
