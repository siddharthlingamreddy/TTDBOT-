"""Dashboard view: hero countdown, booking status, readiness, and official portal CTA."""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from app.config import (
    BOOKING_CATEGORY,
    BOOKING_STATUS_OPTIONS,
    OFFICIAL_INFO_URL,
    OFFICIAL_PORTAL_URL,
    TARGET_MONTH,
)
from app.database import Database
from app.scheduler import CountdownSnapshot, compute_countdown, parse_release_datetime
from app.services import get_authorized_availability_status, open_official_info, open_official_portal
from app.ui.theme import COLORS, font


class DashboardView(ctk.CTkScrollableFrame):
    """Main modern dashboard showing countdown, readiness, status, and quick actions."""

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        db: Database,
        *,
        on_navigate: Callable[[str], None],
        on_start_booking: Callable[[], None],
        on_status_change: Callable[[str], None],
        on_feedback: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.db = db
        self.on_navigate = on_navigate
        self.on_start_booking = on_start_booking
        self.on_status_change = on_status_change
        self.on_feedback = on_feedback

        self.grid_columnconfigure((0, 1, 2), weight=1, uniform="cards")
        self._build_hero()
        self._build_metrics_row()
        self._build_availability_card()
        self._build_quick_actions_row()
        self.refresh_data()

    def _build_hero(self) -> None:
        hero = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_hero"],
            corner_radius=18,
            border_width=1,
            border_color=COLORS["gold"],
        )
        hero.grid(row=0, column=0, columnspan=3, sticky="ew", padx=4, pady=(2, 14))
        hero.grid_columnconfigure(0, weight=3)
        hero.grid_columnconfigure(1, weight=2)

        # Left column: titles, badges, action buttons
        left = ctk.CTkFrame(hero, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=24, pady=22)

        tag_row = ctk.CTkFrame(left, fg_color="transparent")
        tag_row.pack(anchor="w", pady=(0, 8))

        ctk.CTkLabel(
            tag_row,
            text=f"  {TARGET_MONTH.upper()} TARGET  ",
            font=font(11, "bold"),
            text_color=COLORS["text_on_gold"],
            fg_color=COLORS["gold"],
            corner_radius=10,
            height=24,
        ).pack(side="left", padx=(0, 8))

        self.verify_badge = ctk.CTkLabel(
            tag_row,
            text="  Unverified Reference  ",
            font=font(11, "bold"),
            text_color=COLORS["warning_text"],
            fg_color=COLORS["warning_bg"],
            corner_radius=10,
            height=24,
        )
        self.verify_badge.pack(side="left")

        ctk.CTkLabel(
            left,
            text=BOOKING_CATEGORY,
            font=font(24, "bold"),
            text_color=COLORS["text_on_dark"],
            anchor="w",
        ).pack(anchor="w", pady=(2, 4))

        self.hero_headline = ctk.CTkLabel(
            left,
            text="Countdown to Target Quota Release",
            font=font(14, "bold"),
            text_color=COLORS["gold"],
            anchor="w",
        )
        self.hero_headline.pack(anchor="w")

        self.hero_target_label = ctk.CTkLabel(
            left,
            text="Target Release: --",
            font=font(13, "normal"),
            text_color=COLORS["text_on_maroon"],
            anchor="w",
        )
        self.hero_target_label.pack(anchor="w", pady=(2, 4))

        self.hero_detail = ctk.CTkLabel(
            left,
            text="",
            font=font(12, "normal"),
            text_color=COLORS["text_on_maroon"],
            anchor="w",
            justify="left",
            wraplength=470,
        )
        self.hero_detail.pack(anchor="w", pady=(2, 16))

        btn_row = ctk.CTkFrame(left, fg_color="transparent")
        btn_row.pack(anchor="w")

        ctk.CTkButton(
            btn_row,
            text="Start Booking Mode  ↗",
            font=font(13, "bold"),
            fg_color=COLORS["gold"],
            hover_color=COLORS["gold_hover"],
            text_color=COLORS["text_on_gold"],
            corner_radius=10,
            height=40,
            width=205,
            command=self.on_start_booking,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row,
            text="⚡ Fast Copy Sheet",
            font=font(13, "bold"),
            fg_color=COLORS["bg_hero_tile"],
            hover_color=COLORS["nav_active"],
            text_color=COLORS["text_on_dark"],
            border_width=1,
            border_color=COLORS["gold"],
            corner_radius=10,
            height=40,
            width=155,
            command=lambda: self.on_navigate("fast_sheet"),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btn_row,
            text="Edit Schedule",
            font=font(13, "normal"),
            fg_color=COLORS["bg_hero_tile"],
            hover_color=COLORS["nav_active"],
            text_color=COLORS["text_on_dark"],
            border_width=1,
            border_color=COLORS["nav_active"],
            corner_radius=10,
            height=40,
            width=118,
            command=lambda: self.on_navigate("reminders"),
        ).pack(side="left")

        # Right column: 4 countdown tiles
        right = ctk.CTkFrame(hero, fg_color="transparent")
        right.grid(row=0, column=1, sticky="e", padx=(0, 24), pady=22)

        tiles_frame = ctk.CTkFrame(right, fg_color="transparent")
        tiles_frame.pack()

        self._countdown_vars: dict[str, ctk.StringVar] = {}
        for idx, (key, caption) in enumerate(
            [("days", "DAYS"), ("hours", "HOURS"), ("minutes", "MINS"), ("seconds", "SECS")]
        ):
            tile = ctk.CTkFrame(
                tiles_frame,
                fg_color=COLORS["bg_hero_tile"],
                corner_radius=12,
                width=74,
                height=86,
                border_width=1,
                border_color=COLORS["nav_active"],
            )
            tile.grid(row=0, column=idx, padx=5)
            tile.grid_propagate(False)

            var = ctk.StringVar(value="--")
            self._countdown_vars[key] = var

            ctk.CTkLabel(
                tile,
                textvariable=var,
                font=font(26, "bold"),
                text_color=COLORS["text_on_dark"],
            ).place(relx=0.5, rely=0.39, anchor="center")

            ctk.CTkLabel(
                tile,
                text=caption,
                font=font(10, "bold"),
                text_color=COLORS["gold"],
            ).place(relx=0.5, rely=0.76, anchor="center")

        self.source_note_label = ctk.CTkLabel(
            right,
            text="",
            font=font(11, "normal"),
            text_color=COLORS["text_on_maroon"],
            justify="center",
            wraplength=320,
        )
        self.source_note_label.pack(pady=(12, 0))

    def _build_metrics_row(self) -> None:
        # Card 1: Booking Status
        status_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        status_card.grid(row=1, column=0, sticky="nsew", padx=(4, 7), pady=(0, 14))

        ctk.CTkLabel(
            status_card,
            text="MY BOOKING STATUS",
            font=font(11, "bold"),
            text_color=COLORS["text_subtle"],
        ).pack(anchor="w", padx=18, pady=(16, 4))

        ctk.CTkLabel(
            status_card,
            text="Personal Progress Tracker",
            font=font(14, "bold"),
            text_color=COLORS["text_main"],
        ).pack(anchor="w", padx=18, pady=(0, 10))

        self.status_var = ctk.StringVar(value=self.db.get_setting("booking_status"))
        self.status_menu = ctk.CTkOptionMenu(
            status_card,
            variable=self.status_var,
            values=BOOKING_STATUS_OPTIONS,
            font=font(12, "normal"),
            dropdown_font=font(12, "normal"),
            fg_color=COLORS["bg_card_alt"],
            button_color=COLORS["primary"],
            button_hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_main"],
            dropdown_fg_color=COLORS["bg_card"],
            dropdown_text_color=COLORS["text_main"],
            dropdown_hover_color=COLORS["neutral_bg"],
            corner_radius=8,
            height=34,
            command=self._handle_status_selected,
        )
        self.status_menu.pack(fill="x", padx=18, pady=(0, 8))

        ctk.CTkLabel(
            status_card,
            text="Manual status only — never assumes portal booking state.",
            font=font(11, "normal"),
            text_color=COLORS["text_muted"],
            wraplength=240,
            justify="left",
        ).pack(anchor="w", padx=18, pady=(0, 16))

        # Card 2: Checklist Readiness
        chk_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        chk_card.grid(row=1, column=1, sticky="nsew", padx=7, pady=(0, 14))

        ctk.CTkLabel(
            chk_card,
            text="BOOKING READINESS",
            font=font(11, "bold"),
            text_color=COLORS["text_subtle"],
        ).pack(anchor="w", padx=18, pady=(16, 4))

        self.readiness_value = ctk.CTkLabel(
            chk_card,
            text="0 / 9 Required Ready",
            font=font(16, "bold"),
            text_color=COLORS["text_main"],
        )
        self.readiness_value.pack(anchor="w", padx=18, pady=(0, 10))

        self.readiness_bar = ctk.CTkProgressBar(
            chk_card,
            progress_color=COLORS["success_bar"],
            fg_color=COLORS["neutral_bg"],
            height=10,
            corner_radius=5,
        )
        self.readiness_bar.pack(fill="x", padx=18, pady=(0, 8))

        self.readiness_sub = ctk.CTkLabel(
            chk_card,
            text="",
            font=font(11, "normal"),
            text_color=COLORS["text_muted"],
        )
        self.readiness_sub.pack(anchor="w", padx=18, pady=(0, 10))

        ctk.CTkButton(
            chk_card,
            text="Open Checklist →",
            font=font(12, "bold"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=8,
            height=30,
            command=lambda: self.on_navigate("checklist"),
        ).pack(anchor="w", padx=18, pady=(0, 14))

        # Card 3: Pilgrim Summary
        prep_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        prep_card.grid(row=1, column=2, sticky="nsew", padx=(7, 4), pady=(0, 14))

        ctk.CTkLabel(
            prep_card,
            text="TRIP PREPARATION",
            font=font(11, "bold"),
            text_color=COLORS["text_subtle"],
        ).pack(anchor="w", padx=18, pady=(16, 4))

        self.prep_headline = ctk.CTkLabel(
            prep_card,
            text="2 Pilgrims • ₹600 Est.",
            font=font(16, "bold"),
            text_color=COLORS["text_main"],
        )
        self.prep_headline.pack(anchor="w", padx=18, pady=(0, 6))

        self.prep_summary = ctk.CTkLabel(
            prep_card,
            text="",
            font=font(12, "normal"),
            text_color=COLORS["text_muted"],
            justify="left",
            wraplength=240,
        )
        self.prep_summary.pack(anchor="w", padx=18, pady=(0, 10))

        ctk.CTkButton(
            prep_card,
            text="Edit Preferences →",
            font=font(12, "bold"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=8,
            height=30,
            command=lambda: self.on_navigate("preparation"),
        ).pack(anchor="w", padx=18, pady=(0, 14))

    def _build_availability_card(self) -> None:
        avail = get_authorized_availability_status()
        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border_strong"],
        )
        card.grid(row=2, column=0, columnspan=3, sticky="ew", padx=4, pady=(0, 14))
        card.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(card, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 6))

        ctk.CTkLabel(
            header,
            text=f"  {avail.badge_text.upper()}  ",
            font=font(10, "bold"),
            text_color=COLORS["info_text"],
            fg_color=COLORS["info_bg"],
            corner_radius=8,
            height=22,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkLabel(
            header,
            text=avail.headline,
            font=font(14, "bold"),
            text_color=COLORS["text_main"],
        ).pack(side="left")

        ctk.CTkLabel(
            card,
            text=avail.detail,
            font=font(12, "normal"),
            text_color=COLORS["text_muted"],
            justify="left",
            wraplength=790,
            anchor="w",
        ).grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 12))

        link_row = ctk.CTkFrame(card, fg_color="transparent")
        link_row.grid(row=2, column=0, sticky="w", padx=20, pady=(0, 16))

        ctk.CTkButton(
            link_row,
            text=f"Check Booking Portal ({OFFICIAL_PORTAL_URL})",
            font=font(12, "bold"),
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"],
            corner_radius=8,
            height=34,
            command=self._open_portal,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            link_row,
            text=f"Official Notices ({OFFICIAL_INFO_URL})",
            font=font(12, "normal"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=8,
            height=34,
            command=self._open_info,
        ).pack(side="left")

    def _build_quick_actions_row(self) -> None:
        wrapper = ctk.CTkFrame(self, fg_color="transparent")
        wrapper.grid(row=3, column=0, columnspan=3, sticky="ew", padx=4, pady=(0, 10))
        wrapper.grid_columnconfigure((0, 1), weight=1, uniform="bottom")

        # Left: Notification status card
        notif_card = ctk.CTkFrame(
            wrapper,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        notif_card.grid(row=0, column=0, sticky="nsew", padx=(0, 7))

        ctk.CTkLabel(
            notif_card,
            text="Desktop Reminders",
            font=font(14, "bold"),
            text_color=COLORS["text_main"],
        ).pack(anchor="w", padx=18, pady=(16, 4))

        self.notif_summary = ctk.CTkLabel(
            notif_card,
            text="",
            font=font(12, "normal"),
            text_color=COLORS["text_muted"],
            justify="left",
            wraplength=360,
        )
        self.notif_summary.pack(anchor="w", padx=18, pady=(0, 12))

        ctk.CTkButton(
            notif_card,
            text="Configure Reminders →",
            font=font(12, "bold"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=8,
            height=32,
            command=lambda: self.on_navigate("reminders"),
        ).pack(anchor="w", padx=18, pady=(0, 16))

        # Right: Safety & Manual Flow card
        safety_card = ctk.CTkFrame(
            wrapper,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        safety_card.grid(row=0, column=1, sticky="nsew", padx=(7, 0))

        ctk.CTkLabel(
            safety_card,
            text="Safe, Manual-First Booking",
            font=font(14, "bold"),
            text_color=COLORS["text_main"],
        ).pack(anchor="w", padx=18, pady=(16, 4))

        ctk.CTkLabel(
            safety_card,
            text=(
                "• No automated submission, scraping, or queue/CAPTCHA bypass.\n"
                "• Identity verification, OTP & payment stay 100% with you.\n"
                "• Zero passwords, OTPs, Aadhaar numbers, or cards saved locally."
            ),
            font=font(12, "normal"),
            text_color=COLORS["text_muted"],
            justify="left",
        ).pack(anchor="w", padx=18, pady=(0, 12))

        ctk.CTkButton(
            safety_card,
            text="Review Privacy & Rules →",
            font=font(12, "bold"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=8,
            height=32,
            command=lambda: self.on_navigate("about"),
        ).pack(anchor="w", padx=18, pady=(0, 16))

    def _open_portal(self) -> None:
        ok, msg = open_official_portal()
        self.on_feedback(msg, "info" if ok else "error")

    def _open_info(self) -> None:
        ok, msg = open_official_info()
        self.on_feedback(msg, "info" if ok else "error")

    def _handle_status_selected(self, new_status: str) -> None:
        self.on_status_change(new_status)

    def update_countdown(self, snapshot: CountdownSnapshot | None = None) -> None:
        """Update only the live countdown widgets (called every second)."""
        if snapshot is None:
            target = parse_release_datetime(
                self.db.get_setting("release_date", ""),
                self.db.get_setting("release_time", ""),
            )
            snapshot = compute_countdown(target)

        if snapshot.state in {"upcoming", "imminent"}:
            self._countdown_vars["days"].set(f"{snapshot.days:02d}")
            self._countdown_vars["hours"].set(f"{snapshot.hours:02d}")
            self._countdown_vars["minutes"].set(f"{snapshot.minutes:02d}")
            self._countdown_vars["seconds"].set(f"{snapshot.seconds:02d}")
        elif snapshot.state == "release_window":
            self._countdown_vars["days"].set("00")
            self._countdown_vars["hours"].set("00")
            self._countdown_vars["minutes"].set("00")
            self._countdown_vars["seconds"].set("00")
        else:
            for var in self._countdown_vars.values():
                var.set("--")

        self.hero_headline.configure(text=snapshot.headline)
        self.hero_target_label.configure(text=f"Target Release: {snapshot.target_display}")
        self.hero_detail.configure(text=snapshot.detail)

    def refresh_data(self) -> None:
        """Refresh all database-backed dashboard cards."""
        verified = self.db.get_bool("release_verified", False)
        if verified:
            self.verify_badge.configure(
                text="  User-Verified Official Date  ",
                text_color=COLORS["success_text"],
                fg_color=COLORS["success_bg"],
            )
        else:
            self.verify_badge.configure(
                text="  Unverified Reference  ",
                text_color=COLORS["warning_text"],
                fg_color=COLORS["warning_bg"],
            )

        self.source_note_label.configure(
            text=self.db.get_setting("release_source_note", "")
        )

        self.status_var.set(self.db.get_setting("booking_status", BOOKING_STATUS_OPTIONS[0]))

        comp_all, total_all, comp_req, total_req = self.db.get_checklist_progress()
        pct = (comp_req / total_req) if total_req else 0.0
        self.readiness_value.configure(text=f"{comp_req} / {total_req} Required Ready")
        self.readiness_bar.set(pct)
        self.readiness_sub.configure(
            text=f"{comp_all} of {total_all} total checklist items complete ({int(pct * 100)}% required)"
        )

        prep = self.db.get_preparation()
        count = int(prep.get("pilgrim_count", 1))
        est_cost = count * 300
        self.prep_headline.configure(text=f"{count} Pilgrim{'s' if count != 1 else ''} • ₹{est_cost:,} Est.")
        dates = f"{prep.get('preferred_date_start', '—')} to {prep.get('preferred_date_end', '—')}"
        slot = prep.get("time_slot", "Any")
        travel = prep.get("travel_mode", "Undecided")
        self.prep_summary.configure(
            text=f"Dates: {dates}\nSlot: {slot}\nTravel: {travel} • Base fee only"
        )

        notif_on = self.db.get_bool("notifications_enabled", True)
        quiet_on = self.db.get_bool("quiet_hours_enabled", False)
        enabled_offsets = [
            label
            for key, label in [
                ("24h", "24h"),
                ("6h", "6h"),
                ("1h", "1h"),
                ("15m", "15m"),
                ("5m", "5m"),
                ("0m", "release"),
            ]
            if self.db.get_bool(f"notify_release_{key}", True)
        ]
        if notif_on:
            offsets_text = ", ".join(enabled_offsets) if enabled_offsets else "None selected"
            quiet_text = (
                f"Quiet hours: {self.db.get_setting('quiet_hours_start')}–{self.db.get_setting('quiet_hours_end')} IST"
                if quiet_on
                else "Quiet hours: Off"
            )
            self.notif_summary.configure(
                text=f"Enabled (Windows toast + in-app)\nAlerts: {offsets_text}\n{quiet_text}"
            )
        else:
            self.notif_summary.configure(
                text="Desktop notifications are currently paused.\nEnable them in Reminders to get release alerts."
            )

        self.update_countdown()
