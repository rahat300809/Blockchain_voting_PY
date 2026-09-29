/* admin.js — Admin dashboard logic */

document.addEventListener('DOMContentLoaded', () => {
  const loginPanel   = document.getElementById('login-panel');
  const dashboard    = document.getElementById('dashboard');

  // ── Login ────────────────────────────────────────────────
  document.getElementById('btn-admin-login').addEventListener('click', async () => {
    const user = document.getElementById('admin-user').value.trim();
    const pass = document.getElementById('admin-pass').value;
    if (!user || !pass) { showAlert('login-alert', 'Please enter credentials', 'warn'); return; }

    setBtn('btn-admin-login', true, 'Sign In');
    const data = await API.post('/api/admin/login', { username: user, password: pass });
    setBtn('btn-admin-login', false, 'Sign In');

    if (data.ok) {
      loginPanel.classList.add('hidden');
      dashboard.classList.remove('hidden');
      clearAlert('login-alert');
      loadActivityLog();
      loadResults();
    } else {
      showAlert('login-alert', data.msg || 'Login failed', 'error');
    }
  });

  // Enter key on password field
  document.getElementById('admin-pass').addEventListener('keydown', e => {
    if (e.key === 'Enter') document.getElementById('btn-admin-login').click();
  });

  // ── Logout ───────────────────────────────────────────────
  document.getElementById('btn-logout').addEventListener('click', async () => {
    await API.post('/api/admin/logout', {});
    loginPanel.classList.remove('hidden');
    dashboard.classList.add('hidden');
    showAlert('login-alert', 'Logged out successfully', 'success');
  });

  // ── Load voter file ──────────────────────────────────────
  document.getElementById('btn-load-voters').addEventListener('click', async () => {
    const path = document.getElementById('voter-file-path').value.trim();
    setBtn('btn-load-voters', true, 'Load Voter File via C++ Core');
    const data = await API.post('/api/admin/load-voter-file', { path });
    setBtn('btn-load-voters', false, 'Load Voter File via C++ Core');
    writeTerm('term-voters', data.output || data.msg || 'No output', true);
    if (data._status === 401) handleExpired();
  });

  // ── Toggle voting day ────────────────────────────────────
  document.getElementById('btn-toggle-voting').addEventListener('click', async () => {
    setBtn('btn-toggle-voting', true, 'Toggle Voting Day (ON/OFF)');
    const data = await API.post('/api/admin/toggle-voting-day', {});
    setBtn('btn-toggle-voting', false, 'Toggle Voting Day (ON/OFF)');
    writeTerm('term-voters', data.output || data.msg, false);
    if (data._status === 401) handleExpired();
  });

  // ── Add candidate ────────────────────────────────────────
  document.getElementById('btn-add-cand').addEventListener('click', async () => {
    const name = document.getElementById('cand-name').value.trim();
    if (!name) { showAlert('cand-alert', 'Please enter a candidate name', 'warn'); return; }
    if (name.length > 100) { showAlert('cand-alert', 'Name too long (max 100 chars)', 'error'); return; }
    if (/[|\n\r\0]/.test(name)) { showAlert('cand-alert', 'Invalid characters in name', 'error'); return; }

    setBtn('btn-add-cand', true, 'Add Candidate via C++ Core');
    const data = await API.post('/api/admin/add-candidate', { name });
    setBtn('btn-add-cand', false, 'Add Candidate via C++ Core');
    writeTerm('term-cand', data.output || data.msg, true);

    if (data.ok) {
      clearAlert('cand-alert');
      document.getElementById('cand-name').value = '';
      showAlert('cand-alert', `Candidate "${name}" added`, 'success');
    } else {
      showAlert('cand-alert', data.msg || 'Failed', 'error');
    }
    if (data._status === 401) handleExpired();
  });

  // ── View results ─────────────────────────────────────────
  document.getElementById('btn-refresh-results').addEventListener('click', loadResults);

  async function loadResults() {
    const data = await API.get('/api/admin/results');
    if (data.ok) {
      renderResultsChart(data.results, 'results-chart', null, null);
    }
  }

  // ── Integrity check ──────────────────────────────────────
  document.getElementById('btn-verify').addEventListener('click', async () => {
    setBtn('btn-verify', true, 'Run Integrity Check via C++ Core');
    writeTerm('term-integrity', 'Running blockchain integrity verification…', true);
    const data = await API.post('/api/admin/verify-integrity', {});
    setBtn('btn-verify', false, 'Run Integrity Check via C++ Core');
    writeTerm('term-integrity', data.output || data.msg, true);
    if (data._status === 401) handleExpired();
  });

  // ── Audit ────────────────────────────────────────────────
  document.getElementById('btn-audit').addEventListener('click', async () => {
    setBtn('btn-audit', true, 'Generate Audit via C++ Core');
    writeTerm('term-audit', 'Generating full audit…', true);
    const data = await API.post('/api/admin/audit', {});
    setBtn('btn-audit', false, 'Generate Audit via C++ Core');
    writeTerm('term-audit', data.output || data.msg, true);
    if (data._status === 401) handleExpired();
  });

  // ── Resets (with confirmation) ────────────────────────────
  document.getElementById('btn-reset-votes').addEventListener('click', async () => {
    if (!confirm('⚠️ Reset ALL votes? This cannot be undone.')) return;
    setBtn('btn-reset-votes', true, 'Reset Votes');
    const data = await API.post('/api/admin/reset', { type: 'votes' });
    setBtn('btn-reset-votes', false, 'Reset Votes');
    writeTerm('term-danger', data.output || data.msg, true);
    if (data._status === 401) handleExpired();
  });

  document.getElementById('btn-reset-all').addEventListener('click', async () => {
    if (!confirm('⚠️ Reset candidates + votes? Cannot be undone.')) return;
    setBtn('btn-reset-all', true, 'Reset Candidates + Votes');
    const data = await API.post('/api/admin/reset', { type: 'all' });
    setBtn('btn-reset-all', false, 'Reset Candidates + Votes');
    writeTerm('term-danger', data.output || data.msg, true);
    if (data._status === 401) handleExpired();
  });

  document.getElementById('btn-factory').addEventListener('click', async () => {
    const confirm1 = confirm('⚠️ FACTORY RESET — wipes EVERYTHING. This is UNRECOVERABLE. Continue?');
    if (!confirm1) return;
    const word = prompt('Type "CONFIRM" to proceed with factory reset:');
    if (word !== 'CONFIRM') { alert('Cancelled.'); return; }
    setBtn('btn-factory', true, 'Factory Reset');
    const data = await API.post('/api/admin/reset', { type: 'factory' });
    setBtn('btn-factory', false, 'Factory Reset');
    writeTerm('term-danger', data.output || data.msg, true);
    if (data._status === 401) handleExpired();
  });

  // ── Activity log ─────────────────────────────────────────
  document.getElementById('btn-refresh-logs').addEventListener('click', loadActivityLog);

  async function loadActivityLog() {
    const data = await API.get('/api/admin/activity-log');
    if (!data.ok) return;
    const tbody = document.getElementById('log-body');
    tbody.innerHTML = data.logs.map(l => {
      const badge = l.success
        ? '<span class="badge badge-green">OK</span>'
        : '<span class="badge badge-red">FAIL</span>';
      return `<tr>
        <td class="font-mono text-sm">${escHtml(l.ts)}</td>
        <td><span class="badge badge-blue">${escHtml(l.role)}</span></td>
        <td>${escHtml(l.action)}</td>
        <td class="text-sm">${escHtml(l.details)}</td>
        <td>${badge}</td>
        <td class="font-mono text-sm">${escHtml(l.ip || '')}</td>
      </tr>`;
    }).join('');
  }

  // ── Session expired handler ───────────────────────────────
  function handleExpired() {
    dashboard.classList.add('hidden');
    loginPanel.classList.remove('hidden');
    showAlert('login-alert', 'Session expired. Please log in again.', 'warn');
  }
});
