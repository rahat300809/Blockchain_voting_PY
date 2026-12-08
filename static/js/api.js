/* api.js — Shared API utilities for all pages */

const APP_BASE = (typeof window !== 'undefined' && window.APP_BASE) ? window.APP_BASE : '';

function apiUrl(path) {
  if (!path) return APP_BASE || '/';
  if (/^https?:\/\//i.test(path)) return path;
  return APP_BASE + (path.startsWith('/') ? path : '/' + path);
}

const API = {
  async call(url, options = {}) {
    const defaults = {
      method: 'GET',
      headers: { 'Content-Type': 'application/json' },
    };
    const conf = { ...defaults, ...options };
    if (conf.body && typeof conf.body === 'object') {
      conf.body = JSON.stringify(conf.body);
    }
    try {
      const r = await fetch(apiUrl(url), conf);
      if (r.status === 401) {
        // Session expired
        const data = await r.json();
        return { ok: false, msg: data.msg || 'Session expired', _status: 401 };
      }
      return await r.json();
    } catch (e) {
      return { ok: false, msg: `Network error: ${e.message}` };
    }
  },

  post(url, body) { return this.call(url, { method: 'POST', body }); },
  get(url)        { return this.call(url); },
};

/* ── UI helpers ─────────────────────────────────────────── */
function showAlert(containerId, msg, type = 'error') {
  const el = document.getElementById(containerId);
  if (!el) return;
  const icons = { success: '✅', error: '❌', info: 'ℹ️', warn: '⚠️' };
  el.innerHTML = `<div class="alert alert-${type}">${icons[type] || ''} ${escHtml(msg)}</div>`;
}

function clearAlert(containerId) {
  const el = document.getElementById(containerId);
  if (el) el.innerHTML = '';
}

function escHtml(s) {
  return String(s)
    .replace(/&/g,'&amp;').replace(/</g,'&lt;')
    .replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function writeTerm(id, text, clear = false) {
  const el = document.getElementById(id);
  if (!el) return;
  if (clear) el.textContent = '';
  // Colorize lines
  const lines = text.split('\n').map(l => {
    if (l.includes('[SUCCESS]') || l.includes('[OK]') || l.includes('CLEAN'))
      return `<span class="ok">${escHtml(l)}</span>`;
    if (l.includes('[ERROR]') || l.includes('[TAMPER]') || l.includes('[!!!]') || l.includes('COMPROMISED'))
      return `<span class="error">${escHtml(l)}</span>`;
    if (l.includes('[DENIED]') || l.includes('[WARNING]') || l.includes('[INFO]'))
      return `<span class="warn">${escHtml(l)}</span>`;
    return escHtml(l);
  });
  el.innerHTML = lines.join('\n');
  el.scrollTop = el.scrollHeight;
}

function setBtn(id, loading, text) {
  const el = document.getElementById(id);
  if (!el) return;
  el.disabled = loading;
  el.innerHTML = loading
    ? `<span class="spinner"></span> Processing…`
    : text;
}

/* ── Tabs ───────────────────────────────────────────────── */
function initTabs(scope = document) {
  scope.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const parent = btn.closest('.tabs').parentElement;
      parent.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      parent.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
      btn.classList.add('active');
      const panel = parent.querySelector(`[data-panel="${btn.dataset.tab}"]`);
      if (panel) panel.classList.add('active');
    });
  });
}

document.addEventListener('DOMContentLoaded', () => initTabs());

/* ── Results chart renderer ─────────────────────────────── */
function renderResultsChart(results, containerId, totalId, leaderBannerId) {
  const chart = document.getElementById(containerId);
  if (!chart) return;

  const entries = Object.entries(results);
  if (entries.length === 0) {
    chart.innerHTML = '<p class="text-muted text-sm">No candidates / votes yet.</p>';
    return;
  }

  const total = entries.reduce((s, [, v]) => s + v, 0);
  const max   = Math.max(...entries.map(([, v]) => v), 1);

  chart.innerHTML = entries.map(([name, count]) => {
    const pct = ((count / max) * 100).toFixed(1);
    return `<div class="result-row">
      <div class="name">${escHtml(name)}</div>
      <div class="bar-track">
        <div class="bar-fill" style="width:${pct}%"></div>
      </div>
      <div class="count">${count}</div>
    </div>`;
  }).join('');

  if (totalId) {
    const el = document.getElementById(totalId);
    if (el) el.textContent = `Total votes cast: ${total}`;
  }

  if (leaderBannerId && total > 0) {
    const [leaderName, leaderCount] = entries.reduce(
      (best, cur) => cur[1] > best[1] ? cur : best, ['', 0]);
    const banner = document.getElementById(leaderBannerId);
    if (banner) {
      banner.classList.remove('hidden');
      document.getElementById('leader-name').textContent  = leaderName;
      document.getElementById('leader-votes').textContent = leaderCount;
    }
  }
}
