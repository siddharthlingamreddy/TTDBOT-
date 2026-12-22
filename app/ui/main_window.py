"""Main desktop application window for TTDBOT 2.0 (with optional system tray minimize)."""

from __future__ import annotations

import threading
from typing import Any

import customtkinter as ctk

from app.config import APP_ICON_PATH, APP_NAME, TARGET_MONTH
from app.database import Database
from app.logger import configure_logging
from app.notifications import NotificationManager
from app.scheduler import ReminderEvaluator, compute_countdown, parse_release_datetime
from app.services import open_official_portal
from app.ui.about_view import AboutView
from app.ui.booking_day_view import BookingDayView
from app.ui.checklist_view import ChecklistView
from app.ui.dashboard_view import DashboardView
from app.ui.fast_sheet_view import PilgrimManagerView
from app.ui.preparation_view import DatePriorityView
from app.ui.reminders_view import RemindersView
from app.ui.theme import COLORS, font

_log = configure_logging()

NAV_ITEMS = [
    ("dashboard", "Command Center"),
    ("booking_day", "Booking Day Mode"),
    ("pilgrims", "Pilgrim Manager"),
    ("dates", "Date Priorities"),
    ("checklist", "Checklist"),
    ("reminders", "Reminders & Sync"),
    ("about", "Privacy & Info"),
]


class TTDAssistantApp(ctk.CTk):
    """Root CustomTkinter window for TTDBOT 2.0."""

    def __init__(self, db: Database | None = None) -> None:
        self.db = db or Database()
        saved_mode = self.db.get_setting("appearance_mode", "Dark")
        ctk.set_appearance_mode(saved_mode if saved_mode in {"Light", "Dark"} else "Dark")
        ctk.set_default_color_theme("blue")

        super().__init__()
        self.title(f"{APP_NAME} — ₹300 Darshan ({TARGET_MONTH})")
        self.geometry("1180x760")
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
        self._tray_icon: Any = None
        self._exiting = False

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
        self._build_views()

        self.navigate("dashboard")
        self._start_timers()
        self.protocol("WM_DELETE_WINDOW", self._handle_window_close_request)
        _log.info("TTDBOT 2.0 desktop window initialized.")

    def _build_sidebar(self) -> None:
        self.sidebar = ctk.CTkFrame(self, width=240, fg_color=COLORS["bg_sidebar"], corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_rowconfigure(4, weight=1)

        brand = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=20, pady=(24, 18))

        ctk.CTkLabel(
            brand, text="ॐ", font=("Segoe UI Symbol", 22, "bold"),
            text_color=COLORS["text_on_gold"], fg_color=COLORS["gold"],
            width=42, height=42, corner_radius=12,
        ).pack(side="left", padx=(0, 11))

        tcol = ctk.CTkFrame(brand, fg_color="transparent")
        tcol.pack(side="left")
        ctk.CTkLabel(tcol, text="TTDBOT 2.0", font=font(16, "bold"), text_color=COLORS["text_on_dark"], anchor="w").pack(anchor="w")
        ctk.CTkLabel(tcol, text="₹300 Darshan Companion", font=font(10, "normal"), text_color=COLORS["gold"], anchor="w").pack(anchor="w")

        ctk.CTkFrame(self.sidebar, height=1, fg_color=COLORS["border"]).grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 12))

        nav_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        nav_frame.grid(row=2, column=0, sticky="ew", padx=12)

        self._nav_buttons: dict[str, ctk.CTkButton] = {}
        for view_key, label in NAV_ITEMS:
            btn = ctk.CTkButton(
                nav_frame, text=label, font=font(13, "bold"), anchor="w",
                height=40, corner_radius=10, fg_color="transparent",
                hover_color=COLORS["nav_hover"], text_color=COLORS["text_on_maroon"],
                command=lambda k=view_key: self.navigate(k),
            )
            btn.pack(fill="x", pady=2)
            self._nav_buttons[view_key] = btn

        target_box = ctk.CTkFrame(
            self.sidebar, fg_color=COLORS["bg_hero_tile"], corner_radius=12,
            border_width=1, border_color=COLORS["border_strong"],
        )
        target_box.grid(row=5, column=0, sticky="ew", padx=14, pady=(0, 12))
        ctk.CTkLabel(target_box, text="ACTIVE TARGET", font=font(9, "bold"), text_color=COLORS["gold"]).pack(anchor="w", padx=12, pady=(10, 1))
        ctk.CTkLabel(target_box, text="₹300 Special Entry\nMarch 2027", font=font(12, "bold"), text_color=COLORS["text_on_dark"], justify="left").pack(anchor="w", padx=12, pady=(0, 10))

        self.pin_var = ctk.BooleanVar(value=self.db.get_bool("always_on_top", False))
        if self.pin_var.get():
            try:
                self.attributes("-topmost", True)
            except Exception:
                pass
        ctk.CTkSwitch(
            self.sidebar, text="Pin Window on Top", variable=self.pin_var,
            font=font(11, "bold"), text_color=COLORS["text_on_maroon"],
            progress_color=COLORS["gold"], command=self._toggle_pin_on_top,
        ).grid(row=6, column=0, sticky="w", padx=16, pady=(0, 8))

        mode_row = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        mode_row.grid(row=7, column=0, sticky="ew", padx=16, pady=(0, 10))
        ctk.CTkLabel(mode_row, text="Theme", font=font(12, "normal"), text_color=COLORS["text_on_maroon"]).pack(side="left")

        self.theme_switch_var = ctk.StringVar(value="Dark" if ctk.get_appearance_mode() == "Dark" else "Light")
        ctk.CTkSegmentedButton(
            mode_row, values=["Dark", "Light"], variable=self.theme_switch_var,
            font=font(11, "bold"), height=28,
            selected_color=COLORS["nav_active"], selected_hover_color=COLORS["primary_hover"],
            unselected_color=COLORS["bg_hero_tile"], unselected_hover_color=COLORS["nav_hover"],
            text_color=COLORS["text_on_dark"], command=self._change_appearance_mode,
        ).pack(side="right")

        ctk.CTkLabel(
            self.sidebar,
            text="No Aadhaar, passport, OTP,\npassword or payment stored.",
            font=font(10, "normal"), text_color=COLORS["text_on_maroon"], justify="center",
        ).grid(row=8, column=0, padx=12, pady=(0, 16))

    def _build_main_shell(self) -> None:
        self.main_shell = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.main_shell.grid(row=0, column=1, sticky="nsew", padx=22, pady=16)
        self.main_shell.grid_columnconfigure(0, weight=1)
        self.main_shell.grid_rowconfigure(1, weight=1)

        self.banner_frame = ctk.CTkFrame(
            self.main_shell, fg_color=COLORS["info_bg"], corner_radius=10,
            border_width=1, border_color=COLORS["border"],
        )
        self.banner_label = ctk.CTkLabel(
            self.banner_frame, text="", font=font(12, "bold"),
            text_color=COLORS["info_text"], anchor="w", justify="left", wraplength=780,
        )
        self.banner_label.pack(side="left", fill="x", expand=True, padx=14, pady=9)
        ctk.CTkButton(
            self.banner_frame, text="✕", width=26, height=26, font=font(12, "bold"),
            fg_color="transparent", hover_color=COLORS["border"], text_color=COLORS["text_main"],
            command=self._hide_banner,
        ).pack(side="right", padx=(0, 8), pady=6)

        self.view_host = ctk.CTkFrame(self.main_shell, fg_color="transparent")
        self.view_host.grid(row=1, column=0, sticky="nsew")
        self.view_host.grid_columnconfigure(0, weight=1)
        self.view_host.grid_rowconfigure(0, weight=1)

    def _build_views(self) -> None:
        self.dashboard_view = DashboardView(
            self.view_host, self.db,
            on_navigate=self.navigate,
            on_enter_booking_day=lambda: self.navigate("booking_day"),
            on_status_change=self._handle_booking_status_change,
            on_feedback=self.show_banner,
        )
        self.booking_day_view = BookingDayView(
            self.view_host, self.db,
            on_exit=lambda: self.navigate("dashboard"),
            on_status_change=self._handle_booking_status_change,
            on_feedback=self.show_banner,
        )
        self.pilgrims_view = PilgrimManagerView(
            self.view_host, self.db,
            on_changed=self._refresh_all_summaries,
            on_feedback=self.show_banner,
        )
        self.dates_view = DatePriorityView(
            self.view_host, self.db,
            on_saved=self._refresh_all_summaries,
            on_feedback=self.show_banner,
        )
        self.checklist_view = ChecklistView(
            self.view_host, self.db,
            on_changed=self._refresh_all_summaries,
            on_feedback=self.show_banner,
        )
        self.reminders_view = RemindersView(
            self.view_host, self.db, self.notifier,
            on_settings_saved=self._refresh_all_summaries,
            on_feedback=self.show_banner,
        )
        self.about_view = AboutView(self.view_host, on_feedback=self.show_banner)

        self._views: dict[str, ctk.CTkBaseClass] = {
            "dashboard": self.dashboard_view,
            "booking_day": self.booking_day_view,
            "pilgrims": self.pilgrims_view,
            "dates": self.dates_view,
            "checklist": self.checklist_view,
            "reminders": self.reminders_view,
            "about": self.about_view,
        }

    def navigate(self, view_key: str) -> None:
        if view_key not in self._views:
            return
        for k, v in self._views.items():
            if k == view_key:
                v.grid(row=0, column=0, sticky="nsew")
            else:
                v.grid_forget()

        for k, btn in self._nav_buttons.items():
            btn.configure(
                fg_color=COLORS["nav_active"] if k == view_key else "transparent",
                text_color=COLORS["text_on_dark"] if k == view_key else COLORS["text_on_maroon"],
            )

        if view_key == "dashboard":
            self.dashboard_view.refresh_data()
        elif view_key == "booking_day":
            self.booking_day_view.refresh_data()
        elif view_key == "pilgrims":
            self.pilgrims_view.refresh_list()
        elif view_key == "dates":
            self.dates_view.refresh_all()
        elif view_key == "checklist":
            self.checklist_view.render_items()
        elif view_key == "reminders":
            self.reminders_view.load_values()

    def _refresh_all_summaries(self) -> None:
        self.dashboard_view.refresh_data()
        self.booking_day_view.refresh_data()
        self.pilgrims_view.refresh_list()
        self.dates_view.refresh_all()
        self.checklist_view.render_items()

    def _handle_booking_status_change(self, new_status: str) -> None:
        old_status = self.db.get_setting("booking_status", "")
        if new_status == old_status:
            return
        ok, msg = self.db.record_status_update(new_status)
        if not ok:
            self.show_banner(msg, "error")
            return
        self.show_banner(msg, "success")
        self.dashboard_view.refresh_data()
        self.booking_day_view.refresh_data()
        if self.db.get_bool("notify_status_updates", True):
            self.notifier.send("TTD Status Updated", f"Tracker updated to: {new_status}")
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
        self.show_banner("Window pinned on top." if pinned else "Window unpinned.", "info")

    def _on_in_app_notification(self, title: str, message: str) -> None:
        self.show_banner(f"{title}: {message}", "info", auto_hide_ms=9000)

    def show_banner(self, message: str, level: str = "info", auto_hide_ms: int = 6500) -> None:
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

    def _tick_countdown(self) -> None:
        target = parse_release_datetime(
            self.db.get_setting("release_date", ""),
            self.db.get_setting("release_time", ""),
        )
        snap = compute_countdown(target)
        self.dashboard_view.update_countdown(snap)
        self.booking_day_view.update_countdown(snap)
        self._tick_job_id = self.after(1000, self._tick_countdown)

    def _check_reminders(self) -> None:
        due_list = self.reminder_evaluator.collect_due_reminders()
        for reminder in due_list:
            self.db.mark_reminder_fired(reminder.target_key, reminder.offset_key)
            self.notifier.send(reminder.title, reminder.message)
            self.reminders_view.refresh_log()
            self.reminders_view._refresh_next_alert_pill()
            self.dashboard_view.refresh_data()
        self._reminder_job_id = self.after(30_000, self._check_reminders)

    # --- Optional System Tray Support (pystray) ---

    def _minimize_to_tray(self) -> bool:
        try:
            import pystray
            from PIL import Image, ImageDraw
        except ImportError:
            return False

        if self._tray_icon is not None:
            self.withdraw()
            return True

        try:
            if APP_ICON_PATH.exists():
                image = Image.open(APP_ICON_PATH).resize((64, 64))
            else:
                image = Image.new("RGBA", (64, 64), (138, 36, 48, 255))
                ImageDraw.Draw(image).ellipse([16, 16, 48, 48], fill=(227, 178, 78, 255))

            menu = pystray.Menu(
                pystray.MenuItem("Show TTDBOT 2.0", lambda icon, item: self.after(0, self._restore_from_tray), default=True),
                pystray.MenuItem("Open Official TTD Portal", lambda icon, item: open_official_portal()),
                pystray.MenuItem("Exit", lambda icon, item: self.after(0, self._on_close)),
            )
            self._tray_icon = pystray.Icon("ttdbot2", image, APP_NAME, menu)
            threading.Thread(target=self._tray_icon.run, daemon=True).start()
            self.withdraw()
            _log.info("Minimized TTDBOT 2.0 to Windows system tray.")
            return True
        except Exception as exc:
            _log.warning("System tray unavailable: %s", exc)
            self._tray_icon = None
            return False

    def _restore_from_tray(self) -> None:
        self.deiconify()
        self.lift()
        self.focus_force()

    def _handle_window_close_request(self) -> None:
        if not self._exiting and self.db.get_bool("minimize_to_tray", False):
            if self._minimize_to_tray():
                return
        self._on_close()

    def _on_close(self) -> None:
        self._exiting = True
        if self._tray_icon is not None:
            try:
                self._tray_icon.stop()
            except Exception:
                pass
            self._tray_icon = None
        for job_id in (self._tick_job_id, self._reminder_job_id, self._banner_clear_id):
            if job_id is not None:
                try:
                    self.after_cancel(job_id)
                except Exception:
                    pass
        _log.info("TTDBOT 2.0 closed cleanly.")
        self.destroy()
