/* ============================================================
   dashboard.js — loads dashboard, renders KPIs/charts,
   applies filters dynamically
   ============================================================ */

let dashboardData = null;
let activeFilters  = {};      // { column: [values] | { start, end } }
let filterDebounce = null;

// ── Boot ────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  loadDashboard();
});

// ── Load dashboard from API ──────────────────────────────────
async function loadDashboard() {
  const datasetId = window.DATASET_ID;
  if (!datasetId) { showToast('No dataset ID', 'error'); return; }

  try {
    const res = await fetch(`/api/dashboard/${datasetId}`);
    if (!res.ok) { showToast('Failed to load dashboard', 'error'); return; }
    const data = await res.json();
    dashboardData = data;
    renderDashboard(data);
  } catch (e) {
    console.error(e);
    showToast('Dashboard load failed', 'error');
  }
}

// ── Full render ──────────────────────────────────────────────
function renderDashboard(data) {
  document.getElementById('dashboard-loading').style.display = 'none';
  document.getElementById('dashboard-content').style.display = 'block';

  const meta      = data.metadata   || {};
  const dashboard = data.dashboard  || {};

  // Topbar info
  document.getElementById('db-filename').textContent = data.original_filename || 'Dataset';
  document.getElementById('db-meta').innerHTML =
    `<strong>${(data.row_count || 0).toLocaleString()}</strong> rows · ` +
    `<strong>${data.column_count || 0}</strong> cols`;

  // Quality badge
  const score = Math.round(meta.quality_score || 0);
  const label = (meta.quality_report || {}).quality_label || 'Good';
  const qbEl  = document.getElementById('db-quality-badge');
  qbEl.textContent = `${label} · ${score}`;
  qbEl.className   = `quality-badge qb-${label.toLowerCase()}`;

  // Filters
  buildFilters(dashboard.filters || []);

  // KPIs + Charts
  renderKPIs(dashboard.kpis   || []);
  renderCharts(dashboard.charts || []);

  // Insight panel if available
  if (dashboard.insight_panel) showInsightBanner(dashboard.insight_panel, true);
}

// ── KPI rendering ────────────────────────────────────────────
function renderKPIs(kpis, animate = false) {
  const grid = document.getElementById('kpi-grid');
  if (!kpis.length) {
    grid.innerHTML = '<p style="color:var(--tx3);font-size:0.82rem;">No metrics available</p>';
    return;
  }
  grid.innerHTML = kpis.map(k => `
    <div class="kpi-card ${animate ? 'updated' : ''} fade-in">
      <div class="kpi-label">${k.label || k.id || '–'}</div>
      <div class="kpi-value">${fmtNum(k.value)}</div>
      ${k.mean ? `<div class="kpi-sub">Avg ${fmtNum(k.mean)}</div>` : ''}
    </div>`).join('');
}

// ── Chart rendering ──────────────────────────────────────────
function renderCharts(charts) {
  const grid = document.getElementById('charts-grid');
  if (!charts.length) {
    grid.innerHTML = '<p style="color:var(--tx3);font-size:0.82rem;">No charts generated</p>';
    return;
  }
  grid.innerHTML = '';
  charts.forEach((chart, idx) => {
    const id   = `chart-${idx}`;
    const type = (chart.type || '').toLowerCase();
    // Full-width: line, heatmap, grouped bar with many series, box
    const isWide = type === 'line' || type === 'heatmap' || type === 'box' || idx === 0;
    const height = type === 'heatmap' ? 320 : type === 'box' ? 300 : isWide ? 280 : 240;
    const card = document.createElement('div');
    card.className = `chart-card fade-in${isWide ? ' full-width' : ''}`;
    card.innerHTML = `
      <div class="chart-header">
        <span class="chart-title">${chart.title || `Chart ${idx + 1}`}</span>
        <span class="chart-type-badge">${(chart.type || 'CHART').toUpperCase()}</span>
      </div>
      <div class="chart-body">
        <div id="${id}" style="height:${height}px;"></div>
      </div>`;
    grid.appendChild(card);
    renderChart(id, chart);
  });
}

// ── Filter sidebar ───────────────────────────────────────────
function buildFilters(filters) {
  const container = document.getElementById('filters-container');
  if (!filters.length) {
    container.innerHTML = '<p style="color:var(--tx3);font-size:0.8rem;">No filter dimensions detected</p>';
    return;
  }

  container.innerHTML = filters.map(f => {
    if (f.type === 'multiselect') {
      const opts = (f.options || []).map(opt => `
        <label class="filter-option">
          <input type="checkbox" data-col="${f.column}" data-val="${opt}"
            onchange="handleFilterChange(this)" />
          <span class="filter-option-label" title="${opt}">${opt}</span>
        </label>`).join('');
      return `
        <div class="filter-group">
          <div class="filter-group-label">
            <span>${f.label || f.column}</span>
            <span id="fc-count-${f.column}" style="font-size:0.65rem;color:var(--tx3);"></span>
          </div>
          <div class="filter-options">${opts}</div>
        </div>`;
    }
    if (f.type === 'daterange') {
      return `
        <div class="filter-group">
          <div class="filter-group-label">${f.label || f.column}</div>
          <div class="filter-date">
            <input type="date" data-col="${f.column}" data-bound="start"
              value="${(f.min || '').slice(0,10)}" onchange="handleDateFilter(this)" />
            <input type="date" data-col="${f.column}" data-bound="end"
              value="${(f.max || '').slice(0,10)}" onchange="handleDateFilter(this)" />
          </div>
        </div>`;
    }
    return '';
  }).join('');
}

// ── Filter change handlers ───────────────────────────────────
function handleFilterChange(checkbox) {
  const col = checkbox.dataset.col;
  const val = checkbox.dataset.val;

  if (!activeFilters[col]) activeFilters[col] = [];
  if (checkbox.checked) {
    activeFilters[col].push(val);
  } else {
    activeFilters[col] = activeFilters[col].filter(v => v !== val);
    if (!activeFilters[col].length) delete activeFilters[col];
  }

  // Update the count label
  const countEl = document.getElementById(`fc-count-${col}`);
  if (countEl) {
    const n = (activeFilters[col] || []).length;
    countEl.textContent = n ? `${n} selected` : '';
  }

  showClearBtn();
  debouncedApplyFilters();
}

function handleDateFilter(input) {
  const col   = input.dataset.col;
  const bound = input.dataset.bound;
  if (!activeFilters[col] || Array.isArray(activeFilters[col])) {
    activeFilters[col] = {};
  }
  activeFilters[col][bound] = input.value;
  if (!activeFilters[col].start && !activeFilters[col].end) delete activeFilters[col];
  showClearBtn();
  debouncedApplyFilters();
}

function debouncedApplyFilters() {
  clearTimeout(filterDebounce);
  filterDebounce = setTimeout(applyFilters, 350);
}

async function applyFilters() {
  const hasFilters = Object.keys(activeFilters).length > 0;
  const datasetId  = window.DATASET_ID;

  // Show/hide filter tags
  const filterTag = document.getElementById('kpi-filter-label');
  filterTag.style.display = hasFilters ? 'inline-flex' : 'none';

  if (!hasFilters) {
    // Restore original dashboard
    if (dashboardData) {
      renderKPIs(dashboardData.dashboard.kpis || [], true);
      renderCharts(dashboardData.dashboard.charts || []);
      updateRowCount(dashboardData.row_count, false);
    }
    return;
  }

  // Show loading on KPI cards
  document.querySelectorAll('.kpi-card').forEach(c => c.classList.add('updating'));

  try {
    const res = await fetch(`/api/filter/${datasetId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filters: activeFilters }),
    });
    const data = await res.json();

    if (!res.ok) { showToast(data.error || 'Filter failed', 'error'); return; }

    renderKPIs(data.kpis   || [], true);
    renderCharts(data.charts || []);
    updateRowCount(data.row_count, true);

  } catch (e) {
    console.error(e);
    showToast('Filter error — check console', 'error');
  }
}

function updateRowCount(count, filtered) {
  const badge = document.getElementById('filter-row-count');
  const text  = document.getElementById('row-count-text');
  badge.style.display = filtered ? 'inline-flex' : 'none';
  text.textContent    = `${count.toLocaleString()} rows shown`;
}

function clearAllFilters() {
  activeFilters = {};
  document.querySelectorAll('.filter-option input[type="checkbox"]').forEach(cb => cb.checked = false);
  document.querySelectorAll('.filter-date input[type="date"]').forEach(inp => {
    // Reset to original
  });
  document.querySelectorAll('[id^="fc-count-"]').forEach(el => el.textContent = '');
  document.getElementById('clear-filters-btn').style.display = 'none';
  document.getElementById('filter-row-count').style.display  = 'none';
  document.getElementById('kpi-filter-label').style.display  = 'none';
  if (dashboardData) {
    renderKPIs(dashboardData.dashboard.kpis || [], true);
    renderCharts(dashboardData.dashboard.charts || []);
  }
}

function showClearBtn() {
  const btn = document.getElementById('clear-filters-btn');
  btn.style.display = Object.keys(activeFilters).length ? 'flex' : 'none';
}

// ── Sidebar toggle ───────────────────────────────────────────
function toggleSidebar() {
  const sidebar = document.getElementById('filter-sidebar');
  sidebar.classList.toggle('collapsed');
}

// ── Insight banner ───────────────────────────────────────────
function showInsightBanner(text, passed = true) {
  const banner   = document.getElementById('insight-banner');
  const textEl   = document.getElementById('insight-text');
  const validEl  = document.getElementById('insight-validation');
  banner.style.display = 'block';
  textEl.innerHTML = formatMd(text);
  validEl.className = `validation-pill ${passed ? 'vp-passed' : 'vp-failed'}`;
  validEl.textContent = passed ? '✓ Validated' : '⚠ Check results';
  banner.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function dismissInsight() {
  document.getElementById('insight-banner').style.display = 'none';
}

// ── Update dashboard after chat response ─────────────────────
async function refreshDashboardAfterChat(chatResponse) {
  if (!chatResponse.dashboard_updated) return;
  try {
    const res  = await fetch(`/api/dashboard/${window.DATASET_ID}`);
    const data = await res.json();
    dashboardData = data;
    const db = data.dashboard || {};
    renderKPIs(db.kpis   || [], true);
    renderCharts(db.charts || []);
    if (db.insight_panel) {
      showInsightBanner(db.insight_panel, chatResponse.validation?.passed !== false);
    }
  } catch(e) { console.warn('Dashboard refresh skipped', e); }
}

// ── Utilities ────────────────────────────────────────────────
function fmtNum(v) {
  if (v === null || v === undefined) return '–';
  const n = parseFloat(v);
  if (isNaN(n)) return String(v);
  if (Math.abs(n) >= 1e6) return (n / 1e6).toFixed(1) + 'M';
  if (Math.abs(n) >= 1e3) return (n / 1e3).toFixed(1) + 'K';
  return n.toFixed(n % 1 === 0 ? 0 : 2);
}

function formatMd(text) {
  return String(text)
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.*?)\*/g,     '<em>$1</em>')
    .replace(/`(.*?)`/g,       '<code style="background:var(--p-light);padding:0.1em 0.3em;border-radius:4px;font-size:0.85em;">$1</code>')
    .replace(/\n/g,             '<br/>');
}

function showToast(msg, type = 'info', ms = 4000) {
  const icons = { success:'✅', error:'❌', info:'ℹ️', warning:'⚠️' };
  const c = document.getElementById('toast-container');
  const t = document.createElement('div');
  t.className = `toast ${type}`;
  t.innerHTML = `<span>${icons[type]||'ℹ️'}</span><span>${msg}</span>`;
  c.appendChild(t);
  setTimeout(() => { t.style.opacity='0'; t.style.transition='opacity 0.3s'; setTimeout(()=>t.remove(), 300); }, ms);
}
