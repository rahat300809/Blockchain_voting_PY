"""
agent_gui.py — Standalone Polling Agent Panel with Real-Time Reactive Sync
Provides Biometric Verification, Quick Voter Selection from data.txt,
High-Visibility OTP Generation with Countdown, and Live History Feed.
"""

import sys, os, threading, time
from tkinter import messagebox
import customtkinter as ctk
from voting_core import *

class AgentApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("👮 Polling Agent Panel — Blockchain Voting System")
        self.geometry("1080x760")
        self.minsize(920, 640)
        self.configure(fg_color=BG)

        self.db           = DB()
        self.auth         = AuthManager(self.db)
        self.bridge       = Bridge(self.db)
        self.last_sync_ts = self.db.get_last_update_ts()
        _, self.local_enc_mtime = self.db.check_file_sync(0.0)
        self.is_logged_in = False
        self.active_otp   = ""
        self.countdown_id = None

        self.container = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.container.pack(fill="both", expand=True)

        self.show_login()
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

        lbl(login_frame, "👮", size=52).pack(pady=(0, 4))
        lbl(login_frame, "Polling Agent Portal", size=24, weight="bold", color=TEXT).pack(pady=4)
        lbl(login_frame, "Physical booth verification & cryptographic OTP issuance",
            size=12, color=MUTED).pack(pady=(0, 20))

        card_frame = card(login_frame, width=380, height=310)
        card_frame.pack(padx=20, pady=10)
        card_frame.pack_propagate(False)

        lbl(card_frame, "Agent ID", size=12, color=MUTED, weight="bold").pack(padx=20, pady=(20, 2), anchor="w")
        self.id_entry = entry(card_frame, "Enter Agent Username", width=340)
        self.id_entry.pack(padx=20, pady=4)

        lbl(card_frame, "Password", size=12, color=MUTED, weight="bold").pack(padx=20, pady=(10, 2), anchor="w")
        self.pass_entry = entry(card_frame, "Enter Agent Password", width=340, show="●")
        self.pass_entry.pack(padx=20, pady=4)

        btn(card_frame, "Login as Polling Agent →", self.verify_login, color=YELLOW, hover=YELLOW_LT,
            text_color="#0f172a", width=340, height=40).pack(padx=20, pady=(22, 10))

        self.error_lbl = lbl(login_frame, "", size=12, color=RED)
        self.error_lbl.pack(pady=4)

        lbl(login_frame, "🔒 Protected by Cryptographic Salted SHA-256 Authentication", size=11, color=MUTED).pack(pady=(4, 0))

    def verify_login(self):
        agent_id   = self.id_entry.get().strip()
        agent_pass = self.pass_entry.get().strip()

        ok, msg = self.auth.verify_login("agent", agent_id, agent_pass)
        if ok:
            self.show_dashboard()
        else:
            self.error_lbl.configure(text=f"❌ {msg}")

    # ── Change Password Dialog ─────────────────────────────────────────
    def _show_change_password_dialog(self):
        dialog = ctk.CTkToplevel(self)
        dialog.title("🔑 Change Polling Agent Password")
        dialog.geometry("420x370")
        dialog.configure(fg_color=BG)
        dialog.transient(self)
        dialog.grab_set()

        lbl(dialog, "🔑 Update Agent Password", size=16, weight="bold", color=YELLOW).pack(pady=(20, 4))
        lbl(dialog, "Enforce strong authentication for Polling Booth Officer", size=11, color=MUTED).pack(pady=(0, 16))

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
            ok, msg = self.auth.change_password("agent", "agent", cp, np)
            if ok:
                messagebox.showinfo("Success", msg)
                dialog.destroy()
            else:
                err_lbl.configure(text=f"❌ {msg}")

        btn(dcard, "Save New Password", do_change, color=YELLOW, hover=YELLOW_LT,
            text_color="#0f172a", width=340, height=36).pack(padx=16, pady=(14, 10))

    # ── Dashboard Layout ──────────────────────────────────────────────
    def show_dashboard(self):
        self.is_logged_in = True
        for w in self.container.winfo_children():
            w.destroy()

        self.db.log("AGENT", "Login Successful", "", True)

        # Header Bar
        hdr = ctk.CTkFrame(self.container, fg_color=CARD, height=56, corner_radius=0,
                           border_width=1, border_color=BORDER)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        lbl(hdr, "👮  Polling Agent Verification Desk", size=18, weight="bold", color=YELLOW).pack(side="left", padx=18)

        btn(hdr, "↩ Logout", self.show_login, color=CARD2, hover=BORDER, width=90, height=32).pack(side="right", padx=(6, 16))
        btn(hdr, "🔑 Change Password", self._show_change_password_dialog, color=CARD2, hover=BORDER, width=140, height=32).pack(side="right", padx=6)

        self.vd_badge = badge(hdr, "🔴 VOTING DAY: CLOSED", color=RED)
        self.vd_badge.pack(side="right", padx=8)

        # Status Bar
        self.status_lbl = status_bar(self.container, "● Agent Ready · Polling verification requests")

        # Body Layout — 2 Columns
        body = ctk.CTkFrame(self.container, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=16, pady=12)
        body.columnconfigure(0, weight=5)
        body.columnconfigure(1, weight=5)
        body.rowconfigure(0, weight=1)

        left_col  = ctk.CTkScrollableFrame(body, fg_color="transparent")
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=0)

        right_col = ctk.CTkFrame(body, fg_color="transparent")
        right_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=0)

        self._build_left_verification(left_col)
        self._build_right_history(right_col)

        self._update_state()

    def _build_left_verification(self, f):
        # 1. Quick Voter Selector Card
        qcard = card(f, fg_color=CARD)
        qcard.pack(fill="x", pady=(0, 10))
        lbl(qcard, "⚡  Quick Voter Selection (from data.txt)", size=14, weight="bold", color=CYAN).pack(padx=14, pady=(12, 4), anchor="w")
        lbl(qcard, "Click any eligible voter to quickly auto-populate voter number and fingerprint:",
            size=11, color=MUTED).pack(padx=14, pady=(0, 8), anchor="w")

        self.quick_voters_frame = ctk.CTkFrame(qcard, fg_color="transparent")
        self.quick_voters_frame.pack(fill="x", padx=10, pady=(0, 12))
        self._load_quick_voters()

        # 2. Manual Verification Form Card
        vcard = card(f, fg_color=CARD)
        vcard.pack(fill="x", pady=4)
        lbl(vcard, "🔍  Biometric Verification & OTP Issuance", size=14, weight="bold").pack(padx=14, pady=(12, 4), anchor="w")
        lbl(vcard, "Verify the voter's physical presence at the booth before issuing a one-time passcode.",
            size=11, color=MUTED).pack(padx=14, pady=(0, 12), anchor="w")

        lbl(vcard, "Voter Number", size=12, color=TEXT_SEC, weight="bold").pack(padx=14, anchor="w")
        self.voter_num = entry(vcard, "e.g. BD001", width=340)
        self.voter_num.pack(padx=14, pady=(2, 10))

        lbl(vcard, "Biometric Fingerprint Code (4-digit)", size=12, color=TEXT_SEC, weight="bold").pack(padx=14, anchor="w")
        self.fingerprint = entry(vcard, "e.g. 1234", width=340, show="●")
        self.fingerprint.pack(padx=14, pady=(2, 16))

        btn(vcard, "🔑 Verify & Issue Secure OTP", self._issue_otp, color=YELLOW, hover=YELLOW_LT,
            text_color="#0f172a", width=340, height=40).pack(padx=14, pady=(4, 14))

        # 3. High-Visibility Generated OTP Card
        self.otp_card = card(f, fg_color="#18170c", border_color="#544919")
        self.otp_card.pack(fill="x", pady=10)

        lbl(self.otp_card, "🔐  Generated Voter Passcode (OTP)", size=12, color=YELLOW, weight="bold").pack(pady=(12, 2))
        self.otp_lbl = lbl(self.otp_card, "— — — — — —", size=36, weight="bold", color=YELLOW)
        self.otp_lbl.pack(pady=4)

        self.otp_hint = lbl(self.otp_card, "Awaiting biometric verification request...", size=12, color=MUTED)
        self.otp_hint.pack(pady=(2, 6))

        btn_row = ctk.CTkFrame(self.otp_card, fg_color="transparent")
        btn_row.pack(pady=(4, 12))
        self.copy_btn = btn(btn_row, "📋 Copy OTP", self._copy_otp, color=CARD2, hover=BORDER, width=130, height=30)
        self.copy_btn.pack(side="left", padx=4)

        self.countdown_lbl = lbl(self.otp_card, "", size=12, weight="bold", color=MUTED)
        self.countdown_lbl.pack(pady=(0, 10))

    def _build_right_history(self, f):
        # OTP History Section
        hcard = card(f, fg_color=CARD)
        hcard.pack(fill="both", expand=True, pady=(0, 8))

        top_bar = ctk.CTkFrame(hcard, fg_color="transparent")
        top_bar.pack(fill="x", padx=14, pady=(12, 6))
        lbl(top_bar, "📜  Live OTP Issuance Audit Trail", size=14, weight="bold").pack(side="left")
        btn(top_bar, "🔃 Refresh", self._refresh_history, color=CARD2, hover=BORDER, width=80, height=26).pack(side="right")

        self.history_box = ctk.CTkScrollableFrame(hcard, fg_color=CARD2, corner_radius=8, height=220)
        self.history_box.pack(fill="both", expand=True, padx=14, pady=(0, 12))

        # Terminal Output Drawer
        lbl(f, "📟  Agent C++ Execution Console", size=14, weight="bold").pack(pady=(4, 4), anchor="w")
        self.term = terminal_box(f, height=180)
        self.term.pack(fill="both", expand=True, pady=(0, 4))

        self._refresh_history()

    def _load_quick_voters(self):
        for w in self.quick_voters_frame.winfo_children():
            w.destroy()

        voters = self.db.get_eligible_voters()
        if not voters:
            lbl(self.quick_voters_frame, "No voters loaded in data.txt yet.", size=11, color=MUTED).pack(pady=4)
            return

        row = None
        for i, v in enumerate(voters):
            if i % 5 == 0:
                row = ctk.CTkFrame(self.quick_voters_frame, fg_color="transparent")
                row.pack(fill="x", pady=2)

            def select_voter(vnum=v["id"]):
                self.voter_num.delete(0, "end")
                self.voter_num.insert(0, vnum)
                self.fingerprint.delete(0, "end")
                self._set_status(f"Selected voter {vnum}. Awaiting voter biometric scan.", True)

            btn(row, v["id"], select_voter, color=CARD2, hover=BORDER, width=62, height=28,
                font=ctk.CTkFont(size=11, weight="bold")).pack(side="left", padx=2)

    # ── Reactive Auto-Sync ────────────────────────────────────────────
    def _auto_sync(self):
        if self.is_logged_in:
            try:
                changed, self.local_enc_mtime = self.db.check_file_sync(self.local_enc_mtime)
                if changed:
                    self._update_state()

                latest_ts = self.db.get_last_update_ts()
                if latest_ts > self.last_sync_ts:
                    self.last_sync_ts = latest_ts
                    self._update_state()
            except Exception:
                pass
        self.after(1000, self._auto_sync)

    def _update_state(self):
        state = self.db.get_state()
        is_open = state["voting_day"] == "OPEN"
        self.vd_badge.configure(
            text="🟢 VOTING DAY: OPEN" if is_open else "🔴 VOTING DAY: CLOSED",
            text_color=GREEN if is_open else RED,
            fg_color="#0f2e22" if is_open else "#3a1515"
        )
        self._load_quick_voters()
        self._refresh_history()

    def _set_status(self, msg, ok=True):
        self.status_lbl.configure(
            text=f"{'●' if ok else '✗'} {msg}",
            text_color=GREEN if ok else RED)

    def _issue_otp(self):
        vnum = self.voter_num.get().strip()
        fp   = self.fingerprint.get().strip()
        if not vnum or not fp:
            messagebox.showwarning("Incomplete Information", "Please enter both Voter Number and 4-digit Fingerprint.")
            return

        term_write(self.term, f"[AGENT] Verifying voter credentials in blockchain for: {vnum}...")
        def cb(res):
            o, otp, error_msg = res
            self._otp_done(o, otp, error_msg, vnum)
        run_async(self.bridge.agent_issue_otp, vnum, fp, callback=cb)

    def _otp_done(self, output, otp, error_msg, vnum):
        term_write(self.term, output)
        if otp:
            self.active_otp = otp
            self.otp_lbl.configure(text=f"  {otp}  ", text_color=YELLOW)
            self.otp_hint.configure(text=f"Give this 6-digit OTP to voter {vnum} ✓", text_color=GREEN)
            self._set_status(f"OTP successfully issued for {vnum} ✓", True)
            self._start_countdown(300)
            self._refresh_history()
        else:
            self.active_otp = ""
            self.otp_lbl.configure(text="  VERIFICATION FAILED  ", text_color=RED, font=ctk.CTkFont(size=20, weight="bold"))
            self.otp_hint.configure(text=error_msg, text_color=RED)
            self._set_status(f"Biometric verification failed: {error_msg} ✗", False)
            messagebox.showerror("❌ OTP Issuance Failed",
                f"Polling Agent verification failed!\n\nReason: {error_msg}\n\nPlease check C++ console log for details.")

    def _copy_otp(self):
        if self.active_otp:
            self.clipboard_clear()
            self.clipboard_append(self.active_otp)
            self._set_status(f"OTP {self.active_otp} copied to clipboard ✓", True)
        else:
            messagebox.showinfo("No OTP", "No active OTP to copy.")

    def _start_countdown(self, secs):
        if self.countdown_id:
            self.after_cancel(self.countdown_id)

        def tick(s):
            if s <= 0:
                self.countdown_lbl.configure(text="⏰ PASSCODE EXPIRED", text_color=RED)
                self.otp_lbl.configure(text="  EXPIRED  ", text_color=RED)
                self.active_otp = ""
                return
            mins, ss = divmod(s, 60)
            self.countdown_lbl.configure(
                text=f"⏳ Valid for {mins:02d}:{ss:02d} minutes",
                text_color=GREEN if s > 60 else YELLOW
            )
            self.countdown_id = self.after(1000, tick, s - 1)

        tick(secs)

    def _refresh_history(self):
        for w in self.history_box.winfo_children():
            w.destroy()

        rows = self.db.recent_otps(25)
        if not rows:
            lbl(self.history_box, "No OTP records logged yet.", color=MUTED, size=11).pack(pady=16)
            return

        for vn, ts, ov in rows:
            r = card(self.history_box, fg_color=CARD, border_color=BORDER)
            r.pack(fill="x", pady=2, padx=2)

            r_in = ctk.CTkFrame(r, fg_color="transparent")
            r_in.pack(fill="x", padx=10, pady=6)

            badge(r_in, f"👤 {vn}", color=CYAN, size=11).pack(side="left", padx=(0, 8))
            masked_otp = mask_otp(ov) if ov else 'FAILED'
            lbl(r_in, f"OTP: {masked_otp}", size=12, weight="bold", color=YELLOW if ov else RED).pack(side="left")
            lbl(r_in, f"🕒 {ts}", size=11, color=MUTED).pack(side="right")

if __name__ == "__main__":
    app = AgentApp()
    app.mainloop()
