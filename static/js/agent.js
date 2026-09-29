/* agent.js — Polling Agent panel logic */

document.addEventListener('DOMContentLoaded', () => {
  const loginPanel = document.getElementById('login-panel');
  const dashboard  = document.getElementById('dashboard');
  let otpTimer     = null;
  const otpHistory = [];

  // ── Login ────────────────────────────────────────────────
  document.getElementById('btn-agent-login').addEventListener('click', async () => {
    const user = document.getElementById('agent-user').value.trim();
    const pass = document.getElementById('agent-pass').value;
    if (!user || !pass) { showAlert('login-alert', 'Please enter credentials', 'warn'); return; }

    setBtn('btn-agent-login', true, 'Sign In');
    const data = await API.post('/api/agent/login', { username: user, password: pass });
    setBtn('btn-agent-login', false, 'Sign In');

    if (data.ok) {
      loginPanel.classList.add('hidden');
      dashboard.classList.remove('hidden');
      clearAlert('login-alert');
    } else {
      showAlert('login-alert', data.msg || 'Login failed', 'error');
    }
  });

  document.getElementById('agent-pass').addEventListener('keydown', e => {
    if (e.key === 'Enter') document.getElementById('btn-agent-login').click();
  });

  // ── Logout ───────────────────────────────────────────────
  document.getElementById('btn-logout').addEventListener('click', async () => {
    await API.post('/api/agent/logout', {});
    dashboard.classList.add('hidden');
    loginPanel.classList.remove('hidden');
    clearOtpTimer();
  });

  // ── Issue OTP ────────────────────────────────────────────
  document.getElementById('btn-issue-otp').addEventListener('click', async () => {
    const voterNum   = document.getElementById('voter-num').value.trim();
    const fingerprint= document.getElementById('voter-fp').value.trim();

    if (!voterNum || !fingerprint) {
      showAlert('otp-alert', 'Please enter voter number and fingerprint', 'warn');
      return;
    }

    clearAlert('otp-alert');
    setBtn('btn-issue-otp', true, 'Verify & Issue OTP via C++ Core');
    writeTerm('term-agent', 'Contacting C++ core to verify voter…', true);

    const data = await API.post('/api/agent/issue-otp', {
      voter_num: voterNum, fingerprint
    });
    setBtn('btn-issue-otp', false, 'Verify &amp; Issue OTP via C++ Core');
    writeTerm('term-agent', data.output || data.msg || 'No output', true);

    if (data.ok && data.otp) {
      // Show OTP display
      document.getElementById('otp-result-empty').classList.add('hidden');
      document.getElementById('otp-display').classList.remove('hidden');
      document.getElementById('otp-code').textContent = data.otp;

      // Mask for history (show only last 2 digits)
      const masked = '****' + data.otp.slice(-2);
      otpHistory.unshift({ voterNum, masked, time: new Date().toLocaleTimeString() });
      renderOtpHistory();

      // Start countdown timer (5 min = 300s)
      clearOtpTimer();
      startOtpCountdown(300);
      showAlert('otp-alert', 'OTP issued successfully. Communicate verbally to voter.', 'success');

      // Clear fields
      document.getElementById('voter-num').value = '';
      document.getElementById('voter-fp').value  = '';
    } else {
      document.getElementById('otp-result-empty').classList.remove('hidden');
      document.getElementById('otp-display').classList.add('hidden');
      showAlert('otp-alert', data.msg || 'OTP issuance failed. Check C++ output.', 'error');
      if (data._status === 401) handleExpired();
    }
  });

  // ── OTP countdown timer ──────────────────────────────────
  function startOtpCountdown(seconds) {
    let remaining = seconds;
    const countEl = document.getElementById('countdown');
    function tick() {
      const m = String(Math.floor(remaining / 60)).padStart(1, '0');
      const s = String(remaining % 60).padStart(2, '0');
      if (countEl) countEl.textContent = `${m}:${s}`;
      if (remaining <= 0) {
        clearOtpTimer();
        if (countEl) countEl.textContent = 'EXPIRED';
        document.getElementById('otp-code').textContent = '------';
        document.getElementById('otp-code').style.color = 'var(--red)';
        showAlert('otp-alert', 'OTP has expired. Issue a new one if needed.', 'warn');
        return;
      }
      remaining--;
      otpTimer = setTimeout(tick, 1000);
    }
    tick();
  }

  function clearOtpTimer() {
    if (otpTimer) { clearTimeout(otpTimer); otpTimer = null; }
    const countEl = document.getElementById('countdown');
    if (countEl) countEl.textContent = '5:00';
    const codeEl = document.getElementById('otp-code');
    if (codeEl) codeEl.style.color = '';
  }

  // ── OTP history table ────────────────────────────────────
  function renderOtpHistory() {
    const tbody = document.getElementById('otp-history');
    if (!tbody) return;
    tbody.innerHTML = otpHistory.slice(0, 20).map(h => `
      <tr>
        <td>${escHtml(h.voterNum)}</td>
        <td class="font-mono">${escHtml(h.masked)}</td>
        <td class="text-muted text-sm">${escHtml(h.time)}</td>
      </tr>`).join('');
  }

  // ── Session expired ──────────────────────────────────────
  function handleExpired() {
    dashboard.classList.add('hidden');
    loginPanel.classList.remove('hidden');
    showAlert('login-alert', 'Session expired. Please log in again.', 'warn');
    clearOtpTimer();
  }
});
