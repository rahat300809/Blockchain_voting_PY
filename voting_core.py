"""
voting_core.py — Shared library for all role GUIs
DB, Bridge, color constants, and reusable widget helpers.
"""

import os, sys, subprocess, sqlite3, threading, re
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

# ── Palette ───────────────────────────────────────────────────────────
BG      = "#0d1117"
CARD    = "#161b22"
CARD2   = "#21262d"
BLUE    = "#1f6feb"
BLUE_LT = "#388bfd"
RED     = "#da3633"
GREEN   = "#3fb950"
YELLOW  = "#d29922"
ORANGE  = "#f0883e"
TEXT    = "#e6edf3"
MUTED   = "#8b949e"
BORDER  = "#30363d"
HL      = "#58a6ff"

# ═══════════════════════════════════════════════════════════════════════
# DATABASE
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
                CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, val TEXT);
            """)
            self.conn.commit()

    def log(self, role, action, details="", ok=True):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.lock:
            self.conn.execute(
                "INSERT INTO activity_log(ts,role,action,details,success) VALUES(?,?,?,?,?)",
                (ts, role, action, str(details)[:200], 1 if ok else 0))
            self.conn.commit()

    def add_candidate(self, name):
        with self.lock:
            self.conn.execute("INSERT OR IGNORE INTO candidates(name,added_at) VALUES(?,?)",
                (name, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            self.conn.commit()

    def get_candidates(self):
        return [r[0] for r in self.conn.execute(
            "SELECT name FROM candidates ORDER BY id").fetchall()]

    def add_voter(self, voter_num):
        with self.lock:
            self.conn.execute("INSERT INTO voter_sessions(voter_num,reg_at) VALUES(?,?)",
                (voter_num, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            self.conn.commit()

    def add_otp(self, voter_num, otp):
        with self.lock:
            self.conn.execute("INSERT INTO otp_sessions(voter_num,issued_at,otp_val) VALUES(?,?,?)",
                (voter_num, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), otp))
            self.conn.commit()

    def set(self, key, val):
        with self.lock:
            self.conn.execute("INSERT OR REPLACE INTO kv(key,val) VALUES(?,?)", (key, str(val)))
            self.conn.commit()

    def get(self, key, default=""):
        r = self.conn.execute("SELECT val FROM kv WHERE key=?", (key,)).fetchone()
        return r[0] if r else default

    def stats(self):
        return {k: self.conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                for k, t in [("logs","activity_log"),("candidates","candidates"),
                              ("voters","voter_sessions"),("otps","otp_sessions")]}

    def recent_logs(self, n=60):
        return self.conn.execute(
            "SELECT ts,role,action,details,success FROM activity_log ORDER BY id DESC LIMIT ?",
            (n,)).fetchall()

    def recent_otps(self, n=20):
        return self.conn.execute(
            "SELECT voter_num,issued_at,otp_val FROM otp_sessions ORDER BY id DESC LIMIT ?",
            (n,)).fetchall()

# ═══════════════════════════════════════════════════════════════════════
# C++ BRIDGE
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
            out, _ = p.communicate(input=inp.encode(), timeout=timeout)
            text = out.decode("utf-8", errors="replace")
            ok = any(w in text for w in ["[SUCCESS]","[OK]","CLEAN","verified"])
            return text, ok
        except subprocess.TimeoutExpired:
            p.kill(); return "[ERROR] Timed out", False
        except Exception as e:
            return f"[ERROR] {e}", False

    # Admin
    def admin_load_voter_file(self, path):
        o,ok = self._run(ADMIN_EXE,["admin","system","1",path,"8"])
        self.db.log("ADMIN","Load Voter File",path,ok); return o,ok

    def admin_add_candidate(self, name):
        o,ok = self._run(ADMIN_EXE,["admin","system","2",name,"8"])
        if ok: self.db.add_candidate(name)
        self.db.log("ADMIN","Add Candidate",name,ok); return o,ok

    def admin_get_results(self):
        o,_ = self._run(ADMIN_EXE,["admin","system","3","8"])
        return o

    def admin_verify_integrity(self):
        o,ok = self._run(ADMIN_EXE,["admin","system","4","8"])
        self.db.log("ADMIN","Verify Integrity","",ok); return o,ok

    def admin_toggle_voting_day(self):
        o,ok = self._run(ADMIN_EXE,["admin","system","6","8"])
        self.db.log("ADMIN","Toggle Voting Day","",ok); return o,ok

    def admin_audit(self, filepath=""):
        o,ok = self._run(ADMIN_EXE,["admin","system","7",filepath,"8"])
        self.db.log("ADMIN","Audit Ledger",filepath,ok); return o,ok

    def admin_reset_votes(self):
        o,ok = self._run(ADMIN_EXE,["admin","system","5","1","y","8"])
        self.db.log("ADMIN","Reset Votes","",ok); return o,ok

    def admin_reset_all(self):
        o,ok = self._run(ADMIN_EXE,["admin","system","5","2","y","8"])
        self.db.log("ADMIN","Reset Candidates+Votes","",ok); return o,ok

    def admin_factory_reset(self):
        o,ok = self._run(ADMIN_EXE,["admin","system","5","3","CONFIRM","8"])
        self.db.log("ADMIN","Factory Reset","",ok); return o,ok

    # Agent
    def agent_issue_otp(self, voter_num, fingerprint):
        o,ok = self._run(AGENT_EXE,["agent","agentpass","1",voter_num,fingerprint,"2"])
        otp = next((l.split(":")[-1].strip() for l in o.splitlines() if "OTP issued:" in l), "")
        if otp: self.db.add_otp(voter_num, otp)
        self.db.log("AGENT","Issue OTP",voter_num,bool(otp)); return o,otp

    # Voter
    def voter_register(self, voter_num, fingerprint):
        o,_ = self._run(VOTER_EXE,["1",voter_num,fingerprint,"n","3"])
        secret = next((l.split(":",1)[-1].strip() for l in o.splitlines() if "YOUR SECRET KEY" in l), "")
        if secret: self.db.add_voter(voter_num)
        self.db.log("VOTER","Register",voter_num,bool(secret)); return o,secret

    def voter_cast_vote(self, secret, fp, otp, cand_idx):
        o,ok = self._run(VOTER_EXE,["2",secret,fp,"1",otp,str(cand_idx),"5","3"])
        self.db.log("VOTER","Cast Vote",f"cand #{cand_idx}",ok); return o,ok

    def voter_verify(self, secret, fp):
        o,ok = self._run(VOTER_EXE,["2",secret,fp,"3","5","3"])
        self.db.log("VOTER","Verify Vote","",ok); return o,ok

    @staticmethod
    def parse_results(text):
        data = {}
        for line in text.splitlines():
            m = re.match(r'\s+(.+?)\s*:\s*[#]*\s*(\d+)\s*votes?', line)
            if m: data[m.group(1).strip()] = int(m.group(2))
        return data

# ═══════════════════════════════════════════════════════════════════════
# WIDGET HELPERS
# ═══════════════════════════════════════════════════════════════════════
def card(parent, **kw):
    d = dict(fg_color=CARD, corner_radius=12, border_width=1, border_color=BORDER)
    d.update(kw); return ctk.CTkFrame(parent, **d)

def lbl(parent, text, size=13, weight="normal", color=TEXT, **kw):
    return ctk.CTkLabel(parent, text=text,
        font=ctk.CTkFont(size=size, weight=weight), text_color=color, **kw)

def btn(parent, text, cmd, color=BLUE, hover=BLUE_LT, width=160, height=36, **kw):
    return ctk.CTkButton(parent, text=text, command=cmd, fg_color=color,
        hover_color=hover, font=ctk.CTkFont(size=13, weight="bold"),
        width=width, height=height, corner_radius=8, **kw)

def entry(parent, placeholder="", width=280, show=None, **kw):
    e = ctk.CTkEntry(parent, placeholder_text=placeholder, width=width,
        font=ctk.CTkFont(size=13), height=38, fg_color=CARD2,
        border_color=BORDER, text_color=TEXT, corner_radius=8, **kw)
    if show: e.configure(show=show)
    return e

def terminal_box(parent, height=200, **kw):
    t = ctk.CTkTextbox(parent, height=height,
        font=ctk.CTkFont(family="Consolas", size=12),
        fg_color="#0a0f14", text_color="#39d353",
        corner_radius=8, border_width=1, border_color=BORDER, **kw)
    t.configure(state="disabled"); return t

def term_write(widget, text):
    widget.configure(state="normal")
    widget.insert("end", text.rstrip() + "\n")
    widget.see("end")
    widget.configure(state="disabled")

def status_bar(window, initial="● Ready"):
    bar = ctk.CTkFrame(window, fg_color=CARD2, height=30, corner_radius=0)
    bar.pack(fill="x", side="bottom")
    bar.pack_propagate(False)
    lv = ctk.CTkLabel(bar, text=initial,
        font=ctk.CTkFont(size=11), text_color=MUTED)
    lv.pack(side="left", padx=14)
    db_lbl = ctk.CTkLabel(bar, text=f"DB: {os.path.basename(DB_PATH)}",
        font=ctk.CTkFont(size=11), text_color=MUTED)
    db_lbl.pack(side="right", padx=14)
    return lv

def run_async(func, *args, callback=None):
    def worker():
        result = func(*args)
        if callback:
            callback(result)
    threading.Thread(target=worker, daemon=True).start()
