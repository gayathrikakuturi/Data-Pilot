/* ============================================================
   chat.js — floating chat FAB + overlay panel
   ============================================================ */

let chatOpen        = false;
let chatHistory     = [];
let chatBusy        = false;
let tooltipTimer    = null;

const SUGGESTIONS = [
  'Why did profit decrease in Q3?',
  'Which products drive the most revenue?',
  'Compare regions by sales',
  'Show monthly trend',
  'Is discount affecting profit?',
  'Top 5 categories by revenue',
];

// ── Boot ─────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  initSuggestions();
  appendAIMsg(
    `👋 Hi! I'm your DataPilot AI.\n\nAsk me anything about your dataset — trends, comparisons, anomalies, or specific metrics.\n\nI'll update your dashboard based on my analysis.`
  );

  // Auto-show tooltip after 2s
  setTimeout(() => {
    const wrapper = document.getElementById('chat-fab-wrapper');
    if (wrapper && !chatOpen) {
      wrapper.classList.add('show-tooltip');
      setTimeout(() => wrapper.classList.remove('show-tooltip'), 3000);
    }
  }, 2000);
});

// ── Suggestions ──────────────────────────────────────────────
function initSuggestions() {
  const container = document.getElementById('suggestions-chips');
  if (!container) return;
  container.innerHTML = SUGGESTIONS.map(q =>
    `<div class="suggestion-chip" onclick="useQuestion('${q.replace(/'/g, "\\'")}')">${q}</div>`
  ).join('');
}

function hideSuggestions() {
  const el = document.getElementById('chat-suggestions');
  if (el) el.style.display = 'none';
}

function useQuestion(q) {
  document.getElementById('chat-input').value = q;
  autoResize(document.getElementById('chat-input'));
  hideSuggestions();
  sendChatMessage();
}

// ── Toggle panel ─────────────────────────────────────────────
function toggleChat() {
  chatOpen = !chatOpen;
  const panel   = document.getElementById('chat-panel');
  const fab     = document.getElementById('chat-fab');
  const fabIcon = document.getElementById('fab-icon');

  panel.classList.toggle('open', chatOpen);
  fab.classList.toggle('open', chatOpen);
  fabIcon.textContent = chatOpen ? '✕' : '💬';

  if (chatOpen) {
    scrollMessages();
    setTimeout(() => document.getElementById('chat-input')?.focus(), 300);
  }
}

// ── Send message ─────────────────────────────────────────────
async function sendChatMessage() {
  if (chatBusy) return;
  const input = document.getElementById('chat-input');
  const query = input.value.trim();
  if (!query) return;

  chatBusy = true;
  input.value = '';
  input.style.height = 'auto';
  document.getElementById('chat-send-btn').disabled = true;
  hideSuggestions();   // ← hide chips the moment user sends

  appendUserMsg(query);
  const typingEl = showTyping();

  try {
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        dataset_id: window.DATASET_ID,
        query,
        conversation_history: chatHistory,
      }),
    });
    const data = await res.json();
    removeTyping(typingEl);

    if (!res.ok) {
      appendAIMsg(`❌ ${data.error || 'Something went wrong. Please try again.'}`);
      showToast(data.error || 'Chat failed', 'error');
    } else {
      const insight = data.insights || '⚠️ No narrative generated. See dashboard for computed results.';
      const plan    = data.analysis_plan || {};
      const latency = data.latency_ms ? ` · ${(data.latency_ms/1000).toFixed(1)}s` : '';

      appendAIMsg(insight, data.validation, latency);

      chatHistory = data.conversation_history || [
        ...chatHistory,
        { role: 'user', content: query },
        { role: 'assistant', content: insight },
      ];

      // Update dashboard charts
      if (typeof refreshDashboardAfterChat === 'function') {
        refreshDashboardAfterChat(data);
      }
      // Show insight banner on main dashboard
      if (typeof showInsightBanner === 'function' && insight) {
        showInsightBanner(insight, data.validation?.passed !== false);
      }
      // Show intent as toast
      if (plan.intent) {
        showToast(`🎯 ${plan.intent}`, 'info', 3000);
      }
    }
  } catch (e) {
    console.error(e);
    removeTyping(typingEl);
    appendAIMsg('❌ Network error. Please check your connection.');
    showToast('Network error', 'error');
  } finally {
    chatBusy = false;
    document.getElementById('chat-send-btn').disabled = false;
  }
}

// ── Message renderers ────────────────────────────────────────
function appendUserMsg(text) {
  const msgs = document.getElementById('chat-messages');
  const div  = document.createElement('div');
  div.className = 'msg msg-user';
  div.innerHTML = `
    <div class="msg-bubble">${escHtml(text)}</div>
    <div class="msg-time">${timestamp()}</div>`;
  msgs.appendChild(div);
  scrollMessages();
}

function appendAIMsg(text, validation = null, latency = '') {
  const msgs = document.getElementById('chat-messages');
  const div  = document.createElement('div');
  div.className = 'msg msg-ai';

  let footer = '';
  if (validation || latency) {
    const ok = !validation || validation.passed !== false;
    const retries = validation?.retries > 0 ? ` · ${validation.retries} retry` : '';
    const validBadge = validation
      ? `<span style="color:${ok ? '#34d399' : '#fbbf24'}">${ok ? '✓ Validated' : '⚠ Check results'}${retries}</span>`
      : '';
    footer = `<div style="margin-top:0.4rem;font-size:0.67rem;color:var(--tx3);display:flex;gap:0.5rem;flex-wrap:wrap;">
      ${validBadge}${latency ? `<span>${latency}</span>` : ''}
    </div>`;
  }

  div.innerHTML = `
    <div class="msg-bubble">${formatMd(text)}${footer}</div>
    <div class="msg-time">${timestamp()}</div>`;
  msgs.appendChild(div);
  scrollMessages();
}

function showTyping() {
  const msgs = document.getElementById('chat-messages');
  const div  = document.createElement('div');
  div.className = 'msg msg-ai';
  div.id = 'typing-msg';
  div.innerHTML = `
    <div class="typing-bubble">
      <div class="typing-dot"></div>
      <div class="typing-dot"></div>
      <div class="typing-dot"></div>
      <span style="font-size:0.7rem;color:var(--tx3);margin-left:0.5rem;">Analysing…</span>
    </div>`;
  msgs.appendChild(div);
  scrollMessages();
  return div;
}

function removeTyping(el) {
  if (el && el.parentNode) el.remove();
}

// ── Helpers ──────────────────────────────────────────────────
function scrollMessages() {
  const msgs = document.getElementById('chat-messages');
  if (msgs) msgs.scrollTop = msgs.scrollHeight;
}

function timestamp() {
  return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function escHtml(s) {
  return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

function formatMd(text) {
  return String(text)
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.*?)\*/g,     '<em>$1</em>')
    .replace(/`(.*?)`/g,       '<code style="background:var(--p-light);padding:0.1em 0.3em;border-radius:4px;font-size:0.85em;">$1</code>')
    .replace(/\n/g,             '<br/>');
}

function handleChatKey(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    sendChatMessage();
  } else if (!chatHistory.length) {
    // Hide suggestions as soon as the user starts typing
    hideSuggestions();
  }
}

function autoResize(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 110) + 'px';
}
