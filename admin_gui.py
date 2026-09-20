"""
admin_gui.py — Standalone Admin Dashboard with Real-Time Reactive Sync
Provides Election Commission controls: candidate management, voter file loading,
voting day toggle, integrity auditing, live matplotlib tallies, and cross-terminal sync.
"""

import sys, os, threading, time
from tkinter import messagebox, filedialog
import customtkinter as ctk
from voting_core import *

class AdminApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("🔐 Admin Dashboard — Blockchain Voting System")
        self.geometry("1120x780")
        self.minsize(980, 680)
        self.configure(fg_color=BG)

        self.db     = DB()
        self.auth   = AuthManager(self.db)
        self.bridge = Bridge(self.db)
        self.last_sync_ts = 0.0
        self.last_cpp_log_id = 0
        self.local_enc_mtime = 0.0
        self.is_logged_in = False

        # Main view container
        self.container = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.container.pack(fill="both", expand=True)

        self.show_login()

        # Start reactive auto-sync loop (1000ms interval)
        self.after(1000, self._auto_sync)
        self.after(50, self._process_async_queue)

    def _process_async_queue(self):
        poll_async_queue()
        self.after(50, self._process_async_queue)

    def show_login(self):
        self.is_logged_in = False
        for w in self.container.winfo_children():
            w.destroy()

        login_frame = ctk.CTkFrame(self.container, fg_color=BG)
        login_frame.place(relx=0.5, rely=0.5, anchor="center")

        lbl(login_frame, "🔐", size=52).pack(pady=(0, 4))
        lbl(login_frame, "Election Commission Portal", size=24, weight="bold", color=TEXT).pack(pady=4)
        lbl(login_frame, "Authenticate with Admin credentials to manage the blockchain election",
            size=12, color=MUTED).pack(pady=(0, 20))

        card_frame = card(login_frame, width=380, height=310)
        card_frame.pack(padx=20, pady=10)
        card_frame.pack_propagate(False)

        lbl(card_frame, "Admin ID", size=12, color=MUTED, weight="bold").pack(padx=20, pady=(20, 2), anchor="w")
        self.id_entry = entry(card_frame, "Enter Admin Username", width=340)
        self.id_entry.pack(padx=20, pady=4)

        lbl(card_frame, "Password", size=12, color=MUTED, weight="bold").pack(padx=20, pady=(10, 2), anchor="w")
        self.pass_entry = entry(card_frame, "Enter Admin Password", width=340, show="●")
        self.pass_entry.pack(padx=20, pady=4)

        btn(card_frame, "Login to Dashboard →", self.verify_login, color=BLUE, hover=BLUE_LT,
            width=340, height=40).pack(padx=20, pady=(22, 10))

        self.error_lbl = lbl(login_frame, "", size=12, color=RED)
        self.error_lbl.pack(pady=4)

        lbl(login_frame, "🔒 Protected by Cryptographic Salted SHA-256 Authentication", size=11, color=MUTED).pack(pady=(4, 0))

    def verify_login(self):
        admin_id   = self.id_entry.get().strip()
        admin_pass = self.pass_entry.get().strip()

        ok, msg = self.auth.verify_login("admin", admin_id, admin_pass)
        if ok:
            self.show_dashboard()
        else:
            self.error_lbl.configure(text=f"❌ {msg}")

    # ── Change Password Dialog ─────────────────────────────────────────
    def _show_change_password_dialog(self):
        dialog = ctk.CTkToplevel(self)
        dialog.title("🔑 Change Admin Password")
        dialog.geometry("420x370")
        dialog.configure(fg_color=BG)
        dialog.transient(self)
        dialog.grab_set()

        lbl(dialog, "🔑 Update Admin Password", size=16, weight="bold", color=HL).pack(pady=(20, 4))
        lbl(dialog, "Enforce strong authentication for the Election Commission", size=11, color=MUTED).pack(pady=(0, 16))

        dcard = card(dialog, fg_color=CARD, width=380, height=230)
        dcard.pack(padx=20, pady=0)
        dcard.pack_propagate(False)

        lbl(dcard, "Current Password", size=11, color=MUTED).pack(padx=16, pady=(12, 2), anchor="w")
        curr_p = entry(dcard, "Current password", width=340, show="●")
        curr_p.pack(padx=16, pady=2)

        lbl(dcard, "New Password (min 6 characters)", size=11, color=MUTED).pack(padx=16, pady=(8, 2), anchor="w")
        new_p = entry(dcard, "New secure password", width=340, show="●")
        new_p.pack(padx=16, pady=2)

        err_lbl = lbl(dialog, "", size=11, color=RED)
        err_lbl.pack(pady=4)

        def do_change():
            cp = curr_p.get().strip()
            np = new_p.get().strip()
            ok, msg = self.auth.change_password("admin", "admin", cp, np)
            if ok:
                messagebox.showinfo("Success", msg)
                dialog.destroy()
            else:
                err_lbl.configure(text=f"❌ {msg}")

        btn(dcard, "Save New Password", do_change, color=BLUE, hover=BLUE_LT, width=340, height=36).pack(padx=16, pady=(14, 10))

    # ── Dashboard Layout ──────────────────────────────────────────────
    def show_dashboard(self):
        self.is_logged_in = True
        for w in self.container.winfo_children():
            w.destroy()

        self.db.log("ADMIN", "Login Successful", "", True)

        # Header Bar
        hdr = ctk.CTkFrame(self.container, fg_color=CARD, height=56, corner_radius=0,
                           border_width=1, border_color=BORDER)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        lbl(hdr, "🔐  Admin Dashboard", size=18, weight="bold", color=HL).pack(side="left", padx=18)

        # Header right widgets
        btn(hdr, "↩ Logout", self.show_login, color=CARD2, hover=BORDER, width=90, height=32).pack(side="right", padx=(6, 16))
        btn(hdr, "🔑 Change Password", self._show_change_password_dialog, color=CARD2, hover=BORDER, width=140, height=32).pack(side="right", padx=6)

        self.integrity_badge = badge(hdr, "🛡️ CHAIN: CLEAN", color=GREEN)
        self.integrity_badge.pack(side="right", padx=6)

        self.vd_badge = badge(hdr, "🔴 VOTING DAY: CLOSED", color=RED)
        self.vd_badge.pack(side="right", padx=6)

        btn(hdr, "🔄 Toggle Voting Day", self._toggle_vd, color=PURPLE, hover="#9333ea",
            width=160, height=32).pack(side="right", padx=6)

        # Status Bar
        self.status_lbl = status_bar(self.container, "● Admin Connected · Real-Time Sync Active")

        # Top Live Metric Strip
        metric_row = ctk.CTkFrame(self.container, fg_color="transparent")
        metric_row.pack(fill="x", padx=16, pady=(10, 6))

        self.stat_widgets = {
            "blocks":     stat_card(metric_row, "Total Blocks",     "—", "📦", BLUE),
            "eligible":   stat_card(metric_row, "Eligible Voters",  "—", "👥", CYAN),
            "registered": stat_card(metric_row, "Registered",       "—", "📝", GREEN),
            "votes":      stat_card(metric_row, "Votes Cast",       "—", "🗳️", YELLOW),
            "candidates": stat_card(metric_row, "Candidates",       "—", "🏆", PURPLE),
        }

        # Body — 2 Columns (40% Left Controls / 60% Right Results & Console)
        body = ctk.CTkFrame(self.container, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=16, pady=4)
        body.columnconfigure(0, weight=4)
        body.columnconfigure(1, weight=6)
        body.rowconfigure(0, weight=1)

        left_col = ctk.CTkScrollableFrame(body, fg_color="transparent")
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=0)

        right_col = ctk.CTkScrollableFrame(body, fg_color="transparent")
        right_col.grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=0)

        self._build_left_controls(left_col)
        self._build_right_visuals(right_col)

        # Initialize local file mtime baseline to avoid double initial refresh
        _, self.local_enc_mtime = self.db.check_file_sync(0.0)
        self.last_sync_ts = self.db.get_last_update_ts()

        # Trigger initial sync from C++
        self._refresh_results()

    def _build_left_controls(self, f):
        # 1. Voter File Section
        vcard = card(f, fg_color=CARD)
        vcard.pack(fill="x", pady=(0, 8))
        lbl(vcard, "📂  Eligible Voter Whitelist", size=14, weight="bold").pack(padx=14, pady=(12, 4), anchor="w")
        lbl(vcard, "Load eligible voter IDs & biometric hashes into the blockchain ledger.",
            size=11, color=MUTED).pack(padx=14, pady=(0, 8), anchor="w")

        self.vf_entry = entry(vcard, "data.txt", width=340)
        self.vf_entry.insert(0, "data.txt")
        self.vf_entry.pack(padx=14, pady=4)

        vf_btns = ctk.CTkFrame(vcard, fg_color="transparent")
        vf_btns.pack(fill="x", padx=14, pady=(6, 12))
        btn(vf_btns, "📂 Browse File", self._browse_vf, color=CARD2, hover=BORDER, width=150).pack(side="left", padx=(0, 4))
        btn(vf_btns, "⚡ Load Voter File", self._load_vf, color=BLUE, hover=BLUE_LT, width=170).pack(side="left", padx=(4, 0))

        # 2. Candidate Management
        ccard = card(f, fg_color=CARD)
        ccard.pack(fill="x", pady=8)
        lbl(ccard, "🏆  Candidate Management", size=14, weight="bold").pack(padx=14, pady=(12, 4), anchor="w")
        lbl(ccard, "Add new options/candidates for voters to choose from.",
            size=11, color=MUTED).pack(padx=14, pady=(0, 8), anchor="w")

        cand_in_row = ctk.CTkFrame(ccard, fg_color="transparent")
        cand_in_row.pack(fill="x", padx=14, pady=4)
        self.cand_e = entry(cand_in_row, "Candidate name (e.g. Alice)", width=220)
        self.cand_e.pack(side="left", padx=(0, 6))
        btn(cand_in_row, "➕ Add", self._add_cand, color=GREEN, hover=GREEN_LT, width=100).pack(side="left")

        # Candidate List Container
        lbl(ccard, "Current Candidates in Election:", size=12, color=TEXT_SEC, weight="bold").pack(padx=14, pady=(8, 4), anchor="w")
        self.cand_list_frame = ctk.CTkFrame(ccard, fg_color=CARD2, corner_radius=8)
        self.cand_list_frame.pack(fill="x", padx=14, pady=(2, 12))

        # 3. Operations
        opcard = card(f, fg_color=CARD)
        opcard.pack(fill="x", pady=8)
        lbl(opcard, "🔧  Blockchain Audit & Operations", size=14, weight="bold").pack(padx=14, pady=(12, 8), anchor="w")

        op_grid = ctk.CTkFrame(opcard, fg_color="transparent")
        op_grid.pack(fill="x", padx=14, pady=(0, 12))
        btn(op_grid, "🔎 Verify Chain Integrity", self._verify, color=CARD2, hover=BORDER, width=160).grid(row=0, column=0, padx=4, pady=4)
        btn(op_grid, "📋 Audit Full Ledger", self._audit, color=CARD2, hover=BORDER, width=160).grid(row=0, column=1, padx=4, pady=4)
        btn(op_grid, "🔄 Refresh Results Now", self._refresh_results, color=CARD2, hover=BORDER, width=160).grid(row=1, column=0, padx=4, pady=4)
        btn(op_grid, "📅 Toggle Voting Day", self._toggle_vd, color=PURPLE, hover="#9333ea", width=160).grid(row=1, column=1, padx=4, pady=4)

        # 4. Danger Zone
        dcard = card(f, fg_color="#180a0e", border_color="#451119")
        dcard.pack(fill="x", pady=(8, 14))
        lbl(dcard, "⚠️  Administrative Reset Options", size=13, weight="bold", color=RED).pack(padx=14, pady=(10, 4), anchor="w")

        d_btns = ctk.CTkFrame(dcard, fg_color="transparent")
        d_btns.pack(fill="x", padx=14, pady=(4, 10))
        btn(d_btns, "🔥 Reset Votes", self._reset_votes, color="#7f1d1d", hover=RED, width=105, height=30).pack(side="left", padx=3)
        btn(d_btns, "💣 Reset All", self._reset_all, color="#7f1d1d", hover=RED, width=105, height=30).pack(side="left", padx=3)
        btn(d_btns, "☢️ Factory Reset", self._factory_reset, color="#991b1b", hover=RED, width=115, height=30).pack(side="left", padx=3)

    def _build_right_visuals(self, f):
        # Matplotlib Live Results Chart
        lbl(f, "📊  Real-Time Vote Results", size=15, weight="bold").pack(pady=(0, 4), anchor="w")
        self.chart_frame = card(f, fg_color=CARD)
        self.chart_frame.pack(fill="x", pady=(0, 8))

        if USE_MPL:
            self.fig = Figure(figsize=(5.5, 2.0), dpi=90, facecolor=CARD)
            self.ax  = self.fig.add_subplot(111)
            self.fig.subplots_adjust(left=0.22, right=0.95, top=0.88, bottom=0.18)
            self.canvas = FigureCanvasTkAgg(self.fig, master=self.chart_frame)
            self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=6)
        else:
            lbl(self.chart_frame, "Install matplotlib to view live bar chart", color=MUTED).pack(pady=20)

        self.tally_summary_lbl = lbl(self.chart_frame, "Loading blockchain tallies...", size=12, color=TEXT_SEC)
        self.tally_summary_lbl.pack(pady=(0, 8))

        # C++ Process Output Drawer Header & Toolbar
        term_hdr = ctk.CTkFrame(f, fg_color="transparent")
        term_hdr.pack(fill="x", pady=(8, 4))
        lbl(term_hdr, "📟  Live Blockchain Output Log", size=14, weight="bold").pack(side="left")
        btn(term_hdr, "🧹 Clear", self._clear_term, color=CARD2, hover=BORDER, width=70, height=26).pack(side="right")
        btn(term_hdr, "🔃 Refresh", self._refresh_results, color=CARD2, hover=BORDER, width=80, height=26).pack(side="right", padx=4)

        self.term = terminal_box(f, height=220)
        self.term.pack(fill="both", expand=True, pady=(0, 8))

        # Initialize chart with empty or initial frame safely
        if USE_MPL:
            self._draw_chart({})

    def _clear_term(self):
        if hasattr(self, 'term'):
            self.term.configure(state="normal")
            self.term.delete("1.0", "end")
            self.term.configure(state="disabled")

    # ── Reactive Auto-Sync (Runs every 1000ms) ────────────────────────
    def _auto_sync(self):
        if self.is_logged_in:
            try:
                # 1. Detect if election_data.enc was updated on disk by an external process
                changed, self.local_enc_mtime = self.db.check_file_sync(self.local_enc_mtime)
                if changed:
                    self._refresh_results()

                # 2. Update reactive metric cards and badges if DB changed
                latest_ts = self.db.get_last_update_ts()
                if latest_ts > self.last_sync_ts:
                    self.last_sync_ts = latest_ts
                    self._update_ui_state()

                # 3. Poll C++ output logs
                self._poll_cpp_logs()
            except Exception as e:
                pass
        self.after(1000, self._auto_sync)

    def _poll_cpp_logs(self):
        if not hasattr(self, 'term'):
            return
        logs = self.db.get_recent_cpp_logs(15)
        if not logs:
            return
        for lid, ts, exe, inputs, output in reversed(logs):
            if lid > self.last_cpp_log_id:
                self.last_cpp_log_id = lid
                hdr = f"\n>>> [C++ LOG STREAM from {exe.upper()} | {ts}]\n"
                term_write(self.term, hdr + output.strip() + "\n")

    def _update_ui_state(self):
        state = self.db.get_state()

        # Update metric cards
        self.stat_widgets["blocks"].configure(text=str(state["total_blocks"]))
        self.stat_widgets["eligible"].configure(text=str(state["eligible_voters"]))
        self.stat_widgets["registered"].configure(text=str(state["registered_accounts"]))
        self.stat_widgets["votes"].configure(text=str(state["votes_cast"]))
        self.stat_widgets["candidates"].configure(text=str(state["candidates_count"]))

        # Update Voting Day Badge
        is_open = state["voting_day"] == "OPEN"
        self.vd_badge.configure(
            text="🟢 VOTING DAY: OPEN" if is_open else "🔴 VOTING DAY: CLOSED",
            text_color=GREEN if is_open else RED,
            fg_color="#0f2e22" if is_open else "#3a1515"
        )

        # Update Integrity Badge
        clean = state["chain_status"] == "CLEAN"
        self.integrity_badge.configure(
            text="🛡️ CHAIN: CLEAN" if clean else "⚠️ CHAIN: TAMPERED",
            text_color=GREEN if clean else RED,
            fg_color="#0f2e22" if clean else "#3a1515"
        )

        # Update candidate list in card
        cands = self.db.get_candidates()
        for w in self.cand_list_frame.winfo_children():
            w.destroy()

        if not cands:
            lbl(self.cand_list_frame, "No candidates registered yet.", size=11, color=MUTED).pack(pady=8)
        else:
            for i, c in enumerate(cands, 1):
                crow = ctk.CTkFrame(self.cand_list_frame, fg_color="transparent")
                crow.pack(fill="x", padx=8, pady=2)
                badge(crow, f"#{i}", color=BLUE, size=10).pack(side="left", padx=(0, 6))
                lbl(crow, c, size=12, color=TEXT, weight="bold").pack(side="left")

    def _set_status(self, msg, ok=True):
        self.status_lbl.configure(
            text=f"{'●' if ok else '✗'} {msg}",
            text_color=GREEN if ok else RED)

    def _write(self, text):
        if hasattr(self, 'term'):
            term_write(self.term, text)

    # ── Operations & Actions ──────────────────────────────────────────
    def _browse_vf(self):
        path = filedialog.askopenfilename(title="Select Voter Whitelist File", initialdir=BASE_DIR,
            filetypes=[("Text files (*.txt)","*.txt"),("All files","*.*")])
        if path:
            self.vf_entry.delete(0, "end")
            self.vf_entry.insert(0, path)

    def _load_vf(self):
        path = self.vf_entry.get().strip() or "data.txt"
        self._write(f"[ADMIN] Requesting C++ to load voter whitelist: {path}")
        def cb(res):
            o, ok = res
            self._write(o)
            self._set_status("Voter whitelist loaded into blockchain ✓" if ok else "Load failed ✗", ok)
            self._refresh_results()
        run_async(self.bridge.admin_load_voter_file, path, callback=cb)

    def _add_cand(self):
        name = self.cand_e.get().strip()
        if not name:
            messagebox.showwarning("Missing Candidate Name", "Please enter a valid candidate name.")
            return
        if "|" in name:
            messagebox.showerror("Invalid Characters", "Candidate name cannot contain '|'.")
            return
        self._write(f"[ADMIN] Adding candidate to blockchain: {name}")
        def cb(res):
            o, ok = res
            self._write(o)
            self.cand_e.delete(0, "end")
            self._set_status(f"Candidate '{name}' registered ✓" if ok else "Registration failed ✗", ok)
            self._refresh_results()
        run_async(self.bridge.admin_add_candidate, name, callback=cb)

    def _toggle_vd(self):
        self._write("[ADMIN] Toggling Voting Day state...")
        def cb(res):
            o, ok = res
            self._write(o)
            is_open = ("Voting Day is now OPEN" in o) or ("Currently: ON" in o)
            self._set_status(f"Voting Day is now {'OPEN 🟢' if is_open else 'CLOSED 🔴'}", ok)
            self._update_ui_state()
        run_async(self.bridge.admin_toggle_voting_day, callback=cb)

    def _verify(self):
        self._write("[ADMIN] Initiating cryptographic blockchain verification...")
        def cb(res):
            o, ok = res
            self._write(o)
            self._set_status("Blockchain integrity verified: CLEAN ✓" if ok else "Blockchain COMPROMISED ✗", ok)
            self._update_ui_state()
        run_async(self.bridge.admin_verify_integrity, callback=cb)

    def _audit(self):
        save = messagebox.askyesno("Audit Report", "Would you like to export the decoded blockchain audit ledger to a file?")
        fp = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text file","*.txt")]) if save else ""
        self._write(f"[ADMIN] Auditing blockchain ledger (File export: {'Yes' if fp else 'No'})...")
        def cb(res):
            o, ok = res
            self._write(o)
            self._set_status("Audit ledger dump complete ✓" if ok else "Audit failed ✗", ok)
        run_async(self.bridge.admin_audit, fp, callback=cb)

    def _refresh_results(self):
        self._write("[ADMIN] Querying live election results from C++ core...")
        def cb(text):
            self._write(text)
            data = Bridge.parse_results(text)
            self._draw_chart(data)
            self._update_ui_state()
        run_async(self.bridge.admin_get_results, callback=cb)

    def _draw_chart(self, data):
        if not USE_MPL:
            return
        self.ax.clear()
        self.ax.set_facecolor(CARD)
        self.fig.set_facecolor(CARD)

        if not data:
            self.ax.text(0.5, 0.5, "No votes recorded yet", ha="center", va="center",
                         color=MUTED, fontsize=12, transform=self.ax.transAxes)
            if hasattr(self, 'tally_summary_lbl'):
                self.tally_summary_lbl.configure(text="No votes recorded yet. Open Voting Day and cast votes via Voter Portal.")
        else:
            candidates = list(data.keys())
            votes      = list(data.values())
            palette    = [BLUE, GREEN, YELLOW, PURPLE, CYAN, RED] * 5

            bars = self.ax.barh(candidates, votes, color=palette[:len(candidates)], height=0.55, edgecolor="none")
            for b, v in zip(bars, votes):
                self.ax.text(b.get_width() + 0.05, b.get_y() + b.get_height() / 2,
                             f" {v} votes", va="center", color=TEXT, fontsize=11, fontweight="bold")

            mx = max(votes) if votes else 1
            self.ax.set_xlim(0, max(mx * 1.35 + 1, 2))
            self.ax.tick_params(colors=TEXT_SEC, labelsize=10)
            self.ax.spines['top'].set_visible(False)
            self.ax.spines['right'].set_visible(False)
            self.ax.spines['bottom'].set_color(BORDER)
            self.ax.spines['left'].set_color(BORDER)

            total = sum(votes)
            leader = max(data, key=data.get)
            if hasattr(self, 'tally_summary_lbl'):
                self.tally_summary_lbl.configure(
                    text=f"Total Votes Cast: {total}   |   Current Leader: {leader} ({data[leader]} votes)"
                )

        self.canvas.draw()

    def _reset_votes(self):
        if messagebox.askyesno("Confirm Reset Votes", "Are you sure you want to delete all votes? Candidates and voters will be kept."):
            self._write("[ADMIN] Resetting votes...")
            def cb(res):
                self._write(res[0])
                self._refresh_results()
            run_async(self.bridge.admin_reset_votes, callback=cb)

    def _reset_all(self):
        if messagebox.askyesno("Confirm Reset All", "Are you sure you want to delete all candidates and votes?"):
            self._write("[ADMIN] Resetting candidates and votes...")
            def cb(res):
                self._write(res[0])
                self._refresh_results()
            run_async(self.bridge.admin_reset_all, callback=cb)

    def _factory_reset(self):
        if messagebox.askyesno("⚠️ FACTORY RESET", "CRITICAL WARNING: This will completely wipe all blockchain files, votes, voters, and candidates. Proceed?", icon="warning"):
            self._write("[ADMIN] 🚨 Executing factory reset...")
            def cb(res):
                self._write(res[0])
                self._refresh_results()
            run_async(self.bridge.admin_factory_reset, callback=cb)

if __name__ == "__main__":
    app = AdminApp()
    app.mainloop()
