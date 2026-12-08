"""
Fin-Guard Analytics - Dashboard API Server
===========================================
Serves the web dashboard (frontend/) AND live data from PostgreSQL, so the
dashboard shows the real warehouse numbers instead of demo data.

    GET /                          -> frontend/index.html (+ css/js)
    GET /api/health                -> {"ok": true}
    GET /api/dashboard?days=90     -> every KPI / chart / table on the page
    GET /api/investigate?kpi=...   -> root-cause rows (+ AI summary if OPENAI_API_KEY)
                                      kpi = default | par30 | anomaly | npl

Run with:  python run.py frontend      (standard library only - no extra packages)
"""

from __future__ import annotations

import json
import math
import sys
from datetime import date, datetime
from decimal import Decimal
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import sqlalchemy as sa

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent.config import settings, PROJECT_ROOT, DATA_DIR  # noqa: E402

FRONTEND_DIR = PROJECT_ROOT / "frontend"
STATE_FILE = DATA_DIR / "processed" / "agent_state.json"

_engine = sa.create_engine(settings.db_url, pool_pre_ping=True)


# ── helpers ───────────────────────────────────────────────────────────────────

def _rows(sql: str, **params) -> list[dict]:
    with _engine.connect() as conn:
        return [dict(r) for r in conn.execute(sa.text(sql), params).mappings()]


def _one(sql: str, **params) -> dict:
    rows = _rows(sql, **params)
    return rows[0] if rows else {}


def _jsonable(o):
    if isinstance(o, Decimal):
        return float(o)
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None
    return str(o)


def _f(v, default: float = 0.0) -> float:
    return default if v is None else float(v)


# ── /api/dashboard ────────────────────────────────────────────────────────────

def dashboard(days: int) -> dict:
    days = max(7, min(days, 365))
    bucket = "day" if days <= 90 else "week"   # keep charts readable for long ranges

    snap = _one("SELECT * FROM reporting.vw_kpi_snapshot")

    month = _one("""
        SELECT COUNT(*) FILTER (WHERE dd.full_date >= DATE_TRUNC('month', CURRENT_DATE)) AS new_loans_month,
               COALESCE(SUM(fl.principal_amount) FILTER (
                   WHERE dd.full_date >= DATE_TRUNC('month', CURRENT_DATE)), 0)          AS new_principal_month
        FROM warehouse.fact_loan fl
        JOIN warehouse.dim_date dd ON dd.date_key = fl.issue_date_key
    """)

    prev_default = _one("""
        SELECT default_rate_pct FROM reporting.vw_default_rate
        WHERE month_start = DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '1 month'
    """).get("default_rate_pct")

    anomaly_prev_day = _one("""
        SELECT COALESCE(SUM(anomaly_count), 0) AS n FROM reporting.vw_anomaly_summary
        WHERE full_date = CURRENT_DATE - 2
    """).get("n", 0)

    # Default-rate trend: last 18 months + last 10 quarters (by issue date)
    monthly = _rows("""
        SELECT TO_CHAR(month_start, 'Mon YY') AS label, COALESCE(default_rate_pct, 0) AS value
        FROM reporting.vw_default_rate
        WHERE month_start >= DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '17 months'
        ORDER BY month_start
    """)
    quarterly = _rows("""
        SELECT 'Q' || EXTRACT(QUARTER FROM q) || ' ' || TO_CHAR(q, 'YY') AS label,
               ROUND(COUNT(*) FILTER (WHERE loan_status = 'DEFAULTED') * 100.0 / NULLIF(COUNT(*), 0), 2) AS value
        FROM (
            SELECT DATE_TRUNC('quarter', dd.full_date) AS q, fl.loan_status
            FROM warehouse.fact_loan fl
            JOIN warehouse.dim_date dd ON dd.date_key = fl.issue_date_key
            WHERE dd.full_date >= DATE_TRUNC('quarter', CURRENT_DATE) - INTERVAL '27 months'
        ) t
        GROUP BY q ORDER BY q
    """)

    risk_tiers = _rows("""
        SELECT risk_tier, ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 1) AS pct
        FROM warehouse.dim_customer WHERE is_current
        GROUP BY risk_tier
    """)
    tier_pct = {r["risk_tier"]: _f(r["pct"]) for r in risk_tiers}

    par_buckets = _one("""
        SELECT
          ROUND(SUM(outstanding_balance) FILTER (WHERE days_past_due = 0)             * 100.0 / NULLIF(SUM(outstanding_balance), 0), 1) AS current,
          ROUND(SUM(outstanding_balance) FILTER (WHERE days_past_due BETWEEN 1 AND 29)  * 100.0 / NULLIF(SUM(outstanding_balance), 0), 1) AS par1_29,
          ROUND(SUM(outstanding_balance) FILTER (WHERE days_past_due BETWEEN 30 AND 59) * 100.0 / NULLIF(SUM(outstanding_balance), 0), 1) AS par30_59,
          ROUND(SUM(outstanding_balance) FILTER (WHERE days_past_due BETWEEN 60 AND 89) * 100.0 / NULLIF(SUM(outstanding_balance), 0), 1) AS par60_89,
          ROUND(SUM(outstanding_balance) FILTER (WHERE days_past_due >= 90)             * 100.0 / NULLIF(SUM(outstanding_balance), 0), 1) AS npl
        FROM warehouse.fact_loan WHERE loan_status <> 'CLOSED'
    """)

    # Transactions & anomalies over the selected window
    txn = _rows(f"""
        SELECT DATE_TRUNC('{bucket}', dd.full_date)::DATE AS period, ft.transaction_type,
               COUNT(*) AS txn_count, ROUND(SUM(ft.amount), 2) AS volume,
               COUNT(*) FILTER (WHERE ft.is_anomaly) AS anomalies
        FROM warehouse.fact_transaction ft
        JOIN warehouse.dim_date dd ON dd.date_key = ft.txn_date_key
        WHERE dd.full_date > CURRENT_DATE - :days
        GROUP BY 1, 2 ORDER BY 1
    """, days=days)
    periods = _rows(f"""
        SELECT DISTINCT DATE_TRUNC('{bucket}', d)::DATE AS period
        FROM generate_series(CURRENT_DATE - :days + 1, CURRENT_DATE, INTERVAL '1 day') AS g(d)
        ORDER BY 1
    """, days=days)
    labels = [p["period"] for p in periods]
    types = ["REPAYMENT", "TRANSFER", "WITHDRAWAL", "DEPOSIT", "DISBURSEMENT"]
    idx = {p: i for i, p in enumerate(labels)}
    counts = {t: [0] * len(labels) for t in types}
    volumes = {t: [0.0] * len(labels) for t in types}
    anomalies = [0] * len(labels)
    for r in txn:
        i = idx.get(r["period"])
        if i is None:
            continue
        if r["transaction_type"] in counts:
            counts[r["transaction_type"]][i] += int(r["txn_count"])
            volumes[r["transaction_type"]][i] += _f(r["volume"])
        anomalies[i] += int(r["anomalies"])

    loan_status = {r["loan_status"]: int(r["n"]) for r in _rows(
        "SELECT loan_status, COUNT(*) AS n FROM warehouse.fact_loan GROUP BY 1")}

    regions = _rows("""
        WITH loans AS (
            SELECT dr.country, dr.state,
                   COUNT(*) FILTER (WHERE fl.loan_status = 'ACTIVE')                          AS active_loans,
                   COALESCE(SUM(fl.outstanding_balance) FILTER (WHERE fl.loan_status = 'ACTIVE'), 0) AS portfolio,
                   COUNT(*) FILTER (WHERE fl.loan_status = 'DEFAULTED') * 100.0 / NULLIF(COUNT(*), 0) AS default_rate,
                   COALESCE(SUM(fl.outstanding_balance) FILTER (WHERE fl.is_par30 OR fl.is_npl), 0) * 100.0
                     / NULLIF(SUM(fl.outstanding_balance) FILTER (WHERE fl.loan_status <> 'CLOSED'), 0) AS par30
            FROM warehouse.fact_loan fl
            JOIN warehouse.dim_region dr ON dr.region_key = fl.region_key
            GROUP BY dr.country, dr.state
        ),
        anom AS (
            SELECT dr.country, dr.state, COUNT(*) AS anomalies
            FROM warehouse.fact_transaction ft
            JOIN warehouse.dim_region dr ON dr.region_key = ft.region_key
            JOIN warehouse.dim_date dd   ON dd.date_key   = ft.txn_date_key
            WHERE ft.is_anomaly AND dd.full_date > CURRENT_DATE - :days
            GROUP BY dr.country, dr.state
        )
        SELECT l.*, COALESCE(a.anomalies, 0) AS anomalies
        FROM loans l LEFT JOIN anom a USING (country, state)
        ORDER BY l.default_rate DESC
    """, days=days)
    avg_dr = sum(_f(r["default_rate"]) for r in regions) / max(len(regions), 1)
    region_rows = []
    for r in regions:
        dr = _f(r["default_rate"])
        country = str(r["country"])
        region_rows.append({
            "region": country,
            "state": r["state"],
            "loans": int(r["active_loans"]),
            "portfolio": round(_f(r["portfolio"]) / 1e6, 2),
            "defaultRate": round(dr, 2),
            "par30": round(_f(r["par30"]), 2),
            "anomalies": int(r["anomalies"]),
            "score": "HIGH" if dr > avg_dr * 1.15 else "LOW" if dr < avg_dr * 0.85 else "MEDIUM",
        })

    agent_state = {}
    if STATE_FILE.exists():
        try:
            agent_state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            agent_state = {}

    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "days": days,
        "bucket": bucket,
        "kpis": {
            "par30": _f(snap.get("par30_30d_avg")),
            "default_rate": _f(snap.get("current_month_default_rate")),
            "default_rate_prev_month": None if prev_default is None else _f(prev_default),
            "anomalies_yesterday": int(snap.get("anomaly_count_yesterday") or 0),
            "anomalies_day_before": int(anomaly_prev_day or 0),
            "npl_ratio": _f(snap.get("overall_npl_ratio")),
            "active_portfolio": _f(snap.get("total_active_portfolio")),
            "active_loans": int(snap.get("active_loan_count") or 0),
            "new_loans_month": int(month.get("new_loans_month") or 0),
            "new_principal_month": _f(month.get("new_principal_month")),
        },
        "thresholds": {
            "par30": settings.par30_threshold,
            "default_rate": settings.default_rate_threshold,
            "anomalies": settings.anomaly_count_threshold,
            "npl_ratio": settings.npl_ratio_threshold,
        },
        "default_trend": {
            "monthly":   {"labels": [r["label"] for r in monthly],   "values": [_f(r["value"]) for r in monthly]},
            "quarterly": {"labels": [r["label"] for r in quarterly], "values": [_f(r["value"]) for r in quarterly]},
        },
        "risk_tiers": [tier_pct.get(t, 0) for t in ("LOW", "MEDIUM", "HIGH", "CRITICAL")],
        "par_buckets": [_f(par_buckets.get(k)) for k in ("current", "par1_29", "par30_59", "par60_89", "npl")],
        "transactions": {
            "labels": labels,
            "types": types,
            "counts": [counts[t] for t in types],
            "volumes": [[round(v, 2) for v in volumes[t]] for t in types],
        },
        "anomalies": {"labels": labels, "values": anomalies},
        "loan_status": [loan_status.get(s, 0) for s in ("ACTIVE", "CLOSED", "RESTRUCTURED", "DEFAULTED")],
        "regions": region_rows,
        "agent": {
            "last_poll_ts": agent_state.get("last_poll_ts"),
            "total_polls": agent_state.get("total_polls", 0),
            "total_alerts_fired": agent_state.get("total_alerts_fired", 0),
            "active_alerts": [a for a in agent_state.get("active_alerts", []) if not a.get("resolved")],
            "investigations": agent_state.get("investigation_log", [])[-10:],
        },
    }


# ── /api/investigate ──────────────────────────────────────────────────────────

INVESTIGATIONS = {
    "default": ("Default Rate (%)", "Top defaulting segments (loans issued in the last 30 days)",
                "SELECT * FROM reporting.fn_investigate_default_spike() WHERE defaulted_loans > 0 LIMIT 8"),
    "par30":   ("PAR-30 Rate (%)", "Largest loans 30-89 days past due",
                "SELECT * FROM reporting.fn_investigate_par30_spike() LIMIT 8"),
    "anomaly": ("Anomaly Count (Yesterday)", "Highest-scoring flagged transactions (latest day with anomalies)",
                """SELECT * FROM reporting.fn_investigate_anomaly_spike(
                       (SELECT MAX(dd.full_date) FROM warehouse.fact_transaction ft
                        JOIN warehouse.dim_date dd ON dd.date_key = ft.txn_date_key
                        WHERE ft.is_anomaly)) LIMIT 8"""),
    "npl":     ("NPL Ratio (%)", "NPL ratio by risk tier & product (this year)",
                """SELECT risk_tier, product_category, SUM(npl_loans) AS npl_loans,
                          ROUND(AVG(npl_ratio_pct), 2) AS avg_npl_pct
                   FROM reporting.vw_npl_ratio WHERE year = EXTRACT(YEAR FROM NOW())
                   GROUP BY risk_tier, product_category ORDER BY avg_npl_pct DESC LIMIT 8"""),
}


def investigate(kpi: str) -> dict:
    if kpi not in INVESTIGATIONS:
        raise ValueError(f"unknown kpi '{kpi}' (use one of {', '.join(INVESTIGATIONS)})")
    kpi_name, title, sql = INVESTIGATIONS[kpi]
    rows = _rows(sql)

    summary = None
    if settings.openai_api_key:
        # Same path the agent uses: SQL findings -> GPT root-cause summary
        from agent.investigator import Investigator
        from agent.monitor import KPIMonitor

        monitor = KPIMonitor()
        snap = monitor.fetch_kpi_snapshot()
        breach = next((b for b in monitor.evaluate_thresholds(snap) if b.kpi_name == kpi_name), None) if snap else None
        if breach:
            summary = Investigator().investigate(breach)

    return {
        "kpi": kpi, "kpi_name": kpi_name, "title": title,
        "columns": list(rows[0].keys()) if rows else [],
        "rows": rows,
        "summary": summary,
        "llm_enabled": bool(settings.openai_api_key),
    }


# ── HTTP server ───────────────────────────────────────────────────────────────

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(FRONTEND_DIR), **kwargs)

    def _send_json(self, payload, status: int = 200) -> None:
        body = json.dumps(payload, default=_jsonable).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        if not url.path.startswith("/api/"):
            return super().do_GET()
        q = parse_qs(url.query)
        try:
            if url.path == "/api/health":
                self._send_json({"ok": True})
            elif url.path == "/api/dashboard":
                self._send_json(dashboard(int(q.get("days", ["90"])[0])))
            elif url.path == "/api/investigate":
                self._send_json(investigate(q.get("kpi", ["default"])[0]))
            else:
                self._send_json({"error": "not found"}, 404)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, 400)
        except Exception as exc:  # DB down, schema missing, ...
            self._send_json({"error": f"{type(exc).__name__}: {exc}"}, 500)

    def log_message(self, fmt, *args) -> None:
        if "/api/" in (args[0] if args else ""):
            sys.stderr.write(f"[api] {fmt % args}\n")


def serve(port: int = 8000) -> None:
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"[api] Dashboard running at  http://localhost:{port}   (Ctrl+C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8000)
