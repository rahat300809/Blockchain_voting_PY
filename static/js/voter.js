/* voter.js — Voter portal logic */

document.addEventListener('DOMContentLoaded', () => {
  const authPanel     = document.getElementById('auth-panel');
  const voterDashboard= document.getElementById('voter-dashboard');
  let voterSecret     = '';
  let voterPub        = '';

  // ── Register ─────────────────────────────────────────────
  document.getElementById('btn-register').addEventListener('click', async () => {
    const voterNum   = document.getElementById('reg-voter-num').value.trim();
    const fingerprint= document.getElementById('reg-fp').value.trim();

    if (!voterNum || !fingerprint) {
      showAlert('reg-alert', 'Please enter both fields', 'warn'); return;
    }

    clearAlert('reg-alert');
    setBtn('btn-register', true, 'Register via C++ Core');

    const data = await API.post('/api/voter/register', { voter_num: voterNum, fingerprint });
    setBtn('btn-register', false, 'Register via C++ Core');
    writeTerm('term-reg', data.output || data.msg || '', true);

    if (data.ok && data.secret_key) {
      document.getElementById('secret-display').classList.remove('hidden');
      document.getElementById('secret-key-val').textContent = data.secret_key;
      showAlert('reg-alert', 'Account created! Copy your secret key before leaving this page.', 'success');
    } else {
      showAlert('reg-alert', data.msg || 'Registration failed. Check C++ output below.', 'error');
    }
  });

  // ── Copy secret key ──────────────────────────────────────
  document.getElementById('btn-copy-key').addEventListener('click', () => {
    const key = document.getElementById('secret-key-val').textContent;
    navigator.clipboard.writeText(key).then(() => {
      document.getElementById('btn-copy-key').textContent = '✓ Copied!';
      setTimeout(() => {
        document.getElementById('btn-copy-key').innerHTML = '📋 Copy Key';
      }, 2000);
    });
  });

  // ── Login ────────────────────────────────────────────────
  document.getElementById('btn-voter-login').addEventListener('click', async () => {
    const secret     = document.getElementById('secret-input').value.trim();
    const fingerprint= document.getElementById('login-fp').value.trim();

    if (!secret || !fingerprint) {
      showAlert('login-alert', 'Please enter both fields', 'warn'); return;
    }

    clearAlert('login-alert');
    setBtn('btn-voter-login', true, 'Login via C++ Core');
    const data = await API.post('/api/voter/login', { secret_key: secret, fingerprint });
    setBtn('btn-voter-login', false, 'Login via C++ Core');

    if (data.ok) {
      voterSecret = secret;
      voterPub    = data.voter_pub;
      authPanel.classList.add('hidden');
      voterDashboard.classList.remove('hidden');
      document.getElementById('pub-addr-label').textContent =
        voterPub.substring(0, 20) + '…';
      loadCandidates();
    } else {
      showAlert('login-alert', data.msg || 'Login failed', 'error');
    }
  });

  document.getElementById('login-fp').addEventListener('keydown', e => {
    if (e.key === 'Enter') document.getElementById('btn-voter-login').click();
  });

  // ── Logout ───────────────────────────────────────────────
  document.getElementById('btn-voter-logout').addEventListener('click', async () => {
    await API.post('/api/voter/logout', {});
    voterSecret = '';
    voterPub    = '';
    voterDashboard.classList.add('hidden');
    authPanel.classList.remove('hidden');
  });

  // ── Load candidates ──────────────────────────────────────
  async function loadCandidates() {
    const data = await API.get('/api/voter/candidates');
    const sel  = document.getElementById('cand-select');
    const list = document.getElementById('candidate-list');

    if (data.ok && data.candidates.length > 0) {
      sel.innerHTML = data.candidates.map((c, i) =>
        `<option value="${i+1}">${escHtml(c)}</option>`
      ).join('');
      list.innerHTML = data.candidates.map((c, i) =>
        `<div style="padding:10px 0;border-bottom:1px solid var(--border);font-size:.9rem">
          <strong>${i+1}.</strong> ${escHtml(c)}
        </div>`
      ).join('');
    } else {
      sel.innerHTML = '<option value="">No candidates registered yet</option>';
      list.innerHTML = '<p class="text-muted text-sm">No candidates have been added by Admin yet.</p>';
    }
  }

  // ── Cast vote ─────────────────────────────────────────────
  document.getElementById('btn-cast-vote').addEventListener('click', async () => {
    const otp      = document.getElementById('otp-input').value.trim();
    const fp       = document.getElementById('fp-input').value.trim();
    const candIdx  = document.getElementById('cand-select').value;

    if (!otp || !fp || !candIdx) {
      showAlert('vote-alert', 'Please fill in all fields: OTP, fingerprint, and candidate', 'warn');
      return;
    }
    if (otp.length !== 6 || !/^\d+$/.test(otp)) {
      showAlert('vote-alert', 'OTP must be exactly 6 digits', 'error'); return;
    }

    if (!confirm('You are about to cast your vote. This action is irreversible. Proceed?')) return;

    clearAlert('vote-alert');
    setBtn('btn-cast-vote', true, 'Cast Encrypted Vote via C++ Core');
    writeTerm('term-vote', 'Sending vote to C++ blockchain core…', true);

    const data = await API.post('/api/voter/cast-vote', {
      otp,
      fingerprint: fp,
      candidate_index: parseInt(candIdx, 10)
    });
    setBtn('btn-cast-vote', false, 'Cast Encrypted Vote via C++ Core');
    writeTerm('term-vote', data.output || data.msg || '', true);

    if (data.ok) {
      showAlert('vote-alert', '✅ Vote cast successfully! Use "Verify My Vote" to confirm on blockchain.', 'success');
      document.getElementById('btn-cast-vote').disabled = true;
      document.getElementById('otp-input').value = '';
      document.getElementById('fp-input').value  = '';
    } else {
      showAlert('vote-alert', data.msg || 'Vote failed. Check the C++ output.', 'error');
      if (data._status === 401) {
        voterDashboard.classList.add('hidden');
        authPanel.classList.remove('hidden');
        showAlert('login-alert', 'Session expired. Please log in again.', 'warn');
      }
    }
  });

  // ── Verify vote ──────────────────────────────────────────
  document.getElementById('btn-verify-vote').addEventListener('click', async () => {
    const fp = document.getElementById('verify-fp').value.trim();
    if (!fp) { writeTerm('term-verify', 'Please enter your fingerprint code first.', true); return; }

    writeTerm('term-verify', 'Scanning blockchain for your vote…', true);
    setBtn('btn-verify-vote', true, 'Verify via C++ Core');

    const data = await API.post('/api/voter/verify', { fingerprint: fp });
    setBtn('btn-verify-vote', false, 'Verify via C++ Core');
    writeTerm('term-verify', data.output || data.msg || '', true);
  });
});
