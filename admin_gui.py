"""
admin_gui.py — Standalone Admin Panel with password protection
Run:  python admin_gui.py
"""
import sys, os, threading
from tkinter import messagebox, filedialog
import customtkinter as ctk
from voting_core import *

class AdminApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("🔐 Admin Panel — Blockchain Voting System")
        self.geometry("1050x750")
        self.minsize(900, 650)
        self.configure(fg_color=BG)
        self.db     = DB()
        self.bridge = Bridge(self.db)
        
        # Container to hold current view
        self.container = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.container.pack(fill="both", expand=True)
        
        self.show_login()

    def show_login(self):
        # Clear container
        for w in self.container.winfo_children():
            w.destroy()
            
        login_frame = ctk.CTkFrame(self.container, fg_color=BG)
        login_frame.place(relx=0.5, rely=0.5, anchor="center")
        
        lbl(login_frame, "🔐", size=48).pack(pady=(0, 4))
        lbl(login_frame, "Admin Portal Login", size=22, weight="bold", color=TEXT).pack(pady=4)
        lbl(login_frame, "Authentication required to access administrative features", size=12, color=MUTED).pack(pady=(0, 20))
        
        card_frame = card(login_frame, width=340, height=280)
        card_frame.pack(padx=20, pady=10)
        card_frame.pack_propagate(False)
        
        lbl(card_frame, "Admin ID", size=12, color=MUTED).pack(padx=20, pady=(20, 2), anchor="w")
        self.id_entry = entry(card_frame, "e.g. admin", width=300)
        self.id_entry.pack(padx=20, pady=4)
        
        lbl(card_frame, "Password", size=12, color=MUTED).pack(padx=20, pady=(10, 2), anchor="w")
        self.pass_entry = entry(card_frame, "Enter password", width=300, show="●")
        self.pass_entry.pack(padx=20, pady=4)
        
        btn(card_frame, "Login", self.verify_login, color=BLUE, hover=BLUE_LT, width=300).pack(padx=20, pady=(20, 10))
        
        self.error_lbl = lbl(login_frame, "", size=12, color=RED)
        self.error_lbl.pack(pady=4)

    def verify_login(self):
        admin_id = self.id_entry.get().strip()
        admin_pass = self.pass_entry.get().strip()
        
        if admin_id == "admin" and admin_pass == "system":
            self.show_dashboard()
        else:
            self.error_lbl.configure(text="❌ Invalid credentials! Access Denied.")
            self.db.log("ADMIN", "Login Failed", f"Attempted ID: {admin_id}", False)

    # ── Dashboard Layout ──────────────────────────────────────────────
    def show_dashboard(self):
        for w in self.container.winfo_children():
            w.destroy()
            
        self.db.log("ADMIN", "Login Successful", "", True)
        
        # Header
        hdr = ctk.CTkFrame(self.container, fg_color=CARD, height=52, corner_radius=0,
                           border_width=1, border_color=BORDER)
        hdr.pack(fill="x"); hdr.pack_propagate(False)
        lbl(hdr, "🔐  Admin Dashboard", size=17, weight="bold", color=HL).pack(side="left", padx=18)
        
        btn(hdr, "↩ Logout", self.show_login, color=CARD2, hover=BORDER, width=100, height=32).pack(side="right", padx=14)
        
        self.vd_badge = ctk.CTkLabel(hdr, text="◼ CLOSED",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=RED, fg_color="#3a0a0a", corner_radius=6, padx=10, pady=4)
        self.vd_badge.pack(side="right", padx=14)
        lbl(hdr,"Voting Day:", size=12, color=MUTED).pack(side="right", padx=4)

        # Status bar
        self.status_lbl = status_bar(self.container)

        # Stat cards
        stat_row = ctk.CTkFrame(self.container, fg_color=BG)
        stat_row.pack(fill="x", padx=18, pady=10)
        self.stat_lbls = {}
        for key, icon, col in [("candidates","🏆 Candidates",BLUE),
                                ("voters","👤 Voters",GREEN),
                                ("otps","🔢 OTPs",YELLOW),
                                ("logs","📋 Logs",ORANGE)]:
            c = card(stat_row, fg_color=CARD2, border_color=col)
            c.pack(side="left", expand=True, fill="x", padx=4)
            lbl(c, icon, size=11, color=MUTED).pack(pady=(10,2))
            v = lbl(c, "—", size=22, weight="bold", color=col)
            v.pack(pady=(0,10))
            self.stat_lbls[key] = v

        # Body — 2 columns
        body = ctk.CTkFrame(self.container, fg_color=BG)
        body.pack(fill="both", expand=True, padx=18, pady=0)
        body.columnconfigure(0, weight=2); body.columnconfigure(1, weight=3)
        body.rowconfigure(0, weight=1)
        left = card(body); left.grid(row=0,column=0,sticky="nsew",padx=(0,8),pady=4)
        right = card(body); right.grid(row=0,column=1,sticky="nsew",padx=(8,0),pady=4)
        self._left(left); self._right(right)
        self._refresh_stats()

    def _left(self, f):
        lbl(f,"⚙️  Operations", size=15, weight="bold").pack(padx=14,pady=(14,8),anchor="w")

        # Voter file
        sec = card(f, fg_color=CARD2); sec.pack(fill="x", padx=10, pady=4)
        lbl(sec,"📂 Load Voter File", size=13, weight="bold").pack(padx=12,pady=(10,4),anchor="w")
        self.vf_entry = entry(sec,"data.txt",width=260); self.vf_entry.pack(padx=12,pady=4)
        self.vf_entry.insert(0,"data.txt")
        btn(sec,"📂 Browse & Load", self._load_vf, width=220).pack(pady=8)

        # Add candidate
        sec = card(f, fg_color=CARD2); sec.pack(fill="x", padx=10, pady=4)
        lbl(sec,"🏆 Add Candidate", size=13, weight="bold").pack(padx=12,pady=(10,4),anchor="w")
        self.cand_e = entry(sec,"Candidate name",width=260); self.cand_e.pack(padx=12,pady=4)
        btn(sec,"➕ Add Candidate", self._add_cand, color=GREEN, hover="#2ea043", width=220).pack(pady=8)

        # Voting Day toggle
        sec = card(f, fg_color=CARD2); sec.pack(fill="x", padx=10, pady=4)
        lbl(sec,"📅 Voting Day", size=13, weight="bold").pack(padx=12,pady=(10,4),anchor="w")
        self.vd_lbl = lbl(sec,"◉ Status Unknown", size=13, color=YELLOW); self.vd_lbl.pack(padx=12)
        btn(sec,"🔄 Toggle Voting Day", self._toggle_vd, color="#6e40c9",
            hover="#8957e5", width=220).pack(pady=8)

        # Quick actions
        sec = card(f, fg_color=CARD2); sec.pack(fill="x", padx=10, pady=4)
        lbl(sec,"🔧 Quick Actions", size=13, weight="bold").pack(padx=12,pady=(10,4),anchor="w")
        for t, cb in [("🔎 Verify Integrity",self._verify),
                      ("📋 Audit Ledger",    self._audit),
                      ("🔄 Refresh Results", self._refresh_results)]:
            btn(sec, t, cb, color=CARD2, hover=BORDER, width=220).pack(pady=3)
        lbl(sec,"",size=4).pack()

        # Danger
        sec = card(f,fg_color="#1a0a0a",border_color="#5a1a1a"); sec.pack(fill="x",padx=10,pady=4)
        lbl(sec,"⚠️  Danger Zone", size=13, weight="bold", color=RED).pack(padx=12,pady=(10,4),anchor="w")
        for t, cb in [("🔥 Reset Votes Only",      self._reset_votes),
                      ("💣 Reset Candidates+Votes", self._reset_all),
                      ("☢️  Factory Reset",          self._factory_reset)]:
            btn(sec, t, cb, color=RED, hover="#f85149", width=220).pack(pady=3)
        lbl(sec,"",size=4).pack()

    def _right(self, f):
        lbl(f,"📊  Live Results", size=15, weight="bold").pack(padx=14,pady=(14,4),anchor="w")
        self.chart_frame = card(f, fg_color=CARD2)
        self.chart_frame.pack(fill="x", padx=10, pady=4)
        if USE_MPL:
            self.fig = Figure(figsize=(5,2.6), dpi=88, facecolor=CARD2)
            self.ax  = self.fig.add_subplot(111)
            self.fig.subplots_adjust(left=0.2,right=0.97,top=0.9,bottom=0.15)
            self.canvas = FigureCanvasTkAgg(self.fig, master=self.chart_frame)
            self.canvas.get_tk_widget().pack(fill="x", padx=4, pady=4)
            self._draw({})
        else:
            lbl(self.chart_frame,"pip install matplotlib for chart",color=MUTED).pack(pady=20)

        lbl(f,"📟  C++ Output", size=15, weight="bold").pack(padx=14,pady=(8,4),anchor="w")
        self.term = terminal_box(f, height=260)
        self.term.pack(fill="both", expand=True, padx=10, pady=(0,10))

    # ── Actions ───────────────────────────────────────────────────────
    def _set_status(self, msg, ok=True):
        self.status_lbl.configure(
            text=f"{'●' if ok else '✗'} {msg}",
            text_color=GREEN if ok else RED)

    def _write(self, text): term_write(self.term, text)

    def _load_vf(self):
        path = filedialog.askopenfilename(title="Select Voter File", initialdir=BASE_DIR,
            filetypes=[("Text","*.txt"),("All","*.*")])
        if path: self.vf_entry.delete(0,"end"); self.vf_entry.insert(0,path)
        path = self.vf_entry.get().strip() or "data.txt"
        self._write(f"[ADMIN] Loading: {path}")
        def cb(res):
            o,ok=res; self._write(o); self._refresh_stats()
            self.after(0, self._set_status, "Voter file loaded ✓" if ok else "Load failed ✗", ok)
        run_async(self.bridge.admin_load_voter_file, path, callback=lambda r: self.after(0,cb,r))

    def _add_cand(self):
        name = self.cand_e.get().strip()
        if not name: messagebox.showwarning("Missing","Enter a candidate name."); return
        if "|" in name: messagebox.showerror("Invalid","Name cannot contain '|'"); return
        self._write(f"[ADMIN] Adding candidate: {name}")
        def cb(res):
            o,ok=res; self._write(o); self.cand_e.delete(0,"end")
            self._refresh_stats(); self._refresh_results()
            self.after(0, self._set_status, f"Candidate '{name}' added ✓" if ok else "Failed ✗", ok)
        run_async(self.bridge.admin_add_candidate, name, callback=lambda r: self.after(0,cb,r))

    def _toggle_vd(self):
        self._write("[ADMIN] Toggling Voting Day...")
        def cb(res):
            o,ok=res; self._write(o)
            is_open = "OPEN" in o
            self.vd_lbl.configure(text=f"◉ {'OPEN 🟢' if is_open else 'CLOSED 🔴'}",
                text_color=GREEN if is_open else RED)
            self.vd_badge.configure(text="◉ OPEN" if is_open else "◼ CLOSED",
                text_color=GREEN if is_open else RED,
                fg_color="#0a2a0a" if is_open else "#3a0a0a")
            self.after(0, self._set_status, f"Voting Day: {'OPEN' if is_open else 'CLOSED'}", ok)
        run_async(self.bridge.admin_toggle_voting_day, callback=lambda r: self.after(0,cb,r))

    def _verify(self):
        self._write("[ADMIN] Verifying chain...")
        def cb(res):
            o,ok=res; self._write(o)
            self.after(0, self._set_status, "Chain CLEAN ✓" if ok else "Chain COMPROMISED ✗", ok)
        run_async(self.bridge.admin_verify_integrity, callback=lambda r: self.after(0,cb,r))

    def _audit(self):
        save = messagebox.askyesno("Audit","Save report to a file?")
        fp = filedialog.asksaveasfilename(defaultextension=".txt",
            filetypes=[("Text","*.txt")]) if save else ""
        self._write("[ADMIN] Running audit...")
        def cb(res):
            o,ok=res; self._write(o)
            self.after(0, self._set_status, f"Audit done{'→ saved' if fp else ''}", ok)
        run_async(self.bridge.admin_audit, fp, callback=lambda r: self.after(0,cb,r))

    def _refresh_results(self):
        self._write("[ADMIN] Refreshing results...")
        def cb(text):
            self._write(text); self._draw(Bridge.parse_results(text))
        run_async(self.bridge.admin_get_results, callback=lambda r: self.after(0,cb,r))

    def _reset_votes(self):
        if messagebox.askyesno("Reset","Delete all votes?"):
            self._write("[ADMIN] Resetting votes...")
            run_async(self.bridge.admin_reset_votes,
                callback=lambda r: self.after(0,lambda: (self._write(r[0]), self._draw({}))))

    def _reset_all(self):
        if messagebox.askyesno("Reset All","Delete candidates AND votes?"):
            self._write("[ADMIN] Resetting...")
            run_async(self.bridge.admin_reset_all,
                callback=lambda r: self.after(0,lambda: (self._write(r[0]), self._draw({}))))

    def _factory_reset(self):
        if messagebox.askyesno("⚠️ Factory Reset","WIPE EVERYTHING?", icon="warning"):
            self._write("[ADMIN] 🚨 Factory reset...")
            run_async(self.bridge.admin_factory_reset,
                callback=lambda r: self.after(0,lambda: (self._write(r[0]),
                    self._draw({}), self._refresh_stats())))

    def _draw(self, data):
        if not USE_MPL: return
        self.ax.clear(); self.ax.set_facecolor(CARD2); self.fig.set_facecolor(CARD2)
        if not data:
            self.ax.text(0.5,0.5,"No results yet",ha="center",va="center",
                color=MUTED, fontsize=12, transform=self.ax.transAxes)
        else:
            colors=[BLUE,GREEN,ORANGE,RED,YELLOW,HL]*10
            bars=self.ax.barh(list(data.keys()),list(data.values()),
                color=colors[:len(data)],height=0.55,edgecolor="none")
            for b,v in zip(bars,data.values()):
                self.ax.text(b.get_width()+0.05,b.get_y()+b.get_height()/2,
                    str(v),va="center",color=TEXT,fontsize=11,fontweight="bold")
            mx = max(data.values()) if data else 1
            self.ax.set_xlim(0,mx*1.35+1)
            self.ax.tick_params(colors=TEXT,labelsize=10)
            self.ax.spines[:].set_color(BORDER)
        self.canvas.draw()

    def _refresh_stats(self):
        s = self.db.stats()
        for k,v in self.stat_lbls.items(): v.configure(text=str(s.get(k,0)))
        self._refresh_results()

if __name__ == "__main__":
    app = AdminApp(); app.mainloop()
