/* upload.js — Handles file selection, drag-and-drop, and upload flow */

let conversationHistory = [];

function showToast(message, type = 'info', duration = 4000) {
  const container = document.getElementById('toast-container');
  const toast = document.createElement('div');
  const icons = { success: '✅', error: '❌', info: 'ℹ️', warning: '⚠️' };
  toast.className = `toast ${type}`;
  toast.innerHTML = `<span style="font-size:1.1rem;">${icons[type] || 'ℹ️'}</span><span style="font-size:0.875rem;">${message}</span>`;
  container.appendChild(toast);
  setTimeout(() => { toast.style.opacity = '0'; toast.style.transition = 'opacity 0.3s'; setTimeout(() => toast.remove(), 300); }, duration);
}

function setStep(stepId, state) {
  const el = document.getElementById(stepId);
  if (!el) return;
  el.className = `step ${state}`;
  if (state === 'done') el.textContent = '✓ ' + el.textContent.replace('✓ ', '');
}

function activateStep(stepId) { setStep(stepId, 'active'); }
function completeStep(stepId) { setStep(stepId, 'done'); }

function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

async function uploadFile(file) {
  const uploadZone = document.getElementById('upload-zone');
  const processingOverlay = document.getElementById('processing-overlay');
  const resultDiv = document.getElementById('upload-result');

  uploadZone.style.display = 'none';
  processingOverlay.style.display = 'block';

  // Animate through steps
  activateStep('step-upload');
  await sleep(400);

  const formData = new FormData();
  formData.append('file', file);

  completeStep('step-upload');
  activateStep('step-clean');
  await sleep(300);
  activateStep('step-quality');

  try {
    const response = await fetch('/api/upload', { method: 'POST', body: formData });
    const data = await response.json();

    completeStep('step-clean');
    completeStep('step-quality');
    activateStep('step-schema');
    await sleep(200);
    completeStep('step-schema');
    activateStep('step-dashboard');
    await sleep(300);
    completeStep('step-dashboard');

    await sleep(300);
    processingOverlay.style.display = 'none';

    if (!response.ok) {
      showToast(data.error || 'Upload failed', 'error');
      uploadZone.style.display = 'block';
      return;
    }

    // Show result
    resultDiv.style.display = 'block';
    renderUploadResult(data);
    showToast('Dataset processed successfully! Dashboard ready.', 'success');

    // Auto-redirect after 2s
    setTimeout(() => {
      window.location.href = `/dashboard/${data.dataset_id}`;
    }, 2200);

  } catch (err) {
    console.error(err);
    processingOverlay.style.display = 'none';
    uploadZone.style.display = 'block';
    showToast('Network error. Please try again.', 'error');
  }
}

function renderUploadResult(data) {
  const resultDiv = document.getElementById('upload-result');
  const qualityColor = {
    'Excellent': '#34d399',
    'Good': '#818cf8',
    'Fair': '#fbbf24',
    'Poor': '#fb7185',
  }[data.quality_label] || '#a78bfa';

  resultDiv.innerHTML = `
    <div class="result-card">
      <div class="result-header">
        <div>
          <div style="font-weight:700;font-size:1rem;margin-bottom:0.25rem;">✅ ${data.original_filename}</div>
          <div style="font-size:0.8rem;color:var(--text-muted);">${data.dataset_summary || 'Dataset processed successfully'}</div>
        </div>
        <div style="text-align:center;">
          <div style="font-size:2rem;font-weight:800;color:${qualityColor};">${Math.round(data.quality_score)}</div>
          <div style="font-size:0.7rem;color:var(--text-muted);">${data.quality_label}</div>
        </div>
      </div>
      <div class="result-stats">
        <div class="stat-box"><div class="val">${data.row_count?.toLocaleString()}</div><div class="lbl">Rows</div></div>
        <div class="stat-box"><div class="val">${data.column_count}</div><div class="lbl">Columns</div></div>
        <div class="stat-box"><div class="val">${data.measures?.length || 0}</div><div class="lbl">Measures</div></div>
        <div class="stat-box"><div class="val">${data.dimensions?.length || 0}</div><div class="lbl">Dimensions</div></div>
      </div>
      <p style="font-size:0.8rem;color:var(--text-muted);margin-bottom:1rem;text-align:center;">
        Redirecting to dashboard in 2 seconds… <span class="spinner" style="vertical-align:middle;"></span>
      </p>
      <a href="/dashboard/${data.dataset_id}" class="btn btn-primary btn-lg" style="width:100%;justify-content:center;">
        Open Dashboard →
      </a>
    </div>`;
}

function handleFileSelect(input) {
  const file = input.files[0];
  if (file) uploadFile(file);
}

function handleDrop(event) {
  event.preventDefault();
  document.getElementById('upload-zone').classList.remove('dragover');
  const file = event.dataTransfer.files[0];
  if (!file) return;
  const ext = file.name.split('.').pop().toLowerCase();
  if (!['csv', 'xlsx', 'xls'].includes(ext)) {
    showToast('Only CSV and Excel files are supported', 'warning');
    return;
  }
  uploadFile(file);
}

async function loadSample() {
  const btn = document.getElementById('sample-btn');
  btn.textContent = 'Loading…';
  btn.style.pointerEvents = 'none';

  try {
    const response = await fetch('/data/sample/sales_data.csv');
    const text = await response.text();
    const blob = new Blob([text], { type: 'text/csv' });
    const file = new File([blob], 'sales_data.csv', { type: 'text/csv' });
    uploadFile(file);
  } catch (err) {
    showToast('Could not load sample dataset', 'error');
    btn.textContent = 'Try Sample Dataset';
    btn.style.pointerEvents = '';
  }
}
