"""
voting_gui.py — Main Launcher Hub for the Blockchain Voting System
Launches Admin, Agent, Voter, and Activity screens as separate processes.
"""
import sys, os, subprocess
import customtkinter as ctk
from voting_core import *

class LauncherApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("🗳️ Main Hub — Blockchain Voting System")
        self.geometry("900x550")
        self.minsize(800, 480)
        self.configure(fg_color=BG)
        
        self.db = DB()
        self._build()

    def _build(self):
        # Center container
        center = ctk.CTkFrame(self, fg_color=BG)
        center.place(relx=0.5, rely=0.5, anchor="center")

        lbl(center, "🗳️", size=56).pack(pady=(0, 4))
        lbl(center, "Blockchain Voting System v3.0", size=26, weight="bold", color=TEXT).pack()
        lbl(center, "AES-256 Encrypted  ·  SHA-256 PoW  ·  P2P Distributed Nodes",
            size=13, color=MUTED).pack(pady=(4, 30))

        # Role cards container
        cards_row = ctk.CTkFrame(center, fg_color=BG)
        cards_row.pack(pady=8)

        roles = [
            ("🔐", "Admin Panel", "Manage candidates,\nwhitelists, results", "admin_gui.py", BLUE),
            ("👮", "Agent Panel", "Verify voters &\nissue secure OTPs", "agent_gui.py", YELLOW),
            ("🗳️", "Voter Panel", "Register & cast\nyour anonymous vote", "voter_gui.py", GREEN),
            ("📋", "System Logs", "View SQLite\nactivity history", "activity_gui.py", ORANGE),
        ]

        for icon, title, desc, script, col in roles:
            c = card(cards_row, fg_color=CARD2, border_color=col, width=175)
            c.pack(side="left", padx=10, ipady=8)
            lbl(c, icon, size=36).pack(pady=(18, 4))
            lbl(c, title, size=15, weight="bold", color=col).pack()
            lbl(c, desc, size=11, color=MUTED, justify="center").pack(pady=(4, 10))
            
            # Simple wrapper to avoid lambda scoping trap
            def make_cmd(s=script):
                self.launch_screen(s)
                
            btn(c, "Launch ↗", make_cmd, color=col, hover=col, width=150, height=34).pack(pady=(4, 14))

        # System check strip
        chk = ctk.CTkFrame(center, fg_color=CARD, corner_radius=8)
        chk.pack(fill="x", pady=24)
        for exe, name in [(ADMIN_EXE,"admin.exe"),(AGENT_EXE,"agent.exe"),(VOTER_EXE,"voter.exe")]:
            ok = os.path.exists(exe)
            c  = GREEN if ok else RED
            lbl(chk, f"{'✅' if ok else '❌'} {name}", size=12, color=c
                ).pack(side="left", padx=16, pady=10)

        lbl(center, f"DB: {os.path.basename(DB_PATH)}    CWD: {BASE_DIR}",
            size=10, color=MUTED).pack(pady=4)

    def launch_screen(self, script_name):
        path = os.path.join(BASE_DIR, script_name)
        if os.path.exists(path):
            subprocess.Popen([sys.executable, path], creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0)
            self.db.log("HUB", "Launched Window", script_name, True)
        else:
            messagebox.showerror("Error", f"Could not find window file: {script_name}")

if __name__ == "__main__":
    app = LauncherApp()
    app.mainloop()
