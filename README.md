<h1 align="center">🛡️ Fin-Guard Analytics & Agentic AI Monitor</h1>

<p align="center">
  <em>A production-grade financial intelligence system that detects loan portfolio risk, monitors credit KPIs in real time, and autonomously alerts before problems become crises.</em>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Status-Active-brightgreen?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Python-3.11+-blue?style=for-the-badge&logo=python" />
  <img src="https://img.shields.io/badge/PostgreSQL-16%20built--in-336791?style=for-the-badge&logo=postgresql" />
  <img src="https://img.shields.io/badge/LangChain-AI%20Agent-orange?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Power%20BI-Dashboard-F2C811?style=for-the-badge&logo=powerbi" />
  <img src="https://img.shields.io/badge/Docker-Containerized-2496ED?style=for-the-badge&logo=docker" />
  <img src="https://img.shields.io/badge/License-All%20Rights%20Reserved-red?style=for-the-badge" />
</p>

<p align="center">
  <img src="docs/images/dashboard.png" alt="Fin-Guard Analytics live dashboard: KPI cards, breach alerts, default-rate trend, risk mix and PAR buckets" width="900" />
  <br/>
  <em>Live dashboard reading from PostgreSQL. PAR-30 and Default Rate are above their thresholds, so the AI agent raised alerts.</em>
</p>

---

## 📖 The Story Behind This Project

> *"Banks lose millions not because they lack data — but because they lack timely insight."*

### 🔴 The Problem

Financial institutions managing large loan portfolios face a brutal reality:

- **Loan defaults spike silently** — by the time a report is generated, the damage is done.
- **Risk teams drown in spreadsheets** — manually hunting anomalies across thousands of transactions every day.
- **KPI dashboards are reactive** — they tell you what *happened*, not what's *happening*.
- **Early warning systems are expensive** — most small-to-mid-size lenders can't afford proprietary risk platforms.

The result? A **$3.1 trillion global non-performing loan (NPL) problem** (World Bank, 2023) that keeps growing because institutions react too slowly.

---

### 🟡 The Gap

Most existing solutions either:

- Require **expensive enterprise BI tools** with long vendor lock-in contracts, or
- Are **static dashboards** that need a human to notice the red flag and manually investigate

There was no lightweight, **open, intelligent system** that could:
1. Continuously monitor credit risk KPIs
2. Automatically detect anomalies
3. Investigate root causes using SQL
4. Fire real-time alerts to the team

---

### 🟢 The Solution — Fin-Guard Analytics

**Fin-Guard Analytics** is built to close that gap. It's a full-stack data pipeline + AI agent that:

| What It Does | How |
|---|---|
| 🗃️ **Ingests & cleans** raw loan data | PostgreSQL ETL pipeline with CTE transformations |
| 📊 **Computes credit risk KPIs** | SQL views & stored procedures (PAR-30, NPL, Default Rate) |
| 🔍 **Detects anomalies autonomously** | SQL-based threshold logic + statistical flagging |
| 🤖 **Investigates root causes** | LangChain AI Agent with SQL tool access |
| 🚨 **Sends real-time alerts** | Slack Webhook dispatcher with context-rich messages |
| 📈 **Visualizes the portfolio** | Power BI dashboard + standalone HTML/JS web view |

---

## 💡 How It Works — The Data Journey

```
📥 Raw Data (CSV / Kaggle / BigQuery)
        │
        ▼
🧹 ETL Pipeline (SQL Transformations)
   └── Clean → Normalize → Star Schema
        │
        ▼
📐 KPI Engine (PostgreSQL Views)
   └── PAR-30 · Default Rate · NPL Ratio · Volume Trends
        │
        ▼
🤖 AI Agent Monitor (LangChain + GPT-4)
   ├── 🔄 Poller       → Fetches KPI snapshots on schedule
   ├── ⚖️  Threshold Check → Compares vs. business rules
   ├── 🔬 Investigator  → Runs root-cause SQL queries
   └── 📣 Notifier      → Fires Slack alert with findings
        │
        ▼
📊 Dashboard (Power BI / Web)
   └── Visual portfolio health for risk managers
```

---

## 🎯 Key KPIs Tracked & Why They Matter

| KPI | What It Measures | Alert Threshold | Business Impact |
|-----|-----------------|-----------------|-----------------|
| **PAR-30** | Portfolio at Risk (30 days overdue) | > 5% | Predicts near-term defaults |
| **Default Rate** | % of loans defaulted in 30 days | > 3% | Core credit quality signal |
| **NPL Ratio** | Non-Performing Loan ratio | > 8% | Regulatory & capital requirement risk |
| **Anomaly Flag Count** | Suspicious flagged transactions/day | > 50/day | Fraud & data integrity signal |
| **Transaction Volume** | Daily volume change by region | < -20% MoM | Demand shift & economic stress signal |

> 💡 **Storytelling Insight:** A jump in PAR-30 from 4.2% → 6.8% over two weeks is not just a number — it's an early signal that a specific borrower segment is under cash-flow stress. Fin-Guard catches that *before* it becomes a default wave.

---

## 🤖 AI Agent — The Brain of the System

The autonomous AI agent is the most powerful piece of this project. Here's its decision loop:

```
┌────────────────────────────────────────────────────────────────┐
│                     🤖  AI Agent Monitor                       │
│                                                                │
│   ┌──────────────┐     ┌──────────────┐     ┌──────────────┐  │
│   │   🔄 Poller   │────▶│  ⚖️ Threshold │────▶│ 🔬 Investigator│ │
│   │  (KPI Fetch) │     │    Check     │     │ (SQL Root    │  │
│   └──────────────┘     └──────────────┘     │  Cause Query)│  │
│                                             └──────┬───────┘  │
│                                                    │          │
│                                            ┌───────▼───────┐  │
│                                            │  📣 Slack Alert │  │
│                                            │   Dispatcher   │  │
│                                            │  (with context)│  │
│                                            └───────────────┘  │
└────────────────────────────────────────────────────────────────┘
```

**Agent capabilities:**
- 🧠 Maintains **memory of past alerts** to avoid duplicate noise
- 🔧 Uses **LangChain tools** (SQL Tool, KPI Tool, Alert Tool) to autonomously investigate
- 📋 Generates **human-readable explanations** — not just raw numbers
- 🔁 Runs on a **configurable polling schedule** (cron-based)

---

## 🛠️ Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| 🗄️ **Database** | PostgreSQL 15 | Core data warehouse |
| ⚙️ **ETL / SQL** | Pure SQL (CTEs, Window Functions, Stored Procs) | Data transformation & KPI computation |
| 🔍 **EDA** | SQL + Jupyter Notebooks | Exploratory analysis & model validation |
| 📊 **Excel Reporting** | openpyxl / xlsxwriter | Pivot-table prototypes for stakeholders |
| 📈 **BI Dashboard** | Power BI + HTML/JS Web View | Visual portfolio monitoring |
| 🤖 **AI Agent** | LangChain + OpenAI GPT-4 | Autonomous monitoring & investigation |
| 🚨 **Alerting** | Slack Webhooks | Real-time team notifications |
| 🐳 **Infrastructure** | Docker + Docker Compose | Portable, reproducible environment |

---

## 📁 Project Structure

```
Fin-Guard-Analytics/
│
├── run.py                      # ▶ One entry point for everything (see Quick Start)
│
├── 📂 backend/                 # Python + SQL: database, ETL, AI agent, reports
│   ├── requirements.txt        # Python dependencies
│   ├── local_db.py             # Built-in PostgreSQL (start/stop)
│   ├── api.py                  # Dashboard server + live data API (/api/...)
│   ├── 📂 agent/               # AI monitoring agent
│   │   ├── main.py             # Agent entry point (scheduler loop)
│   │   ├── config.py           # Settings loaded from .env
│   │   ├── monitor.py          # KPI polling & threshold checks
│   │   ├── investigator.py     # Root-cause SQL + GPT summary
│   │   ├── notifier.py         # Slack alert dispatcher
│   │   ├── memory.py           # Alert state (no duplicate alerts)
│   │   └── 📂 tools/           # LangChain tools (SQL, KPI, alert)
│   ├── 📂 sql/
│   │   ├── 01_schema/          # Star schema + staging tables
│   │   ├── 02_etl/             # Staging → warehouse transform
│   │   ├── 03_eda/             # Exploratory queries
│   │   ├── 04_kpis/            # KPI views
│   │   └── 05_anomaly/         # Investigation functions & outliers
│   └── 📂 scripts/
│       ├── generate_sample_data.py   # Synthetic CSV data
│       ├── setup_database.py         # One-shot warehouse build
│       └── generate_excel_report.py  # Excel KPI report
│
├── 📂 frontend/                # Web dashboard (HTML / CSS / Chart.js)
│   ├── index.html              # Page layout
│   ├── styles.css              # Look & feel
│   ├── app.js                  # Charts & interactions (demo data built in)
│   └── live.js                 # Loads live data from the API into the page
│
├── 📂 data/                    # Generated at runtime (git-ignored)
│   ├── pgdata/                 # Built-in PostgreSQL database files
│   ├── raw/                    # Sample CSVs
│   └── processed/              # Agent state & logs
├── 📂 excel/reports/           # Generated Excel reports (git-ignored)
├── 📂 docs/                    # Architecture, KPI definitions, setup guide
├── 📂 powerbi/                 # Power BI connection guide
│
├── docker-compose.yml          # Optional: PostgreSQL + pgAdmin in Docker
├── .env.example                # Settings template → copy to .env
└── README.md
```

---

## 🚀 Quick Start

**No Docker or PostgreSQL install needed.** The project ships with a built-in PostgreSQL 16 server (the `pgserver` package) that runs from `data/pgdata/`.

### Prerequisites
- **Python 3.11 or 3.12** (the built-in database does not support 3.13 yet; check with `py -0` on Windows)
- *Optional:* OpenAI API key (AI summaries) and a Slack webhook (alerts). Without them the agent still runs: it logs raw SQL findings and skips Slack.

All commands run from the project root folder.

### 1 — Create a virtual environment and install
```bash
# Windows
py -3.11 -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python3.11 -m venv .venv
source .venv/bin/activate

python run.py install
```

### 2 — Run it
```bash
python run.py start
```
On the first run this creates `.env`, starts the built-in database, generates sample data and builds the warehouse. Then it opens the **live dashboard** at http://localhost:8000 and starts the **AI agent**. Later runs skip the build. Press **Ctrl+C** to stop.

### All commands

| Command | What it does |
|---|---|
| `python run.py start` | ▶ Everything: database + live dashboard + AI agent |
| `python run.py agent` | ▶ **Backend**: the AI monitoring agent |
| `python run.py frontend` | ▶ **Frontend**: live dashboard at http://localhost:8000 (without the agent) |
| `python run.py report` | Build the Excel report → `excel/reports/` |
| `python run.py setup` | Regenerate sample data and rebuild the database |
| `python run.py db-status` / `db-stop` | Check or stop the built-in database |

> The dashboard reads live data from PostgreSQL through `backend/api.py` and refreshes every 60 s; the navbar shows **LIVE · PostgreSQL**. Opened directly as a file (no server) it falls back to demo data and shows **DEMO DATA**.

### Optional: use Docker or your own PostgreSQL instead
Set `DB_MODE=external` in `.env` (plus `DB_PORT`, `DB_PASSWORD`, …), run `docker compose up -d` (or point at your server), then `python run.py setup` and `python run.py agent`. This mode also works on Python 3.13.

---

## 📌 Real-World Impact

> *Fin-Guard is designed to empower risk analysts and data teams at financial institutions to move from **reactive reporting** to **proactive intelligence**.*

- ⏱️ **Reduces anomaly detection time** from hours (manual) to seconds (automated)
- 💰 **Protects portfolio value** by catching risk signals before they cascade
- 📣 **Eliminates alert fatigue** — the AI agent only fires when thresholds are genuinely breached and root cause is confirmed
- 🔓 **Open & extensible** — no vendor lock-in, fully customizable thresholds and KPIs

---

## 🗺️ Roadmap

- [x] PostgreSQL Star Schema & ETL pipeline
- [x] KPI computation views & stored procedures
- [x] AI Agent with LangChain (Monitor → Investigate → Alert)
- [x] Live web dashboard + REST API for KPI querying
- [x] Built-in PostgreSQL (runs without Docker)
- [x] Automated Excel report generation
- [ ] Power BI dashboard file (connection guide available in `powerbi/`)
- [ ] ML-based anomaly detection (Isolation Forest / LSTM)
- [ ] Multi-channel alerting (Email, MS Teams, PagerDuty)
- [ ] PDF report generation

---

## 🤝 Feedback

Feedback and suggestions are welcome. Feel free to open an issue.

---

## 📜 License

**© 2026 sh1vxn. All rights reserved.**

This code is published for viewing and evaluation only (for example by recruiters and interviewers).
Copying, modifying, redistributing or using it in other projects is not permitted without written permission.
See [LICENSE](LICENSE) for details.

---


