"""
activity_gui.py — Standalone Activity Log Viewer with Live Streaming & Reactive Sync
Provides real-time audit trail of all actions across Admin, Agent, and Voter terminals
with live auto-refresh, role filters, and keyword search.
"""

import sys, os, time
from tkinter import messagebox
import customtkinter as ctk
from voting_core import *

class ActivityApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("📋 Activity & Audit Log — Blockchain Voting System")
        self.geometry("1100x740")
        self.minsize(940, 580)
        self.configure(fg_color=BG)

        self.db           = DB()
        self.auth         = AuthManager(self.db)
        self.last_sync_ts = self.db.get_last_update_ts()
        _, self.local_enc_mtime = self.db.check_file_sync(0.0)
        self.is_logged_in = False
        self.current_filter = "ALL"
        self.auto_refresh_enabled = True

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

        lbl(login_frame, "📋", size=52).pack(pady=(0, 4))
        lbl(login_frame, "Audit Trail & Activity Log", size=24, weight="bold", color=TEXT).pack(pady=4)
        lbl(login_frame, "Authentication required to inspect system transaction records",
            size=12, color=MUTED).pack(pady=(0, 20))

        card_frame = card(login_frame, width=380, height=310)
        card_frame.pack(padx=20, pady=10)
        card_frame.pack_propagate(False)

        lbl(card_frame, "Username", size=12, color=MUTED, weight="bold").pack(padx=20, pady=(20, 2), anchor="w")
        self.id_entry = entry(card_frame, "Enter Admin or Agent ID", width=340)
        self.id_entry.pack(padx=20, pady=4)

        lbl(card_frame, "Password", size=12, color=MUTED, weight="bold").pack(padx=20, pady=(10, 2), anchor="w")
        self.pass_entry = entry(card_frame, "Enter Password", width=340, show="●")
        self.pass_entry.pack(padx=20, pady=4)

        btn(card_frame, "Access Audit Logs →", self.verify_login, color=ORANGE, hover="#ea580c",
            width=340, height=40).pack(padx=20, pady=(22, 10))

        self.error_lbl = lbl(login_frame, "", size=12, color=RED)
        self.error_lbl.pack(pady=4)

        lbl(login_frame, "🔒 Protected by Cryptographic Salted SHA-256 Authentication", size=11, color=MUTED).pack(pady=(4, 0))

    def verify_login(self):
        user_id = self.id_entry.get().strip()
        user_pass = self.pass_entry.get().strip()

        ok, msg = self.auth.verify_any_login(user_id, user_pass)
        if ok:
            self.show_logs()
        else:
            self.error_lbl.configure(text=f"❌ {msg}")

    # ── Log Dashboard Layout ──────────────────────────────────────────
    def show_logs(self):
        self.is_logged_in = True
        self.last_cpp_id = 0
        for w in self.container.winfo_children():
            w.destroy()

        # Header
        hdr = ctk.CTkFrame(self.container, fg_color=CARD, height=56, corner_radius=0,
                           border_width=1, border_color=BORDER)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        lbl(hdr, "📋  Real-Time Activity & Blockchain Visualizer", size=18, weight="bold", color=ORANGE).pack(side="left", padx=18)

        btn(hdr, "↩ Logout", self.show_login, color=CARD2, hover=BORDER, width=90, height=32).pack(side="right", padx=(6, 16))

        self.stream_badge = badge(hdr, "● LIVE STREAMING", color=GREEN)
        self.stream_badge.pack(side="right", padx=8)

        # Status bar
        self.status_lbl = status_bar(self.container, "● Real-Time Blockchain & Audit Stream Active")

        # Tabview for Activity Log vs C++ Execution Output
        self.tabs = ctk.CTkTabview(self.container, fg_color=CARD,
                                  segmented_button_selected_color=ORANGE,
                                  segmented_button_selected_hover_color="#ea580c")
        self.tabs.pack(fill="both", expand=True, padx=16, pady=(8, 12))

        tab_audit = self.tabs.add("📜  Activity Audit Ledger")
        tab_cpp   = self.tabs.add("📟  Live C++ Blockchain Execution Stream")

        self._build_audit_tab(tab_audit)
        self._build_cpp_tab(tab_cpp)

        self._refresh()
        self._refresh_cpp_stream()

    def _build_audit_tab(self, parent):
        toolbar = ctk.CTkFrame(parent, fg_color="transparent")
        toolbar.pack(fill="x", padx=4, pady=(6, 6))

        self.filter_seg = ctk.CTkSegmentedButton(
            toolbar, values=["ALL", "ADMIN", "AGENT", "VOTER", "ERRORS"],
            command=self._on_filter_changed,
            selected_color=BLUE, unselected_color=CARD2, text_color=TEXT, height=34
        )
        self.filter_seg.set("ALL")
        self.filter_seg.pack(side="left")

        self.search_entry = entry(toolbar, "Search logs (e.g. BD001, OTP, Vote)...", width=280)
        self.search_entry.pack(side="left", padx=(14, 0))
        self.search_entry.bind("<KeyRelease>", lambda e: self._refresh())

        btn(toolbar, "🔃 Refresh", self._refresh, color=CARD2, hover=BORDER, width=90, height=34).pack(side="right")

        self.count_lbl = lbl(toolbar, "Loading records...", size=12, color=MUTED)
        self.count_lbl.pack(side="right", padx=14)

        f = card(parent, fg_color=CARD2)
        f.pack(fill="both", expand=True, padx=4, pady=(4, 6))

        hdr_row = ctk.CTkFrame(f, fg_color=CARD, corner_radius=6, height=36)
        hdr_row.pack(fill="x", padx=8, pady=(8, 4))
        hdr_row.pack_propagate(False)

        headers = [
            ("Timestamp", 160),
            ("Role", 90),
            ("Action Performed", 180),
            ("Event Details", 420),
            ("Status", 70)
        ]
        for txt, w in headers:
            lbl(hdr_row, txt, size=11, weight="bold", color=TEXT_SEC, width=w, anchor="w").pack(
                side="left", padx=6, pady=8)

        self.scroll = ctk.CTkScrollableFrame(f, fg_color="transparent")
        self.scroll.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    def _build_cpp_tab(self, parent):
        bar = ctk.CTkFrame(parent, fg_color="transparent")
        bar.pack(fill="x", padx=4, pady=(6, 6))

        lbl(bar, "Running C++ Engine Process Outputs (admin.exe, agent.exe, voter.exe):", size=13, color=TEXT, weight="bold").pack(side="left")
        btn(bar, "🧹 Clear Stream", self._clear_cpp_stream, color=CARD2, hover=BORDER, width=120, height=30).pack(side="right")
        btn(bar, "🔃 Refresh Stream", self._refresh_cpp_stream, color=CARD2, hover=BORDER, width=130, height=30).pack(side="right", padx=6)

        self.cpp_term = terminal_box(parent, height=400)
        self.cpp_term.pack(fill="both", expand=True, padx=4, pady=(4, 6))

    def _clear_cpp_stream(self):
        self.cpp_term.configure(state="normal")
        self.cpp_term.delete("1.0", "end")
        self.cpp_term.configure(state="disabled")

    def _refresh_cpp_stream(self):
        logs = self.db.get_recent_cpp_logs(30)
        if not logs:
            return
        for lid, ts, exe, inputs, output in reversed(logs):
            if lid > self.last_cpp_id:
                self.last_cpp_id = lid
                hdr = f"\n>>> [C++ LOG STREAM | {exe.upper()} | {ts}] stdin: {inputs or 'default'}\n"
                term_write(self.cpp_term, hdr)
                term_write(self.cpp_term, output.strip() + "\n")

    def _on_filter_changed(self, val):
        self.current_filter = val
        self._refresh()

    # ── Reactive Auto-Sync ────────────────────────────────────────────
    def _auto_sync(self):
        if self.is_logged_in and self.auto_refresh_enabled:
            try:
                changed, self.local_enc_mtime = self.db.check_file_sync(self.local_enc_mtime)
                if changed:
                    self._refresh()
                    self._refresh_cpp_stream()

                latest_ts = self.db.get_last_update_ts()
                if latest_ts > self.last_sync_ts:
                    self.last_sync_ts = latest_ts
                    self._refresh()
                    self._refresh_cpp_stream()
            except Exception:
                pass
        self.after(1000, self._auto_sync)

    def _refresh(self):
        for w in self.scroll.winfo_children():
            w.destroy()

        rows = self.db.recent_logs(150)
        if not rows:
            lbl(self.scroll, "No activity records found in voting_system.db", color=MUTED, size=12).pack(pady=30)
            self.count_lbl.configure(text="0 logs")
            return

        search_q = self.search_entry.get().strip().lower() if hasattr(self, 'search_entry') else ""
        filter_mode = self.current_filter

        filtered = []
        for ts, role, action, details, success in rows:
            # Check filter
            if filter_mode == "ADMIN" and role != "ADMIN": continue
            if filter_mode == "AGENT" and role != "AGENT": continue
            if filter_mode == "VOTER" and role != "VOTER": continue
            if filter_mode == "ERRORS" and success == 1: continue

            # Check keyword search
            full_text = f"{ts} {role} {action} {details}".lower()
            if search_q and search_q not in full_text:
                continue

            filtered.append((ts, role, action, details, success))

        self.count_lbl.configure(text=f"Showing {len(filtered)} of {len(rows)} logs")

        if not filtered:
            lbl(self.scroll, "No logs matching current filter or search criteria.", color=MUTED, size=12).pack(pady=20)
            return

        for ts, role, action, details, success in filtered:
            row = ctk.CTkFrame(self.scroll, fg_color=CARD2, corner_radius=6)
            row.pack(fill="x", pady=2, padx=2)

            role_col = {
                "ADMIN": BLUE,
                "AGENT": YELLOW,
                "VOTER": GREEN,
                "HUB": PURPLE
            }.get(role, MUTED)

            lbl(row, ts, size=11, color=MUTED, width=160, anchor="w").pack(side="left", padx=6, pady=6)
            badge(row, role, color=role_col, size=10).pack(side="left", padx=6)
            lbl(row, action, size=12, weight="bold", color=TEXT, width=170, anchor="w").pack(side="left", padx=6)
            lbl(row, str(details or "—"), size=11, color=TEXT_SEC, width=410, anchor="w").pack(side="left", padx=6)

            st_icon = "✅ OK" if success else "❌ FAIL"
            st_col  = GREEN if success else RED
            lbl(row, st_icon, size=11, weight="bold", color=st_col, width=60, anchor="w").pack(side="left", padx=6)

if __name__ == "__main__":
    app = ActivityApp()
    app.mainloop()
