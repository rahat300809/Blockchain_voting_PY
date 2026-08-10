#!/usr/bin/env python3
"""
Blockchain Voting System — Python GUI Interface v1.0
=====================================================
Modern visual wrapper for admin.exe / agent.exe / voter.exe.
Drives C++ processes via stdin/stdout subprocess pipes.
SQLite local database for activity tracking & statistics.

Install deps first:
    pip install customtkinter matplotlib Pillow
"""

import os, sys, subprocess, sqlite3, threading, time, re, json
import tkinter as tk
from tkinter import messagebox, filedialog
from datetime import datetime

try:
    import customtkinter as ctk
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    USE_CTK = True
except ImportError:
    USE_CTK = False
    print("[!] Run:  pip install customtkinter")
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

# ── Colour palette ────────────────────────────────────────────────────
BG       = "#0d1117"
CARD     = "#161b22"
CARD2    = "#21262d"
BLUE     = "#1f6feb"
BLUE_LT  = "#388bfd"
RED      = "#da3633"
GREEN    = "#3fb950"
YELLOW   = "#d29922"
TEXT     = "#e6edf3"
MUTED    = "#8b949e"
BORDER   = "#30363d"
HL       = "#58a6ff"
ORANGE   = "#f0883e"


# ═══════════════════════════════════════════════════════════════════════
# DATABASE LAYER
# ═══════════════════════════════════════════════════════════════════════
class DB:
    def __init__(self):
        self.conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        self.lock = threading.Lock()
        self._create_tables()

    def _create_tables(self):
        with self.lock:
            self.conn.executescript("""
                CREATE TABLE IF NOT EXISTS activity_log (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts        TEXT NOT NULL,
                    role      TEXT NOT NULL,
                    action    TEXT NOT NULL,
                    details   TEXT,
                    success   INTEGER DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS candidates (
                    id       INTEGER PRIMARY KEY AUTOINCREMENT,
                    name     TEXT UNIQUE NOT NULL,
                    added_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS voter_sessions (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    voter_num TEXT NOT NULL,
                    reg_at    TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS otp_sessions (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    voter_num TEXT NOT NULL,
                    issued_at TEXT NOT NULL,
                    otp_val   TEXT
                );
                CREATE TABLE IF NOT EXISTS kv (
                    key TEXT PRIMARY KEY,
                    val TEXT
                );
            """)
            self.conn.commit()

    def log(self, role, action, details="", ok=True):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.lock:
            self.conn.execute(
                "INSERT INTO activity_log(ts,role,action,details,success) VALUES(?,?,?,?,?)",
                (ts, role, action, details[:200], 1 if ok else 0))
            self.conn.commit()

    def add_candidate(self, name):
        with self.lock:
            self.conn.execute(
                "INSERT OR IGNORE INTO candidates(name,added_at) VALUES(?,?)",
                (name, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            self.conn.commit()

    def get_candidates(self):
        return [r[0] for r in self.conn.execute(
            "SELECT name FROM candidates ORDER BY id").fetchall()]

    def add_voter(self, voter_num):
        with self.lock:
            self.conn.execute(
                "INSERT INTO voter_sessions(voter_num,reg_at) VALUES(?,?)",
                (voter_num, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            self.conn.commit()

    def add_otp(self, voter_num, otp):
        with self.lock:
            self.conn.execute(
                "INSERT INTO otp_sessions(voter_num,issued_at,otp_val) VALUES(?,?,?)",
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
        return {
            "logs":      self.conn.execute("SELECT COUNT(*) FROM activity_log").fetchone()[0],
            "candidates":self.conn.execute("SELECT COUNT(*) FROM candidates").fetchone()[0],
            "voters":    self.conn.execute("SELECT COUNT(*) FROM voter_sessions").fetchone()[0],
            "otps":      self.conn.execute("SELECT COUNT(*) FROM otp_sessions").fetchone()[0],
        }

    def recent_logs(self, n=60):
        return self.conn.execute(
            "SELECT ts,role,action,details,success FROM activity_log ORDER BY id DESC LIMIT ?",
            (n,)).fetchall()


# ═══════════════════════════════════════════════════════════════════════
# C++ PROCESS BRIDGE
# ═══════════════════════════════════════════════════════════════════════
class Bridge:
    def __init__(self, db: DB):
        self.db = db

    def _run(self, exe, inputs, timeout=30):
        if not os.path.exists(exe):
            return f"[ERROR] Not found: {exe}", False
        inp = "\n".join(str(x) for x in inputs) + "\n"
        try:
            p = subprocess.Popen([exe],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, cwd=BASE_DIR,
                creationflags=WIN_FLAG)
            out, err = p.communicate(input=inp.encode(), timeout=timeout)
            text = out.decode("utf-8", errors="replace")
            ok = ("[SUCCESS]" in text or "[OK]" in text or
                  "CLEAN" in text or "verified" in text.lower())
            return text, ok
        except subprocess.TimeoutExpired:
            p.kill()
            return "[ERROR] Timed out", False
        except Exception as e:
            return f"[ERROR] {e}", False

    # ── Admin ─────────────────────────────────────────────
    def admin_load_voter_file(self, path):
        o, ok = self._run(ADMIN_EXE, ["admin","system","1",path,"8"])
        self.db.log("ADMIN","Load Voter File", path, ok)
        return o, ok

    def admin_add_candidate(self, name):
        o, ok = self._run(ADMIN_EXE, ["admin","system","2",name,"8"])
        if ok: self.db.add_candidate(name)
        self.db.log("ADMIN","Add Candidate", name, ok)
        return o, ok

    def admin_get_results(self):
        o, _ = self._run(ADMIN_EXE, ["admin","system","3","8"])
        self.db.log("ADMIN","View Results","",True)
        return o

    def admin_verify_integrity(self):
        o, ok = self._run(ADMIN_EXE, ["admin","system","4","8"])
        self.db.log("ADMIN","Verify Integrity","",ok)
        return o, ok

    def admin_toggle_voting_day(self):
        o, ok = self._run(ADMIN_EXE, ["admin","system","6","8"])
        status = "OPEN" if "OPEN" in o else "CLOSED"
        self.db.log("ADMIN","Toggle Voting Day", status, ok)
        return o, ok

    def admin_audit(self, filepath=""):
        o, ok = self._run(ADMIN_EXE, ["admin","system","7", filepath,"8"])
        self.db.log("ADMIN","Audit Ledger", filepath or "(console)", ok)
        return o, ok

    def admin_reset_votes(self):
        o, ok = self._run(ADMIN_EXE, ["admin","system","5","1","y","8"])
        self.db.log("ADMIN","Reset Votes","",ok)
        return o, ok

    def admin_reset_all(self):
        o, ok = self._run(ADMIN_EXE, ["admin","system","5","2","y","8"])
        self.db.log("ADMIN","Reset Candidates+Votes","",ok)
        return o, ok

    def admin_factory_reset(self):
        o, ok = self._run(ADMIN_EXE, ["admin","system","5","3","CONFIRM","8"])
        self.db.log("ADMIN","Factory Reset","",ok)
        return o, ok

    # ── Agent ─────────────────────────────────────────────
    def agent_issue_otp(self, voter_num, fingerprint):
        o, ok = self._run(AGENT_EXE, ["agent","agentpass","1",voter_num,fingerprint,"2"])
        otp = ""
        for line in o.splitlines():
            if "OTP issued:" in line:
                otp = line.split(":")[-1].strip()
        if otp: self.db.add_otp(voter_num, otp)
        self.db.log("AGENT","Issue OTP", voter_num, bool(otp))
        return o, otp

    # ── Voter ─────────────────────────────────────────────
    def voter_register(self, voter_num, fingerprint):
        o, _ = self._run(VOTER_EXE, ["1",voter_num,fingerprint,"n","3"])
        secret = ""
        for line in o.splitlines():
            if "YOUR SECRET KEY" in line:
                secret = line.split(":",1)[-1].strip()
        if secret: self.db.add_voter(voter_num)
        self.db.log("VOTER","Register", voter_num, bool(secret))
        return o, secret

    def voter_cast_vote(self, secret, fp, otp, cand_idx):
        o, ok = self._run(VOTER_EXE, ["2",secret,fp,"1",otp,str(cand_idx),"5","3"])
        self.db.log("VOTER","Cast Vote", f"cand #{cand_idx}", ok)
        return o, ok

    def voter_verify(self, secret, fp):
        o, ok = self._run(VOTER_EXE, ["2",secret,fp,"3","5","3"])
        self.db.log("VOTER","Verify Vote","",ok)
        return o, ok

    @staticmethod
    def parse_results(text):
        """Extract {candidate: votes} from admin results output."""
        data = {}
        for line in text.splitlines():
            m = re.match(r'\s+(.+?)\s*:\s*[#]*\s*(\d+)\s*votes?', line)
            if m:
                data[m.group(1).strip()] = int(m.group(2))
        return data


# ═══════════════════════════════════════════════════════════════════════
# HELPER WIDGETS
# ═══════════════════════════════════════════════════════════════════════
def card(parent, **kw):
    defaults = dict(fg_color=CARD, corner_radius=12, border_width=1, border_color=BORDER)
    defaults.update(kw)
    return ctk.CTkFrame(parent, **defaults)

def lbl(parent, text, size=13, weight="normal", color=TEXT, **kw):
    return ctk.CTkLabel(parent, text=text,
                        font=ctk.CTkFont(size=size, weight=weight),
                        text_color=color, **kw)

def btn(parent, text, cmd, color=BLUE, hover=BLUE_LT, width=160, height=36, **kw):
    return ctk.CTkButton(parent, text=text, command=cmd,
                         fg_color=color, hover_color=hover,
                         font=ctk.CTkFont(size=13, weight="bold"),
                         width=width, height=height, corner_radius=8, **kw)

def entry(parent, placeholder="", width=280, show=None, **kw):
    e = ctk.CTkEntry(parent, placeholder_text=placeholder, width=width,
                     font=ctk.CTkFont(size=13), height=38,
                     fg_color=CARD2, border_color=BORDER,
                     text_color=TEXT, corner_radius=8, **kw)
    if show: e.configure(show=show)
    return e

def terminal(parent, height=180, **kw):
    t = ctk.CTkTextbox(parent, height=height, font=ctk.CTkFont(family="Consolas", size=12),
                        fg_color="#0a0f14", text_color="#39d353", corner_radius=8,
                        border_width=1, border_color=BORDER, **kw)
    return t

def out(widget, text):
    """Append text to a CTkTextbox terminal."""
    widget.configure(state="normal")
    widget.insert("end", text + "\n")
    widget.see("end")
    widget.configure(state="disabled")


# ═══════════════════════════════════════════════════════════════════════
# ADMIN VIEW
# ═══════════════════════════════════════════════════════════════════════
class AdminView(ctk.CTkFrame):
    def __init__(self, parent, bridge: Bridge, db: DB, app):
        super().__init__(parent, fg_color=BG)
        self.bridge = bridge
        self.db     = db
        self.app    = app
        self._build()

    def _build(self):
        # ── Title row ──────────────────────────────────────────────────
        top = ctk.CTkFrame(self, fg_color=BG)
        top.pack(fill="x", padx=20, pady=(16,0))
        lbl(top, "🔐  Admin Dashboard", size=22, weight="bold").pack(side="left")
        btn(top, "↩ Logout", self.app.show_login, color=CARD2, hover=CARD,
            width=100, height=32).pack(side="right")

        # ── Stats row ──────────────────────────────────────────────────
        stats_row = ctk.CTkFrame(self, fg_color=BG)
        stats_row.pack(fill="x", padx=20, pady=12)
        self.stat_labels = {}
        for key, icon, color in [
            ("candidates","🏆 Candidates", BLUE),
            ("voters",    "👤 Voters",     GREEN),
            ("otps",      "🔢 OTPs Issued",YELLOW),
            ("logs",      "📋 Log Entries",ORANGE),
        ]:
            c = card(stats_row, fg_color=CARD2, border_color=color)
            c.pack(side="left", expand=True, fill="x", padx=5)
            lbl(c, icon, size=12, color=MUTED).pack(pady=(10,2))
            v = lbl(c, "—", size=24, weight="bold", color=color)
            v.pack(pady=(0,10))
            self.stat_labels[key] = v

        # ── Main 2-col layout ──────────────────────────────────────────
        body = ctk.CTkFrame(self, fg_color=BG)
        body.pack(fill="both", expand=True, padx=20, pady=0)
        body.columnconfigure(0, weight=2)
        body.columnconfigure(1, weight=3)
        body.rowconfigure(0, weight=1)

        left = card(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0,8), pady=4)
        right = card(body)
        right.grid(row=0, column=1, sticky="nsew", padx=(8,0), pady=4)

        self._build_left(left)
        self._build_right(right)
        self.refresh_stats()

    def _build_left(self, f):
        lbl(f, "⚙️  Operations", size=15, weight="bold").pack(padx=16, pady=(14,8), anchor="w")
        # Voter file
        vf = card(f, fg_color=CARD2)
        vf.pack(fill="x", padx=12, pady=5)
        lbl(vf, "📂 Load Voter File", size=13, weight="bold").pack(padx=12, pady=(10,4), anchor="w")
        self.voter_file_entry = entry(vf, "data.txt or full path", width=260)
        self.voter_file_entry.pack(padx=12, pady=4)
        self.voter_file_entry.insert(0, "data.txt")
        btn(vf, "📂 Browse & Load", self._load_voter_file, width=220).pack(pady=8)

        # Add candidate
        ac = card(f, fg_color=CARD2)
        ac.pack(fill="x", padx=12, pady=5)
        lbl(ac, "🏆 Add Candidate", size=13, weight="bold").pack(padx=12, pady=(10,4), anchor="w")
        self.cand_entry = entry(ac, "Candidate full name", width=260)
        self.cand_entry.pack(padx=12, pady=4)
        btn(ac, "➕ Add Candidate", self._add_candidate, color=GREEN,
            hover="#2ea043", width=220).pack(pady=8)

        # Voting Day toggle
        vd = card(f, fg_color=CARD2)
        vd.pack(fill="x", padx=12, pady=5)
        lbl(vd, "📅 Voting Day", size=13, weight="bold").pack(padx=12, pady=(10,4), anchor="w")
        self.vd_status = lbl(vd, "◉ Status Unknown", size=13, color=YELLOW)
        self.vd_status.pack(padx=12)
        btn(vd, "🔄 Toggle Voting Day", self._toggle_vd, color="#6e40c9",
            hover="#8957e5", width=220).pack(pady=8)

        # Action buttons
        acts = card(f, fg_color=CARD2)
        acts.pack(fill="x", padx=12, pady=5)
        lbl(acts, "🔧 Actions", size=13, weight="bold").pack(padx=12, pady=(10,4), anchor="w")
        for txt, cmd, col, hov in [
            ("🔎 Verify Integrity",  self._verify_integrity, BLUE,   BLUE_LT),
            ("📋 Audit Ledger",      self._audit_ledger,    CARD2,  "#30363d"),
            ("🔄 Refresh Results",   self._refresh_results, CARD2,  "#30363d"),
        ]:
            btn(acts, txt, cmd, color=col, hover=hov, width=220).pack(pady=3)

        # Danger zone
        dz = card(f, fg_color="#1a0a0a", border_color="#5a1a1a")
        dz.pack(fill="x", padx=12, pady=5)
        lbl(dz, "⚠️  Danger Zone", size=13, weight="bold", color=RED).pack(padx=12,pady=(10,4),anchor="w")
        for txt, cmd in [
            ("🔥 Reset Votes Only",      self._reset_votes),
            ("💣 Reset Candidates+Votes",self._reset_all),
            ("☢️  Factory Reset",         self._factory_reset),
        ]:
            btn(dz, txt, cmd, color=RED, hover="#f85149", width=220).pack(pady=3)
        lbl(dz, "", size=4).pack()

    def _build_right(self, f):
        # Chart
        lbl(f, "📊  Live Results", size=15, weight="bold").pack(padx=16, pady=(14,4), anchor="w")
        self.chart_frame = card(f, fg_color=CARD2)
        self.chart_frame.pack(fill="x", padx=12, pady=4)

        if USE_MPL:
            self.fig = Figure(figsize=(5, 2.6), dpi=90, facecolor=CARD2)
            self.ax  = self.fig.add_subplot(111)
            self.fig.subplots_adjust(left=0.18, right=0.97, top=0.88, bottom=0.15)
            self.canvas = FigureCanvasTkAgg(self.fig, master=self.chart_frame)
            self.canvas.get_tk_widget().pack(fill="x", padx=4, pady=4)
            self._draw_chart({})
        else:
            lbl(self.chart_frame, "Install matplotlib to see chart", color=MUTED).pack(pady=20)

        # Terminal output
        lbl(f, "📟  C++ Output", size=15, weight="bold").pack(padx=16, pady=(8,4), anchor="w")
        self.term = terminal(f, height=200)
        self.term.pack(fill="both", expand=True, padx=12, pady=(0,12))
        self.term.configure(state="disabled")

    # ── Actions ───────────────────────────────────────────────────────
    def _run_async(self, func, *args, done_cb=None):
        def worker():
            result = func(*args)
            if done_cb:
                self.after(0, done_cb, result)
        threading.Thread(target=worker, daemon=True).start()

    def _write(self, text):
        out(self.term, text)

    def _load_voter_file(self):
        path = filedialog.askopenfilename(
            title="Select Voter File", initialdir=BASE_DIR,
            filetypes=[("Text files","*.txt"),("All files","*.*")])
        if path:
            self.voter_file_entry.delete(0,"end")
            self.voter_file_entry.insert(0, path)
        path = self.voter_file_entry.get().strip() or "data.txt"
        self._write(f"[ADMIN] Loading voter file: {path}")
        def _cb(res):
            o, ok = res
            self._write(o)
            self.refresh_stats()
            self.app.set_status("Voter file loaded ✓" if ok else "Load failed ✗", ok)
        self._run_async(self.bridge.admin_load_voter_file, path, done_cb=_cb)

    def _add_candidate(self):
        name = self.cand_entry.get().strip()
        if not name:
            messagebox.showwarning("Missing", "Enter a candidate name.")
            return
        if "|" in name:
            messagebox.showerror("Invalid", "Name cannot contain '|'")
            return
        self._write(f"[ADMIN] Adding candidate: {name}")
        def _cb(res):
            o, ok = res
            self._write(o)
            self.cand_entry.delete(0,"end")
            self.refresh_stats()
            self._refresh_results()
            self.app.set_status(f"Candidate '{name}' added ✓" if ok else "Failed ✗", ok)
        self._run_async(self.bridge.admin_add_candidate, name, done_cb=_cb)

    def _toggle_vd(self):
        self._write("[ADMIN] Toggling Voting Day...")
        def _cb(res):
            o, ok = res
            self._write(o)
            status = "OPEN 🟢" if "OPEN" in o else "CLOSED 🔴"
            self.vd_status.configure(
                text=f"◉ Voting Day: {status}",
                text_color=GREEN if "OPEN" in o else RED)
            self.app.set_voting_day_badge("OPEN" in o)
            self.app.set_status(f"Voting Day toggled → {status}", ok)
        self._run_async(self.bridge.admin_toggle_voting_day, done_cb=_cb)

    def _verify_integrity(self):
        self._write("[ADMIN] Verifying blockchain integrity...")
        def _cb(res):
            o, ok = res
            self._write(o)
            self.app.set_status("Chain CLEAN ✓" if ok else "Chain COMPROMISED ✗", ok)
        self._run_async(self.bridge.admin_verify_integrity, done_cb=_cb)

    def _audit_ledger(self):
        save = messagebox.askyesno("Audit Ledger", "Save audit report to a file?")
        filepath = ""
        if save:
            filepath = filedialog.asksaveasfilename(
                title="Save Audit Report", defaultextension=".txt",
                initialdir=BASE_DIR, filetypes=[("Text","*.txt")])
        self._write("[ADMIN] Fetching audit ledger...")
        def _cb(res):
            o, ok = res
            self._write(o)
            if save and filepath:
                self.app.set_status(f"Audit saved: {os.path.basename(filepath)}", ok)
        self._run_async(self.bridge.admin_audit, filepath or "", done_cb=_cb)

    def _refresh_results(self):
        self._write("[ADMIN] Fetching live results...")
        def _cb(text):
            self._write(text)
            data = Bridge.parse_results(text)
            self._draw_chart(data)
        self._run_async(self.bridge.admin_get_results, done_cb=_cb)

    def _reset_votes(self):
        if messagebox.askyesno("Reset Votes", "Delete all votes? This cannot be undone."):
            self._write("[ADMIN] Resetting votes...")
            def _cb(res): o, ok = res; self._write(o); self._draw_chart({})
            self._run_async(self.bridge.admin_reset_votes, done_cb=_cb)

    def _reset_all(self):
        if messagebox.askyesno("Reset All", "Delete candidates AND votes?"):
            self._write("[ADMIN] Resetting candidates + votes...")
            def _cb(res): o, ok = res; self._write(o); self._draw_chart({})
            self._run_async(self.bridge.admin_reset_all, done_cb=_cb)

    def _factory_reset(self):
        if messagebox.askyesno("⚠ Factory Reset",
                "WIPE EVERYTHING from the blockchain?\nThis cannot be undone!",
                icon="warning"):
            self._write("[ADMIN] 🚨 Factory reset...")
            def _cb(res): o, ok = res; self._write(o); self._draw_chart({}); self.refresh_stats()
            self._run_async(self.bridge.admin_factory_reset, done_cb=_cb)

    def _draw_chart(self, data):
        if not USE_MPL: return
        self.ax.clear()
        self.ax.set_facecolor(CARD2)
        self.fig.set_facecolor(CARD2)
        if not data:
            self.ax.text(0.5, 0.5, "No results yet", ha="center", va="center",
                         color=MUTED, fontsize=12, transform=self.ax.transAxes)
        else:
            names  = list(data.keys())
            counts = list(data.values())
            colors = [BLUE, GREEN, ORANGE, RED, YELLOW, HL] * 10
            bars = self.ax.barh(names, counts, color=colors[:len(names)],
                                height=0.55, edgecolor="none")
            for bar, v in zip(bars, counts):
                self.ax.text(bar.get_width() + 0.05, bar.get_y() + bar.get_height()/2,
                             str(v), va="center", color=TEXT, fontsize=11, fontweight="bold")
            self.ax.set_xlim(0, max(counts)*1.3 + 1)
            self.ax.set_xlabel("Votes", color=MUTED, fontsize=10)
            self.ax.tick_params(colors=TEXT, labelsize=10)
            self.ax.spines[:].set_color(BORDER)
            self.ax.title.set_color(TEXT)
        self.canvas.draw()

    def refresh_stats(self):
        s = self.db.stats()
        for key, lv in self.stat_labels.items():
            lv.configure(text=str(s.get(key, 0)))

    def on_show(self):
        self.refresh_stats()
        self._refresh_results()


# ═══════════════════════════════════════════════════════════════════════
# AGENT VIEW
# ═══════════════════════════════════════════════════════════════════════
class AgentView(ctk.CTkFrame):
    def __init__(self, parent, bridge: Bridge, db: DB, app):
        super().__init__(parent, fg_color=BG)
        self.bridge = bridge
        self.db     = db
        self.app    = app
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color=BG)
        top.pack(fill="x", padx=20, pady=(16,0))
        lbl(top,"👮  Polling Agent Dashboard", size=22, weight="bold").pack(side="left")
        btn(top,"↩ Logout", self.app.show_login, color=CARD2, hover=CARD,
            width=100, height=32).pack(side="right")

        body = ctk.CTkFrame(self, fg_color=BG)
        body.pack(fill="both", expand=True, padx=20, pady=12)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        left  = card(body); left.grid(row=0,column=0,sticky="nsew",padx=(0,8),pady=4)
        right = card(body); right.grid(row=0,column=1,sticky="nsew",padx=(8,0),pady=4)

        # ── OTP Issue Form ────────────────────────────────────────────
        lbl(left,"🔢  Issue OTP", size=16, weight="bold").pack(padx=16,pady=(16,12),anchor="w")
        lbl(left,"Voter Number", size=12, color=MUTED).pack(padx=16, anchor="w")
        self.voter_num = entry(left,"e.g. BD001", width=280)
        self.voter_num.pack(padx=16, pady=(2,12))
        lbl(left,"Fingerprint (4-digit)", size=12, color=MUTED).pack(padx=16, anchor="w")
        self.fingerprint = entry(left,"e.g. 1234", width=280)
        self.fingerprint.pack(padx=16, pady=(2,16))
        btn(left,"🔑 Issue OTP", self._issue_otp, color=YELLOW,
            hover="#bb8009", width=280).pack(pady=4)

        # OTP display
        otp_card = card(left, fg_color="#1a1a0a", border_color="#5a5a10")
        otp_card.pack(fill="x", padx=12, pady=12)
        lbl(otp_card,"Generated OTP", size=12, color=MUTED).pack(pady=(12,4))
        self.otp_lbl = lbl(otp_card,"  ——————  ", size=32, weight="bold", color=YELLOW)
        self.otp_lbl.pack(pady=4)
        self.otp_hint = lbl(otp_card,"Give this to the voter", size=11, color=MUTED)
        self.otp_hint.pack(pady=(0,12))

        # Countdown
        self.countdown_lbl = lbl(left,"", size=12, color=MUTED)
        self.countdown_lbl.pack(pady=4)

        # ── Right: History + terminal ─────────────────────────────────
        lbl(right,"📜  OTP History", size=16, weight="bold").pack(padx=16,pady=(16,8),anchor="w")
        self.history_box = ctk.CTkScrollableFrame(right, fg_color=CARD2,
                                                   corner_radius=8, height=200)
        self.history_box.pack(fill="x", padx=12, pady=4)

        lbl(right,"📟  Process Output", size=14, weight="bold").pack(padx=16,pady=(12,4),anchor="w")
        self.term = terminal(right, height=220)
        self.term.pack(fill="both", expand=True, padx=12, pady=(0,12))
        self.term.configure(state="disabled")
        self._refresh_history()

    def _issue_otp(self):
        vnum = self.voter_num.get().strip()
        fp   = self.fingerprint.get().strip()
        if not vnum or not fp:
            messagebox.showwarning("Missing","Enter Voter Number and Fingerprint.")
            return
        out(self.term, f"[AGENT] Issuing OTP for voter: {vnum}")
        def worker():
            o, otp = self.bridge.agent_issue_otp(vnum, fp)
            self.after(0, self._otp_done, o, otp)
        threading.Thread(target=worker, daemon=True).start()

    def _otp_done(self, output, otp):
        out(self.term, output)
        if otp:
            self.otp_lbl.configure(text=f"  {otp}  ", text_color=YELLOW)
            self.otp_hint.configure(text="Give this 6-digit code to the voter ✓", text_color=GREEN)
            self.app.set_status(f"OTP issued for {self.voter_num.get()} ✓", True)
            self._start_countdown(300)
            self._refresh_history()
        else:
            self.otp_lbl.configure(text="  ✗ Failed  ", text_color=RED)
            self.otp_hint.configure(text="Check voter number / fingerprint", text_color=RED)
            self.app.set_status("OTP issue failed ✗", False)

    def _start_countdown(self, secs):
        def tick(s):
            if s <= 0:
                self.countdown_lbl.configure(text="⏰ OTP Expired", text_color=RED)
                self.otp_lbl.configure(text="  EXPIRED  ", text_color=RED)
                return
            mins, ss = divmod(s, 60)
            self.countdown_lbl.configure(
                text=f"⏳ Expires in {mins:02d}:{ss:02d}",
                text_color=GREEN if s > 60 else YELLOW)
            self.after(1000, tick, s-1)
        tick(secs)

    def _refresh_history(self):
        for w in self.history_box.winfo_children(): w.destroy()
        rows = self.db.conn.execute(
            "SELECT voter_num,issued_at,otp_val FROM otp_sessions ORDER BY id DESC LIMIT 20"
        ).fetchall()
        if not rows:
            lbl(self.history_box,"No OTPs issued yet", color=MUTED).pack(pady=10)
            return
        for vn, ts, ov in rows:
            r = card(self.history_box, fg_color=CARD)
            r.pack(fill="x", pady=2)
            lbl(r, f"👤 {vn}    🔢 {ov or '?'}    🕐 {ts}", size=11, color=TEXT).pack(
                padx=8, pady=6, anchor="w")

    def on_show(self):
        self._refresh_history()


# ═══════════════════════════════════════════════════════════════════════
# VOTER VIEW
# ═══════════════════════════════════════════════════════════════════════
class VoterView(ctk.CTkFrame):
    def __init__(self, parent, bridge: Bridge, db: DB, app):
        super().__init__(parent, fg_color=BG)
        self.bridge = bridge
        self.db     = db
        self.app    = app
        self.secret_key = ""
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color=BG)
        top.pack(fill="x", padx=20, pady=(16,0))
        lbl(top,"🗳️  Voter Portal", size=22, weight="bold").pack(side="left")
        btn(top,"↩ Back", self.app.show_login, color=CARD2, hover=CARD,
            width=100, height=32).pack(side="right")

        # Tab bar
        self.tabview = ctk.CTkTabview(self, fg_color=BG,
                                       segmented_button_fg_color=CARD,
                                       segmented_button_selected_color=BLUE,
                                       segmented_button_unselected_color=CARD,
                                       text_color=TEXT)
        self.tabview.pack(fill="both", expand=True, padx=20, pady=12)
        self.tabview.add("📝 Register")
        self.tabview.add("🗳️  Cast Vote")
        self.tabview.add("✅ Verify Vote")
        self.tabview.add("📟 Output")

        self._build_register_tab(self.tabview.tab("📝 Register"))
        self._build_vote_tab(self.tabview.tab("🗳️  Cast Vote"))
        self._build_verify_tab(self.tabview.tab("✅ Verify Vote"))

        # Shared terminal
        self.term = terminal(self.tabview.tab("📟 Output"), height=380)
        self.term.pack(fill="both", expand=True, padx=8, pady=8)
        self.term.configure(state="disabled")

    # ── Register tab ─────────────────────────────────────────────────
    def _build_register_tab(self, tab):
        f = card(tab)
        f.pack(fill="both", expand=True, padx=8, pady=8)
        lbl(f,"📝  New Voter Registration", size=16, weight="bold").pack(padx=16,pady=(16,4),anchor="w")
        lbl(f,"Your ID and fingerprint must be in the admin-loaded voter file.",
            size=12, color=MUTED).pack(padx=16, pady=(0,12), anchor="w")

        lbl(f,"Voter Number (e.g. BD001)", size=12, color=MUTED).pack(padx=16, anchor="w")
        self.reg_vnum = entry(f,"BD001", width=320)
        self.reg_vnum.pack(padx=16, pady=(2,12))

        lbl(f,"Fingerprint (4-digit)", size=12, color=MUTED).pack(padx=16, anchor="w")
        self.reg_fp = entry(f,"1234", width=320, show="●")
        self.reg_fp.pack(padx=16, pady=(2,16))

        btn(f,"📝 Register Account", self._submit_registration, color=GREEN,
            hover="#2ea043", width=320).pack(pady=4)

        # Key display
        key_card = card(f, fg_color="#0a1a0a", border_color="#1a5a1a")
        key_card.pack(fill="x", padx=16, pady=12)
        lbl(key_card,"Your Secret Key (copy & save this!)", size=12, color=GREEN).pack(
            padx=12, pady=(10,4), anchor="w")
        self.key_display = ctk.CTkTextbox(
            key_card, height=52, font=ctk.CTkFont(family="Consolas", size=11),
            fg_color="#0a1a0a", text_color="#3fb950", corner_radius=6,
            border_width=0, wrap="word")
        self.key_display.pack(fill="x", padx=12, pady=(0,10))
        self.key_display.configure(state="disabled")

        btn(f,"📋 Copy Key to Clipboard", self._copy_key, color=CARD2,
            hover=CARD, width=200).pack(pady=4)

    # ── Cast Vote tab ─────────────────────────────────────────────────
    def _build_vote_tab(self, tab):
        f = card(tab)
        f.pack(fill="both", expand=True, padx=8, pady=8)
        lbl(f,"🗳️  Cast Your Vote", size=16, weight="bold").pack(padx=16,pady=(16,4),anchor="w")

        # Login section
        login_row = ctk.CTkFrame(f, fg_color=CARD)
        login_row.pack(fill="x", padx=12, pady=4)
        lbl(login_row,"Secret Key:", size=12, color=MUTED).pack(side="left", padx=8)
        self.vote_secret = entry(login_row, "Your secret key", width=340)
        self.vote_secret.pack(side="left", padx=4, pady=6)

        fp_row = ctk.CTkFrame(f, fg_color=CARD)
        fp_row.pack(fill="x", padx=12, pady=4)
        lbl(fp_row,"Fingerprint:", size=12, color=MUTED).pack(side="left", padx=8)
        self.vote_fp = entry(fp_row, "4-digit fingerprint", width=340, show="●")
        self.vote_fp.pack(side="left", padx=4, pady=6)

        otp_row = ctk.CTkFrame(f, fg_color=CARD)
        otp_row.pack(fill="x", padx=12, pady=4)
        lbl(otp_row,"OTP from Agent:", size=12, color=MUTED).pack(side="left", padx=8)
        self.vote_otp = entry(otp_row, "6-digit OTP", width=180)
        self.vote_otp.pack(side="left", padx=4, pady=6)

        # Candidate selection
        lbl(f,"Select Candidate:", size=13, weight="bold").pack(padx=16,pady=(12,4),anchor="w")
        self.cand_frame = ctk.CTkScrollableFrame(f, fg_color=CARD2,
                                                  corner_radius=8, height=120)
        self.cand_frame.pack(fill="x", padx=12, pady=4)
        self.selected_cand = tk.IntVar(value=0)

        btn(f,"🔃 Refresh Candidates", self._load_candidates, color=CARD2,
            hover=CARD, width=200).pack(pady=4)
        btn(f,"🗳️  Submit Vote", self._cast_vote, color=BLUE,
            hover=BLUE_LT, width=320).pack(pady=8)

        self.vote_result = lbl(f,"", size=14, weight="bold")
        self.vote_result.pack(pady=4)
        self._load_candidates()

    # ── Verify tab ────────────────────────────────────────────────────
    def _build_verify_tab(self, tab):
        f = card(tab)
        f.pack(fill="both", expand=True, padx=8, pady=8)
        lbl(f,"✅  Verify Your Vote on the Blockchain", size=16, weight="bold").pack(
            padx=16, pady=(16,4), anchor="w")
        lbl(f,"Enter your secret key to prove your vote is recorded immutably.",
            size=12, color=MUTED).pack(padx=16, pady=(0,12), anchor="w")

        lbl(f,"Secret Key", size=12, color=MUTED).pack(padx=16, anchor="w")
        self.ver_secret = entry(f,"Your secret key", width=380)
        self.ver_secret.pack(padx=16, pady=(2,12))
        lbl(f,"Fingerprint", size=12, color=MUTED).pack(padx=16, anchor="w")
        self.ver_fp = entry(f,"4-digit fingerprint", width=380, show="●")
        self.ver_fp.pack(padx=16, pady=(2,16))
        btn(f,"🔍 Verify My Vote", self._verify_vote, color=BLUE,
            hover=BLUE_LT, width=320).pack(pady=4)

        self.verify_box = ctk.CTkTextbox(
            f, height=200, font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=CARD2, text_color=GREEN, corner_radius=8,
            border_width=1, border_color=BORDER, wrap="word")
        self.verify_box.pack(fill="x", padx=16, pady=12)
        self.verify_box.configure(state="disabled")

    # ── Actions ───────────────────────────────────────────────────────
    def _submit_registration(self):
        vnum = self.reg_vnum.get().strip()
        fp   = self.reg_fp.get().strip()
        if not vnum or not fp:
            messagebox.showwarning("Missing","Enter Voter Number and Fingerprint.")
            return
        out(self.term, f"[VOTER] Registering: {vnum}")
        self.tabview.set("📟 Output")
        def worker():
            o, secret = self.bridge.voter_register(vnum, fp)
            self.after(0, self._reg_done, o, secret)
        threading.Thread(target=worker, daemon=True).start()

    def _reg_done(self, output, secret):
        out(self.term, output)
        if secret:
            self.secret_key = secret
            self.key_display.configure(state="normal")
            self.key_display.delete("1.0","end")
            self.key_display.insert("1.0", secret)
            self.key_display.configure(state="disabled")
            self.vote_secret.delete(0,"end")
            self.vote_secret.insert(0, secret)
            self.ver_secret.delete(0,"end")
            self.ver_secret.insert(0, secret)
            self.tabview.set("📝 Register")
            self.app.set_status("Registration successful ✓ Save your key!", True)
            messagebox.showinfo("✓ Registered",
                f"Account created!\n\nYour Secret Key:\n{secret}\n\n⚠ Save it now — it won't be shown again!")
        else:
            self.tabview.set("📟 Output")
            self.app.set_status("Registration failed ✗", False)

    def _copy_key(self):
        if self.secret_key:
            self.clipboard_clear()
            self.clipboard_append(self.secret_key)
            self.app.set_status("Secret key copied to clipboard ✓", True)

    def _load_candidates(self):
        for w in self.cand_frame.winfo_children(): w.destroy()
        self.selected_cand.set(0)
        def worker():
            o = self.bridge.admin_get_results()
            data = Bridge.parse_results(o)
            cands = list(data.keys()) if data else self.db.get_candidates()
            self.after(0, self._populate_candidates, cands)
        threading.Thread(target=worker, daemon=True).start()

    def _populate_candidates(self, cands):
        for w in self.cand_frame.winfo_children(): w.destroy()
        if not cands:
            lbl(self.cand_frame,"No candidates found. Ask admin to add some.", color=MUTED).pack(pady=12)
            return
        self.candidates_list = cands
        for i, name in enumerate(cands, start=1):
            r = ctk.CTkRadioButton(
                self.cand_frame, text=f"  {name}",
                variable=self.selected_cand, value=i,
                font=ctk.CTkFont(size=13), text_color=TEXT,
                fg_color=BLUE, hover_color=BLUE_LT)
            r.pack(anchor="w", padx=12, pady=4)

    def _cast_vote(self):
        secret = self.vote_secret.get().strip()
        fp     = self.vote_fp.get().strip()
        otp    = self.vote_otp.get().strip()
        cand_i = self.selected_cand.get()
        if not secret or not fp or not otp:
            messagebox.showwarning("Missing","Enter secret key, fingerprint, and OTP.")
            return
        if cand_i == 0:
            messagebox.showwarning("Select Candidate","Please select a candidate.")
            return
        if not messagebox.askyesno("Confirm Vote",
                f"Confirm your vote for:\n\n  {self.candidates_list[cand_i-1]}\n\nThis cannot be changed!"):
            return
        out(self.term, f"[VOTER] Casting vote for candidate #{cand_i}...")
        self.tabview.set("📟 Output")
        def worker():
            o, ok = self.bridge.voter_cast_vote(secret, fp, otp, cand_i)
            self.after(0, self._vote_done, o, ok, self.candidates_list[cand_i-1])
        threading.Thread(target=worker, daemon=True).start()

    def _vote_done(self, output, ok, cand_name):
        out(self.term, output)
        if ok:
            self.vote_result.configure(text=f"✓ Vote cast for {cand_name}!", text_color=GREEN)
            self.app.set_status("Vote cast successfully ✓", True)
            self.tabview.set("🗳️  Cast Vote")
            messagebox.showinfo("✓ Vote Cast",
                f"Your vote for '{cand_name}' has been recorded on the blockchain!\n\nUse 'Verify Vote' tab to confirm.")
        else:
            self.vote_result.configure(text="✗ Vote failed — check OTP/credentials", text_color=RED)
            self.app.set_status("Vote failed ✗", False)
            self.tabview.set("📟 Output")

    def _verify_vote(self):
        secret = self.ver_secret.get().strip()
        fp     = self.ver_fp.get().strip()
        if not secret or not fp:
            messagebox.showwarning("Missing","Enter secret key and fingerprint.")
            return
        out(self.term, "[VOTER] Verifying vote on blockchain...")
        def worker():
            o, ok = self.bridge.voter_verify(secret, fp)
            self.after(0, self._verify_done, o, ok)
        threading.Thread(target=worker, daemon=True).start()

    def _verify_done(self, output, ok):
        out(self.term, output)
        self.verify_box.configure(state="normal")
        self.verify_box.delete("1.0","end")
        color = GREEN if ok else RED
        self.verify_box.configure(text_color=color)
        self.verify_box.insert("1.0", output.strip())
        self.verify_box.configure(state="disabled")
        self.tabview.set("✅ Verify Vote")
        self.app.set_status("Vote verified ✓" if ok else "Vote not found ✗", ok)

    def on_show(self):
        self._load_candidates()


# ═══════════════════════════════════════════════════════════════════════
# ACTIVITY LOG VIEW
# ═══════════════════════════════════════════════════════════════════════
class ActivityView(ctk.CTkFrame):
    def __init__(self, parent, db: DB, app):
        super().__init__(parent, fg_color=BG)
        self.db  = db
        self.app = app
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color=BG)
        top.pack(fill="x", padx=20, pady=(16,0))
        lbl(top,"📋  Activity Log", size=22, weight="bold").pack(side="left")
        btn(top,"↩ Back", self.app.show_login, color=CARD2, hover=CARD,
            width=100, height=32).pack(side="right")
        btn(top,"🔃 Refresh", self.on_show, color=BLUE, hover=BLUE_LT,
            width=100, height=32).pack(side="right", padx=8)

        f = card(self)
        f.pack(fill="both", expand=True, padx=20, pady=12)

        # Table header
        hdr = ctk.CTkFrame(f, fg_color=CARD2, corner_radius=6)
        hdr.pack(fill="x", padx=8, pady=(8,0))
        for txt, w in [("Timestamp",150),("Role",60),("Action",140),("Details",260),("✓",30)]:
            lbl(hdr, txt, size=11, weight="bold", color=MUTED, width=w, anchor="w").pack(
                side="left", padx=4, pady=6)

        self.scroll = ctk.CTkScrollableFrame(f, fg_color=CARD, corner_radius=6)
        self.scroll.pack(fill="both", expand=True, padx=8, pady=4)

    def on_show(self):
        for w in self.scroll.winfo_children(): w.destroy()
        rows = self.db.recent_logs(80)
        for ts, role, action, details, success in rows:
            row = ctk.CTkFrame(self.scroll, fg_color=CARD2, corner_radius=4)
            row.pack(fill="x", pady=1)
            icon = "✅" if success else "❌"
            role_color = {
                "ADMIN": BLUE, "AGENT": YELLOW, "VOTER": GREEN
            }.get(role, MUTED)
            for txt, w in [
                (ts,        150), (role, 60),
                (action,    140), (str(details or ""), 260),
                (icon,       30),
            ]:
                lbl(row, txt, size=11,
                    color=role_color if txt==role else TEXT,
                    width=w, anchor="w").pack(side="left", padx=4, pady=5)


# ═══════════════════════════════════════════════════════════════════════
# LOGIN / ROLE SELECTION SCREEN
# ═══════════════════════════════════════════════════════════════════════
class LoginView(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=BG)
        self.app = app
        self._build()

    def _build(self):
        # Hero
        hero = ctk.CTkFrame(self, fg_color=BG)
        hero.pack(expand=True, fill="both")

        # Center container
        center = ctk.CTkFrame(hero, fg_color=BG)
        center.place(relx=0.5, rely=0.5, anchor="center")

        lbl(center,"🗳️", size=52).pack(pady=(0,4))
        lbl(center,"Blockchain Voting System", size=28, weight="bold", color=TEXT).pack()
        lbl(center,"AES-256 Encrypted  ·  SHA-256 PoW  ·  P2P Distributed",
            size=13, color=MUTED).pack(pady=(4,32))

        # Role cards
        cards_row = ctk.CTkFrame(center, fg_color=BG)
        cards_row.pack(pady=8)

        for icon, title, desc, cb, col in [
            ("🔐","Admin",   "Manage candidates,\nvoter file & results", self.app.show_admin, BLUE),
            ("👮","Agent",   "Verify voters &\nissue secure OTPs",       self.app.show_agent, YELLOW),
            ("🗳️","Voter",   "Register & cast\nyour anonymous vote",     self.app.show_voter, GREEN),
            ("📋","Activity","View full system\nactivity log",            self.app.show_activity, ORANGE),
        ]:
            c = card(cards_row, fg_color=CARD2, border_color=col, width=155)
            c.pack(side="left", padx=10, ipady=8)
            lbl(c, icon, size=34).pack(pady=(18,4))
            lbl(c, title, size=15, weight="bold", color=col).pack()
            lbl(c, desc, size=11, color=MUTED, justify="center").pack(pady=(4,8))
            btn(c, f"Open →", cb, color=col,
                hover=col, width=130, height=34).pack(pady=(4,14))

        # System check strip
        chk = ctk.CTkFrame(center, fg_color=CARD, corner_radius=8)
        chk.pack(fill="x", pady=24)
        for exe, name in [(ADMIN_EXE,"admin.exe"),(AGENT_EXE,"agent.exe"),(VOTER_EXE,"voter.exe")]:
            ok = os.path.exists(exe)
            c  = GREEN if ok else RED
            lbl(chk, f"{'✅' if ok else '❌'} {name}", size=12, color=c
                ).pack(side="left", padx=16, pady=10)

        lbl(center, f"DB: {os.path.basename(DB_PATH)}    Base: {BASE_DIR}",
            size=10, color=MUTED).pack(pady=4)


# ═══════════════════════════════════════════════════════════════════════
# MAIN APPLICATION
# ═══════════════════════════════════════════════════════════════════════
class VotingApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Blockchain Voting System v3.0")
        self.geometry("1100x720")
        self.minsize(900, 620)
        self.configure(fg_color=BG)

        self.db     = DB()
        self.bridge = Bridge(self.db)

        self._build_header()
        self._build_content()
        self._build_statusbar()

        # Init views
        self.login_view    = LoginView(self.content, self)
        self.admin_view    = AdminView(self.content, self.bridge, self.db, self)
        self.agent_view    = AgentView(self.content, self.bridge, self.db, self)
        self.voter_view    = VoterView(self.content, self.bridge, self.db, self)
        self.activity_view = ActivityView(self.content, self.db, self)

        self.current_view = None
        self.show_login()

    def _build_header(self):
        hdr = ctk.CTkFrame(self, fg_color=CARD, height=52, corner_radius=0,
                            border_width=1, border_color=BORDER)
        hdr.pack(fill="x", side="top")
        hdr.pack_propagate(False)
        lbl(hdr,"🗳️  Blockchain Voting System", size=16, weight="bold",
            color=HL).pack(side="left", padx=20)
        # Voting day badge
        self.vd_badge = ctk.CTkLabel(hdr, text="◼ CLOSED",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=RED, fg_color="#3a0a0a",
            corner_radius=6, padx=10, pady=4)
        self.vd_badge.pack(side="right", padx=16)
        lbl(hdr,"Voting Day:", size=12, color=MUTED).pack(side="right", padx=4)

    def _build_content(self):
        self.content = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.content.pack(fill="both", expand=True)

    def _build_statusbar(self):
        bar = ctk.CTkFrame(self, fg_color=CARD2, height=30, corner_radius=0)
        bar.pack(fill="x", side="bottom")
        bar.pack_propagate(False)
        self.status_lbl = ctk.CTkLabel(bar, text="● Ready",
            font=ctk.CTkFont(size=11), text_color=MUTED)
        self.status_lbl.pack(side="left", padx=14)
        ctk.CTkLabel(bar, text=f"DB: {os.path.basename(DB_PATH)}",
            font=ctk.CTkFont(size=11), text_color=MUTED).pack(side="right", padx=14)

    def _show_view(self, view):
        if self.current_view:
            self.current_view.pack_forget()
        view.pack(fill="both", expand=True)
        self.current_view = view
        if hasattr(view, "on_show"):
            view.on_show()

    def show_login(self):    self._show_view(self.login_view)
    def show_admin(self):    self._show_view(self.admin_view)
    def show_agent(self):    self._show_view(self.agent_view)
    def show_voter(self):    self._show_view(self.voter_view)
    def show_activity(self): self._show_view(self.activity_view)

    def set_status(self, msg, ok=True):
        color = GREEN if ok else RED
        icon  = "●" if ok else "✗"
        self.status_lbl.configure(text=f"{icon} {msg}", text_color=color)

    def set_voting_day_badge(self, is_open: bool):
        if is_open:
            self.vd_badge.configure(text="◉ OPEN", text_color=GREEN, fg_color="#0a2a0a")
        else:
            self.vd_badge.configure(text="◼ CLOSED", text_color=RED, fg_color="#3a0a0a")


# ═══════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    # Quick dep check
    missing = []
    try: import customtkinter
    except ImportError: missing.append("customtkinter")
    try: import matplotlib
    except ImportError: missing.append("matplotlib")

    if missing:
        print(f"[!] Missing packages: {', '.join(missing)}")
        print(f"    Run: pip install {' '.join(missing)}")
        sys.exit(1)

    app = VotingApp()
    app.mainloop()
