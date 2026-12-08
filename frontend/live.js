/**
 * Fin-Guard Analytics – Live Data Layer
 * ======================================
 * Loaded after app.js. When the dashboard is served by the backend
 * (`python run.py frontend` → http://localhost:8000) it replaces every demo
 * number with real data from PostgreSQL via /api/dashboard, refreshes it
 * every 60 s, and runs real root-cause investigations via /api/investigate.
 *
 * Opened directly as a file (file://…) there is no API, so the page keeps
 * the demo data from app.js and says so in the navbar.
 */
(() => {
    'use strict';

    const REFRESH_MS = 60_000;
    const $ = id => document.getElementById(id);
    const esc = s => String(s ?? '').replace(/[&<>"']/g,
        c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const pct = (v, d = 2) => `${(+v).toFixed(d)}%`;
    const money = v => v >= 1e9 ? `$${(v / 1e9).toFixed(2)}B` : v >= 1e6 ? `$${(v / 1e6).toFixed(1)}M` : `$${Math.round(v).toLocaleString()}`;

    let live = false;
    let data = null;
    let txnMode = 'count';

    // ── Navbar: LIVE vs DEMO badge ───────────────────────────────────────────
    function setMode(isLive, note) {
        const el = $('data-mode');
        if (!el) return;
        el.textContent = isLive ? 'LIVE · PostgreSQL' : 'DEMO DATA';
        el.title = note || '';
        el.closest('.live-indicator')?.classList.toggle('demo', !isLive);
    }

    // ── KPI cards ─────────────────────────────────────────────────────────────
    function setKpi({ card, val, delta, fill, value, threshold, display, deltaText, deltaGood }) {
        const breach = threshold != null && value > threshold;
        const critical = threshold != null && value > threshold * 1.5;
        $(val).textContent = display;
        $(val).classList.toggle('breach', breach);
        $(card).classList.toggle('breach-warning', breach);
        if (delta) {
            $(delta).textContent = deltaText;
            $(delta).className = `kpi-delta ${deltaGood ? 'positive' : 'negative'}`;
        }
        if (fill && threshold) {
            const f = $(fill);
            f.style.width = `${Math.min(100, (value / threshold) * 100).toFixed(0)}%`;
            f.className = `threshold-fill ${critical ? 'critical' : breach ? 'warning' : 'ok'}`;
            const label = f.closest('.kpi-threshold')?.querySelector('.threshold-label');
            if (label) label.textContent = `Threshold: ${threshold}${card === 'kpi-txn' ? '' : '%'}`;
        }
    }

    function vsThreshold(v, t, unit = '%') {
        const diff = v - t;
        return diff > 0 ? `▲ ${diff.toFixed(2)}${unit} above threshold` : `▼ ${Math.abs(diff).toFixed(2)}${unit} below threshold`;
    }

    function renderKpis(d) {
        const k = d.kpis, t = d.thresholds;
        setKpi({ card: 'kpi-par30', val: 'val-par30', delta: 'delta-par30', fill: 'fill-par30',
            value: k.par30, threshold: t.par30, display: pct(k.par30),
            deltaText: vsThreshold(k.par30, t.par30), deltaGood: k.par30 <= t.par30 });

        const dPrev = k.default_rate_prev_month;
        setKpi({ card: 'kpi-default', val: 'val-default', delta: 'delta-default', fill: 'fill-default',
            value: k.default_rate, threshold: t.default_rate, display: pct(k.default_rate),
            deltaText: dPrev == null ? vsThreshold(k.default_rate, t.default_rate)
                : `${k.default_rate >= dPrev ? '▲' : '▼'} ${Math.abs(k.default_rate - dPrev).toFixed(2)}% vs last month`,
            deltaGood: k.default_rate <= t.default_rate });

        const aDiff = k.anomalies_yesterday - k.anomalies_day_before;
        setKpi({ card: 'kpi-txn', val: 'val-anomaly', delta: 'delta-anomaly', fill: 'fill-anomaly',
            value: k.anomalies_yesterday, threshold: t.anomalies, display: k.anomalies_yesterday.toLocaleString(),
            deltaText: `${aDiff > 0 ? '▲' : aDiff < 0 ? '▼' : '='} ${Math.abs(aDiff)} vs day before`,
            deltaGood: k.anomalies_yesterday <= t.anomalies });

        setKpi({ card: 'kpi-npl', val: 'val-npl', delta: 'delta-npl', fill: 'fill-npl',
            value: k.npl_ratio, threshold: t.npl_ratio, display: pct(k.npl_ratio),
            deltaText: vsThreshold(k.npl_ratio, t.npl_ratio), deltaGood: k.npl_ratio <= t.npl_ratio });

        setKpi({ card: 'kpi-portfolio', val: 'val-portfolio', delta: 'delta-portfolio',
            value: k.active_portfolio, display: money(k.active_portfolio),
            deltaText: `▲ ${money(k.new_principal_month)} issued this month`, deltaGood: true });

        setKpi({ card: 'kpi-loans', val: 'val-loans', delta: 'delta-loans',
            value: k.active_loans, display: k.active_loans.toLocaleString(),
            deltaText: `▲ ${k.new_loans_month.toLocaleString()} new this month`, deltaGood: true });

        // Alert banner: real breaches only
        const breached = [
            k.par30 > t.par30 && `PAR-30 ${pct(k.par30)} (limit ${t.par30}%)`,
            k.default_rate > t.default_rate && `Default Rate ${pct(k.default_rate)} (limit ${t.default_rate}%)`,
            k.anomalies_yesterday > t.anomalies && `Anomalies ${k.anomalies_yesterday} (limit ${t.anomalies})`,
            k.npl_ratio > t.npl_ratio && `NPL Ratio ${pct(k.npl_ratio)} (limit ${t.npl_ratio}%)`,
        ].filter(Boolean);
        if (breached.length) showAlert(`KPI threshold breach: ${breached.join(' · ')}`);
        else dismissAlert();
    }

    // ── Charts ────────────────────────────────────────────────────────────────
    const chart = id => Chart.getChart(id);
    const dayLabel = iso => new Date(iso + 'T00:00:00').toLocaleDateString('en-US', { month: 'short', day: 'numeric' });

    function renderCharts(d) {
        // 1. Default-rate trend (reuse app.js data object so Monthly/Quarterly toggle keeps working)
        defaultRateData.monthly = d.default_trend.monthly;
        defaultRateData.quarterly = d.default_trend.quarterly;
        const view = defaultRateData[defaultRateView];
        defaultRateChart.data.labels = view.labels;
        defaultRateChart.data.datasets[0].data = view.values;
        defaultRateChart.data.datasets[1].data = new Array(view.labels.length).fill(d.thresholds.default_rate);
        defaultRateChart.update();

        // 2. Risk tiers + legend
        const tier = chart('riskTierChart');
        tier.data.datasets[0].data = d.risk_tiers;
        tier.update();
        $('risk-legend').innerHTML = tier.data.labels.map((label, i) => `
          <div style="display:flex;align-items:center;gap:6px;font-size:0.75rem;color:#475569">
            <div style="width:10px;height:10px;border-radius:2px;background:${riskTierConfig.colors[i]};flex-shrink:0"></div>
            <span>${esc(label)} (${d.risk_tiers[i]}%)</span>
          </div>`).join('');

        // 3. PAR buckets
        const par = chart('parBucketChart');
        par.data.datasets[0].data = d.par_buckets;
        par.update();

        // 4. Transactions (Count / Volume toggle)
        renderTxn(d);

        // 5. Anomalies
        const an = chart('anomalyChart');
        const aLabels = d.anomalies.labels.map(dayLabel);
        an.data.labels = aLabels;
        an.data.datasets[0].data = d.anomalies.values;
        an.data.datasets[1].data = new Array(aLabels.length).fill(d.thresholds.anomalies);
        an.options.scales.x.ticks.callback = (_, i) => i % Math.ceil(aLabels.length / 6) === 0 ? aLabels[i] : '';
        an.update();

        // 6. Loan status
        const ls = chart('loanStatusChart');
        ls.data.datasets[0].data = d.loan_status;
        ls.update();
    }

    function renderTxn(d) {
        const tx = chart('txnVolumeChart');
        const labels = d.transactions.labels.map(dayLabel);
        const series = txnMode === 'volume' ? d.transactions.volumes : d.transactions.counts;
        tx.data.labels = labels;
        tx.data.datasets.forEach((ds, i) => { ds.data = series[i] || []; });
        const yTicks = tx.options.scales?.y?.ticks;
        if (yTicks) yTicks.callback = v => txnMode === 'volume' ? money(v) : v.toLocaleString();
        const xTicks = tx.options.scales?.x?.ticks;
        if (xTicks) xTicks.callback = (_, i) => i % Math.ceil(labels.length / 6) === 0 ? labels[i] : '';
        tx.update();
    }

    // ── Regions table + region filter ─────────────────────────────────────────
    function renderRegions(d) {
        regionData.splice(0, regionData.length, ...d.regions);   // app.js sorting/filter use this array
        const sel = $('region-filter');
        const current = sel.value;
        const countries = [...new Set(d.regions.map(r => r.region))].sort();
        sel.innerHTML = `<option value="all">All Regions</option>` +
            countries.map(c => `<option value="${esc(c.toLowerCase())}">${esc(c)}</option>`).join('');
        sel.value = [...sel.options].some(o => o.value === current) ? current : 'all';
        const filtered = sel.value === 'all' ? regionData : regionData.filter(r => r.region.toLowerCase() === sel.value);
        renderRegionTable(filtered);
    }

    // ── AI agent panel ────────────────────────────────────────────────────────
    function renderAgent(d) {
        const a = d.agent;
        const pollEl = $('last-poll-time');
        if (pollEl) pollEl.textContent = a.last_poll_ts ? timeAgo(a.last_poll_ts) : 'agent not started yet';

        const log = $('agent-log');
        log.innerHTML = '';
        const entries = [];
        a.investigations.forEach(i => entries.push({ ts: i.logged_at, type: 'info', badge: '🔍 INVESTIGATE',
            msg: `${esc(i.kpi_name)}: ${esc(summaryLine(i.summary))}` }));
        a.active_alerts.forEach(al => entries.push({ ts: al.triggered_at, type: 'critical', badge: '🚨 BREACH',
            msg: `${esc(al.kpi_name)} = ${(+al.current_value).toFixed(2)} (threshold ${al.threshold}) – alert active` }));
        entries.sort((x, y) => (y.ts || '').localeCompare(x.ts || ''));
        if (!entries.length) {
            entries.push({ ts: a.last_poll_ts, type: 'success', badge: '✓ OK',
                msg: a.last_poll_ts ? `Agent poll #${a.total_polls}: all KPIs within thresholds.`
                    : 'No agent activity yet. Start the agent with: python run.py agent' });
        }
        entries.slice(0, 20).forEach(e => {
            const badgeClass = { success: 'ok', critical: 'breach', info: 'investigating' }[e.type];
            const ts = e.ts ? new Date(e.ts).toISOString().slice(11, 16) + ' UTC' : '--:--';
            log.insertAdjacentHTML('beforeend', `
              <div class="log-entry ${e.type}">
                <span class="log-ts">${ts}</span>
                <span class="log-badge ${badgeClass}">${e.badge}</span>
                <span class="log-msg">${e.msg}</span>
              </div>`);
        });
        aiBadgeCount = a.active_alerts.length;
        updateBadge();
    }

    // First readable line of an investigation summary (drop markdown tables / bold markers)
    function summaryLine(text) {
        const line = String(text || '').split('\n')
            .map(l => l.replace(/\*\*/g, '').replace(/^[#>*\-\s]+/, '').trim())
            .find(l => l && !l.startsWith('|'));
        const s = line || 'investigation completed';
        return s.length > 160 ? s.slice(0, 160) + '…' : s;
    }

    function timeAgo(iso) {
        const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
        if (s < 60) return `${Math.round(s)}s ago`;
        if (s < 3600) return `${Math.round(s / 60)} min ago`;
        if (s < 86400) return `${Math.round(s / 3600)} h ago`;
        return `${Math.round(s / 86400)} days ago`;
    }

    // ── Load / refresh ────────────────────────────────────────────────────────
    async function load() {
        const days = $('timeframe-select').value;
        const res = await fetch(`/api/dashboard?days=${encodeURIComponent(days)}`, { cache: 'no-store' });
        const body = await res.json();
        if (!res.ok) throw new Error(body.error || res.statusText);
        data = body;
        renderKpis(data);
        renderCharts(data);
        renderRegions(data);
        renderAgent(data);
        secondsSinceRefresh = 0;
        $('last-refresh').textContent = 'Just now';
    }

    // ── Real investigation modal ──────────────────────────────────────────────
    function breachedKpiKey() {
        if (!data) return 'default';
        const k = data.kpis, t = data.thresholds;
        const ratios = [
            ['par30', k.par30 / t.par30], ['default', k.default_rate / t.default_rate],
            ['anomaly', k.anomalies_yesterday / t.anomalies], ['npl', k.npl_ratio / t.npl_ratio],
        ];
        return ratios.sort((a, b) => b[1] - a[1])[0][0];   // worst KPI relative to its limit
    }

    async function liveInvestigation() {
        if (aiPanelOpen) toggleAIPanel();
        const kpi = breachedKpiKey();
        $('investigation-modal').classList.add('open');
        $('modal-body').innerHTML = `
          <div class="investigating-spinner"><div class="spinner"></div>
            <p>🤖 Running root-cause SQL for <strong>${esc(kpi)}</strong> against PostgreSQL…</p></div>`;
        try {
            const res = await fetch(`/api/investigate?kpi=${kpi}`, { cache: 'no-store' });
            const r = await res.json();
            if (!res.ok) throw new Error(r.error || res.statusText);
            const head = r.columns.map(c => `<th style="text-align:left;padding:0.4rem;color:#64748B">${esc(c)}</th>`).join('');
            const body = r.rows.map(row => `<tr>${r.columns.map(c => {
                const v = row[c];
                const s = typeof v === 'number' ? (Number.isInteger(v) ? v.toLocaleString() : v.toFixed(2)) : v;
                return `<td style="padding:0.4rem;border-bottom:1px solid #F1F5F9">${esc(s)}</td>`;
            }).join('')}</tr>`).join('');
            const ai = r.summary
                ? `<div style="margin-top:1.25rem;padding:0.9rem;background:#F5F3FF;border:1px solid #DDD6FE;border-radius:8px;white-space:pre-wrap;font-size:0.85rem;color:#4C1D95">🧠 <strong>AI root-cause summary</strong>\n\n${esc(r.summary)}</div>`
                : `<div style="margin-top:1.25rem;padding:0.75rem;background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;font-size:0.8rem;color:#475569">
                     ${r.llm_enabled ? 'KPI is within its threshold, so no AI summary was generated.'
                       : 'ℹ️ Add <code>OPENAI_API_KEY</code> to <code>.env</code> to get an AI-written root-cause summary. Showing the raw SQL findings.'}</div>`;
            $('modal-body').innerHTML = `
              <div class="fade-in">
                <h4 style="color:#1D4ED8;margin-bottom:0.5rem">🔍 Root-Cause Analysis: ${esc(r.kpi_name)}</h4>
                <p style="color:#475569;margin-bottom:1rem">${esc(r.title)} · ${new Date().toUTCString()}</p>
                <div style="overflow-x:auto">
                  <table style="width:100%;border-collapse:collapse;font-size:0.78rem">
                    <tr style="background:#F8FAFC">${head}</tr>${body || '<tr><td>No rows found.</td></tr>'}
                  </table>
                </div>
                ${ai}
              </div>`;
            addAgentLogEntry('info', '🔍 INVESTIGATE', `Manual investigation of ${r.kpi_name}: ${r.rows.length} rows returned.`);
        } catch (err) {
            $('modal-body').innerHTML = `<p style="color:#B91C1C">Investigation failed: ${esc(err.message)}</p>`;
        }
    }

    // ── Wire up (only when served by the API) ─────────────────────────────────
    async function init() {
        if (!location.protocol.startsWith('http')) {
            setMode(false, 'Opened as a file. Run "python run.py frontend" for live data.');
            return;
        }
        // Cancel app.js's fake "3.71% breach" banner/toast; real alerts come from the API
        clearTimeout(demoAlertTimer);
        try {
            await load();
        } catch (err) {
            setMode(false, `API unavailable: ${err.message}`);
            console.warn('Fin-Guard: live data unavailable, showing demo data.', err);
            showAlert('Demo data shown – backend API not reachable. Run: python run.py frontend');
            return;
        }
        live = true;
        setMode(true, `Live data from PostgreSQL · refreshes every ${REFRESH_MS / 1000}s`);
        clearInterval(demoAgentTimer);   // stop app.js fake agent messages

        // Replace demo handlers with live ones (inline onclick= attributes call these globals)
        window.triggerInvestigation = liveInvestigation;
        window.refreshData = async () => {
            const btn = $('refresh-btn');
            btn.textContent = '⟳ Refreshing…'; btn.disabled = true;
            try { await load(); } catch (e) { showAlert(`Refresh failed: ${e.message}`); }
            btn.textContent = '⟳ Refresh'; btn.disabled = false;
        };
        window.updateTimeframe = () => window.refreshData();
        window.updateRegion = () => data && renderRegions(data);
        const demoSetChartView = window.setChartView;
        window.setChartView = (which, view) => {
            if (which === 'txn') {
                txnMode = view;
                document.querySelectorAll('.chart-btn').forEach(b => {
                    const h = b.getAttribute('onclick') || '';
                    if (h.includes("'txn'")) b.classList.toggle('active', h.includes(`'${view}'`));
                });
                if (data) renderTxn(data);
            } else {
                demoSetChartView(which, view);
            }
        };

        setInterval(() => load().catch(e => setMode(false, `API unavailable: ${e.message}`)), REFRESH_MS);
    }

    init();
})();
