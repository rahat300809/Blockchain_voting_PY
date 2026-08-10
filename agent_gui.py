"""
agent_gui.py — Standalone Polling Agent Panel with password protection
Run:  python agent_gui.py
"""
import sys, os, threading
from tkinter import messagebox
import customtkinter as ctk
from voting_core import *

class AgentApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("👮 Agent Panel — Blockchain Voting System")
        self.geometry("1000x700")
        self.minsize(800, 600)
        self.configure(fg_color=BG)
        self.db     = DB()
        self.bridge = Bridge(self.db)
        
        # Container to hold current view
        self.container = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.container.pack(fill="both", expand=True)
        
        self.show_login()

    def show_login(self):
        for w in self.container.winfo_children():
            w.destroy()
            
        login_frame = ctk.CTkFrame(self.container, fg_color=BG)
        login_frame.place(relx=0.5, rely=0.5, anchor="center")
        
        lbl(login_frame, "👮", size=48).pack(pady=(0, 4))
        lbl(login_frame, "Agent Portal Login", size=22, weight="bold", color=TEXT).pack(pady=4)
        lbl(login_frame, "Authentication required to issue voter OTPs", size=12, color=MUTED).pack(pady=(0, 20))
        
        card_frame = card(login_frame, width=340, height=280)
        card_frame.pack(padx=20, pady=10)
        card_frame.pack_propagate(False)
        
        lbl(card_frame, "Agent ID", size=12, color=MUTED).pack(padx=20, pady=(20, 2), anchor="w")
        self.id_entry = entry(card_frame, "e.g. agent", width=300)
        self.id_entry.pack(padx=20, pady=4)
        
        lbl(card_frame, "Password", size=12, color=MUTED).pack(padx=20, pady=(10, 2), anchor="w")
        self.pass_entry = entry(card_frame, "Enter password", width=300, show="●")
        self.pass_entry.pack(padx=20, pady=4)
        
        btn(card_frame, "Login", self.verify_login, color=YELLOW, hover="#bb8009", width=300).pack(padx=20, pady=(20, 10))
        
        self.error_lbl = lbl(login_frame, "", size=12, color=RED)
        self.error_lbl.pack(pady=4)

    def verify_login(self):
        agent_id = self.id_entry.get().strip()
        agent_pass = self.pass_entry.get().strip()
        
        if agent_id == "agent" and agent_pass == "agentpass":
            self.show_dashboard()
        else:
            self.error_lbl.configure(text="❌ Invalid credentials! Access Denied.")
            self.db.log("AGENT", "Login Failed", f"Attempted ID: {agent_id}", False)

    # ── Dashboard Layout ──────────────────────────────────────────────
    def show_dashboard(self):
        for w in self.container.winfo_children():
            w.destroy()
            
        self.db.log("AGENT", "Login Successful", "", True)
        
        # Header
        hdr = ctk.CTkFrame(self.container, fg_color=CARD, height=52, corner_radius=0,
                           border_width=1, border_color=BORDER)
        hdr.pack(fill="x"); hdr.pack_propagate(False)
        lbl(hdr, "👮  Polling Agent Dashboard", size=17, weight="bold", color=YELLOW).pack(side="left", padx=18)
        
        btn(hdr, "↩ Logout", self.show_login, color=CARD2, hover=BORDER, width=100, height=32).pack(side="right", padx=14)

        # Status bar
        self.status_lbl = status_bar(self.container)

        # Body
        body = ctk.CTkFrame(self.container, fg_color=BG)
        body.pack(fill="both", expand=True, padx=18, pady=12)
        body.columnconfigure(0, weight=1); body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        left  = card(body); left.grid(row=0,column=0,sticky="nsew",padx=(0,8),pady=4)
        right = card(body); right.grid(row=0,column=1,sticky="nsew",padx=(8,0),pady=4)

        # ── OTP Issue Form ────────────────────────────────────────────
        lbl(left,"🔢  Issue OTP", size=16, weight="bold").pack(padx=16,pady=(16,12),anchor="w")
        lbl(left,"Voter Number", size=12, color=MUTED).pack(padx=16, anchor="w")
        self.voter_num = entry(left,"e.g. BD001", width=280)
        self.voter_num.pack(padx=16, pady=(2,12))
        lbl(left,"Fingerprint (4-digit)", size=12, color=MUTED).pack(padx=16, anchor="w")
        self.fingerprint = entry(left,"e.g. 1234", width=280, show="●")
        self.fingerprint.pack(padx=16, pady=(2,16))
        btn(left,"🔑 Issue OTP", self._issue_otp, color=YELLOW, hover="#bb8009", width=280).pack(pady=4)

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
        self.history_box = ctk.CTkScrollableFrame(right, fg_color=CARD2, corner_radius=8, height=200)
        self.history_box.pack(fill="x", padx=12, pady=4)

        lbl(right,"📟  Process Output", size=14, weight="bold").pack(padx=16,pady=(12,4),anchor="w")
        self.term = terminal_box(right, height=220)
        self.term.pack(fill="both", expand=True, padx=12, pady=(0,12))
        
        self._refresh_history()

    def _set_status(self, msg, ok=True):
        self.status_lbl.configure(
            text=f"{'●' if ok else '✗'} {msg}",
            text_color=GREEN if ok else RED)

    def _issue_otp(self):
        vnum = self.voter_num.get().strip()
        fp   = self.fingerprint.get().strip()
        if not vnum or not fp:
            messagebox.showwarning("Missing","Enter Voter Number and Fingerprint.")
            return
        term_write(self.term, f"[AGENT] Issuing OTP for voter: {vnum}")
        
        def cb(res):
            o, otp = res
            self.after(0, self._otp_done, o, otp, vnum)
        run_async(self.bridge.agent_issue_otp, vnum, fp, callback=lambda r: self.after(0, cb, r))

    def _otp_done(self, output, otp, vnum):
        term_write(self.term, output)
        if otp:
            self.otp_lbl.configure(text=f"  {otp}  ", text_color=YELLOW)
            self.otp_hint.configure(text="Give this 6-digit code to the voter ✓", text_color=GREEN)
            self._set_status(f"OTP issued for {vnum} ✓", True)
            self._start_countdown(300)
            self._refresh_history()
        else:
            self.otp_lbl.configure(text="  ✗ Failed  ", text_color=RED)
            self.otp_hint.configure(text="Check voter number / fingerprint", text_color=RED)
            self._set_status("OTP issue failed ✗", False)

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
        rows = self.db.recent_otps(20)
        if not rows:
            lbl(self.history_box,"No OTPs issued yet", color=MUTED).pack(pady=10)
            return
        for vn, ts, ov in rows:
            r = card(self.history_box, fg_color=CARD)
            r.pack(fill="x", pady=2)
            lbl(r, f"👤 {vn}    🔢 {ov or '?'}    🕐 {ts}", size=11, color=TEXT).pack(
                padx=8, pady=6, anchor="w")

if __name__ == "__main__":
    app = AgentApp(); app.mainloop()
