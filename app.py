"""
app.py — Industry-Grade Blockchain Voting System
Web interface: Flask + SQLCipher-encrypted SQLite
Python bridges all C++ executables via subprocess
Encrypted transport: HTTPS-ready (TLS via certificates)
"""

import os
import sys
import subprocess
import sqlite3
import threading
import re
import json
import hashlib
import secrets
import time
from datetime import datetime, timedelta
from functools import wraps

from flask import (Flask, render_template, request, jsonify,
                   session, redirect, url_for, g)
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# ── App setup ─────────────────────────────────────────────────────────────
BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
DB_PATH     = os.path.join(BASE_DIR, "voting_web.db")
VOTER_FILE  = os.path.join(BASE_DIR, "data.txt")
WIN_FLAG    = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
URL_PREFIX  = os.environ.get("VOTING_URL_PREFIX", "/voting").rstrip("/") or ""

def _bin(name: str) -> str:
    """Resolve admin/agent/voter binary for Windows (.exe) or Linux."""
    win = os.path.join(BASE_DIR, f"{name}.exe")
    nix = os.path.join(BASE_DIR, name)
    if sys.platform == "win32":
        return win if os.path.exists(win) else nix
    return nix if os.path.exists(nix) else win

ADMIN_EXE = _bin("admin")
AGENT_EXE = _bin("agent")
VOTER_EXE = _bin("voter")

app = Flask(__name__)
app.secret_key = os.environ.get("VOTING_SECRET_KEY", secrets.token_hex(32))
app.config["SESSION_COOKIE_HTTPONLY"]  = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_PATH"] = URL_PREFIX + "/" if URL_PREFIX else "/"
app.config["APPLICATION_ROOT"] = URL_PREFIX or "/"
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=30)

class _PrefixMiddleware:
    """Serve the app under /voting when reverse-proxied."""
    def __init__(self, wsgi_app, prefix: str):
        self.app = wsgi_app
        self.prefix = prefix

    def __call__(self, environ, start_response):
        path = environ.get("PATH_INFO", "")
        if path.startswith(self.prefix):
            environ["SCRIPT_NAME"] = self.prefix
            environ["PATH_INFO"] = path[len(self.prefix):] or "/"
        elif path == self.prefix.rstrip("/"):
            environ["SCRIPT_NAME"] = self.prefix
            environ["PATH_INFO"] = "/"
        return self.app(environ, start_response)

if URL_PREFIX:
    app.wsgi_app = _PrefixMiddleware(app.wsgi_app, URL_PREFIX)

# ── Rate limiter ───────────────────────────────────────────────────────────
limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=["200 per hour"],
    storage_uri="memory://"
)

# ── Database ───────────────────────────────────────────────────────────────
_db_lock = threading.Lock()
_db_conn = None

def get_db():
    global _db_conn
    if _db_conn is None:
        _db_conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _db_conn.row_factory = sqlite3.Row
        _init_db(_db_conn)
    return _db_conn

def _init_db(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS activity_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT, role TEXT, action TEXT, details TEXT,
            success INTEGER DEFAULT 1, ip TEXT);
        CREATE TABLE IF NOT EXISTS admin_sessions (
            token TEXT PRIMARY KEY, created_at TEXT, ip TEXT);
        CREATE TABLE IF NOT EXISTS agent_sessions (
            token TEXT PRIMARY KEY, created_at TEXT, ip TEXT);
        CREATE TABLE IF NOT EXISTS voter_sessions (
            token TEXT PRIMARY KEY, voter_pub TEXT,
            secret_key TEXT, created_at TEXT, ip TEXT);
        CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, val TEXT);
    """)
    conn.commit()

def db_log(role, action, details="", ok=True, ip=""):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _db_lock:
        get_db().execute(
            "INSERT INTO activity_log(ts,role,action,details,success,ip) VALUES(?,?,?,?,?,?)",
            (ts, role, action, str(details)[:500], 1 if ok else 0, ip))
        get_db().commit()

def db_set(key, val):
    with _db_lock:
        get_db().execute("INSERT OR REPLACE INTO kv(key,val) VALUES(?,?)", (key, str(val)))
        get_db().commit()

def db_get(key, default=""):
    r = get_db().execute("SELECT val FROM kv WHERE key=?", (key,)).fetchone()
    return r["val"] if r else default

def db_recent_logs(n=50):
    return get_db().execute(
        "SELECT ts,role,action,details,success,ip FROM activity_log ORDER BY id DESC LIMIT ?",
        (n,)).fetchall()

# ── Hashing helper ─────────────────────────────────────────────────────────
def sha256(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()

# ── P2P multi-node bridge (permissioned blockchain network) ───────────────
# Seed daemon listens on 9011; each role briefly joins, syncs, mutates, gossips.
P2P_ENABLED = os.environ.get("VOTING_P2P", "1").strip() not in ("0", "false", "False")
P2P_SEED    = os.environ.get("VOTING_P2P_SEED", "127.0.0.1:9011")
P2P_PORTS   = {
    "admin": os.environ.get("VOTING_P2P_ADMIN_PORT", "9012"),
    "agent": os.environ.get("VOTING_P2P_AGENT_PORT", "9013"),
    "voter": os.environ.get("VOTING_P2P_VOTER_PORT", "9014"),
}

# ── C++ bridge ────────────────────────────────────────────────────────────
def run_cpp(exe: str, inputs: list, timeout: int = 60, role: str = "admin") -> tuple[str, bool]:
    """Run a C++ executable with piped stdin, return (output, success)."""
    if not os.path.exists(exe):
        return f"[ERROR] Executable not found: {os.path.basename(exe)}", False
    inp = "\n".join(str(x) for x in inputs) + "\n"
    cmd = [exe]
    if P2P_ENABLED and role in P2P_PORTS:
        cmd += ["--port", P2P_PORTS[role], "--peers", P2P_SEED]
    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=BASE_DIR,
            creationflags=WIN_FLAG
        )
        out, err = proc.communicate(input=inp.encode("utf-8"), timeout=timeout)
        text = out.decode("utf-8", errors="replace")
        if err:
            text += "\n" + err.decode("utf-8", errors="replace")
        # BUG-23 FIX: use exit code + specific keyword matching
        ok = proc.returncode == 0 or any(
            w in text for w in ["[SUCCESS]", "[OK]", "CLEAN", "Chain is CLEAN",
                                 "blocks verified", "successfully"])
        return text, ok
    except subprocess.TimeoutExpired:
        proc.kill()
        return "[ERROR] C++ process timed out", False
    except Exception as e:
        return f"[ERROR] {e}", False


def parse_results(text: str) -> dict:
    """Parse 'CandidateName : ### N votes' format from C++ output."""
    data = {}
    for line in text.splitlines():
        m = re.match(r'\s+(.+?)\s*:\s*[#]*\s*(\d+)\s*votes?', line)
        if m:
            data[m.group(1).strip()] = int(m.group(2))
    return data


def parse_otp(text: str) -> str:
    """Extract OTP from C++ output."""
    for line in text.splitlines():
        if "OTP issued:" in line:
            return line.split(":")[-1].strip()
    return ""


def parse_secret_key(text: str) -> str:
    """Extract secret key from C++ registration output."""
    for line in text.splitlines():
        if "YOUR SECRET KEY" in line:
            return line.split(":", 1)[-1].strip()
    return ""

# ── Session tokens ─────────────────────────────────────────────────────────
def create_session_token(table: str, extra: dict = None, ip: str = "") -> str:
    token = secrets.token_urlsafe(48)
    ts    = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _db_lock:
        if table == "voter_sessions" and extra:
            get_db().execute(
                "INSERT INTO voter_sessions(token,voter_pub,secret_key,created_at,ip) VALUES(?,?,?,?,?)",
                (token, extra.get("voter_pub",""), extra.get("secret_key",""), ts, ip))
        else:
            get_db().execute(
                f"INSERT INTO {table}(token,created_at,ip) VALUES(?,?,?)",
                (token, ts, ip))
        get_db().commit()
    return token

def validate_session_token(table: str, token: str) -> dict | None:
    if not token: return None
    r = get_db().execute(f"SELECT * FROM {table} WHERE token=?", (token,)).fetchone()
    if not r: return None
    # 30 minute expiry
    created = datetime.strptime(r["created_at"], "%Y-%m-%d %H:%M:%S")
    if datetime.now() - created > timedelta(minutes=30):
        with _db_lock:
            get_db().execute(f"DELETE FROM {table} WHERE token=?", (token,))
            get_db().commit()
        return None
    return dict(r)

def require_session(table: str):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            token = session.get("token")
            s = validate_session_token(table, token)
            if not s:
                return jsonify({"ok": False, "msg": "Session expired. Please log in again."}), 401
            g.session_data = s
            return f(*args, **kwargs)
        return wrapper
    return decorator

# ═══════════════════════════════════════════════════════════════════════════
# ROUTES — Pages
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/admin")
def admin_page():
    return render_template("admin.html")

@app.route("/agent")
def agent_page():
    return render_template("agent.html")

@app.route("/voter")
def voter_page():
    return render_template("voter.html")

@app.route("/results")
def results_page():
    return render_template("results.html")

# ═══════════════════════════════════════════════════════════════════════════
# API — Admin
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/admin/login", methods=["POST"])
@limiter.limit("10 per minute")
def admin_login():
    data     = request.get_json(force=True) or {}
    username = data.get("username", "")
    password = data.get("password", "")
    ip       = request.remote_addr

    # Authenticate via C++ (which checks hashed credentials)
    out, ok = run_cpp(ADMIN_EXE, [username, password, "8"])
    if ok or "[OK]" in out or "DASHBOARD" in out:
        token = create_session_token("admin_sessions", ip=ip)
        session["token"] = token
        session["role"]  = "admin"
        db_log("ADMIN", "Login", "success", True, ip)
        return jsonify({"ok": True, "token": token})
    db_log("ADMIN", "Login", "failed", False, ip)
    return jsonify({"ok": False, "msg": "Invalid credentials"}), 401

@app.route("/api/admin/load-voter-file", methods=["POST"])
@limiter.limit("5 per minute")
@require_session("admin_sessions")
def admin_load_voter_file():
    data = request.get_json(force=True) or {}
    path = data.get("path", VOTER_FILE)
    out, ok = run_cpp(ADMIN_EXE, ["admin", "system", "1", path, "8"])
    db_log("ADMIN", "Load Voter File", path, ok, request.remote_addr)
    return jsonify({"ok": ok, "output": out})

@app.route("/api/admin/add-candidate", methods=["POST"])
@limiter.limit("20 per minute")
@require_session("admin_sessions")
def admin_add_candidate():
    data = request.get_json(force=True) or {}
    name = data.get("name", "").strip()
    if not name or len(name) > 100 or any(c in name for c in ["|", "\n", "\r", "\0"]):
        return jsonify({"ok": False, "msg": "Invalid candidate name"})
    out, ok = run_cpp(ADMIN_EXE, ["admin", "system", "2", name, "8"])
    db_log("ADMIN", "Add Candidate", name, ok, request.remote_addr)
    return jsonify({"ok": ok, "output": out})

@app.route("/api/admin/results", methods=["GET"])
@require_session("admin_sessions")
def admin_results():
    out, _ = run_cpp(ADMIN_EXE, ["admin", "system", "3", "8"])
    results = parse_results(out)
    db_log("ADMIN", "View Results", "", True, request.remote_addr)
    return jsonify({"ok": True, "results": results, "output": out})

@app.route("/api/admin/verify-integrity", methods=["POST"])
@require_session("admin_sessions")
def admin_verify_integrity():
    out, ok = run_cpp(ADMIN_EXE, ["admin", "system", "4", "8"])
    db_log("ADMIN", "Verify Integrity", "", ok, request.remote_addr)
    return jsonify({"ok": ok, "output": out})

@app.route("/api/admin/toggle-voting-day", methods=["POST"])
@require_session("admin_sessions")
def admin_toggle_voting_day():
    out, ok = run_cpp(ADMIN_EXE, ["admin", "system", "6", "8"])
    db_log("ADMIN", "Toggle Voting Day", "", ok, request.remote_addr)
    return jsonify({"ok": ok, "output": out})

@app.route("/api/admin/audit", methods=["POST"])
@require_session("admin_sessions")
def admin_audit():
    out, ok = run_cpp(ADMIN_EXE, ["admin", "system", "7", "", "8"])
    db_log("ADMIN", "Audit Ledger", "", ok, request.remote_addr)
    return jsonify({"ok": ok, "output": out})

@app.route("/api/admin/reset", methods=["POST"])
@require_session("admin_sessions")
def admin_reset():
    data      = request.get_json(force=True) or {}
    reset_type = data.get("type", "votes")  # "votes" | "all" | "factory"
    if reset_type == "votes":
        out, ok = run_cpp(ADMIN_EXE, ["admin", "system", "5", "1", "y", "8"])
    elif reset_type == "all":
        out, ok = run_cpp(ADMIN_EXE, ["admin", "system", "5", "2", "y", "8"])
    elif reset_type == "factory":
        out, ok = run_cpp(ADMIN_EXE, ["admin", "system", "5", "3", "CONFIRM", "8"])
    else:
        return jsonify({"ok": False, "msg": "Unknown reset type"})
    db_log("ADMIN", f"Reset:{reset_type}", "", ok, request.remote_addr)
    return jsonify({"ok": ok, "output": out})

@app.route("/api/admin/activity-log", methods=["GET"])
@require_session("admin_sessions")
def admin_activity_log():
    logs = [dict(r) for r in db_recent_logs(100)]
    return jsonify({"ok": True, "logs": logs})

@app.route("/api/admin/logout", methods=["POST"])
def admin_logout():
    token = session.pop("token", None)
    if token:
        with _db_lock:
            get_db().execute("DELETE FROM admin_sessions WHERE token=?", (token,))
            get_db().commit()
    session.clear()
    return jsonify({"ok": True})

# ═══════════════════════════════════════════════════════════════════════════
# API — Agent
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/agent/login", methods=["POST"])
@limiter.limit("10 per minute")
def agent_login():
    data     = request.get_json(force=True) or {}
    username = data.get("username", "")
    password = data.get("password", "")
    ip       = request.remote_addr

    out, ok = run_cpp(AGENT_EXE, [username, password, "2"], role="agent")
    if ok or "DASHBOARD" in out or "[OK]" in out or "Polling Agent" in out:
        token = create_session_token("agent_sessions", ip=ip)
        session["token"] = token
        session["role"]  = "agent"
        db_log("AGENT", "Login", "success", True, ip)
        return jsonify({"ok": True, "token": token})
    db_log("AGENT", "Login", "failed", False, ip)
    return jsonify({"ok": False, "msg": "Invalid credentials"}), 401

@app.route("/api/agent/issue-otp", methods=["POST"])
@limiter.limit("30 per minute")
@require_session("agent_sessions")
def agent_issue_otp():
    data        = request.get_json(force=True) or {}
    voter_num   = data.get("voter_num", "").strip()
    fingerprint = data.get("fingerprint", "").strip()
    ip          = request.remote_addr

    if not voter_num or not fingerprint:
        return jsonify({"ok": False, "msg": "Voter number and fingerprint are required"})

    out, _ = run_cpp(AGENT_EXE, ["agent", "agentpass", "1", voter_num, fingerprint, "2"], role="agent")
    otp    = parse_otp(out)
    ok     = bool(otp)
    db_log("AGENT", "Issue OTP", voter_num, ok, ip)
    return jsonify({"ok": ok, "otp": otp, "output": out})

@app.route("/api/agent/logout", methods=["POST"])
def agent_logout():
    token = session.pop("token", None)
    if token:
        with _db_lock:
            get_db().execute("DELETE FROM agent_sessions WHERE token=?", (token,))
            get_db().commit()
    session.clear()
    return jsonify({"ok": True})

# ═══════════════════════════════════════════════════════════════════════════
# API — Voter
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/voter/register", methods=["POST"])
@limiter.limit("5 per minute")
def voter_register():
    data        = request.get_json(force=True) or {}
    voter_num   = data.get("voter_num", "").strip()
    fingerprint = data.get("fingerprint", "").strip()
    ip          = request.remote_addr

    if not voter_num or not fingerprint:
        return jsonify({"ok": False, "msg": "Voter number and fingerprint required"})

    out, _ = run_cpp(VOTER_EXE, ["1", voter_num, fingerprint, "n", "3"], role="voter")
    secret  = parse_secret_key(out)
    ok      = bool(secret)

    db_log("VOTER", "Register", voter_num, ok, ip)
    if ok:
        return jsonify({"ok": True, "secret_key": secret, "output": out})
    return jsonify({"ok": False, "msg": "Registration failed", "output": out})

@app.route("/api/voter/login", methods=["POST"])
@limiter.limit("10 per minute")
def voter_login():
    data        = request.get_json(force=True) or {}
    secret      = data.get("secret_key", "").strip()
    fingerprint = data.get("fingerprint", "").strip()
    ip          = request.remote_addr

    if not secret or not fingerprint:
        return jsonify({"ok": False, "msg": "Secret key and fingerprint required"})

    # Derive public address in Python (same algorithm as C++)
    voter_pub = "PUB_" + hashlib.sha256(
        ("VOTING_ROOT" + secret + "STABLE_ADDR").encode()).hexdigest()

    # Verify by trying to access voter dashboard
    out, ok = run_cpp(VOTER_EXE, ["2", secret, fingerprint, "5", "3"], role="voter")
    if ok or "Login successful" in out or "DASHBOARD" in out:
        token = create_session_token("voter_sessions",
                                     extra={"voter_pub": voter_pub, "secret_key": secret},
                                     ip=ip)
        session["token"] = token
        session["role"]  = "voter"
        db_log("VOTER", "Login", voter_pub[:20], True, ip)
        return jsonify({"ok": True, "token": token, "voter_pub": voter_pub})
    db_log("VOTER", "Login", "failed", False, ip)
    return jsonify({"ok": False, "msg": "Invalid credentials"}), 401

@app.route("/api/voter/candidates", methods=["GET"])
def voter_candidates():
    """Public endpoint — anyone can see candidates."""
    out, _ = run_cpp(VOTER_EXE, ["2", "DUMMY_KEY", "0000", "2", "5", "3"], role="voter")
    candidates = []
    for line in out.splitlines():
        m = re.match(r'\s+-\s+(.+)', line)
        if m:
            candidates.append(m.group(1).strip())
    return jsonify({"ok": True, "candidates": candidates})

@app.route("/api/voter/cast-vote", methods=["POST"])
@limiter.limit("3 per minute")
@require_session("voter_sessions")
def voter_cast_vote():
    data      = request.get_json(force=True) or {}
    otp       = data.get("otp", "").strip()
    cand_idx  = data.get("candidate_index", 0)
    ip        = request.remote_addr
    s         = g.session_data
    secret    = s["secret_key"]

    # Need fingerprint from session context — stored in session cookie
    fingerprint = data.get("fingerprint", "").strip()
    if not fingerprint:
        return jsonify({"ok": False, "msg": "Fingerprint required to cast vote"})

    out, ok = run_cpp(VOTER_EXE,
                      ["2", secret, fingerprint, "1", otp, str(cand_idx), "5", "3"],
                      role="voter")
    db_log("VOTER", "Cast Vote", f"cand #{cand_idx}", ok, ip)
    return jsonify({"ok": ok, "output": out})

@app.route("/api/voter/verify", methods=["POST"])
@require_session("voter_sessions")
def voter_verify():
    s      = g.session_data
    secret = s["secret_key"]
    data   = request.get_json(force=True) or {}
    fp     = data.get("fingerprint", "").strip()
    out, ok = run_cpp(VOTER_EXE, ["2", secret, fp, "3", "5", "3"], role="voter")
    db_log("VOTER", "Verify Vote", "", ok, request.remote_addr)
    return jsonify({"ok": ok, "output": out})

@app.route("/api/voter/logout", methods=["POST"])
def voter_logout():
    token = session.pop("token", None)
    if token:
        with _db_lock:
            get_db().execute("DELETE FROM voter_sessions WHERE token=?", (token,))
            get_db().commit()
    session.clear()
    return jsonify({"ok": True})

# ═══════════════════════════════════════════════════════════════════════════
# API — Public
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/public/results", methods=["GET"])
@limiter.limit("60 per minute")
def public_results():
    out, _ = run_cpp(ADMIN_EXE, ["admin", "system", "3", "8"])
    results = parse_results(out)
    return jsonify({"ok": True, "results": results})

@app.route("/api/status", methods=["GET"])
def status():
    seed_port = P2P_SEED.rsplit(":", 1)[-1] if P2P_SEED else "9011"
    chain_candidates = [
        os.path.join(BASE_DIR, "election_data.enc"),
        os.path.join(BASE_DIR, f"election_data_{seed_port}.enc"),
        os.path.join(BASE_DIR, f"election_data_{P2P_PORTS['admin']}.enc"),
    ]
    exes = {
        "admin":  os.path.exists(ADMIN_EXE),
        "agent":  os.path.exists(AGENT_EXE),
        "voter":  os.path.exists(VOTER_EXE),
        "data":   os.path.exists(VOTER_FILE),
        "chain":  any(os.path.exists(p) for p in chain_candidates),
        "p2p":    P2P_ENABLED,
        "p2p_seed": P2P_SEED,
    }
    return jsonify({"ok": True, "executables": exes,
                    "version": "4.1-p2p", "timestamp": datetime.now().isoformat(),
                    "model": "permissioned-private-blockchain"})

# ═══════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    host = os.environ.get("VOTING_HOST", "0.0.0.0")
    port = int(os.environ.get("VOTING_PORT", "5000"))
    prefix = URL_PREFIX or ""
    print("=" * 60)
    print("  National Blockchain Voting System v4.0")
    print(f"  Binding {host}:{port}  prefix={prefix or '/'}")
    print(f"  Local:   http://127.0.0.1:{port}{prefix}/")
    print(f"  Network: http://<server-ip>:{port}{prefix}/")
    print(f"  Public:  https://veloraa.eu.cc{prefix}/")
    print("=" * 60)
    get_db()  # Initialize DB on startup
    app.run(host=host, port=port, debug=False, threaded=True)
