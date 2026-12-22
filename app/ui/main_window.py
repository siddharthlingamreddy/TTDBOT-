"""Main desktop application window with sidebar navigation, live countdown, and reminders."""

from __future__ import annotations

import customtkinter as ctk

from app.config import APP_ICON_PATH, APP_NAME, TARGET_MONTH
from app.database import Database
from app.notifications import NotificationManager
from app.scheduler import ReminderEvaluator, compute_countdown, parse_release_datetime
from app.services import open_official_portal
from app.ui.about_view import AboutView
from app.ui.checklist_view import ChecklistView
from app.ui.dashboard_view import DashboardView
from app.ui.fast_sheet_view import FastSheetView
from app.ui.preparation_view import PreparationView
from app.ui.reminders_view import RemindersView
from app.ui.theme import COLORS, font


NAV_ITEMS = [
    ("dashboard", "🏠  Dashboard"),
    ("fast_sheet", "⚡  Fast Copy Sheet"),
    ("preparation", "🧳  Preparation"),
    ("checklist", "☑  Checklist"),
    ("reminders", "🔔  Reminders & Schedule"),
    ("about", "🛡  Privacy & Official Links"),
]


class TTDAssistantApp(ctk.CTk):
    """Root CustomTkinter window for the TTD ₹300 Special Entry Darshan Assistant."""

    def __init__(self, db: Database | None = None) -> None:
        self.db = db or Database()
        saved_mode = self.db.get_setting("appearance_mode", "Light")
        ctk.set_appearance_mode(saved_mode if saved_mode in {"Light", "Dark"} else "Light")
        ctk.set_default_color_theme("blue")

        super().__init__()
        self.title(f"{APP_NAME} — {TARGET_MONTH}")
        self.geometry("1160x760")
        self.minsize(980, 650)
        self.configure(fg_color=COLORS["bg_app"])

        if APP_ICON_PATH.exists():
            try:
                self.iconbitmap(str(APP_ICON_PATH))
            except Exception:
                pass

        self._tick_job_id: str | None = None
        self._reminder_job_id: str | None = None
        self._banner_clear_id: str | None = None
        self._mini_mode = False
        self._normal_geometry = "1160x760"

        self.notifier = NotificationManager(
            self.db,
            in_app_callback=self._on_in_app_notification,
        )
        self.reminder_evaluator = ReminderEvaluator(self.db)

        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_main_shell()
        self._build_mini_bar()
        self._build_views()
        self.bind("<Control-Shift-C>", lambda _e: self._hotkey_copy_next())
        self.bind("<Control-Shift-c>", lambda _e: self._hotkey_copy_next())

        self.navigate("dashboard")
        self._start_timers()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_sidebar(self) -> None:
        self.sidebar = ctk.CTkFrame(
            self,
            width=248,
            fg_color=COLORS["bg_sidebar"],
            corner_radius=0,
        )
        sidebar = self.sidebar
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        sidebar.grid_rowconfigure(4, weight=1)

        # Brand emblem
        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=20, pady=(24, 18))

        emblem = ctk.CTkLabel(
            brand,
            text="ॐ",
            font=("Segoe UI Symbol", 24, "bold"),
            text_color=COLORS["text_on_gold"],
            fg_color=COLORS["gold"],
            width=46,
            height=46,
            corner_radius=12,
        )
        emblem.pack(side="left", padx=(0, 12))

        title_col = ctk.CTkFrame(brand, fg_color="transparent")
        title_col.pack(side="left", fill="x")

        ctk.CTkLabel(
            title_col,
            text="TTD ₹300",
            font=font(18, "bold"),
            text_color=COLORS["text_on_dark"],
            anchor="w",
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_col,
            text="Darshan Assistant",
            font=font(11, "normal"),
            text_color=COLORS["gold"],
            anchor="w",
        ).pack(anchor="w")

        # Divider
        ctk.CTkFrame(sidebar, height=1, fg_color=COLORS["nav_active"]).grid(
            row=1, column=0, sticky="ew", padx=18, pady=(0, 14)
        )

        # Navigation buttons
        nav_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        nav_frame.grid(row=2, column=0, sticky="ew", padx=12)

        self._nav_buttons: dict[str, ctk.CTkButton] = {}
        for view_key, label in NAV_ITEMS:
            btn = ctk.CTkButton(
                nav_frame,
                text=label,
                font=font(13, "bold"),
                anchor="w",
                height=42,
                corner_radius=10,
                fg_color="transparent",
                hover_color=COLORS["nav_hover"],
                text_color=COLORS["text_on_maroon"],
                command=lambda k=view_key: self.navigate(k),
            )
            btn.pack(fill="x", pady=3)
            self._nav_buttons[view_key] = btn

        # Target pill
        target_box = ctk.CTkFrame(
            sidebar,
            fg_color=COLORS["bg_hero_tile"],
            corner_radius=12,
            border_width=1,
            border_color=COLORS["nav_active"],
        )
        target_box.grid(row=5, column=0, sticky="ew", padx=16, pady=(0, 12))

        ctk.CTkLabel(
            target_box,
            text="ACTIVE TARGET",
            font=font(10, "bold"),
            text_color=COLORS["gold"],
        ).pack(anchor="w", padx=14, pady=(10, 2))

        ctk.CTkLabel(
            target_box,
            text="₹300 Special Entry\nMarch 2027",
            font=font(12, "bold"),
            text_color=COLORS["text_on_dark"],
            justify="left",
        ).pack(anchor="w", padx=14, pady=(0, 10))

        # Pin on top switch (handy beside browser on booking morning)
        self.pin_var = ctk.BooleanVar(value=self.db.get_bool("always_on_top", False))
        if self.pin_var.get():
            try:
                self.attributes("-topmost", True)
            except Exception:
                pass
        ctk.CTkSwitch(
            sidebar,
            text="Pin Window on Top",
            variable=self.pin_var,
            font=font(11, "bold"),
            text_color=COLORS["text_on_maroon"],
            progress_color=COLORS["gold"],
            command=self._toggle_pin_on_top,
        ).grid(row=6, column=0, sticky="w", padx=18, pady=(0, 8))

        # Appearance mode switch
        mode_row = ctk.CTkFrame(sidebar, fg_color="transparent")
        mode_row.grid(row=7, column=0, sticky="ew", padx=18, pady=(0, 10))

        self.theme_switch_var = ctk.StringVar(
            value="Dark" if ctk.get_appearance_mode() == "Dark" else "Light"
        )
        ctk.CTkLabel(
            mode_row,
            text="Theme",
            font=font(12, "normal"),
            text_color=COLORS["text_on_maroon"],
        ).pack(side="left")

        ctk.CTkSegmentedButton(
            mode_row,
            values=["Light", "Dark"],
            variable=self.theme_switch_var,
            font=font(11, "bold"),
            height=28,
            selected_color=COLORS["nav_active"],
            selected_hover_color=COLORS["primary_hover"],
            unselected_color=COLORS["bg_hero_tile"],
            unselected_hover_color=COLORS["nav_hover"],
            text_color=COLORS["text_on_dark"],
            command=self._change_appearance_mode,
        ).pack(side="right")

        ctk.CTkLabel(
            sidebar,
            text="🔒 No passwords, OTPs, Aadhaar\nor payment info stored locally.",
            font=font(10, "normal"),
            text_color=COLORS["text_on_maroon"],
            justify="center",
        ).grid(row=8, column=0, padx=14, pady=(0, 18))

    def _build_main_shell(self) -> None:
        self.main_shell = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.main_shell.grid(row=0, column=1, sticky="nsew", padx=22, pady=16)
        self.main_shell.grid_columnconfigure(0, weight=1)
        self.main_shell.grid_rowconfigure(1, weight=1)

        # Inline feedback / notification banner
        self.banner_frame = ctk.CTkFrame(
            self.main_shell,
            fg_color=COLORS["info_bg"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        self.banner_label = ctk.CTkLabel(
            self.banner_frame,
            text="",
            font=font(12, "bold"),
            text_color=COLORS["info_text"],
            anchor="w",
            justify="left",
            wraplength=760,
        )
        self.banner_label.pack(side="left", fill="x", expand=True, padx=14, pady=9)

        ctk.CTkButton(
            self.banner_frame,
            text="✕",
            width=26,
            height=26,
            font=font(12, "bold"),
            fg_color="transparent",
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            command=self._hide_banner,
        ).pack(side="right", padx=(0, 8), pady=6)

        self.view_host = ctk.CTkFrame(self.main_shell, fg_color="transparent")
        self.view_host.grid(row=1, column=0, sticky="nsew")
        self.view_host.grid_columnconfigure(0, weight=1)
        self.view_host.grid_rowconfigure(0, weight=1)

    def _build_mini_bar(self) -> None:
        """Compact always-on-top floating helper strip for side-by-side manual booking."""
        self.mini_bar = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_sidebar"],
            corner_radius=0,
        )
        self.mini_countdown_lbl = ctk.CTkLabel(
            self.mini_bar,
            text="--:--:--",
            font=font(18, "bold"),
            text_color=COLORS["gold"],
        )
        self.mini_countdown_lbl.pack(side="left", padx=(14, 12), pady=12)

        self.mini_copy_btn = ctk.CTkButton(
            self.mini_bar,
            text="Copy Next  ▸",
            font=font(12, "bold"),
            fg_color=COLORS["gold"],
            hover_color=COLORS["gold_hover"],
            text_color=COLORS["text_on_gold"],
            corner_radius=8,
            height=36,
            width=190,
            command=self._mini_copy_next,
        )
        self.mini_copy_btn.pack(side="left", padx=(0, 8), pady=10)

        ctk.CTkButton(
            self.mini_bar,
            text="↺",
            font=font(13, "bold"),
            fg_color=COLORS["bg_hero_tile"],
            hover_color=COLORS["nav_active"],
            text_color=COLORS["text_on_dark"],
            corner_radius=8,
            height=36,
            width=36,
            command=self._mini_reset_queue,
        ).pack(side="left", padx=(0, 8), pady=10)

        ctk.CTkButton(
            self.mini_bar,
            text="Portal ↗",
            font=font(11, "bold"),
            fg_color=COLORS["bg_hero_tile"],
            hover_color=COLORS["nav_active"],
            text_color=COLORS["text_on_dark"],
            border_width=1,
            border_color=COLORS["gold"],
            corner_radius=8,
            height=36,
            width=76,
            command=lambda: open_official_portal(),
        ).pack(side="left", padx=(0, 8), pady=10)

        ctk.CTkButton(
            self.mini_bar,
            text="Expand",
            font=font(11, "bold"),
            fg_color=COLORS["nav_active"],
            hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"],
            corner_radius=8,
            height=36,
            width=74,
            command=lambda: self.set_mini_mode(False),
        ).pack(side="right", padx=(0, 12), pady=10)

    def _build_views(self) -> None:
        self.dashboard_view = DashboardView(
            self.view_host,
            self.db,
            on_navigate=self.navigate,
            on_start_booking=self.start_booking_mode,
            on_status_change=self._handle_booking_status_change,
            on_feedback=self.show_banner,
        )
        self.fast_sheet_view = FastSheetView(
            self.view_host,
            self.db,
            on_feedback=self.show_banner,
        )
        self.fast_sheet_view.set_mini_mode_callback(lambda: self.set_mini_mode(True))
        self.preparation_view = PreparationView(
            self.view_host,
            self.db,
            on_saved=self._refresh_dashboard_only,
            on_feedback=self.show_banner,
        )
        self.checklist_view = ChecklistView(
            self.view_host,
            self.db,
            on_changed=self._refresh_dashboard_only,
            on_feedback=self.show_banner,
        )
        self.reminders_view = RemindersView(
            self.view_host,
            self.db,
            self.notifier,
            on_settings_saved=self._refresh_dashboard_only,
            on_feedback=self.show_banner,
        )
        self.about_view = AboutView(
            self.view_host,
            on_feedback=self.show_banner,
        )

        self._views: dict[str, ctk.CTkBaseClass] = {
            "dashboard": self.dashboard_view,
            "fast_sheet": self.fast_sheet_view,
            "preparation": self.preparation_view,
            "checklist": self.checklist_view,
            "reminders": self.reminders_view,
            "about": self.about_view,
        }

    def navigate(self, view_key: str) -> None:
        if view_key not in self._views:
            return
        for key, view in self._views.items():
            if key == view_key:
                view.grid(row=0, column=0, sticky="nsew")
            else:
                view.grid_forget()

        for key, btn in self._nav_buttons.items():
            if key == view_key:
                btn.configure(
                    fg_color=COLORS["nav_active"],
                    text_color=COLORS["text_on_dark"],
                )
            else:
                btn.configure(
                    fg_color="transparent",
                    text_color=COLORS["text_on_maroon"],
                )

        if view_key == "dashboard":
            self.dashboard_view.refresh_data()
        elif view_key == "reminders":
            self.reminders_view.refresh_log()

    def _refresh_dashboard_only(self) -> None:
        self.dashboard_view.refresh_data()

    def _handle_booking_status_change(self, new_status: str) -> None:
        old_status = self.db.get_setting("booking_status", "")
        if new_status == old_status:
            return
        self.db.set_setting("booking_status", new_status)
        self.show_banner(f"Personal booking status updated to: {new_status}", "success")
        if self.db.get_bool("notify_status_updates", True):
            self.notifier.send(
                "TTD Status Updated",
                f"March 2027 ₹300 Darshan tracker set to: {new_status}",
            )
            self.reminders_view.refresh_log()

    def _change_appearance_mode(self, mode: str) -> None:
        ctk.set_appearance_mode(mode)
        self.db.set_setting("appearance_mode", mode)

    def _toggle_pin_on_top(self) -> None:
        pinned = bool(self.pin_var.get())
        self.db.set_setting("always_on_top", "1" if pinned else "0")
        try:
            self.attributes("-topmost", pinned)
        except Exception:
            pass
        self.show_banner(
            "Window pinned above your browser — ideal for side-by-side manual booking."
            if pinned
            else "Window unpinned.",
            "info",
        )

    def _on_in_app_notification(self, title: str, message: str) -> None:
        self.show_banner(f"{title}: {message}", "info", auto_hide_ms=10000)

    def show_banner(self, message: str, level: str = "info", auto_hide_ms: int = 7000) -> None:
        palette_map = {
            "success": (COLORS["success_bg"], COLORS["success_text"]),
            "warning": (COLORS["warning_bg"], COLORS["warning_text"]),
            "error": (COLORS["danger_bg"], COLORS["danger_text"]),
            "info": (COLORS["info_bg"], COLORS["info_text"]),
        }
        bg, fg = palette_map.get(level, palette_map["info"])
        self.banner_frame.configure(fg_color=bg)
        self.banner_label.configure(text=message, text_color=fg)
        self.banner_frame.grid(row=0, column=0, sticky="ew", padx=4, pady=(0, 10))

        if self._banner_clear_id is not None:
            try:
                self.after_cancel(self._banner_clear_id)
            except Exception:
                pass
        if auto_hide_ms > 0:
            self._banner_clear_id = self.after(auto_hide_ms, self._hide_banner)

    def _hide_banner(self) -> None:
        self.banner_frame.grid_forget()
        self._banner_clear_id = None

    def _start_timers(self) -> None:
        self._tick_countdown()
        self._check_reminders()

    def start_booking_mode(self) -> None:
        """One-click prep: jump to Fast Copy Sheet, pin on top, and open official TTD portal."""
        ok, msg = open_official_portal()
        self.db.set_setting("booking_status", "Portal Opened (Manual Check)")
        self.navigate("fast_sheet")
        self.pin_var.set(True)
        self._toggle_pin_on_top()
        self.fast_sheet_view.refresh_queue_banner()
        _, _, comp_req, total_req = self.db.get_checklist_progress()
        if comp_req < total_req:
            self.show_banner(
                f"Booking Mode started! ({total_req - comp_req} required checklist item(s) still unchecked.) {msg}",
                "warning",
                auto_hide_ms=9000,
            )
        else:
            self.show_banner(
                f"Booking Mode ready — all required checklist items done! {msg}",
                "success" if ok else "error",
                auto_hide_ms=9000,
            )

    def set_mini_mode(self, enabled: bool) -> None:
        if enabled == self._mini_mode:
            return
        self._mini_mode = enabled
        if enabled:
            self._normal_geometry = self.geometry()
            self.sidebar.grid_forget()
            self.main_shell.grid_forget()
            self.minsize(560, 66)
            self.geometry("600x66")
            self.mini_bar.grid(row=0, column=0, columnspan=2, sticky="nsew")
            self._update_mini_bar()
            try:
                self.attributes("-topmost", True)
            except Exception:
                pass
        else:
            self.mini_bar.grid_forget()
            self.minsize(980, 650)
            self.geometry(self._normal_geometry)
            self.sidebar.grid(row=0, column=0, sticky="nsew")
            self.main_shell.grid(row=0, column=1, sticky="nsew", padx=22, pady=16)
            try:
                self.attributes("-topmost", bool(self.pin_var.get()))
            except Exception:
                pass
            self.fast_sheet_view.refresh_queue_banner()

    def _hotkey_copy_next(self) -> None:
        self.fast_sheet_view.copy_next_in_queue()
        self._update_mini_bar()

    def _mini_copy_next(self) -> None:
        self.fast_sheet_view.copy_next_in_queue()
        self._update_mini_bar()

    def _mini_reset_queue(self) -> None:
        self.fast_sheet_view.reset_queue()
        self._update_mini_bar()

    def _update_mini_bar(self) -> None:
        if not self._mini_mode:
            return
        target = parse_release_datetime(
            self.db.get_setting("release_date", ""),
            self.db.get_setting("release_time", ""),
        )
        snap = compute_countdown(target)
        if snap.state in {"upcoming", "imminent"}:
            if snap.days > 0:
                cd_text = f"{snap.days}d {snap.hours:02d}:{snap.minutes:02d}:{snap.seconds:02d}"
            else:
                cd_text = f"{snap.hours:02d}:{snap.minutes:02d}:{snap.seconds:02d}"
        elif snap.state == "release_window":
            cd_text = "OPEN NOW"
        else:
            cd_text = "--:--:--"
        self.mini_countdown_lbl.configure(text=cd_text)
        self.mini_copy_btn.configure(text=self.fast_sheet_view.get_next_queue_label())

    def _tick_countdown(self) -> None:
        target = parse_release_datetime(
            self.db.get_setting("release_date", ""),
            self.db.get_setting("release_time", ""),
        )
        snapshot = compute_countdown(target)
        self.dashboard_view.update_countdown(snapshot)
        self._update_mini_bar()
        self._tick_job_id = self.after(1000, self._tick_countdown)

    def _check_reminders(self) -> None:
        due_list = self.reminder_evaluator.collect_due_reminders()
        for reminder in due_list:
            self.db.mark_reminder_fired(reminder.target_key, reminder.offset_key)
            self.notifier.send(reminder.title, reminder.message)
            self.reminders_view.refresh_log()
        self._reminder_job_id = self.after(30_000, self._check_reminders)

    def _on_close(self) -> None:
        try:
            self.fast_sheet_view.wipe_memory_silent()
        except Exception:
            pass
        for job_id in (self._tick_job_id, self._reminder_job_id, self._banner_clear_id):
            if job_id is not None:
                try:
                    self.after_cancel(job_id)
                except Exception:
                    pass
        self.destroy()
