/* ═══════════════════════════════════════════════════════════════════════════
   SheetPulse AI — Frontend JavaScript
   ═══════════════════════════════════════════════════════════════════════════ */

const API = '';  // same origin


// ── Connection Status ─────────────────────────────────────────────────────
function updateConnectionStatus(connected, title) {
    const badge = document.getElementById('connectionStatus');
    if (!badge) return;
    if (connected) {
        badge.innerHTML = `<i class="bi bi-circle-fill text-success"></i> ${title || 'Connected'}`;
    } else {
        badge.innerHTML = `<i class="bi bi-circle-fill text-secondary"></i> Not Connected`;
    }
}


// ══════════════════════════════════════════════════════════════════════════
//  HOME PAGE — Connect & Preview
// ══════════════════════════════════════════════════════════════════════════

async function connectSheet() {
    const spreadsheetId = document.getElementById('spreadsheetId')?.value?.trim();
    const tabName = document.getElementById('tabName')?.value?.trim() || 'Data';
    const msgEl = document.getElementById('connectMessage');

    if (!spreadsheetId) {
        showMessage(msgEl, 'Please enter a Spreadsheet ID.', 'error');
        return;
    }

    showMessage(msgEl, '<span class="spinner-pulse"></span> Connecting…', 'info');

    try {
        const res = await fetch(`${API}/api/connect`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ spreadsheet_id: spreadsheetId, tab_name: tabName }),
        });
        const data = await res.json();

        if (!res.ok) throw new Error(data.detail || 'Connection failed');

        showMessage(msgEl,
            `✅ Connected to <strong>${data.meta.title}</strong> — ${data.meta.rows} rows, ${data.meta.cols} columns`,
            'success');
        updateConnectionStatus(true, data.meta.title);
        loadPreview();
    } catch (err) {
        showMessage(msgEl, `❌ ${err.message}`, 'error');
    }
}


async function loadSample() {
    const msgEl = document.getElementById('connectMessage');
    showMessage(msgEl, '<span class="spinner-pulse"></span> Loading sample data…', 'info');

    try {
        // Connect with a dummy ID — backend will fall back to sample CSV
        const res = await fetch(`${API}/api/connect`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ spreadsheet_id: 'sample', tab_name: 'Data' }),
        });
        const data = await res.json();

        if (!res.ok) throw new Error(data.detail || 'Failed to load sample');

        showMessage(msgEl,
            `✅ Loaded <strong>${data.meta.title}</strong> — ${data.meta.rows} rows, ${data.meta.cols} columns`,
            'success');
        updateConnectionStatus(true, data.meta.title);
        loadPreview();
    } catch (err) {
        showMessage(msgEl, `❌ ${err.message}`, 'error');
    }
}


async function loadPreview() {
    const section = document.getElementById('previewSection');
    const headEl = document.getElementById('previewHead');
    const bodyEl = document.getElementById('previewBody');

    if (!section || !headEl || !bodyEl) return;

    try {
        const res = await fetch(`${API}/api/preview?n=10`);
        const data = await res.json();

        if (!data.rows || data.rows.length === 0) {
            section.style.display = 'none';
            return;
        }

        const cols = Object.keys(data.rows[0]);

        // Header
        headEl.innerHTML = `<tr>${cols.map(c => `<th>${c}</th>`).join('')}</tr>`;

        // Body
        bodyEl.innerHTML = data.rows.map(row =>
            `<tr>${cols.map(c => `<td>${row[c] ?? '<span class="text-muted">null</span>'}</td>`).join('')}</tr>`
        ).join('');

        section.style.display = 'block';
    } catch (err) {
        console.error('Preview error:', err);
    }
}


// ══════════════════════════════════════════════════════════════════════════
//  DASHBOARD — Stats, Charts, Insights
// ══════════════════════════════════════════════════════════════════════════

async function loadStats() {
    try {
        const res = await fetch(`${API}/api/stats`);
        const data = await res.json();

        if (!data.stats) return;

        const s = data.stats;
        setKPI('kpiRows', s.rows);
        setKPI('kpiCols', s.columns);
        setKPI('kpiNulls', s.total_nulls);
        setKPI('kpiDupes', s.total_duplicates);
        setKPI('kpiNumeric', s.numeric_columns?.length ?? 0);
        setKPI('kpiCateg', s.categorical_columns?.length ?? 0);

        updateConnectionStatus(true, 'Data loaded');
    } catch (err) {
        console.error('Stats error:', err);
    }
}


async function loadCharts() {
    const container = document.getElementById('chartsContainer');
    const placeholder = document.getElementById('chartsPlaceholder');
    if (!container) return;

    try {
        const res = await fetch(`${API}/api/charts`);
        const data = await res.json();

        if (!data.charts || data.charts.length === 0) {
            if (placeholder) placeholder.textContent = 'No charts available. Connect data first.';
            return;
        }

        if (placeholder) placeholder.style.display = 'none';

        container.innerHTML = data.charts.map(chart => `
      <div class="col-md-6">
        <div class="chart-wrapper">
          <img src="${chart.chart_url}?t=${Date.now()}" alt="${chart.chart_type} chart">
          <div class="chart-label">${chart.chart_type} — ${chart.column || ''}</div>
        </div>
      </div>
    `).join('');

    } catch (err) {
        console.error('Charts error:', err);
        if (placeholder) placeholder.textContent = 'Failed to load charts.';
    }
}


async function generateInsights() {
    const contentEl = document.getElementById('insightsContent');
    const sourceEl = document.getElementById('insightsSource');
    if (!contentEl) return;

    contentEl.innerHTML = '<span class="spinner-pulse"></span> Generating insights…';

    try {
        const res = await fetch(`${API}/api/insights`, { method: 'POST' });
        const data = await res.json();

        contentEl.textContent = data.insights || 'No insights generated.';
        if (sourceEl) {
            sourceEl.textContent = `Source: ${data.source} | Time: ${data.processing_time_ms}ms`;
        }
    } catch (err) {
        contentEl.textContent = `❌ Error: ${err.message}`;
    }
}


async function cleanData() {
    const msgEl = document.getElementById('cleanMessage');
    const fillSelect = document.getElementById('fillStrategy');
    const removeDupes = document.getElementById('removeDuplicates');

    const fillVal = fillSelect?.value || '';
    const body = {
        remove_duplicates: removeDupes?.checked || false,
        drop_nulls: fillVal === 'drop',
        fill_strategy: (fillVal && fillVal !== 'drop') ? fillVal : null,
    };

    showMessage(msgEl, '<span class="spinner-pulse"></span> Cleaning…', 'info');

    try {
        const res = await fetch(`${API}/api/clean`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
        });
        const data = await res.json();

        if (!res.ok) throw new Error(data.detail || 'Cleaning failed');

        const s = data.summary;
        let msg = '✅ Data cleaned!';
        if (s.duplicates_removed) msg += ` Removed ${s.duplicates_removed} duplicates.`;
        if (s.rows_dropped_nulls) msg += ` Dropped ${s.rows_dropped_nulls} null rows.`;
        if (s.nulls_filled) msg += ` Filled ${s.nulls_filled} nulls (${s.fill_strategy}).`;
        if (s.outliers_removed) msg += ` Removed ${s.outliers_removed} outliers.`;
        msg += ` Shape: ${s.final_shape[0]}×${s.final_shape[1]}`;

        showMessage(msgEl, msg, 'success');

        // Refresh stats + charts
        loadStats();
        loadCharts();
    } catch (err) {
        showMessage(msgEl, `❌ ${err.message}`, 'error');
    }
}


// ══════════════════════════════════════════════════════════════════════════
//  CHAT PAGE
// ══════════════════════════════════════════════════════════════════════════

async function sendChat() {
    const inputEl = document.getElementById('chatInput');
    const question = inputEl?.value?.trim();
    if (!question) return;

    appendChatBubble(question, 'user');
    inputEl.value = '';

    // Show typing indicator
    const typingId = appendChatBubble('<span class="spinner-pulse"></span> Thinking…', 'bot');

    try {
        const res = await fetch(`${API}/api/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question }),
        });
        const data = await res.json();

        // Remove typing indicator
        removeBubble(typingId);

        if (!res.ok) throw new Error(data.detail || 'Chat error');

        let response = data.response || JSON.stringify(data.computed_result, null, 2);
        const sourceTag = `<br><small class="text-muted">Source: ${data.source} | ${data.processing_time_ms}ms</small>`;
        appendChatBubble(response + sourceTag, 'bot');

    } catch (err) {
        removeBubble(typingId);
        appendChatBubble(`❌ Error: ${err.message}`, 'bot');
    }
}


function askQuick(question) {
    const inputEl = document.getElementById('chatInput');
    if (inputEl) inputEl.value = question;
    sendChat();
}


let bubbleCounter = 0;

function appendChatBubble(content, role) {
    const container = document.getElementById('chatMessages');
    if (!container) return null;

    const id = `bubble-${++bubbleCounter}`;
    const icon = role === 'bot' ? 'bi-robot' : 'bi-person';

    const div = document.createElement('div');
    div.className = `chat-bubble ${role}`;
    div.id = id;
    div.innerHTML = `
    <div class="bubble-avatar"><i class="bi ${icon}"></i></div>
    <div class="bubble-content">${content}</div>
  `;

    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
    return id;
}


function removeBubble(id) {
    if (!id) return;
    const el = document.getElementById(id);
    if (el) el.remove();
}


// ══════════════════════════════════════════════════════════════════════════
//  LOGS PAGE
// ══════════════════════════════════════════════════════════════════════════

async function loadLogs() {
    const bodyEl = document.getElementById('logsBody');
    const msgEl = document.getElementById('logsMessage');
    if (!bodyEl) return;

    try {
        const res = await fetch(`${API}/api/logs?n=50`);
        const data = await res.json();

        if (!data.logs || data.logs.length === 0) {
            bodyEl.innerHTML = '<tr><td colspan="6" class="text-muted text-center">No logs recorded yet. Chat with your data to generate logs.</td></tr>';
            if (msgEl) msgEl.textContent = '0 logs found';
            return;
        }

        bodyEl.innerHTML = data.logs.map(log => `
      <tr>
        <td title="${log.timestamp || ''}">${formatTimestamp(log.timestamp)}</td>
        <td title="${log.question || ''}">${truncate(log.question, 60)}</td>
        <td title="${log.answer_summary || ''}">${truncate(log.answer_summary, 80)}</td>
        <td>${log.sheet_name || '—'}</td>
        <td>${log.processing_time_ms || '—'}</td>
        <td>${log.source || '—'}</td>
      </tr>
    `).join('');

        if (msgEl) msgEl.textContent = `${data.count} logs loaded`;

    } catch (err) {
        bodyEl.innerHTML = '<tr><td colspan="6" class="text-muted text-center">Could not load logs (Sheets not connected or no logs yet).</td></tr>';
        if (msgEl) msgEl.textContent = '';
    }
}


// ══════════════════════════════════════════════════════════════════════════
//  UTILITIES
// ══════════════════════════════════════════════════════════════════════════

function showMessage(el, html, type) {
    if (!el) return;
    el.style.display = 'block';
    el.className = `alert-glass ${type}`;
    el.innerHTML = html;
}


function setKPI(id, value) {
    const el = document.getElementById(id);
    if (el) el.textContent = value ?? '—';
}


function truncate(str, max) {
    if (!str) return '—';
    return str.length > max ? str.slice(0, max) + '…' : str;
}


function formatTimestamp(ts) {
    if (!ts) return '—';
    try {
        const d = new Date(ts);
        return d.toLocaleString('en-IN', { dateStyle: 'short', timeStyle: 'short' });
    } catch {
        return ts;
    }
}
