"""
activity_gui.py — Standalone Activity Log Viewer with password protection
Run:  python activity_gui.py
"""
import sys, os
from tkinter import messagebox
import customtkinter as ctk
from voting_core import *

class ActivityApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("📋 Activity Log — Blockchain Voting System")
        self.geometry("1000x700")
        self.minsize(800, 500)
        self.configure(fg_color=BG)
        self.db = DB()
        
        # Container to hold current view
        self.container = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.container.pack(fill="both", expand=True)
        
        self.show_login()

    def show_login(self):
        for w in self.container.winfo_children():
            w.destroy()
            
        login_frame = ctk.CTkFrame(self.container, fg_color=BG)
        login_frame.place(relx=0.5, rely=0.5, anchor="center")
        
        lbl(login_frame, "📋", size=48).pack(pady=(0, 4))
        lbl(login_frame, "Activity Log Login", size=22, weight="bold", color=TEXT).pack(pady=4)
        lbl(login_frame, "Enter Admin Credentials to view audit logs", size=12, color=MUTED).pack(pady=(0, 20))
        
        card_frame = card(login_frame, width=340, height=280)
        card_frame.pack(padx=20, pady=10)
        card_frame.pack_propagate(False)
        
        lbl(card_frame, "Admin ID", size=12, color=MUTED).pack(padx=20, pady=(20, 2), anchor="w")
        self.id_entry = entry(card_frame, "e.g. admin", width=300)
        self.id_entry.pack(padx=20, pady=4)
        
        lbl(card_frame, "Password", size=12, color=MUTED).pack(padx=20, pady=(10, 2), anchor="w")
        self.pass_entry = entry(card_frame, "Enter password", width=300, show="●")
        self.pass_entry.pack(padx=20, pady=4)
        
        btn(card_frame, "Login", self.verify_login, color=ORANGE, hover="#d06a1e", width=300).pack(padx=20, pady=(20, 10))
        
        self.error_lbl = lbl(login_frame, "", size=12, color=RED)
        self.error_lbl.pack(pady=4)

    def verify_login(self):
        admin_id = self.id_entry.get().strip()
        admin_pass = self.pass_entry.get().strip()
        
        if admin_id == "admin" and admin_pass == "system":
            self.show_logs()
        else:
            self.error_lbl.configure(text="❌ Invalid credentials! Access Denied.")

    # ── Log Dashboard Layout ──────────────────────────────────────────
    def show_logs(self):
        for w in self.container.winfo_children():
            w.destroy()
            
        # Header
        hdr = ctk.CTkFrame(self.container, fg_color=CARD, height=52, corner_radius=0,
                           border_width=1, border_color=BORDER)
        hdr.pack(fill="x"); hdr.pack_propagate(False)
        lbl(hdr, "📋  Activity Log View", size=17, weight="bold", color=ORANGE).pack(side="left", padx=18)
        
        btn(hdr, "↩ Logout", self.show_login, color=CARD2, hover=BORDER, width=100, height=32).pack(side="right", padx=14)
        btn(hdr, "🔃 Refresh", self._refresh, color=BLUE, hover=BLUE_LT, width=100, height=32).pack(side="right", padx=8)

        # Status bar
        self.status_lbl = status_bar(self.container)

        f = card(self.container)
        f.pack(fill="both", expand=True, padx=20, pady=12)

        # Table header
        hdr_row = ctk.CTkFrame(f, fg_color=CARD2, corner_radius=6)
        hdr_row.pack(fill="x", padx=8, pady=(8,0))
        for txt, w in [("Timestamp",150),("Role",60),("Action",140),("Details",260),("✓",30)]:
            lbl(hdr_row, txt, size=11, weight="bold", color=MUTED, width=w, anchor="w").pack(
                side="left", padx=4, pady=6)

        self.scroll = ctk.CTkScrollableFrame(f, fg_color=CARD, corner_radius=6)
        self.scroll.pack(fill="both", expand=True, padx=8, pady=4)
        
        self._refresh()

    def _refresh(self):
        for w in self.scroll.winfo_children(): w.destroy()
        rows = self.db.recent_logs(100)
        
        if not rows:
            lbl(self.scroll, "No activity records found.", color=MUTED).pack(pady=20)
            return
            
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
                    
        self.status_lbl.configure(text=f"● Loaded {len(rows)} logs", text_color=MUTED)

if __name__ == "__main__":
    app = ActivityApp(); app.mainloop()
