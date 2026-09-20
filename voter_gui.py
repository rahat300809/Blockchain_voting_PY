"""
voter_gui.py — Standalone Voter Portal with Real-Time Reactive Sync
Provides Account Registration, Quick-Fill Biometrics, Auto-Detect OTP,
Real-Time Dynamic Candidate Selection, and Cryptographic Blockchain Verification.
"""

import sys, os, threading, time
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from voting_core import *

class VoterApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("🗳️ Voter Portal — Blockchain Voting System")
        self.geometry("1100x780")
        self.minsize(940, 660)
        self.configure(fg_color=BG)

        self.db              = DB()
        self.bridge          = Bridge(self.db)
        self.secret_key      = ""
        self.last_sync_ts    = self.db.get_last_update_ts()
        _, self.local_enc_mtime = self.db.check_file_sync(0.0)
        self.candidates_list = []
        self.cached_voting_day = "CLOSED"

        self._build_ui()
        self.after(1000, self._auto_sync)
        self.after(50, self._process_async_queue)

    def _process_async_queue(self):
        poll_async_queue()
        self.after(50, self._process_async_queue)

    def _build_ui(self):
        # 1. Header Bar
        hdr = ctk.CTkFrame(self, fg_color=CARD, height=56, corner_radius=0,
                           border_width=1, border_color=BORDER)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        lbl(hdr, "🗳️  Decentralized Voter Portal", size=18, weight="bold", color=GREEN).pack(side="left", padx=18)

        self.vd_badge = badge(hdr, "🔴 VOTING DAY: CLOSED", color=RED)
        self.vd_badge.pack(side="right", padx=16)

        # 2. Global Election Status Banner
        self.banner_frame = card(self, fg_color="#200d11", border_color="#541924")
        self.banner_frame.pack(fill="x", padx=16, pady=(10, 4))

        self.banner_lbl = lbl(
            self.banner_frame,
            "🔴 ELECTION IS CLOSED — The Election Commission has not opened voting yet. You can register your account, but votes can only be cast when Voting Day is OPEN.",
            size=12, weight="bold", color=RED_LT
        )
        self.banner_lbl.pack(padx=16, pady=10)

        # 3. Status Bar
        self.status_lbl = status_bar(self, "● Voter Terminal Ready · Connected to Blockchain")

        # 4. Tab View Container
        self.tabview = ctk.CTkTabview(self, fg_color=BG,
                                       segmented_button_fg_color=CARD,
                                       segmented_button_selected_color=BLUE,
                                       segmented_button_unselected_color=CARD,
                                       text_color=TEXT)
        self.tabview.pack(fill="both", expand=True, padx=16, pady=(4, 8))

        self.tabview.add("📝 1. Register Account")
        self.tabview.add("🗳️ 2. Cast Vote")
        self.tabview.add("✅ 3. Verify Vote")
        self.tabview.add("📟 4. Console Log")

        self._build_register_tab(self.tabview.tab("📝 1. Register Account"))
        self._build_vote_tab(self.tabview.tab("🗳️ 2. Cast Vote"))
        self._build_verify_tab(self.tabview.tab("✅ 3. Verify Vote"))

        self.term = terminal_box(self.tabview.tab("📟 4. Console Log"), height=420)
        self.term.pack(fill="both", expand=True, padx=10, pady=10)

        self._update_state()

    # ── Tab 1: Registration ───────────────────────────────────────────
    def _build_register_tab(self, tab):
        container = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=8, pady=8)

        f = card(container, fg_color=CARD)
        f.pack(fill="x", pady=(0, 8))

        lbl(f, "📝  Voter Account Registration", size=16, weight="bold").pack(padx=16, pady=(16, 4), anchor="w")
        lbl(f, "Enter your Voter ID and biometric fingerprint. Both must exist in the Election Commission whitelist.",
            size=11, color=MUTED).pack(padx=16, pady=(0, 12), anchor="w")

        # Security & Privacy Notice Card
        notice_card = card(f, fg_color=CARD2, border_color=BORDER)
        notice_card.pack(fill="x", padx=16, pady=(0, 14))
        lbl(notice_card, "🔒  Private Booth Authentication", size=12, weight="bold", color=GREEN).pack(padx=12, pady=(10, 2), anchor="w")
        lbl(notice_card, "Voters must manually enter their registered Voter ID and secret biometric PIN.\nCredentials are protected on-chain via salted SHA-256 and never shared.",
            size=11, color=TEXT_SEC).pack(padx=12, pady=(0, 10), anchor="w")

        lbl(f, "Voter Number", size=12, color=TEXT_SEC, weight="bold").pack(padx=16, anchor="w")
        self.reg_vnum = entry(f, "Enter your Voter Number (e.g. BD001)", width=420)
        self.reg_vnum.pack(padx=16, pady=(2, 10))

        lbl(f, "Biometric Fingerprint (4-digit)", size=12, color=TEXT_SEC, weight="bold").pack(padx=16, anchor="w")
        self.reg_fp = entry(f, "Enter 4-digit code", width=420, show="●")
        self.reg_fp.pack(padx=16, pady=(2, 16))

        btn(f, "🔑 Register & Generate Cryptographic Key", self._submit_registration,
            color=GREEN, hover=GREEN_LT, width=420, height=42).pack(padx=16, pady=(4, 16))

        # Secret Key Reveal Card
        self.key_card = card(container, fg_color="#0a1a15", border_color="#184a38")
        self.key_card.pack(fill="x", pady=8)

        lbl(self.key_card, "🔐  Your Unique Blockchain Secret Key", size=13, weight="bold", color=GREEN).pack(
            padx=16, pady=(14, 4), anchor="w")
        lbl(self.key_card, "Keep this key secure. It is required along with your fingerprint and OTP to cast your anonymous vote.",
            size=11, color=MUTED).pack(padx=16, pady=(0, 8), anchor="w")

        self.key_display = ctk.CTkTextbox(
            self.key_card, height=60, font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            fg_color="#06120e", text_color="#34d399", corner_radius=8,
            border_width=1, border_color="#184a38", wrap="word")
        self.key_display.pack(fill="x", padx=16, pady=(0, 10))
        self.key_display.insert("1.0", "Your secret key will be generated here upon successful registration...")
        self.key_display.configure(state="disabled")

        kb_frame = ctk.CTkFrame(self.key_card, fg_color="transparent")
        kb_frame.pack(fill="x", padx=16, pady=(0, 14))
        btn(kb_frame, "📋 Copy Secret Key", self._copy_key, color=CARD2, hover=BORDER, width=170).pack(side="left", padx=(0, 6))
        btn(kb_frame, "🗳️ Proceed to Cast Vote →", lambda: self.tabview.set("🗳️ 2. Cast Vote"),
            color=BLUE, hover=BLUE_LT, width=190).pack(side="left")

    # ── Tab 2: Cast Vote ──────────────────────────────────────────────
    def _build_vote_tab(self, tab):
        container = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=8, pady=8)

        f = card(container, fg_color=CARD)
        f.pack(fill="x", pady=(0, 8))

        lbl(f, "🗳️  Cast Your Anonymous Ballot", size=16, weight="bold").pack(padx=16, pady=(16, 4), anchor="w")
        lbl(f, "Your vote is bundled into a block with SHA-256 Proof-of-Work and encrypted with AES-256.",
            size=11, color=MUTED).pack(padx=16, pady=(0, 14), anchor="w")

        # Credentials Fields
        lbl(f, "Secret Key", size=12, color=TEXT_SEC, weight="bold").pack(padx=16, anchor="w")
        self.vote_secret = entry(f, "Paste your secret key here", width=420)
        self.vote_secret.pack(padx=16, pady=(2, 10))

        lbl(f, "Biometric Fingerprint Code (4-digit)", size=12, color=TEXT_SEC, weight="bold").pack(padx=16, anchor="w")
        self.vote_fp = entry(f, "4-digit fingerprint", width=420, show="●")
        self.vote_fp.pack(padx=16, pady=(2, 10))

        # OTP Entry (must be physically obtained from polling booth agent)
        lbl(f, "6-Digit Agent OTP (Issued at Polling Booth)", size=12, color=TEXT_SEC, weight="bold").pack(padx=16, anchor="w")
        self.vote_otp = entry(f, "Enter 6-digit OTP from Polling Officer", width=420)
        self.vote_otp.pack(padx=16, pady=(2, 14))

        # Candidate Selection List
        cand_header = ctk.CTkFrame(f, fg_color="transparent")
        cand_header.pack(fill="x", padx=16, pady=(8, 4))
        lbl(cand_header, "Select Candidate:", size=13, weight="bold", color=TEXT).pack(side="left")
        btn(cand_header, "🔃 Refresh Candidates", self._load_candidates, color=CARD2, hover=BORDER, width=150, height=28).pack(side="right")

        self.cand_frame = ctk.CTkFrame(f, fg_color=CARD2, corner_radius=8)
        self.cand_frame.pack(fill="x", padx=16, pady=(2, 14))
        self.selected_cand = tk.IntVar(value=0)

        # Submit Button
        self.submit_btn = btn(f, "🗳️  Cast Anonymous Vote on Blockchain", self._cast_vote,
                             color=BLUE, hover=BLUE_LT, width=420, height=42)
        self.submit_btn.pack(padx=16, pady=(6, 12))

        self.vote_result = lbl(f, "", size=13, weight="bold")
        self.vote_result.pack(pady=(0, 14))

        self._load_candidates()

    # ── Tab 3: Verify Vote ────────────────────────────────────────────
    def _build_verify_tab(self, tab):
        container = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=8, pady=8)

        f = card(container, fg_color=CARD)
        f.pack(fill="x", pady=(0, 8))

        lbl(f, "✅  Verify Your Vote on the Blockchain", size=16, weight="bold").pack(padx=16, pady=(16, 4), anchor="w")
        lbl(f, "Prove mathematically that your ballot has been mined into a block without revealing who you voted for.",
            size=11, color=MUTED).pack(padx=16, pady=(0, 14), anchor="w")

        lbl(f, "Secret Key", size=12, color=TEXT_SEC, weight="bold").pack(padx=16, anchor="w")
        self.ver_secret = entry(f, "Your secret key", width=420)
        self.ver_secret.pack(padx=16, pady=(2, 10))

        lbl(f, "Biometric Fingerprint", size=12, color=TEXT_SEC, weight="bold").pack(padx=16, anchor="w")
        self.ver_fp = entry(f, "4-digit fingerprint", width=420, show="●")
        self.ver_fp.pack(padx=16, pady=(2, 14))

        btn(f, "🔍 Verify Cryptographic Proof", self._verify_vote, color=PURPLE,
            hover="#9333ea", width=420, height=38).pack(padx=16, pady=(4, 16))

        # Result Details Display Box
        self.verify_box = ctk.CTkTextbox(
            f, height=220, font=ctk.CTkFont(family="Consolas", size=11),
            fg_color=CARD2, text_color=GREEN, corner_radius=8,
            border_width=1, border_color=BORDER, wrap="word")
        self.verify_box.pack(fill="x", padx=16, pady=(0, 16))
        self.verify_box.insert("1.0", "Verification proof will appear here...")
        self.verify_box.configure(state="disabled")

    # ── Reactive Auto-Sync ────────────────────────────────────────────
    def _auto_sync(self):
        try:
            changed, self.local_enc_mtime = self.db.check_file_sync(self.local_enc_mtime)
            if changed:
                self._load_candidates()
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
        self.cached_voting_day = state["voting_day"]

        self.vd_badge.configure(
            text="🟢 VOTING DAY: OPEN" if is_open else "🔴 VOTING DAY: CLOSED",
            text_color=GREEN if is_open else RED,
            fg_color="#0f2e22" if is_open else "#3a1515"
        )

        if is_open:
            self.banner_frame.configure(fg_color="#0d2319", border_color="#184a38")
            self.banner_lbl.configure(
                text="🟢 ELECTION IS ACTIVE — Voting Day is OPEN! Cast your ballot securely below.",
                text_color=GREEN_LT
            )
        else:
            self.banner_frame.configure(fg_color="#200d11", border_color="#541924")
            self.banner_lbl.configure(
                text="🔴 ELECTION IS CLOSED — The Election Commission has not opened voting yet. You can register your account, but cannot cast a vote.",
                text_color=RED_LT
            )

        self._load_candidates()

    def _set_status(self, msg, ok=True):
        self.status_lbl.configure(
            text=f"{'●' if ok else '✗'} {msg}",
            text_color=GREEN if ok else RED)

    # ── Actions ───────────────────────────────────────────────────────
    def _submit_registration(self):
        vnum = self.reg_vnum.get().strip()
        fp   = self.reg_fp.get().strip()

        ok_v, val_v = validate_voter_num(vnum)
        if not ok_v:
            messagebox.showwarning("Invalid Voter Number", val_v)
            return
        ok_f, val_f = validate_fingerprint(fp)
        if not ok_f:
            messagebox.showwarning("Invalid Fingerprint PIN", val_f)
            return

        term_write(self.term, f"[VOTER] Requesting blockchain account generation for: {val_v}...")
        self.tabview.set("📟 4. Console Log")

        def cb(res):
            o, secret, error_msg = res
            self._reg_done(o, secret, error_msg, val_v, val_f)
        run_async(self.bridge.voter_register, val_v, val_f, callback=cb)

    def _reg_done(self, output, secret, error_msg, vnum, fp):
        term_write(self.term, output)
        if secret:
            self.secret_key = secret
            self.key_display.configure(state="normal")
            self.key_display.delete("1.0", "end")
            self.key_display.insert("1.0", secret)
            self.key_display.configure(state="disabled")

            # Forward to cast vote & verify vote tabs
            self.vote_secret.delete(0, "end")
            self.vote_secret.insert(0, secret)
            self.vote_fp.delete(0, "end")
            self.vote_fp.insert(0, fp)

            self.ver_secret.delete(0, "end")
            self.ver_secret.insert(0, secret)
            self.ver_fp.delete(0, "end")
            self.ver_fp.insert(0, fp)

            self.tabview.set("📝 1. Register Account")
            self._set_status(f"Account registered for {vnum} ✓ Secret key issued", True)
            messagebox.showinfo("✓ Registration Succeeded",
                f"Voter Account Created!\n\nYour Secret Key:\n{secret}\n\nKey has been automatically copied into the voting tabs.")
        else:
            self.tabview.set("📟 4. Console Log")
            self._set_status(f"Registration rejected: {error_msg} ✗", False)
            messagebox.showerror("❌ Registration Rejected by C++ Core",
                f"Account creation was rejected by the blockchain core!\n\nReason: {error_msg}\n\nPlease review the C++ Console Log tab for exact details.")

    def _copy_key(self):
        if self.secret_key:
            self.clipboard_clear()
            self.clipboard_append(self.secret_key)
            self._set_status("Secret key copied to clipboard ✓", True)
        else:
            messagebox.showinfo("No Key", "Please register first to generate a key.")

    def _load_candidates(self):
        cands = self.db.get_candidates()
        if not cands:
            # Fallback: query from C++ results
            def cb(o):
                data = Bridge.parse_results(o)
                c = list(data.keys()) if data else self.db.get_candidates()
                self._populate_candidates(c)
            run_async(self.bridge.admin_get_results, callback=cb)
        else:
            self._populate_candidates(cands)

    def _populate_candidates(self, cands):
        for w in self.cand_frame.winfo_children():
            w.destroy()

        if not cands:
            lbl(self.cand_frame, "No candidates registered yet. The Admin must add candidates.",
                size=12, color=MUTED).pack(pady=14)
            return

        self.candidates_list = cands
        for i, name in enumerate(cands, start=1):
            cand_row = ctk.CTkFrame(self.cand_frame, fg_color="transparent")
            cand_row.pack(fill="x", padx=12, pady=4)

            r = ctk.CTkRadioButton(
                cand_row, text="",
                variable=self.selected_cand, value=i,
                fg_color=BLUE, hover_color=BLUE_LT)
            r.pack(side="left", padx=(0, 6))

            badge(cand_row, f"#{i}", color=CYAN, size=10).pack(side="left", padx=(0, 8))
            lbl(cand_row, name, size=13, weight="bold", color=TEXT).pack(side="left")

    def _cast_vote(self):
        if self.cached_voting_day != "OPEN":
            messagebox.showerror("Voting Closed",
                "Voting Day is currently CLOSED!\n\nThe Election Commission must open Voting Day before votes can be cast.")
            return

        secret = self.vote_secret.get().strip()
        fp     = self.vote_fp.get().strip()
        otp    = self.vote_otp.get().strip()
        cand_i = self.selected_cand.get()

        if not secret:
            messagebox.showwarning("Missing Secret Key", "Please paste your Secret Key.")
            return

        ok_f, val_f = validate_fingerprint(fp)
        if not ok_f:
            messagebox.showwarning("Invalid Fingerprint PIN", val_f)
            return

        ok_o, val_o = validate_otp_code(otp)
        if not ok_o:
            messagebox.showwarning("Invalid OTP", val_o)
            return

        if cand_i == 0 or cand_i > len(self.candidates_list):
            messagebox.showwarning("Select Candidate", "Please select a candidate to vote for.")
            return

        candidate_name = self.candidates_list[cand_i - 1]

        if not messagebox.askyesno("Confirm Immutable Vote",
            f"Are you sure you want to cast your ballot for:\n\n   👉  {candidate_name}\n\nOnce mined into the blockchain, this vote is final and cannot be altered!"):
            return

        term_write(self.term, f"[VOTER] Mining vote block for candidate #{cand_i} ({candidate_name})...")
        self.tabview.set("📟 4. Console Log")

        def cb(res):
            o, ok, error_msg = res
            self._vote_done(o, ok, error_msg, candidate_name)
        run_async(self.bridge.voter_cast_vote, secret, val_f, val_o, cand_i, callback=cb)

    def _vote_done(self, output, ok, error_msg, cand_name):
        term_write(self.term, output)
        if ok:
            self.vote_result.configure(text=f"✓ Vote successfully recorded on blockchain for {cand_name}!", text_color=GREEN)
            self._set_status(f"Vote mined successfully for {cand_name} ✓", True)
            self.tabview.set("🗳️ 2. Cast Vote")
            messagebox.showinfo("✓ Vote Confirmed",
                f"Congratulations! Your ballot for '{cand_name}' has been mined and added to the AES-256 encrypted blockchain ledger.\n\nYou can verify your transaction under the 'Verify Vote' tab.")
        else:
            self.vote_result.configure(text=f"✗ Vote REJECTED: {error_msg}", text_color=RED)
            self._set_status(f"Vote rejected: {error_msg} ✗", False)
            self.tabview.set("📟 4. Console Log")
            messagebox.showerror("❌ Vote Rejected by Blockchain Core",
                f"Your vote was REJECTED by the C++ blockchain core!\n\nReason: {error_msg}\n\nPlease review the C++ Console Log tab for full execution details.")
            self._set_status("Vote submission rejected by blockchain ✗", False)
            self.tabview.set("📟 4. Console Log")

    def _verify_vote(self):
        secret = self.ver_secret.get().strip()
        fp     = self.ver_fp.get().strip()

        if not secret or not fp:
            messagebox.showwarning("Missing Credentials", "Enter Secret Key and Fingerprint to locate your ballot.")
            return

        term_write(self.term, "[VOTER] Querying blockchain for matching transaction proof...")
        def cb(res):
            o, ok = res
            self._verify_done(o, ok)
        run_async(self.bridge.voter_verify, secret, fp, callback=cb)

    def _verify_done(self, output, ok):
        term_write(self.term, output)
        self.verify_box.configure(state="normal")
        self.verify_box.delete("1.0", "end")
        self.verify_box.configure(text_color=GREEN if ok else RED)
        self.verify_box.insert("1.0", output.strip())
        self.verify_box.configure(state="disabled")
        self.tabview.set("✅ 3. Verify Vote")
        self._set_status("Vote verified on blockchain ledger ✓" if ok else "Vote record not found on blockchain ✗", ok)

if __name__ == "__main__":
    app = VoterApp()
    app.mainloop()
