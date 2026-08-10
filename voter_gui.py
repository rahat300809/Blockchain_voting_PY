"""
voter_gui.py — Standalone Voter Panel for Registration, Casting Votes, and Verification
Run:  python voter_gui.py
"""
import sys, os, threading
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from voting_core import *

class VoterApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("🗳️ Voter Portal — Blockchain Voting System")
        self.geometry("1000x750")
        self.minsize(800, 600)
        self.configure(fg_color=BG)
        self.db     = DB()
        self.bridge = Bridge(self.db)
        self.secret_key = ""
        self._build()

    def _build(self):
        # Header
        hdr = ctk.CTkFrame(self, fg_color=CARD, height=52, corner_radius=0,
                           border_width=1, border_color=BORDER)
        hdr.pack(fill="x"); hdr.pack_propagate(False)
        lbl(hdr, "🗳️  Voter Portal", size=17, weight="bold", color=GREEN).pack(side="left", padx=18)

        # Status bar
        self.status_lbl = status_bar(self)

        # Tab bar
        self.tabview = ctk.CTkTabview(self, fg_color=BG,
                                       segmented_button_fg_color=CARD,
                                       segmented_button_selected_color=GREEN,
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
        self.term = terminal_box(self.tabview.tab("📟 Output"), height=420)
        self.term.pack(fill="both", expand=True, padx=8, pady=8)

    def _set_status(self, msg, ok=True):
        self.status_lbl.configure(
            text=f"{'●' if ok else '✗'} {msg}",
            text_color=GREEN if ok else RED)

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
        self.cand_frame = ctk.CTkScrollableFrame(f, fg_color=CARD2, corner_radius=8, height=120)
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
        term_write(self.term, f"[VOTER] Registering: {vnum}")
        self.tabview.set("📟 Output")
        
        def cb(res):
            o, secret = res
            self.after(0, self._reg_done, o, secret, vnum)
        run_async(self.bridge.voter_register, vnum, fp, callback=lambda r: self.after(0, cb, r))

    def _reg_done(self, output, secret, vnum):
        term_write(self.term, output)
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
            self._set_status("Registration successful ✓ Save your key!", True)
            messagebox.showinfo("✓ Registered",
                f"Account created!\n\nYour Secret Key:\n{secret}\n\n⚠ Save it now — it won't be shown again!")
        else:
            self.tabview.set("📟 Output")
            self._set_status("Registration failed ✗", False)

    def _copy_key(self):
        if self.secret_key:
            self.clipboard_clear()
            self.clipboard_append(self.secret_key)
            self._set_status("Secret key copied to clipboard ✓", True)

    def _load_candidates(self):
        for w in self.cand_frame.winfo_children(): w.destroy()
        self.selected_cand.set(0)
        
        def cb(o):
            data = Bridge.parse_results(o)
            cands = list(data.keys()) if data else self.db.get_candidates()
            self.after(0, self._populate_candidates, cands)
        run_async(self.bridge.admin_get_results, callback=lambda r: self.after(0, cb, r))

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
                fg_color=GREEN, hover_color="#2ea043")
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
        term_write(self.term, f"[VOTER] Casting vote for candidate #{cand_i}...")
        self.tabview.set("📟 Output")
        
        def cb(res):
            o, ok = res
            self.after(0, self._vote_done, o, ok, self.candidates_list[cand_i-1])
        run_async(self.bridge.voter_cast_vote, secret, fp, otp, cand_i, callback=lambda r: self.after(0, cb, r))

    def _vote_done(self, output, ok, cand_name):
        term_write(self.term, output)
        if ok:
            self.vote_result.configure(text=f"✓ Vote cast for {cand_name}!", text_color=GREEN)
            self._set_status("Vote cast successfully ✓", True)
            self.tabview.set("🗳️  Cast Vote")
            messagebox.showinfo("✓ Vote Cast",
                f"Your vote for '{cand_name}' has been recorded on the blockchain!\n\nUse 'Verify Vote' tab to confirm.")
        else:
            self.vote_result.configure(text="✗ Vote failed — check OTP/credentials", text_color=RED)
            self._set_status("Vote failed ✗", False)
            self.tabview.set("📟 Output")

    def _verify_vote(self):
        secret = self.ver_secret.get().strip()
        fp     = self.ver_fp.get().strip()
        if not secret or not fp:
            messagebox.showwarning("Missing","Enter secret key and fingerprint.")
            return
        term_write(self.term, "[VOTER] Verifying vote on blockchain...")
        
        def cb(res):
            o, ok = res
            self.after(0, self._verify_done, o, ok)
        run_async(self.bridge.voter_verify, secret, fp, callback=lambda r: self.after(0, cb, r))

    def _verify_done(self, output, ok):
        term_write(self.term, output)
        self.verify_box.configure(state="normal")
        self.verify_box.delete("1.0","end")
        color = GREEN if ok else RED
        self.verify_box.configure(text_color=color)
        self.verify_box.insert("1.0", output.strip())
        self.verify_box.configure(state="disabled")
        self.tabview.set("✅ Verify Vote")
        self._set_status("Vote verified ✓" if ok else "Vote not found ✗", ok)

if __name__ == "__main__":
    app = VoterApp(); app.mainloop()
