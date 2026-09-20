"""
voting_gui.py — Main Launcher Hub for the Blockchain Voting System
Provides real-time system monitoring, role launch cards, workflow visualizer,
and binary integrity diagnostics.
"""

import sys, os, subprocess, time
from tkinter import messagebox
import customtkinter as ctk
from voting_core import *

class LauncherApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("🗳️ Main Hub — Blockchain Voting System v3.0")
        self.geometry("1100x750")
        self.minsize(960, 650)
        self.configure(fg_color=BG)

        self.db = DB()
        self.bridge = Bridge(self.db)
        self.last_sync_ts = self.db.get_last_update_ts()
        self.last_cpp_log_id = 0
        _, self.local_enc_mtime = self.db.check_file_sync(0.0)

        self._build_ui()
        self.after(1000, self._auto_sync)
        self.after(50, self._process_async_queue)

    def _process_async_queue(self):
        poll_async_queue()
        self.after(50, self._process_async_queue)

    def _build_ui(self):
        # Header Banner
        hdr = ctk.CTkFrame(self, fg_color=CARD, height=64, corner_radius=0,
                           border_width=1, border_color=BORDER)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        lbl(hdr, "🗳️  Blockchain Voting System v3.0", size=20, weight="bold", color=TEXT).pack(side="left", padx=20)
        lbl(hdr, "AES-256 Encrypted  ·  SHA-256 PoW  ·  P2P Distributed Consensus",
            size=12, color=MUTED).pack(side="left", padx=10)

        self.hub_vd_badge = badge(hdr, "🔴 VOTING DAY: CLOSED", color=RED)
        self.hub_vd_badge.pack(side="right", padx=16)

        self.hub_chain_badge = badge(hdr, "🛡️ CHAIN: CLEAN", color=GREEN)
        self.hub_chain_badge.pack(side="right", padx=6)

        # Status Bar
        self.status_lbl = status_bar(self, f"● Main Hub Online · CWD: {BASE_DIR}")

        # Scrollable Main Content
        main_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        main_frame.pack(fill="both", expand=True, padx=20, pady=12)

        # 1. Live Overview Strip
        strip_card = card(main_frame, fg_color=CARD)
        strip_card.pack(fill="x", pady=(0, 14))

        lbl(strip_card, "📊  Live Blockchain Network Status", size=14, weight="bold", color=CYAN).pack(
            padx=16, pady=(12, 6), anchor="w")

        metrics_row = ctk.CTkFrame(strip_card, fg_color="transparent")
        metrics_row.pack(fill="x", padx=12, pady=(0, 12))

        self.metric_widgets = {
            "blocks":     stat_card(metrics_row, "Blocks on Chain", "—", "📦", BLUE),
            "eligible":   stat_card(metrics_row, "Eligible Voters", "—", "👥", CYAN),
            "registered": stat_card(metrics_row, "Registered Accounts", "—", "📝", GREEN),
            "votes":      stat_card(metrics_row, "Votes Cast", "—", "🗳️", YELLOW),
            "candidates": stat_card(metrics_row, "Candidates", "—", "🏆", PURPLE),
        }

        # 2. 4 Role Launcher Cards
        lbl(main_frame, "🖥️  Select Role Terminal to Launch", size=15, weight="bold").pack(pady=(4, 8), anchor="w")

        cards_row = ctk.CTkFrame(main_frame, fg_color="transparent")
        cards_row.pack(fill="x", pady=(0, 14))
        cards_row.columnconfigure((0, 1, 2, 3), weight=1)

        roles = [
            ("🔐", "Admin Panel", "Manage candidates, load voter whitelist, toggle voting day, and audit full ledger.",
             "admin_gui.py", BLUE, "🛡️ Commission Authority"),
            ("👮", "Agent Panel", "Physically verify voter biometrics at the polling booth and generate time-limited OTPs.",
             "agent_gui.py", YELLOW, "🛂 Polling Officer"),
            ("🗳️", "Voter Panel", "Register account, generate unique secret key, cast encrypted vote, and verify proof.",
             "voter_gui.py", GREEN, "👤 Citizen Terminal"),
            ("📋", "System Logs", "View real-time SQLite audit trail of all transactions and events across all terminals.",
             "activity_gui.py", ORANGE, "📜 Audit Ledger"),
        ]

        for i, (icon, title, desc, script, col, cred) in enumerate(roles):
            c = card(cards_row, fg_color=CARD, border_color=BORDER)
            c.grid(row=0, column=i, sticky="nsew", padx=6, pady=4)

            top_row = ctk.CTkFrame(c, fg_color="transparent")
            top_row.pack(fill="x", padx=12, pady=(16, 4))
            lbl(top_row, icon, size=28).pack(side="left")
            badge(top_row, cred, color=col, size=10).pack(side="right")

            lbl(c, title, size=16, weight="bold", color=col).pack(padx=12, pady=(4, 4), anchor="w")
            lbl(c, desc, size=11, color=TEXT_SEC, justify="left", wraplength=190).pack(
                padx=12, pady=(0, 8), anchor="w")

            def make_cmd(s=script):
                self.launch_screen(s)

            btn(c, f"Launch {title} ↗", make_cmd, color=col, hover=BLUE_LT if col==BLUE else CARD_HOV,
                text_color="#0f172a" if col in (YELLOW, GREEN) else "#ffffff", width=190, height=36).pack(
                padx=12, pady=(8, 16))

        # 3. Live C++ Blockchain Execution Terminal & Output Visualizer
        cpp_box_card = card(main_frame, fg_color=CARD, border_color=BORDER)
        cpp_box_card.pack(fill="x", pady=(0, 14))

        cpp_hdr = ctk.CTkFrame(cpp_box_card, fg_color="transparent")
        cpp_hdr.pack(fill="x", padx=16, pady=(12, 6))

        lbl(cpp_hdr, "📟  Live C++ Blockchain Execution Terminal & Output Visualizer", size=15, weight="bold", color=HL).pack(side="left")
        self.cpp_live_badge = badge(cpp_hdr, "● STREAMING C++ OUTPUT", color=GREEN, size=10)
        self.cpp_live_badge.pack(side="right", padx=6)

        # Quick Actions Row
        cpp_btn_bar = ctk.CTkFrame(cpp_box_card, fg_color="transparent")
        cpp_btn_bar.pack(fill="x", padx=16, pady=(0, 6))

        btn(cpp_btn_bar, "⚡ Sync Blockchain", self._sync_cpp_now, color=BLUE, hover=BLUE_LT, width=145, height=28).pack(side="left", padx=(0, 4))
        btn(cpp_btn_bar, "📊 View Results", self._view_results_now, color=CARD2, hover=BORDER, width=130, height=28).pack(side="left", padx=4)
        btn(cpp_btn_bar, "🛡️ Verify PoW", self._verify_integrity_now, color=CARD2, hover=BORDER, width=125, height=28).pack(side="left", padx=4)
        btn(cpp_btn_bar, "📜 Audit Ledger", self._audit_ledger_now, color=CARD2, hover=BORDER, width=125, height=28).pack(side="left", padx=4)
        btn(cpp_btn_bar, "🧹 Clear Stream", self._clear_cpp_term, color=CARD2, hover=BORDER, width=110, height=28).pack(side="right")

        # Custom C++ Execution Runner Bar
        custom_bar = ctk.CTkFrame(cpp_box_card, fg_color=CARD2, corner_radius=8)
        custom_bar.pack(fill="x", padx=16, pady=(2, 6))

        lbl(custom_bar, "▶ Run C++:", size=11, weight="bold", color=CYAN).pack(side="left", padx=(10, 6), pady=6)
        self.custom_exe_var = ctk.StringVar(value="admin.exe")
        self.custom_exe_menu = ctk.CTkOptionMenu(
            custom_bar, values=["admin.exe", "agent.exe", "voter.exe"],
            variable=self.custom_exe_var, width=115, height=28, fg_color=CARD, button_color=BORDER)
        self.custom_exe_menu.pack(side="left", padx=4)

        self.custom_input_entry = entry(custom_bar, "Stdin (comma-separated, e.g. admin, system, 3, 8)", width=480, height=28)
        self.custom_input_entry.pack(side="left", fill="x", expand=True, padx=6)
        self.custom_input_entry.bind("<Return>", lambda e: self._run_custom_cpp())

        btn(custom_bar, "Execute ▶", self._run_custom_cpp, color=GREEN, hover=GREEN_LT, width=100, height=28).pack(side="right", padx=(4, 10))

        # Real CMD Spawn Bar
        cmd_bar = ctk.CTkFrame(cpp_box_card, fg_color="transparent")
        cmd_bar.pack(fill="x", padx=16, pady=(0, 8))
        lbl(cmd_bar, "💻 Spawn in Windows CMD Prompt:", size=11, color=TEXT_SEC, weight="bold").pack(side="left", padx=(0, 8))
        btn(cmd_bar, "Open Admin CMD", lambda: self._spawn_cmd("admin.exe"), color=CARD2, hover=BORDER, width=140, height=24, font=ctk.CTkFont(size=11)).pack(side="left", padx=3)
        btn(cmd_bar, "Open Agent CMD", lambda: self._spawn_cmd("agent.exe"), color=CARD2, hover=BORDER, width=140, height=24, font=ctk.CTkFont(size=11)).pack(side="left", padx=3)
        btn(cmd_bar, "Open Voter CMD", lambda: self._spawn_cmd("voter.exe"), color=CARD2, hover=BORDER, width=140, height=24, font=ctk.CTkFont(size=11)).pack(side="left", padx=3)

        self.cpp_term = terminal_box(cpp_box_card, height=220)
        self.cpp_term.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        # 4. Security & Cryptographic Protection Standards
        sec_card = card(main_frame, fg_color=CARD)
        sec_card.pack(fill="x", pady=(0, 10))

        sec_header = ctk.CTkFrame(sec_card, fg_color="transparent")
        sec_header.pack(fill="x", padx=16, pady=(12, 6))
        lbl(sec_header, "🛡️  Blockchain Cryptographic & Security Safeguards", size=14, weight="bold", color=GREEN).pack(side="left")
        badge(sec_header, "ENFORCED", color=GREEN, size=10).pack(side="right")

        sec_grid = ctk.CTkFrame(sec_card, fg_color="transparent")
        sec_grid.pack(fill="x", padx=14, pady=(0, 12))
        sec_grid.columnconfigure((0, 1, 2, 3), weight=1)

        safeguards = [
            ("🔒 AES-256 Ledger", "All blocks on disk encrypted with 256-bit AES-CBC and SHA-256 stretched master key.", BLUE),
            ("⛏️ SHA-256 PoW", "Every block requires computational nonce mining and cryptographic hash chaining.", CYAN),
            ("🔐 Salted SHA-256 Auth", "Zero plaintext credentials. Dynamic 16-byte salts and constant-time HMAC verification.", PURPLE),
            ("👤 Biometric Zero Leak", "Fingerprints hashed before chain entry. Booth terminals operate strictly air-gapped.", GREEN),
        ]
        for idx, (stitle, sdesc, scol) in enumerate(safeguards):
            sc = card(sec_grid, fg_color=CARD2, border_color=BORDER)
            sc.grid(row=0, column=idx, sticky="nsew", padx=4, pady=2)
            lbl(sc, stitle, size=12, weight="bold", color=scol).pack(padx=10, pady=(10, 4), anchor="w")
            lbl(sc, sdesc, size=11, color=TEXT_SEC, justify="left").pack(padx=10, pady=(0, 10), anchor="w")

        # 5. 4-Step Interactive Workflow Visualizer
        wf_card = card(main_frame, fg_color=CARD)
        wf_card.pack(fill="x", pady=8)

        lbl(wf_card, "🔄  Standard End-to-End Election Workflow", size=14, weight="bold", color=TEXT).pack(
            padx=16, pady=(14, 4), anchor="w")
        lbl(wf_card, "Follow these four steps to run a complete, tamper-proof voting cycle:",
            size=11, color=MUTED).pack(padx=16, pady=(0, 10), anchor="w")

        steps_row = ctk.CTkFrame(wf_card, fg_color="transparent")
        steps_row.pack(fill="x", padx=12, pady=(0, 14))
        steps_row.columnconfigure((0, 1, 2, 3), weight=1)

        steps = [
            ("Step 1: Admin Setup", "1. Load data.txt whitelist\n2. Add Candidate(s)\n3. Toggle Voting Day to OPEN", BLUE),
            ("Step 2: Polling Agent", "1. Voter arrives at booth\n2. Agent checks ID + Fingerprint\n3. Agent issues 6-digit OTP", YELLOW),
            ("Step 3: Voter Ballot", "1. Voter registers account\n2. Enters Secret Key + OTP\n3. Submits vote into block", GREEN),
            ("Step 4: Audit & Proof", "1. Admin checks live bar chart\n2. Voter verifies proof on chain\n3. Logs stream all events", PURPLE),
        ]

        for idx, (stitle, sdesc, scol) in enumerate(steps):
            sc = card(steps_row, fg_color=CARD2, border_color=BORDER)
            sc.grid(row=0, column=idx, sticky="nsew", padx=4, pady=2)
            lbl(sc, stitle, size=12, weight="bold", color=scol).pack(padx=10, pady=(10, 4), anchor="w")
            lbl(sc, sdesc, size=11, color=TEXT_SEC, justify="left").pack(padx=10, pady=(0, 10), anchor="w")

        # 6. Executable & File Diagnostics Strip
        chk_card = card(main_frame, fg_color=CARD2)
        chk_card.pack(fill="x", pady=(8, 16))

        chk_in = ctk.CTkFrame(chk_card, fg_color="transparent")
        chk_in.pack(fill="x", padx=14, pady=8)
        lbl(chk_in, "Binary Diagnostics:", size=11, weight="bold", color=TEXT_SEC).pack(side="left", padx=(0, 12))

        diagnostics = [
            (ADMIN_EXE, "admin.exe"),
            (AGENT_EXE, "agent.exe"),
            (VOTER_EXE, "voter.exe"),
            (os.path.join(BASE_DIR, "election_data.enc"), "election_data.enc"),
            (os.path.join(BASE_DIR, "data.txt"), "data.txt"),
        ]
        for path, name in diagnostics:
            ok = os.path.exists(path)
            badge(chk_in, f"{'✓' if ok else '✗'} {name}", color=GREEN if ok else RED, size=10).pack(
                side="left", padx=4)

        # Initial C++ sync
        self._sync_cpp_now()

    # ── Reactive Auto-Sync (1000ms) ───────────────────────────────────
    def _auto_sync(self):
        try:
            # Check if election_data.enc file modified on disk by external C++ process
            changed, self.local_enc_mtime = self.db.check_file_sync(self.local_enc_mtime)
            if changed:
                self._sync_cpp_now()

            latest_ts = self.db.get_last_update_ts()
            if latest_ts > self.last_sync_ts:
                self.last_sync_ts = latest_ts
                self._update_metrics()
                self._poll_cpp_logs()
        except Exception:
            pass
        self.after(1000, self._auto_sync)

    def _poll_cpp_logs(self):
        logs = self.db.get_recent_cpp_logs(20)
        if not logs:
            return
        for lid, ts, exe, inputs, output in reversed(logs):
            if lid > self.last_cpp_log_id:
                self.last_cpp_log_id = lid
                hdr = f"\n>>> [C++ STREAM | {exe.upper()} | {ts}] cmd: {inputs or 'default'}\n"
                term_write(self.cpp_term, hdr)
                term_write(self.cpp_term, output.strip() + "\n")

    def _sync_cpp_now(self):
        term_write(self.cpp_term, "\n[SYSTEM] Triggering C++ blockchain query (admin.exe)...\n")
        def cb(o):
            self._update_metrics()
            self._poll_cpp_logs()
        run_async(self.bridge.sync_blockchain_state, callback=cb)

    def _view_results_now(self):
        term_write(self.cpp_term, "\n[SYSTEM] Querying live election tallies (admin.exe 3)...\n")
        def cb(text):
            self._update_metrics()
            self._poll_cpp_logs()
        run_async(self.bridge.admin_get_results, callback=cb)

    def _verify_integrity_now(self):
        term_write(self.cpp_term, "\n[SYSTEM] Running cryptographic proof-of-work integrity verification...\n")
        def cb(res):
            o, ok = res
            self._update_metrics()
            self._poll_cpp_logs()
        run_async(self.bridge.admin_verify_integrity, callback=cb)

    def _audit_ledger_now(self):
        term_write(self.cpp_term, "\n[SYSTEM] Auditing full blockchain ledger (admin.exe 7)...\n")
        def cb(res):
            o, ok = res
            self._update_metrics()
            self._poll_cpp_logs()
        run_async(self.bridge.admin_audit, "", callback=cb)

    def _run_custom_cpp(self):
        exe = self.custom_exe_var.get().strip()
        raw_in = self.custom_input_entry.get().strip()
        if not raw_in:
            messagebox.showwarning("Input Required", "Enter stdin inputs (e.g. 'admin, system, 3, 8').")
            return
        inputs = [x.strip() for x in raw_in.replace(",", " ").split() if x.strip()]
        term_write(self.cpp_term, f"\n[USER RUN] Executing {exe} with inputs: {inputs}...\n")
        def cb(res):
            o, ok = res
            self._update_metrics()
            self._poll_cpp_logs()
        run_async(self.bridge.run_raw_command, exe, inputs, callback=lambda r: self.after(0, cb, r))

    def _spawn_cmd(self, exe_name):
        exe_path = os.path.join(BASE_DIR, exe_name)
        if not os.path.exists(exe_path):
            messagebox.showerror("Not Found", f"Executable not found: {exe_path}")
            return
        cmd = f'start cmd.exe /k "echo Starting {exe_name}... && .\\{exe_name}"'
        subprocess.Popen(cmd, shell=True, cwd=BASE_DIR)
        self.status_lbl.configure(text=f"● Spawned real CMD window for {exe_name} ✓", text_color=GREEN)

    def _clear_cpp_term(self):
        self.cpp_term.configure(state="normal")
        self.cpp_term.delete("1.0", "end")
        self.cpp_term.configure(state="disabled")

    def _update_metrics(self):
        state = self.db.get_state()

        self.metric_widgets["blocks"].configure(text=str(state["total_blocks"]))
        self.metric_widgets["eligible"].configure(text=str(state["eligible_voters"]))
        self.metric_widgets["registered"].configure(text=str(state["registered_accounts"]))
        self.metric_widgets["votes"].configure(text=str(state["votes_cast"]))
        self.metric_widgets["candidates"].configure(text=str(state["candidates_count"]))

        is_open = state["voting_day"] == "OPEN"
        self.hub_vd_badge.configure(
            text="🟢 VOTING DAY: OPEN" if is_open else "🔴 VOTING DAY: CLOSED",
            text_color=GREEN if is_open else RED,
            fg_color="#0f2e22" if is_open else "#3a1515"
        )

        clean = state["chain_status"] == "CLEAN"
        self.hub_chain_badge.configure(
            text="🛡️ CHAIN: CLEAN" if clean else "⚠️ CHAIN: TAMPERED",
            text_color=GREEN if clean else RED,
            fg_color="#0f2e22" if clean else "#3a1515"
        )

    def launch_screen(self, script_name):
        path = os.path.join(BASE_DIR, script_name)
        if os.path.exists(path):
            subprocess.Popen([sys.executable, path],
                             creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0)
            self.db.log("HUB", "Launched Window", script_name, True)
            self.status_lbl.configure(text=f"● Launched {script_name} in new process", text_color=GREEN)
        else:
            messagebox.showerror("File Not Found", f"Could not locate application file:\n{path}")

if __name__ == "__main__":
    app = LauncherApp()
    app.mainloop()
