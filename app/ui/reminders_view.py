"""Reminders, target schedule editor, notification settings, .ics export, and JSON sync view."""

from __future__ import annotations

import json
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Callable

import customtkinter as ctk

from app.config import (
    DEFAULT_RELEASE_SOURCE_NOTE,
    REMINDER_OFFSETS,
)
from app.database import Database, validate_no_sensitive_data
from app.notifications import NotificationManager, play_chime_async
from app.scheduler import (
    get_next_scheduled_reminder,
    parse_release_datetime,
    validate_date_str,
    validate_time_str,
)
from app.services import (
    export_safe_config_dict,
    generate_ics_calendar,
    import_safe_config_dict,
)
from app.startup import is_startup_enabled, set_startup_enabled
from app.ui.theme import COLORS, font


class RemindersView(ctk.CTkScrollableFrame):
    """Configures quota release countdown target, desktop reminders, and calendar/JSON sync."""

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        db: Database,
        notifier: NotificationManager,
        *,
        on_settings_saved: Callable[[], None],
        on_feedback: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.db = db
        self.notifier = notifier
        self.on_settings_saved = on_settings_saved
        self.on_feedback = on_feedback

        self.grid_columnconfigure(0, weight=1)
        self._build_header()
        self._build_schedule_card()
        self._build_notification_card()
        self._build_integration_card()
        self._build_log_card()
        self.load_values()

    def _build_header(self) -> None:
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=4, pady=(2, 10))

        ctk.CTkLabel(
            head,
            text="Schedule, Reminders & Desktop Integration",
            font=font(22, "bold"),
            text_color=COLORS["text_main"],
        ).pack(anchor="w")

        ctk.CTkLabel(
            head,
            text="Manage the target March 2027 release timestamp (IST), Windows alerts, .ics calendar & web sync.",
            font=font(13, "normal"),
            text_color=COLORS["text_muted"],
        ).pack(anchor="w", pady=(2, 0))

    def _build_schedule_card(self) -> None:
        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        card.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 14))
        card.grid_columnconfigure((0, 1), weight=1, uniform="sched")

        ctk.CTkLabel(
            card,
            text="Target TTD Quota Release (IST)",
            font=font(15, "bold"),
            text_color=COLORS["text_main"],
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=20, pady=(18, 4))

        ctk.CTkLabel(
            card,
            text="Always confirm the exact official release date on ttdevasthanams.ap.gov.in before marking verified.",
            font=font(12, "normal"),
            text_color=COLORS["text_muted"],
        ).grid(row=1, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 12))

        ctk.CTkLabel(
            card, text="Release Date (YYYY-MM-DD)", font=font(12, "bold"), text_color=COLORS["text_main"]
        ).grid(row=2, column=0, sticky="w", padx=20, pady=(0, 4))
        ctk.CTkLabel(
            card, text="Release Time (HH:MM, 24h IST)", font=font(12, "bold"), text_color=COLORS["text_main"]
        ).grid(row=2, column=1, sticky="w", padx=20, pady=(0, 4))

        self.date_entry = ctk.CTkEntry(
            card,
            placeholder_text="YYYY-MM-DD",
            font=font(12, "normal"),
            fg_color=COLORS["bg_input"],
            text_color=COLORS["text_main"],
            border_color=COLORS["border_strong"],
            height=36,
            corner_radius=8,
        )
        self.date_entry.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 12))

        self.time_entry = ctk.CTkEntry(
            card,
            placeholder_text="10:00",
            font=font(12, "normal"),
            fg_color=COLORS["bg_input"],
            text_color=COLORS["text_main"],
            border_color=COLORS["border_strong"],
            height=36,
            corner_radius=8,
        )
        self.time_entry.grid(row=3, column=1, sticky="ew", padx=20, pady=(0, 12))

        ctk.CTkLabel(
            card, text="Source Note (Displayed under Countdown)", font=font(12, "bold"), text_color=COLORS["text_main"]
        ).grid(row=4, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 4))

        self.source_entry = ctk.CTkEntry(
            card,
            placeholder_text="e.g., Confirmed from official TTD press release / portal banner",
            font=font(12, "normal"),
            fg_color=COLORS["bg_input"],
            text_color=COLORS["text_main"],
            border_color=COLORS["border_strong"],
            height=36,
            corner_radius=8,
        )
        self.source_entry.grid(row=5, column=0, columnspan=2, sticky="ew", padx=20, pady=(0, 10))

        self.verified_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            card,
            text="I personally verified this release date & time on an official TTD notice",
            variable=self.verified_var,
            font=font(12, "normal"),
            text_color=COLORS["text_main"],
            fg_color=COLORS["success_bar"],
            hover_color=COLORS["primary"],
        ).grid(row=6, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 14))

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.grid(row=7, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 18))

        ctk.CTkButton(
            btn_row,
            text="Save Schedule",
            font=font(13, "bold"),
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"],
            corner_radius=9,
            height=36,
            width=150,
            command=self._save_schedule,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row,
            text="Clear Date",
            font=font(12, "bold"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=9,
            height=36,
            width=110,
            command=self._clear_schedule,
        ).pack(side="left")

    def _build_notification_card(self) -> None:
        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        card.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 14))
        card.grid_columnconfigure((0, 1), weight=1, uniform="notif")

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.grid(row=0, column=0, columnspan=2, sticky="ew", padx=20, pady=(18, 8))

        ctk.CTkLabel(
            top,
            text="Desktop Notification Preferences",
            font=font(15, "bold"),
            text_color=COLORS["text_main"],
        ).pack(side="left")

        self.next_alert_pill = ctk.CTkLabel(
            top,
            text="  Next alert: --  ",
            font=font(11, "bold"),
            text_color=COLORS["info_text"],
            fg_color=COLORS["info_bg"],
            corner_radius=8,
            height=24,
        )
        self.next_alert_pill.pack(side="right")

        self.master_notif_var = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(
            card,
            text="Enable Windows desktop notifications (Plyer)",
            variable=self.master_notif_var,
            font=font(13, "bold"),
            text_color=COLORS["text_main"],
            progress_color=COLORS["primary"],
        ).grid(row=1, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 8))

        self.in_app_var = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(
            card,
            text="Show in-app alert banner inside the dashboard",
            variable=self.in_app_var,
            font=font(12, "normal"),
            text_color=COLORS["text_main"],
            progress_color=COLORS["primary"],
        ).grid(row=2, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 8))

        self.status_notif_var = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(
            card,
            text="Notify when I update my booking status",
            variable=self.status_notif_var,
            font=font(12, "normal"),
            text_color=COLORS["text_main"],
            progress_color=COLORS["primary"],
        ).grid(row=3, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 8))

        self.sound_notif_var = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(
            card,
            text="Play audible release chime on reminders & alerts",
            variable=self.sound_notif_var,
            font=font(12, "normal"),
            text_color=COLORS["text_main"],
            progress_color=COLORS["gold"],
        ).grid(row=4, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 8))

        self.tray_var = ctk.BooleanVar(value=False)
        ctk.CTkSwitch(
            card,
            text="Minimize to Windows system tray on close (keeps reminders active)",
            variable=self.tray_var,
            font=font(12, "normal"),
            text_color=COLORS["text_main"],
            progress_color=COLORS["primary"],
        ).grid(row=5, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 8))

        self.startup_var = ctk.BooleanVar(value=is_startup_enabled())
        ctk.CTkSwitch(
            card,
            text="Launch TTDBOT on Windows startup (explicit opt-in; off by default)",
            variable=self.startup_var,
            font=font(12, "normal"),
            text_color=COLORS["text_main"],
            progress_color=COLORS["gold"],
            command=self._toggle_startup,
        ).grid(row=6, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 14))

        ctk.CTkLabel(
            card,
            text="Scheduled Quota Release Reminders (only fire when schedule is Officially Verified)",
            font=font(12, "bold"),
            text_color=COLORS["text_main"],
        ).grid(row=7, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 8))

        self._offset_vars: dict[str, ctk.BooleanVar] = {}
        for idx, (key, label, _) in enumerate(REMINDER_OFFSETS):
            var = ctk.BooleanVar(value=True)
            self._offset_vars[key] = var
            r = 8 + (idx // 2)
            c = idx % 2
            ctk.CTkCheckBox(
                card,
                text=label,
                variable=var,
                font=font(12, "normal"),
                text_color=COLORS["text_main"],
                fg_color=COLORS["primary"],
                hover_color=COLORS["primary_hover"],
            ).grid(row=r, column=c, sticky="w", padx=20, pady=4)

        qh_row = ctk.CTkFrame(card, fg_color=COLORS["bg_card_alt"], corner_radius=10)
        qh_row.grid(row=11, column=0, columnspan=2, sticky="ew", padx=20, pady=(14, 14))

        self.quiet_var = ctk.BooleanVar(value=False)
        ctk.CTkSwitch(
            qh_row,
            text="Quiet Hours (IST)",
            variable=self.quiet_var,
            font=font(12, "bold"),
            text_color=COLORS["text_main"],
            progress_color=COLORS["gold"],
        ).pack(side="left", padx=14, pady=10)

        ctk.CTkLabel(qh_row, text="From:", font=font(12, "normal"), text_color=COLORS["text_muted"]).pack(side="left", padx=(8, 4))
        self.quiet_start_entry = ctk.CTkEntry(qh_row, width=74, height=30, font=font(12, "normal"), fg_color=COLORS["bg_input"], text_color=COLORS["text_main"])
        self.quiet_start_entry.pack(side="left")

        ctk.CTkLabel(qh_row, text="To:", font=font(12, "normal"), text_color=COLORS["text_muted"]).pack(side="left", padx=(10, 4))
        self.quiet_end_entry = ctk.CTkEntry(qh_row, width=74, height=30, font=font(12, "normal"), fg_color=COLORS["bg_input"], text_color=COLORS["text_main"])
        self.quiet_end_entry.pack(side="left")

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.grid(row=12, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 18))

        ctk.CTkButton(
            btn_row,
            text="Save Notification Settings",
            font=font(13, "bold"),
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"],
            corner_radius=9,
            height=38,
            width=210,
            command=self._save_notification_settings,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row,
            text="Send Test Notification",
            font=font(12, "bold"),
            fg_color=COLORS["gold"],
            hover_color=COLORS["gold_hover"],
            text_color=COLORS["text_on_gold"],
            corner_radius=9,
            height=38,
            width=185,
            command=self._send_test_notification,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row,
            text="Test Chime",
            font=font(12, "normal"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=9,
            height=38,
            width=110,
            command=self._test_chime,
        ).pack(side="left")

    def _build_integration_card(self) -> None:
        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border_strong"],
        )
        card.grid(row=3, column=0, sticky="ew", padx=4, pady=(0, 14))

        ctk.CTkLabel(
            card,
            text="Calendar & Web Companion Sync (Non-Sensitive)",
            font=font(15, "bold"),
            text_color=COLORS["text_main"],
        ).pack(anchor="w", padx=20, pady=(16, 4))

        ctk.CTkLabel(
            card,
            text=(
                "Export an .ics calendar event for OS-level reminders even when the app is closed, "
                "or sync schedule, preferred dates, checklist, and reminder flags with the web app via JSON."
            ),
            font=font(12, "normal"),
            text_color=COLORS["text_muted"],
            wraplength=790,
            justify="left",
        ).pack(anchor="w", padx=20, pady=(0, 12))

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(anchor="w", padx=20, pady=(0, 16))

        ctk.CTkButton(
            row,
            text="Export Calendar (.ics)",
            font=font(12, "bold"),
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"],
            corner_radius=8,
            height=36,
            width=180,
            command=self._export_ics,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            row,
            text="Export Config (.json)",
            font=font(12, "bold"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=8,
            height=36,
            width=165,
            command=self._export_json,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            row,
            text="Import Web Config (.json)",
            font=font(12, "bold"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=8,
            height=36,
            width=195,
            command=self._import_json,
        ).pack(side="left")

    def _build_log_card(self) -> None:
        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        card.grid(row=4, column=0, sticky="ew", padx=4, pady=(0, 14))
        card.grid_columnconfigure(0, weight=1)

        head = ctk.CTkFrame(card, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 8))

        ctk.CTkLabel(
            head,
            text="Recent Notification Log",
            font=font(14, "bold"),
            text_color=COLORS["text_main"],
        ).pack(side="left")

        ctk.CTkButton(
            head,
            text="Clear Log",
            font=font(11, "bold"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=8,
            height=28,
            width=90,
            command=self._clear_log,
        ).pack(side="right")

        self.log_container = ctk.CTkFrame(card, fg_color="transparent")
        self.log_container.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 16))
        self.log_container.grid_columnconfigure(0, weight=1)

    def _refresh_next_alert_pill(self) -> None:
        nxt = get_next_scheduled_reminder(self.db)
        if nxt.active:
            self.next_alert_pill.configure(
                text=f"  {nxt.summary} • {nxt.detail}  ",
                text_color=COLORS["info_text"],
                fg_color=COLORS["info_bg"],
            )
        else:
            self.next_alert_pill.configure(
                text=f"  {nxt.summary}  ",
                text_color=COLORS["neutral_text"],
                fg_color=COLORS["neutral_bg"],
            )

    def load_values(self) -> None:
        self.date_entry.delete(0, "end")
        self.date_entry.insert(0, self.db.get_setting("release_date", ""))

        self.time_entry.delete(0, "end")
        self.time_entry.insert(0, self.db.get_setting("release_time", "10:00"))

        self.source_entry.delete(0, "end")
        self.source_entry.insert(0, self.db.get_setting("release_source_note", ""))

        self.verified_var.set(
            bool(self.db.get_setting("release_date", "").strip())
            and self.db.get_bool("release_verified", False)
        )
        self.master_notif_var.set(self.db.get_bool("notifications_enabled", True))
        self.in_app_var.set(self.db.get_bool("in_app_alerts_enabled", True))
        self.status_notif_var.set(self.db.get_bool("notify_status_updates", True))
        self.sound_notif_var.set(self.db.get_bool("sound_alerts_enabled", True))
        self.tray_var.set(self.db.get_bool("minimize_to_tray", False))
        self.startup_var.set(is_startup_enabled())

        for key, var in self._offset_vars.items():
            var.set(self.db.get_bool(f"notify_release_{key}", True))

        self.quiet_var.set(self.db.get_bool("quiet_hours_enabled", False))
        self.quiet_start_entry.delete(0, "end")
        self.quiet_start_entry.insert(0, self.db.get_setting("quiet_hours_start", "23:00"))
        self.quiet_end_entry.delete(0, "end")
        self.quiet_end_entry.insert(0, self.db.get_setting("quiet_hours_end", "06:30"))

        self._refresh_next_alert_pill()
        self.refresh_log()

    def refresh_log(self) -> None:
        for child in self.log_container.winfo_children():
            child.destroy()

        logs = self.db.get_notification_logs(limit=12)
        if not logs:
            ctk.CTkLabel(
                self.log_container,
                text="No notifications recorded yet. Click 'Send Test Notification' to verify Windows toast alerts.",
                font=font(12, "normal"),
                text_color=COLORS["text_subtle"],
            ).grid(row=0, column=0, sticky="w", padx=6, pady=6)
            return

        for idx, row in enumerate(logs):
            item = ctk.CTkFrame(self.log_container, fg_color=COLORS["bg_card_alt"], corner_radius=8)
            item.grid(row=idx, column=0, sticky="ew", pady=(0, 6))
            item.grid_columnconfigure(0, weight=1)

            ctk.CTkLabel(
                item,
                text=f"{row['title']}  •  {row['created_at']}",
                font=font(12, "bold"),
                text_color=COLORS["text_main"],
                anchor="w",
            ).grid(row=0, column=0, sticky="w", padx=12, pady=(8, 1))

            ctk.CTkLabel(
                item,
                text=f"  {row['channel']}  ",
                font=font(10, "bold"),
                text_color=COLORS["info_text"],
                fg_color=COLORS["info_bg"],
                corner_radius=6,
                height=20,
            ).grid(row=0, column=1, sticky="e", padx=12, pady=(8, 1))

            ctk.CTkLabel(
                item,
                text=f"{row['message']}  [{row['status']}]",
                font=font(11, "normal"),
                text_color=COLORS["text_muted"],
                wraplength=710,
                justify="left",
                anchor="w",
            ).grid(row=1, column=0, columnspan=2, sticky="ew", padx=12, pady=(0, 8))

    def _save_schedule(self) -> None:
        date_s = self.date_entry.get().strip()
        time_s = self.time_entry.get().strip() or "10:00"
        note_s = self.source_entry.get().strip()
        verified = bool(self.verified_var.get())

        if date_s and not validate_date_str(date_s):
            self.on_feedback("Release Date must use YYYY-MM-DD format.", "error")
            return
        if not validate_time_str(time_s):
            self.on_feedback("Release Time must use 24-hour HH:MM format (e.g., 10:00).", "error")
            return
        if verified and not date_s:
            self.verified_var.set(False)
            self.on_feedback("Set a valid Release Date before marking it verified.", "error")
            return

        ok, msg = validate_no_sensitive_data(note_s)
        if not ok:
            self.on_feedback(msg, "error")
            return

        if date_s and parse_release_datetime(date_s, time_s) is None:
            self.on_feedback("Invalid release date/time combination.", "error")
            return

        prev_key = f"{self.db.get_setting('release_date')}|{self.db.get_setting('release_time')}"
        norm_time = time_s[:5]
        new_key = f"{date_s}|{norm_time}"
        updates = {
            "release_date": date_s,
            "release_time": norm_time,
            "release_source_note": note_s,
            "release_verified": "1" if (date_s and verified) else "0",
        }
        if prev_key != new_key:
            updates["fired_reminders_key"] = ""
            updates["fired_reminders_json"] = "[]"

        self.db.set_settings(updates)
        self._refresh_next_alert_pill()
        self.on_settings_saved()
        self.on_feedback("Target release schedule updated (IST).", "success")

    def _clear_schedule(self) -> None:
        self.date_entry.delete(0, "end")
        self.source_entry.delete(0, "end")
        self.source_entry.insert(0, DEFAULT_RELEASE_SOURCE_NOTE)
        self.verified_var.set(False)
        self.db.set_settings(
            {
                "release_date": "",
                "release_verified": "0",
                "release_source_note": DEFAULT_RELEASE_SOURCE_NOTE,
                "fired_reminders_key": "",
                "fired_reminders_json": "[]",
            }
        )
        self._refresh_next_alert_pill()
        self.on_settings_saved()
        self.on_feedback("Release date cleared. Countdown paused.", "info")

    def _save_notification_settings(self) -> None:
        q_start = self.quiet_start_entry.get().strip() or "23:00"
        q_end = self.quiet_end_entry.get().strip() or "06:30"
        if not validate_time_str(q_start) or not validate_time_str(q_end):
            self.on_feedback("Quiet hours must use 24-hour HH:MM format (e.g., 23:00).", "error")
            return

        updates: dict[str, str] = {
            "notifications_enabled": "1" if self.master_notif_var.get() else "0",
            "in_app_alerts_enabled": "1" if self.in_app_var.get() else "0",
            "notify_status_updates": "1" if self.status_notif_var.get() else "0",
            "sound_alerts_enabled": "1" if self.sound_notif_var.get() else "0",
            "minimize_to_tray": "1" if self.tray_var.get() else "0",
            "quiet_hours_enabled": "1" if self.quiet_var.get() else "0",
            "quiet_hours_start": q_start[:5],
            "quiet_hours_end": q_end[:5],
        }
        for key, var in self._offset_vars.items():
            updates[f"notify_release_{key}"] = "1" if var.get() else "0"

        self.db.set_settings(updates)
        self._refresh_next_alert_pill()
        self.on_settings_saved()
        self.on_feedback("Notification settings saved.", "success")

    def _export_ics(self) -> None:
        target = parse_release_datetime(
            self.db.get_setting("release_date", ""),
            self.db.get_setting("release_time", ""),
        )
        if target is None:
            self.on_feedback("Set a target Release Date before exporting a calendar reminder.", "warning")
            return
        alarms = [
            mins for key, _, mins in REMINDER_OFFSETS
            if self.db.get_bool(f"notify_release_{key}", True)
        ] or [1440, 60, 15, 0]
        ics_content = generate_ics_calendar(
            target,
            alarm_minutes=alarms,
            verified=self.db.get_bool("release_verified", False),
        )
        path = filedialog.asksaveasfilename(
            title="Save Calendar Reminder (.ics)",
            defaultextension=".ics",
            initialfile="ttd-march-2027-release.ics",
            filetypes=[("iCalendar file", "*.ics")],
        )
        if not path:
            return
        try:
            Path(path).write_text(ics_content, encoding="utf-8")
            self.on_feedback("Calendar reminder (.ics) saved — double-click to add to Windows/Outlook Calendar.", "success")
        except Exception as exc:
            self.on_feedback(f"Failed to save .ics file: {exc}", "error")

    def _export_json(self) -> None:
        data = export_safe_config_dict(self.db)
        path = filedialog.asksaveasfilename(
            title="Export Non-Sensitive Config (.json)",
            defaultextension=".json",
            initialfile="ttd-assistant-config.json",
            filetypes=[("JSON file", "*.json")],
        )
        if not path:
            return
        try:
            Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")
            self.on_feedback("Exported non-sensitive config JSON (no IDs, OTPs, passwords, or payments).", "success")
        except Exception as exc:
            self.on_feedback(f"Failed to export config: {exc}", "error")

    def _import_json(self) -> None:
        path = filedialog.askopenfilename(
            title="Import Non-Sensitive Web Config (.json)",
            filetypes=[("JSON file", "*.json")],
        )
        if not path:
            return
        try:
            payload = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception as exc:
            self.on_feedback(f"Could not read JSON file: {exc}", "error")
            return
        ok, msg = import_safe_config_dict(self.db, payload)
        if not ok:
            self.on_feedback(msg, "error")
            return
        self.load_values()
        self.on_settings_saved()
        self.on_feedback(msg, "success")

    def _send_test_notification(self) -> None:
        res = self.notifier.send(
            "TTD Darshan Assistant — Test Alert",
            "Desktop reminders are working! Verify official March 2027 quota times at ttdevasthanams.ap.gov.in.",
            force=True,
        )
        self.refresh_log()
        if res.sent:
            self.on_feedback("Test Windows notification sent!", "success")
        else:
            self.on_feedback(res.detail, "warning")

    def _toggle_startup(self) -> None:
        want = bool(self.startup_var.get())
        ok, msg = set_startup_enabled(want)
        if not ok:
            self.startup_var.set(not want)
            self.on_feedback(msg, "error")
            return
        self.db.set_setting("launch_on_startup", "1" if want else "0")
        self.on_feedback(msg, "success")

    def _test_chime(self) -> None:
        play_chime_async()
        self.on_feedback("Played release chime test.", "info")

    def _clear_log(self) -> None:
        if messagebox.askyesno("Clear Notification Log", "Delete all recorded notification history entries?"):
            self.db.clear_notification_logs()
            self.refresh_log()
            self.on_feedback("Notification history cleared.", "info")
