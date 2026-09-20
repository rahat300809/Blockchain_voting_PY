"""
voting_core.py — Shared Reactive Library for all Blockchain Voting System GUIs
Provides SQLite reactive state sync, C++ bridge with automatic output parsing,
modern dark-mode tokens, and unified widget helpers.
"""

import os, sys, subprocess, sqlite3, threading, re, time, secrets, hashlib, hmac, queue
import tkinter as tk
from datetime import datetime

try:
    import customtkinter as ctk
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
except ImportError:
    print("[!] pip install customtkinter")
    sys.exit(1)

try:
    import matplotlib
    matplotlib.use("TkAgg")
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    USE_MPL = True
except ImportError:
    USE_MPL = False

# ── Paths ─────────────────────────────────────────────────────────────
BASE_DIR  = os.path.dirname(os.path.abspath(__file__))
DB_PATH   = os.path.join(BASE_DIR, "voting_system.db")
ADMIN_EXE = os.path.join(BASE_DIR, "admin.exe")
AGENT_EXE = os.path.join(BASE_DIR, "agent.exe")
VOTER_EXE = os.path.join(BASE_DIR, "voter.exe")
WIN_FLAG  = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

# ── Modern Cyberpunk / Obsidian Dark Palette ──────────────────────────
BG        = "#0a0e17" # Deep space dark
BG_SEC    = "#0f1422" # Secondary dark
CARD      = "#131b2e" # Primary card surface
CARD2     = "#1a243c" # Elevated card / inputs
CARD_HOV  = "#243254" # Card hover
BORDER    = "#23304a" # Card border
BORDER_LT = "#354870" # Light border
BLUE      = "#2563eb" # Primary sapphire blue
BLUE_LT   = "#3b82f6" # Interactive blue
GREEN     = "#10b981" # Emerald success
GREEN_LT  = "#34d399"
RED       = "#ef4444" # Coral red
RED_LT    = "#f87171"
YELLOW    = "#f59e0b" # Amber gold
YELLOW_LT = "#fbbf24"
ORANGE    = "#f97316" # Vibrant orange
PURPLE    = "#8b5cf6" # Royal purple
CYAN      = "#06b6d4" # Cyan accent
TEXT      = "#f8fafc" # Bright white
TEXT_SEC  = "#cbd5e1" # Slate text
MUTED     = "#818cf8" if False else "#94a3b8" # Soft muted
HL        = "#38bdf8" # Sky highlight

# ═══════════════════════════════════════════════════════════════════════
# REACTIVE DATABASE & SHARED STATE
# ═══════════════════════════════════════════════════════════════════════
class DB:
    def __init__(self):
        self.conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        self.lock = threading.Lock()
        self._init()

    def _init(self):
        with self.lock:
            self.conn.executescript("""
                CREATE TABLE IF NOT EXISTS activity_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT, role TEXT, action TEXT, details TEXT, success INTEGER DEFAULT 1);
                CREATE TABLE IF NOT EXISTS candidates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE, added_at TEXT);
                CREATE TABLE IF NOT EXISTS voter_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    voter_num TEXT, reg_at TEXT);
                CREATE TABLE IF NOT EXISTS otp_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    voter_num TEXT, issued_at TEXT, otp_val TEXT);
                CREATE TABLE IF NOT EXISTS cpp_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT, exe TEXT, inputs TEXT, output TEXT);
                CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, val TEXT);
            """)

            # Cryptographically secure default credentials with unique salts
            admin_salt = secrets.token_hex(16)
            admin_hash = hashlib.sha256((admin_salt + "system").encode('utf-8')).hexdigest()
            agent_salt = secrets.token_hex(16)
            agent_hash = hashlib.sha256((agent_salt + "agentpass").encode('utf-8')).hexdigest()

            defaults = [
                ("voting_day", "CLOSED"),
                ("total_blocks", "0"),
                ("eligible_voters", "0"),
                ("registered_accounts", "0"),
                ("candidates_count", "0"),
                ("votes_cast", "0"),
                ("chain_status", "CLEAN"),
                ("voter_file", "data.txt"),
                ("last_update_ts", str(time.time())),
                ("admin_auth", f"{admin_salt}:{admin_hash}"),
                ("agent_auth", f"{agent_salt}:{agent_hash}"),
            ]
            for k, v in defaults:
                self.conn.execute("INSERT OR IGNORE INTO kv(key,val) VALUES(?,?)", (k, v))
            self.conn.commit()

    def log(self, role, action, details="", ok=True):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.lock:
            self.conn.execute(
                "INSERT INTO activity_log(ts,role,action,details,success) VALUES(?,?,?,?,?)",
                (ts, role, action, str(details)[:200], 1 if ok else 0))
            self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES('last_update_ts',?)",
                             (str(time.time()),))
            self.conn.commit()

    def add_candidate(self, name):
        with self.lock:
            self.conn.execute("INSERT OR IGNORE INTO candidates(name,added_at) VALUES(?,?)",
                (name, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES('last_update_ts',?)",
                             (str(time.time()),))
            self.conn.commit()

    def get_candidates(self):
        with self.lock:
            return [r[0] for r in self.conn.execute(
                "SELECT name FROM candidates ORDER BY id").fetchall()]

    def add_voter(self, voter_num):
        with self.lock:
            self.conn.execute("INSERT INTO voter_sessions(voter_num,reg_at) VALUES(?,?)",
                (voter_num, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES('last_update_ts',?)",
                             (str(time.time()),))
            self.conn.commit()

    def add_otp(self, voter_num, otp):
        with self.lock:
            self.conn.execute("INSERT INTO otp_sessions(voter_num,issued_at,otp_val) VALUES(?,?,?)",
                (voter_num, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), otp))
            self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES('last_update_ts',?)",
                             (str(time.time()),))
            self.conn.commit()

    def set(self, key, val):
        with self.lock:
            self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES(?,?)", (key, str(val)))
            self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES('last_update_ts',?)",
                             (str(time.time()),))
            self.conn.commit()

    def get(self, key, default=""):
        with self.lock:
            r = self.conn.execute("SELECT val FROM kv WHERE key=?", (key,)).fetchone()
            return r[0] if r else default

    def touch(self):
        with self.lock:
            self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES('last_update_ts',?)",
                             (str(time.time()),))
            self.conn.commit()

    def get_last_update_ts(self):
        try:
            with self.lock:
                r = self.conn.execute("SELECT val FROM kv WHERE key='last_update_ts'").fetchone()
                return float(r[0]) if r else 0.0
        except Exception:
            return 0.0

    def clear_candidates(self):
        with self.lock:
            self.conn.execute("DELETE FROM candidates")
            self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES('candidates_count','0')")
            self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES('last_update_ts',?)", (str(time.time()),))
            self.conn.commit()

    def clear_all_for_factory_reset(self):
        with self.lock:
            self.conn.execute("DELETE FROM candidates")
            self.conn.execute("DELETE FROM voter_sessions")
            self.conn.execute("DELETE FROM otp_sessions")
            for k in ["total_blocks", "registered_accounts", "candidates_count", "votes_cast"]:
                self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES(?, '0')", (k,))
            self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES('voting_day', 'CLOSED')")
            self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES('chain_status', 'CLEAN')")
            self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES('last_update_ts',?)", (str(time.time()),))
            self.conn.commit()

    def sync_candidates_from_data(self, cands_list):
        if not cands_list:
            return
        with self.lock:
            existing = set(r[0] for r in self.conn.execute("SELECT name FROM candidates").fetchall())
            new_cands = [c for c in cands_list if c not in existing]
            if new_cands:
                for name in new_cands:
                    self.conn.execute("INSERT OR IGNORE INTO candidates(name,added_at) VALUES(?,?)",
                        (name, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
                self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES('candidates_count',?)",
                                  (str(len(existing) + len(new_cands)),))
                self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES('last_update_ts',?)", (str(time.time()),))
                self.conn.commit()

    def update_from_cpp_output(self, text):
        """Automatically parses C++ blockchain printouts and stores unified state."""
        if not text:
            return
        updates = {}

        m = re.findall(r'Total Blocks\s*:\s*(\d+)', text)
        if m: updates['total_blocks'] = m[-1]

        m = re.findall(r'Eligible Voters\s*:\s*(\d+)', text)
        if m: updates['eligible_voters'] = m[-1]

        m = re.findall(r'Registered Accounts\s*:\s*(\d+)', text)
        if m: updates['registered_accounts'] = m[-1]

        m = re.findall(r'Candidates\s*:\s*(\d+)', text)
        if m: updates['candidates_count'] = m[-1]

        m = re.findall(r'Votes Cast\s*:\s*(\d+)', text)
        if m: updates['votes_cast'] = m[-1]

        if "Voting Day is now CLOSED" in text:
            updates['voting_day'] = "CLOSED"
        elif "Voting Day is now OPEN" in text:
            updates['voting_day'] = "OPEN"
        else:
            m_curr = re.findall(r'Currently:\s*(ON|OFF)', text, re.IGNORECASE)
            if m_curr:
                updates['voting_day'] = "OPEN" if m_curr[-1].upper() == "ON" else "CLOSED"
            else:
                m = re.findall(r'Voting Day\s*:\s*(OPEN|CLOSED)', text, re.IGNORECASE)
                if m: updates['voting_day'] = m[-1].upper()

        m = re.findall(r'from:\s*([^\)\n]+)', text)
        if m: updates['voter_file'] = m[-1].strip()

        if "BLOCKCHAIN INTEGRITY FAILED" in text or "CHAIN COMPROMISED" in text or "[TAMPER]" in text:
            updates['chain_status'] = "COMPROMISED"
        elif "All blocks passed" in text or "Chain is CLEAN" in text:
            updates['chain_status'] = "CLEAN"

        if updates:
            with self.lock:
                changed = False
                for k, v in updates.items():
                    r = self.conn.execute("SELECT val FROM kv WHERE key=?", (k,)).fetchone()
                    if r is None or r[0] != str(v):
                        self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES(?,?)", (k, str(v)))
                        changed = True
                if changed:
                    self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES('last_update_ts',?)",
                                     (str(time.time()),))
                self.conn.commit()

    def get_state(self):
        with self.lock:
            rows = self.conn.execute("SELECT key, val FROM kv").fetchall()
            d = {r[0]: r[1] for r in rows}
            return {
                "voting_day":          d.get("voting_day", "CLOSED").upper(),
                "total_blocks":        int(d.get("total_blocks", 0)),
                "eligible_voters":     int(d.get("eligible_voters", 0)),
                "registered_accounts": int(d.get("registered_accounts", 0)),
                "candidates_count":    int(d.get("candidates_count", 0)),
                "votes_cast":          int(d.get("votes_cast", 0)),
                "chain_status":        d.get("chain_status", "CLEAN").upper(),
                "voter_file":          d.get("voter_file", "data.txt"),
                "last_update_ts":      float(d.get("last_update_ts", 0)),
            }

    def get_eligible_voters(self, filepath=None):
        """Parse voter file (data.txt) for auto-complete and dropdown selection."""
        candidates = [
            filepath,
            self.get("voter_file", "data.txt"),
            os.path.join(BASE_DIR, "data.txt"),
            "data.txt"
        ]
        target = None
        for p in candidates:
            if p and os.path.exists(p):
                target = p
                break
        if not target:
            return []

        voters = []
        try:
            with open(target, "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.strip().split()
                    if len(parts) >= 2:
                        voters.append({"id": parts[0], "fp": parts[1]})
        except Exception:
            pass
        return voters

    def get_latest_otp(self, voter_num=None):
        with self.lock:
            if voter_num:
                r = self.conn.execute(
                    "SELECT otp_val, issued_at FROM otp_sessions WHERE voter_num=? ORDER BY id DESC LIMIT 1",
                    (voter_num,)).fetchone()
            else:
                r = self.conn.execute(
                    "SELECT otp_val, issued_at, voter_num FROM otp_sessions ORDER BY id DESC LIMIT 1").fetchone()
            return r

    def stats(self):
        with self.lock:
            return {k: self.conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                    for k, t in [("logs","activity_log"),("candidates","candidates"),
                                  ("voters","voter_sessions"),("otps","otp_sessions")]}

    def recent_logs(self, n=60):
        with self.lock:
            return self.conn.execute(
                "SELECT ts,role,action,details,success FROM activity_log ORDER BY id DESC LIMIT ?",
                (n,)).fetchall()

    def recent_otps(self, n=20):
        with self.lock:
            return self.conn.execute(
                "SELECT voter_num,issued_at,otp_val FROM otp_sessions ORDER BY id DESC LIMIT ?",
                (n,)).fetchall()

    def log_cpp_output(self, exe, inputs, output):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_inputs = " | ".join(str(x) for x in inputs if str(x) not in ("system", "agentpass"))
        with self.lock:
            self.conn.execute(
                "INSERT INTO cpp_logs(ts, exe, inputs, output) VALUES(?,?,?,?)",
                (ts, os.path.basename(exe), clean_inputs, output)
            )
            # Retain last 120 C++ output logs
            self.conn.execute("DELETE FROM cpp_logs WHERE id NOT IN (SELECT id FROM cpp_logs ORDER BY id DESC LIMIT 120)")
            self.conn.commit()

    def get_recent_cpp_logs(self, limit=15):
        with self.lock:
            return self.conn.execute(
                "SELECT id, ts, exe, inputs, output FROM cpp_logs ORDER BY id DESC LIMIT ?",
                (limit,)
            ).fetchall()

    def check_file_sync(self, local_mtime=None):
        """Detects if election_data.enc was updated on disk by any external C++ process.
        If local_mtime is provided, compares against it and returns (changed, new_mtime).
        Otherwise updates database record and returns bool.
        """
        enc_file = os.path.join(BASE_DIR, "election_data.enc")
        if os.path.exists(enc_file):
            try:
                mtime = os.path.getmtime(enc_file)
                if local_mtime is not None:
                    return (mtime > local_mtime), mtime
                last_mtime = float(self.get("enc_file_mtime", "0"))
                if mtime > last_mtime:
                    self.set("enc_file_mtime", str(mtime))
                    return True
            except Exception:
                pass
        return (False, local_mtime if local_mtime is not None else 0.0) if local_mtime is not None else False


# ═══════════════════════════════════════════════════════════════════════
# CRYPTOGRAPHIC AUTHENTICATION & SECURITY
# ═══════════════════════════════════════════════════════════════════════
class AuthManager:
    def __init__(self, db: DB):
        self.db = db
        self._lock = threading.Lock()
        self._failed_attempts = {"admin": [], "agent": []}

    def _clean_attempts(self, role):
        now = time.time()
        self._failed_attempts[role] = [t for t in self._failed_attempts[role] if now - t < 120]

    def is_locked_out(self, role):
        with self._lock:
            r = role.lower()
            if r not in self._failed_attempts:
                return False, 0
            self._clean_attempts(r)
            if len(self._failed_attempts[r]) >= 5:
                elapsed = time.time() - self._failed_attempts[r][-1]
                if elapsed < 60:
                    return True, int(60 - elapsed)
            return False, 0

    def verify_login(self, role, user_id, password):
        role_lower = role.lower()
        if role_lower == "admin" and user_id.strip().lower() != "admin":
            return False, "Invalid credentials. Access Denied."
        if role_lower == "agent" and user_id.strip().lower() != "agent":
            return False, "Invalid credentials. Access Denied."

        locked, remaining = self.is_locked_out(role_lower)
        if locked:
            return False, f"Account locked due to 5 failed attempts! Cooldown: {remaining}s remaining."

        auth_str = self.db.get(f"{role_lower}_auth", "")
        if not auth_str or ":" not in auth_str:
            return False, "Authentication configuration error."

        salt, stored_hash = auth_str.split(":", 1)
        calc_hash = hashlib.sha256((salt + password).encode('utf-8')).hexdigest()

        if hmac.compare_digest(calc_hash, stored_hash):
            with self._lock:
                self._failed_attempts[role_lower].clear()
            self.db.log(role.upper(), "Authentication Success", "Session authenticated", True)
            return True, "Success"
        else:
            with self._lock:
                self._failed_attempts[role_lower].append(time.time())
                fails = len(self._failed_attempts[role_lower])
            self.db.log(role.upper(), "SECURITY_ALERT", f"Failed login attempt ({fails}/5)", False)
            if fails >= 5:
                return False, "Account locked due to 5 consecutive failed attempts! Cooldown: 60 seconds."
            return False, f"Invalid credentials! Access Denied ({fails}/5 attempts)."

    def verify_any_login(self, user_id, password):
        u = user_id.strip().lower()
        if u in ("admin", "agent"):
            return self.verify_login(u, user_id, password)
        return False, "Invalid role identity. Must be admin or agent."

    def change_password(self, role, user_id, current_pass, new_pass):
        ok, msg = self.verify_login(role, user_id, current_pass)
        if not ok:
            return False, f"Current password incorrect: {msg}"

        if len(new_pass) < 6:
            return False, "New password must be at least 6 characters long."

        new_salt = secrets.token_hex(16)
        new_hash = hashlib.sha256((new_salt + new_pass).encode('utf-8')).hexdigest()
        self.db.set(f"{role.lower()}_auth", f"{new_salt}:{new_hash}")
        self.db.log(role.upper(), "PASSWORD_CHANGED", "Credentials updated securely", True)
        return True, "Password successfully updated!"

# ── Input Sanitization & Sensitive Data Masking Helpers ────────────────
def sanitize_text(text, max_len=100):
    if not text:
        return ""
    t = str(text).strip()
    for bad in ["|", "\n", "\r", "\0", ";", "--"]:
        if bad in t:
            raise ValueError(f"Input contains prohibited characters: '{bad}'")
    return t[:max_len]

def validate_voter_num(vnum):
    if not vnum:
        return False, "Voter Number cannot be empty."
    v = vnum.strip()
    if not re.match(r'^[A-Za-z0-9_-]{2,20}$', v):
        return False, "Voter Number must be 2-20 alphanumeric characters (e.g. BD001)."
    return True, v

def validate_fingerprint(fp):
    if not fp:
        return False, "Fingerprint code cannot be empty."
    f = fp.strip()
    if not re.match(r'^\d{4}$', f):
        return False, "Fingerprint code must be exactly 4 numeric digits."
    return True, f

def validate_otp_code(otp):
    if not otp:
        return False, "OTP cannot be empty."
    o = otp.strip()
    if not re.match(r'^\d{6}$', o):
        return False, "OTP must be exactly 6 numeric digits."
    return True, o

def mask_otp(otp):
    if not otp:
        return "******"
    s = str(otp)
    if len(s) < 3:
        return "***"
    return "*" * (len(s) - 2) + s[-2:]

def mask_secret(sec):
    if not sec:
        return "SEC_***"
    s = str(sec)
    if len(s) < 10:
        return s[:4] + "***"
    return s[:7] + "..." + s[-4:]


# ═══════════════════════════════════════════════════════════════════════
# C++ EXECUTION BRIDGE
# ═══════════════════════════════════════════════════════════════════════
class Bridge:
    def __init__(self, db: DB):
        self.db = db

    def _run(self, exe, inputs, timeout=30):
        if not os.path.exists(exe):
            return f"[ERROR] Not found: {exe}", False
        inp = "\n".join(str(x) for x in inputs) + "\n"
        try:
            p = subprocess.Popen([exe], stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                cwd=BASE_DIR, creationflags=WIN_FLAG)
            out, err = p.communicate(input=inp.encode(), timeout=timeout)
            text = out.decode("utf-8", errors="replace")
            err_text = err.decode("utf-8", errors="replace")
            full_output = text + ("\n" + err_text if err_text.strip() else "")

            # Log to real-time shared C++ stream for visualizer
            self.db.log_cpp_output(exe, inputs, full_output)
            self.db.update_from_cpp_output(full_output)

            ok = any(w in text for w in ["[SUCCESS]","[OK]","CLEAN","verified","Account created"])
            return full_output, ok
        except subprocess.TimeoutExpired:
            p.kill()
            err_msg = f"[ERROR] C++ Process '{os.path.basename(exe)}' timed out"
            self.db.log_cpp_output(exe, inputs, err_msg)
            return err_msg, False
        except Exception as e:
            err_msg = f"[ERROR] C++ execution failed: {e}"
            self.db.log_cpp_output(exe, inputs, err_msg)
            return err_msg, False

    def run_raw_command(self, exe_name, input_lines):
        """Allows running any C++ executable directly with custom inputs from the visualizer."""
        exe_path = os.path.join(BASE_DIR, exe_name)
        inputs = [str(x).strip() for x in input_lines if str(x).strip()]
        return self._run(exe_path, inputs)

    def sync_blockchain_state(self):
        """Extracts complete live state from C++ blockchain core and broadcasts to all visualizers."""
        o, ok = self._run(ADMIN_EXE, ["admin", "system", "3", "8"])
        data = self.parse_results(o)
        if data:
            self.db.sync_candidates_from_data(list(data.keys()))
        return o, ok

    # Admin Methods
    def admin_load_voter_file(self, path):
        try:
            safe_path = sanitize_text(path, max_len=260)
        except ValueError as e:
            return f"[ERROR] {e}", False
        o, ok = self._run(ADMIN_EXE, ["admin", "system", "1", safe_path, "8"])
        self.db.log("ADMIN", "Load Voter File", safe_path, ok)
        if ok:
            threading.Thread(target=self.sync_blockchain_state, daemon=True).start()
        return o, ok

    def admin_add_candidate(self, name):
        try:
            safe_name = sanitize_text(name, max_len=50)
        except ValueError as e:
            return f"[ERROR] {e}", False
        o, ok = self._run(ADMIN_EXE, ["admin", "system", "2", safe_name, "8"])
        if ok:
            self.db.add_candidate(safe_name)
            threading.Thread(target=self.sync_blockchain_state, daemon=True).start()
        self.db.log("ADMIN", "Add Candidate", safe_name, ok)
        return o, ok

    def admin_get_results(self):
        o, _ = self._run(ADMIN_EXE, ["admin", "system", "3", "8"])
        data = self.parse_results(o)
        if data:
            self.db.sync_candidates_from_data(list(data.keys()))
        return o

    def admin_verify_integrity(self):
        o, ok = self._run(ADMIN_EXE, ["admin", "system", "4", "8"])
        self.db.log("ADMIN", "Verify Integrity", "", ok)
        return o, ok

    def admin_toggle_voting_day(self):
        o, ok = self._run(ADMIN_EXE, ["admin", "system", "6", "8"])
        if "Voting Day is now CLOSED" in o:
            is_open = False
        elif "Voting Day is now OPEN" in o:
            is_open = True
        else:
            m_curr = re.findall(r'Currently:\s*(ON|OFF)', o, re.IGNORECASE)
            if m_curr:
                is_open = (m_curr[-1].upper() == "ON")
            else:
                m = re.findall(r'Voting Day\s*:\s*(OPEN|CLOSED)', o, re.IGNORECASE)
                is_open = (m[-1].upper() == "OPEN") if m else False
        self.db.set("voting_day", "OPEN" if is_open else "CLOSED")
        self.db.log("ADMIN", "Toggle Voting Day", "OPEN" if is_open else "CLOSED", ok)
        return o, ok

    def admin_audit(self, filepath=""):
        safe_path = ""
        if filepath:
            try:
                safe_path = sanitize_text(filepath, max_len=260)
            except ValueError as e:
                return f"[ERROR] {e}", False
        o, ok = self._run(ADMIN_EXE, ["admin", "system", "7", safe_path, "8"])
        self.db.log("ADMIN", "Audit Ledger", safe_path, ok)
        return o, ok

    def admin_reset_votes(self):
        o, ok = self._run(ADMIN_EXE, ["admin", "system", "5", "1", "y", "8"])
        self.db.set("votes_cast", "0")
        self.db.log("ADMIN", "Reset Votes", "", ok)
        threading.Thread(target=self.sync_blockchain_state, daemon=True).start()
        return o, ok

    def admin_reset_all(self):
        o, ok = self._run(ADMIN_EXE, ["admin", "system", "5", "2", "y", "8"])
        self.db.clear_candidates()
        self.db.set("votes_cast", "0")
        self.db.set("candidates_count", "0")
        self.db.log("ADMIN", "Reset Candidates+Votes", "", ok)
        threading.Thread(target=self.sync_blockchain_state, daemon=True).start()
        return o, ok

    def admin_factory_reset(self):
        o, ok = self._run(ADMIN_EXE, ["admin", "system", "5", "3", "CONFIRM", "8"])
        self.db.clear_all_for_factory_reset()
        self.db.log("ADMIN", "Factory Reset", "", ok)
        threading.Thread(target=self.sync_blockchain_state, daemon=True).start()
        return o, ok

    # Agent Methods
    def agent_issue_otp(self, voter_num, fingerprint):
        ok_v, val_v = validate_voter_num(voter_num)
        if not ok_v:
            return f"[ERROR] {val_v}", "", val_v
        ok_f, val_f = validate_fingerprint(fingerprint)
        if not ok_f:
            return f"[ERROR] {val_f}", "", val_f

        o, _ = self._run(AGENT_EXE, ["agent", "agentpass", "1", val_v, val_f, "2"])
        otp = next((l.split(":")[-1].strip() for l in o.splitlines() if "OTP issued:" in l), "")
        ok = bool(otp) and "[SUCCESS] OTP issued:" in o
        error_msg = ""
        if not ok:
            if "Voting Day is not open" in o:
                error_msg = "Voting Day is CLOSED! The Admin must open it first."
            elif "Voter has not registered yet" in o:
                error_msg = "Voter has not registered their blockchain account yet!"
            elif "Fingerprint mismatch" in o:
                error_msg = "Fingerprint mismatch! Biometrics do not match registered voter."
            elif "already cast their vote" in o:
                error_msg = "This voter has already voted! Cannot issue another OTP."
            elif "Active OTP already exists" in o:
                error_msg = "An active unexpired OTP already exists for this voter."
            elif "Voter address not found" in o:
                error_msg = "Voter address not found on blockchain."
            else:
                error_msg = "Biometric verification rejected by C++ core."

        if ok:
            self.db.add_otp(val_v, otp)
        self.db.log("AGENT", "Issue OTP", f"{val_v} -> {'OTP ' + mask_otp(otp) if ok else error_msg}", ok)
        return o, otp, error_msg

    # Voter Methods
    def voter_register(self, voter_num, fingerprint):
        ok_v, val_v = validate_voter_num(voter_num)
        if not ok_v:
            return f"[ERROR] {val_v}", "", val_v
        ok_f, val_f = validate_fingerprint(fingerprint)
        if not ok_f:
            return f"[ERROR] {val_f}", "", val_f

        o, _ = self._run(VOTER_EXE, ["1", val_v, val_f, "n", "3"])
        secret = next((l.split(":", 1)[-1].strip() for l in o.splitlines() if "YOUR SECRET KEY" in l), "")
        ok = bool(secret) and "[SUCCESS] Voter Account Created!" in o
        error_msg = ""
        if not ok:
            if "Account already exists" in o:
                error_msg = "Account already exists for this voter! Double registration is not permitted."
            elif "ID / Fingerprint not in records" in o:
                error_msg = "Voter ID or Fingerprint not found in eligible voter records (data.txt)!"
            elif "Voter not in allowed list" in o:
                error_msg = "Voter not loaded into blockchain yet! Admin must load the voter file first."
            else:
                error_msg = "Registration rejected by C++ blockchain core."

        if ok:
            self.db.add_voter(val_v)
            threading.Thread(target=self.sync_blockchain_state, daemon=True).start()
        self.db.log("VOTER", "Register", f"{val_v} -> {'SUCCESS' if ok else error_msg}", ok)
        return o, secret, error_msg

    def voter_cast_vote(self, secret, fp, otp, cand_idx):
        ok_f, val_f = validate_fingerprint(fp)
        if not ok_f:
            return f"[ERROR] {val_f}", False, val_f
        ok_o, val_o = validate_otp_code(otp)
        if not ok_o:
            return f"[ERROR] {val_o}", False, val_o
        try:
            sec = sanitize_text(secret, max_len=100)
        except ValueError as e:
            return f"[ERROR] {e}", False, str(e)

        o, _ = self._run(VOTER_EXE, ["2", sec, val_f, "1", val_o, str(cand_idx), "5", "3"])
        # Main code logic verification: Vote is ONLY taken if C++ confirms "[SUCCESS] Vote cast and recorded!"
        ok = "[SUCCESS] Vote cast and recorded!" in o
        error_msg = ""
        if not ok:
            if "You have already voted" in o:
                error_msg = "You have already voted! Double voting is blocked by the blockchain."
            elif "Voting Day is not currently open" in o:
                error_msg = "Voting Day is currently CLOSED! The Election Commission must enable it first."
            elif "Incorrect OTP" in o:
                error_msg = "Incorrect OTP! The passcode you entered is invalid."
            elif "OTP expired" in o:
                error_msg = "OTP has expired! Please request a fresh OTP from the Polling Agent."
            elif "No OTP found" in o:
                error_msg = "No OTP found for this account! Please visit the Polling Agent first."
            elif "Invalid credentials or account not found" in o:
                error_msg = "Invalid Secret Key or Fingerprint! Account does not exist."
            elif "Invalid selection" in o:
                error_msg = "Invalid candidate selection number!"
            elif "No candidates available" in o:
                error_msg = "No candidates available on the ballot yet."
            else:
                error_msg = "Vote was rejected by the C++ blockchain core."

        if ok:
            threading.Thread(target=self.sync_blockchain_state, daemon=True).start()
        self.db.log("VOTER", "Cast Vote", f"Candidate #{cand_idx} -> {'SUCCESS' if ok else 'REJECTED: ' + error_msg}", ok)
        return o, ok, error_msg

    def voter_verify(self, secret, fp):
        ok_f, val_f = validate_fingerprint(fp)
        if not ok_f:
            return f"[ERROR] {val_f}", False
        try:
            sec = sanitize_text(secret, max_len=100)
        except ValueError as e:
            return f"[ERROR] {e}", False

        o, _ = self._run(VOTER_EXE, ["2", sec, val_f, "3", "5", "3"])
        ok = "[FOUND] Your vote is recorded" in o
        self.db.log("VOTER", "Verify Vote", "FOUND on chain" if ok else "NOT FOUND on chain", ok)
        return o, ok

    @staticmethod
    def parse_results(text):
        data = {}
        for line in text.splitlines():
            m = re.match(r'\s+(.+?)\s*:\s*[#]*\s*(\d+)\s*votes?', line)
            if m:
                data[m.group(1).strip()] = int(m.group(2))
        return data


# ═══════════════════════════════════════════════════════════════════════
# REUSABLE MODERN WIDGET SYSTEM
# ═══════════════════════════════════════════════════════════════════════
def card(parent, **kw):
    d = dict(fg_color=CARD, corner_radius=12, border_width=1, border_color=BORDER)
    d.update(kw)
    return ctk.CTkFrame(parent, **d)

def lbl(parent, text, size=13, weight="normal", color=TEXT, **kw):
    return ctk.CTkLabel(parent, text=text,
        font=ctk.CTkFont(size=size, weight=weight), text_color=color, **kw)

def btn(parent, text, cmd, color=BLUE, hover=BLUE_LT, width=160, height=36, text_color="#ffffff", font=None, **kw):
    f = font if font is not None else ctk.CTkFont(size=13, weight="bold")
    return ctk.CTkButton(parent, text=text, command=cmd, fg_color=color,
        hover_color=hover, font=f,
        text_color=text_color, width=width, height=height, corner_radius=8, **kw)

def entry(parent, placeholder="", width=280, height=38, show=None, font=None, **kw):
    f = font if font is not None else ctk.CTkFont(size=13)
    d = dict(placeholder_text=placeholder, width=width, font=f, height=height,
             fg_color=CARD2, border_color=BORDER, text_color=TEXT, corner_radius=8)
    d.update(kw)
    e = ctk.CTkEntry(parent, **d)
    if show: e.configure(show=show)
    return e

def badge(parent, text, color=GREEN, bg=None, size=11, weight="bold"):
    if not bg:
        # Subtle translucent background matching tint
        bg = "#0f2e22" if color == GREEN else "#3a1515" if color == RED else "#3a280d" if color == YELLOW else "#172554"
    return ctk.CTkLabel(parent, text=f" {text} ",
        font=ctk.CTkFont(size=size, weight=weight), text_color=color,
        fg_color=bg, corner_radius=6, padx=8, pady=3)

def stat_card(parent, title, value, icon="📦", color=BLUE, width=140):
    c = card(parent, fg_color=CARD2, border_color=BORDER, width=width)
    c.pack(side="left", expand=True, fill="x", padx=4, pady=2)
    top = ctk.CTkFrame(c, fg_color="transparent")
    top.pack(fill="x", padx=10, pady=(8, 2))
    lbl(top, icon, size=14).pack(side="left")
    lbl(top, f" {title}", size=11, color=TEXT_SEC, weight="bold").pack(side="left")
    val_lbl = lbl(c, str(value), size=20, weight="bold", color=color)
    val_lbl.pack(pady=(0, 8), padx=10, anchor="w")
    return val_lbl

def terminal_box(parent, height=200, **kw):
    t = ctk.CTkTextbox(parent, height=height,
        font=ctk.CTkFont(family="Consolas", size=11),
        fg_color="#060910", text_color="#10b981",
        corner_radius=8, border_width=1, border_color=BORDER, wrap="word", **kw)
    t.configure(state="disabled")
    return t

def term_write(widget, text):
    widget.configure(state="normal")
    ts = datetime.now().strftime("%H:%M:%S")
    for line in text.rstrip().splitlines():
        widget.insert("end", f"[{ts}] {line}\n")
    widget.see("end")
    widget.configure(state="disabled")

def status_bar(window, initial="● System Ready"):
    bar = ctk.CTkFrame(window, fg_color=BG_SEC, height=32, corner_radius=0,
                      border_width=1, border_color=BORDER)
    bar.pack(fill="x", side="bottom")
    bar.pack_propagate(False)

    dot = ctk.CTkLabel(bar, text="●", font=ctk.CTkFont(size=14, weight="bold"), text_color=GREEN)
    dot.pack(side="left", padx=(12, 4))

    lv = ctk.CTkLabel(bar, text=initial, font=ctk.CTkFont(size=11), text_color=TEXT_SEC)
    lv.pack(side="left", padx=4)

    sync_lbl = ctk.CTkLabel(bar, text="⚡ Real-Time SQLite Sync Active",
                           font=ctk.CTkFont(size=11), text_color=MUTED)
    sync_lbl.pack(side="right", padx=16)

    return lv

_ASYNC_QUEUE = queue.Queue()

def poll_async_queue():
    """Processes any pending asynchronous results on the main GUI thread."""
    while not _ASYNC_QUEUE.empty():
        try:
            cb, result = _ASYNC_QUEUE.get_nowait()
            if cb:
                cb(result)
        except Exception as e:
            pass

def run_async(func, *args, callback=None):
    """Executes a blocking function in a background worker thread and safely posts the result to the main thread."""
    def worker():
        try:
            result = func(*args)
        except Exception as e:
            result = (f"[ERROR] {e}", False)
        if callback:
            _ASYNC_QUEUE.put((callback, result))
    threading.Thread(target=worker, daemon=True).start()
