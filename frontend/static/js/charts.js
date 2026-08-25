/* charts.js — Plotly.js rendering helpers — Light Theme + Rich Chart Types */

// ── Light-theme Plotly base layout ─────────────────────────────
const PLOTLY_LAYOUT_BASE = {
  paper_bgcolor: 'rgba(0,0,0,0)',
  plot_bgcolor:  '#fafbff',
  font: { family: 'Inter, sans-serif', color: '#4b5563', size: 12 },
  margin: { t: 16, r: 16, b: 48, l: 56 },
  xaxis: {
    gridcolor: 'rgba(99,102,241,0.08)',
    linecolor: 'rgba(99,102,241,0.18)',
    tickcolor: 'rgba(99,102,241,0.18)',
    tickfont:  { color: '#6b7280', size: 11 },
    zeroline:  false,
  },
  yaxis: {
    gridcolor: 'rgba(99,102,241,0.08)',
    linecolor: 'rgba(99,102,241,0.18)',
    tickcolor: 'rgba(99,102,241,0.18)',
    tickfont:  { color: '#6b7280', size: 11 },
    zeroline:  false,
  },
  legend: {
    bgcolor: 'rgba(255,255,255,0.85)',
    bordercolor: 'rgba(99,102,241,0.12)',
    borderwidth: 1,
    font: { color: '#4b5563', size: 11 },
  },
  hoverlabel: {
    bgcolor: '#1e1b4b',
    bordercolor: 'rgba(99,102,241,0.5)',
    font: { color: '#f5f7ff', size: 12 },
  },
  colorway: ['#6366f1','#06b6d4','#10b981','#f59e0b','#f43f5e','#8b5cf6','#ec4899','#14b8a6'],
};

const PLOTLY_CONFIG = {
  displayModeBar: true,
  displaylogo:    false,
  modeBarButtonsToRemove: ['pan2d', 'lasso2d', 'select2d', 'resetScale2d'],
  responsive: true,
  toImageButtonOptions: { format: 'png', scale: 2 },
};

// ── Accent color palette ────────────────────────────────────────
const PALETTE = [
  '#6366f1','#06b6d4','#10b981','#f59e0b',
  '#f43f5e','#8b5cf6','#ec4899','#14b8a6',
];

// ── Main render function ─────────────────────────────────────────
function renderChart(containerId, spec) {
  const el = document.getElementById(containerId);
  if (!el) return;

  const chartType = (spec.type || '').toLowerCase();
  let layout = deepMerge(PLOTLY_LAYOUT_BASE, spec.layout || {});

  // Per-chart-type layout tweaks
  if (chartType === 'heatmap') {
    layout.margin = { t: 20, r: 80, b: 80, l: 90 };
    layout.plot_bgcolor = '#fafbff';
  }
  if (chartType === 'box') {
    layout.showlegend = false;
    layout.boxmode = 'group';
  }
  if (chartType === 'pie' || chartType === 'donut') {
    layout.plot_bgcolor = 'rgba(0,0,0,0)';
    layout.margin = { t: 16, r: 16, b: 32, l: 16 };
  }

  const traces = (spec.traces || []).map((trace, idx) => {
    const t = Object.assign({}, trace);

    // Auto-color assignment
    if (!t.marker) t.marker = {};
    if (!t.marker.color && chartType !== 'heatmap') {
      t.marker.color = PALETTE[idx % PALETTE.length];
    }
    if (t.type === 'line' || t.mode?.includes('lines')) {
      if (!t.line) t.line = {};
      if (!t.line.color) t.line.color = PALETTE[idx % PALETTE.length];
      t.line.width = t.line.width ?? 2.5;
    }

    // Scatter markers
    if (t.mode === 'markers') {
      t.marker.size   = t.marker.size ?? 6;
      t.marker.opacity = t.marker.opacity ?? 0.75;
      t.marker.line = { color: '#fff', width: 0.5 };
    }

    // Histogram
    if (t.type === 'histogram') {
      t.marker.color   = t.marker.color || PALETTE[0];
      t.marker.opacity = t.marker.opacity ?? 0.85;
      t.marker.line    = { color: '#fff', width: 0.5 };
    }

    // Line area fill
    if (chartType === 'line' || t.mode?.includes('lines')) {
      t.fill = t.fill ?? 'tozeroy';
      t.fillcolor = t.fillcolor ?? (PALETTE[idx % PALETTE.length] + '18');
    }

    // Pie / donut
    if (t.type === 'pie') {
      t.hole        = t.hole ?? 0.4;
      t.marker      = t.marker ?? {};
      t.marker.colors = t.marker.colors ?? PALETTE;
      t.textinfo    = t.textinfo ?? 'percent+label';
      t.hoverinfo   = 'label+percent+value';
    }

    return t;
  });

  try {
    Plotly.newPlot(el, traces, layout, PLOTLY_CONFIG);
  } catch (err) {
    console.error('Plotly render error:', err, spec);
    el.innerHTML = `<div style="color:var(--tx3);font-size:0.8rem;padding:1rem;text-align:center;">
      ⚠️ Chart could not render
    </div>`;
  }
}

// ── Update existing chart (reactive) ────────────────────────────
function updateChart(containerId, spec) {
  const el = document.getElementById(containerId);
  if (!el || !el.data) { renderChart(containerId, spec); return; }
  const layout = deepMerge(PLOTLY_LAYOUT_BASE, spec.layout || {});
  Plotly.react(el, spec.traces || [], layout, PLOTLY_CONFIG);
}

// ── Utilities ────────────────────────────────────────────────────
function formatNumber(val, decimals = 2) {
  if (val === null || val === undefined) return '–';
  const n = parseFloat(val);
  if (isNaN(n)) return '–';
  if (Math.abs(n) >= 1_000_000) return (n / 1_000_000).toFixed(1) + 'M';
  if (Math.abs(n) >= 1_000)     return (n / 1_000).toFixed(1) + 'K';
  return n % 1 === 0 ? n.toString() : n.toFixed(decimals);
}

function deepMerge(base, override) {
  const out = Object.assign({}, base);
  for (const [k, v] of Object.entries(override)) {
    if (v && typeof v === 'object' && !Array.isArray(v) && base[k] && typeof base[k] === 'object') {
      out[k] = deepMerge(base[k], v);
    } else {
      out[k] = v;
    }
  }
  return out;
}
