"""Redesigned Dashboard view prioritizing countdown, portal, readiness, preferred dates, and status timeline."""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from app.config import (
    BOOKING_CATEGORY,
    BOOKING_STATUS_OPTIONS,
    BOOKING_TIMELINE_STEPS,
    OFFICIAL_INFO_URL,
    OFFICIAL_PORTAL_URL,
    TARGET_MONTH,
)
from app.database import Database
from app.scheduler import (
    CountdownSnapshot,
    compute_countdown,
    get_next_scheduled_reminder,
    now_ist,
    parse_release_datetime,
)
from app.services import get_authorized_availability_status, open_official_info, open_official_portal
from app.ui.theme import COLORS, font


class DashboardView(ctk.CTkScrollableFrame):
    """Main dashboard prioritizing IST countdown, official portal, readiness, dates, and timeline."""

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        db: Database,
        *,
        on_navigate: Callable[[str], None],
        on_status_change: Callable[[str], None],
        on_feedback: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.db = db
        self.on_navigate = on_navigate
        self.on_status_change = on_status_change
        self.on_feedback = on_feedback

        self.grid_columnconfigure((0, 1), weight=1, uniform="dash2")
        self._build_hero()
        self._build_readiness_and_dates_row()
        self._build_status_timeline_card()
        self._build_availability_card()
        self._build_bottom_row()
        self.refresh_data()

    def _build_hero(self) -> None:
        hero = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_hero"],
            corner_radius=18,
            border_width=1,
            border_color=COLORS["gold"],
        )
        hero.grid(row=0, column=0, columnspan=2, sticky="ew", padx=4, pady=(2, 14))
        hero.grid_columnconfigure(0, weight=3)
        hero.grid_columnconfigure(1, weight=2)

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
        self.hero_target_label.pack(anchor="w", pady=(2, 2))

        self.current_ist_label = ctk.CTkLabel(
            left,
            text="Current Time: --",
            font=font(11, "normal"),
            text_color=COLORS["text_on_maroon"],
            anchor="w",
        )
        self.current_ist_label.pack(anchor="w", pady=(0, 4))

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
            text="Open Official TTD Portal  ↗",
            font=font(13, "bold"),
            fg_color=COLORS["gold"],
            hover_color=COLORS["gold_hover"],
            text_color=COLORS["text_on_gold"],
            corner_radius=10,
            height=40,
            width=224,
            command=self._open_portal,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row,
            text="Edit Schedule",
            font=font(13, "bold"),
            fg_color=COLORS["bg_hero_tile"],
            hover_color=COLORS["nav_active"],
            text_color=COLORS["text_on_dark"],
            border_width=1,
            border_color=COLORS["gold"],
            corner_radius=10,
            height=40,
            width=128,
            command=lambda: self.on_navigate("reminders"),
        ).pack(side="left")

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

    def _build_readiness_and_dates_row(self) -> None:
        # Left: Booking Readiness
        chk_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        chk_card.grid(row=1, column=0, sticky="nsew", padx=(4, 7), pady=(0, 14))

        chk_top = ctk.CTkFrame(chk_card, fg_color="transparent")
        chk_top.pack(fill="x", padx=18, pady=(16, 4))

        ctk.CTkLabel(
            chk_top,
            text="BOOKING READINESS",
            font=font(11, "bold"),
            text_color=COLORS["text_subtle"],
        ).pack(side="left")

        self.readiness_pill = ctk.CTkLabel(
            chk_top,
            text="  0%  ",
            font=font(11, "bold"),
            text_color=COLORS["warning_text"],
            fg_color=COLORS["warning_bg"],
            corner_radius=8,
            height=22,
        )
        self.readiness_pill.pack(side="right")

        self.readiness_value = ctk.CTkLabel(
            chk_card,
            text="0 / 9 Required Ready",
            font=font(18, "bold"),
            text_color=COLORS["text_main"],
        )
        self.readiness_value.pack(anchor="w", padx=18, pady=(2, 8))

        self.readiness_bar = ctk.CTkProgressBar(
            chk_card,
            progress_color=COLORS["success_bar"],
            fg_color=COLORS["neutral_bg"],
            height=12,
            corner_radius=6,
        )
        self.readiness_bar.pack(fill="x", padx=18, pady=(0, 8))

        self.readiness_sub = ctk.CTkLabel(
            chk_card,
            text="",
            font=font(12, "normal"),
            text_color=COLORS["text_muted"],
        )
        self.readiness_sub.pack(anchor="w", padx=18, pady=(0, 10))

        self.prep_mini_label = ctk.CTkLabel(
            chk_card,
            text="",
            font=font(12, "bold"),
            text_color=COLORS["primary"],
        )
        self.prep_mini_label.pack(anchor="w", padx=18, pady=(0, 12))

        chk_btns = ctk.CTkFrame(chk_card, fg_color="transparent")
        chk_btns.pack(anchor="w", padx=18, pady=(0, 16))

        ctk.CTkButton(
            chk_btns,
            text="Open Checklist →",
            font=font(12, "bold"),
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"],
            corner_radius=8,
            height=32,
            command=lambda: self.on_navigate("checklist"),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            chk_btns,
            text="Pilgrim Sheet →",
            font=font(12, "bold"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=8,
            height=32,
            command=lambda: self.on_navigate("pilgrim_sheet"),
        ).pack(side="left")

        # Right: Preferred March 2027 Dates
        dates_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        dates_card.grid(row=1, column=1, sticky="nsew", padx=(7, 4), pady=(0, 14))

        dates_top = ctk.CTkFrame(dates_card, fg_color="transparent")
        dates_top.pack(fill="x", padx=18, pady=(16, 6))

        ctk.CTkLabel(
            dates_top,
            text="PREFERRED MARCH 2027 DATES",
            font=font(11, "bold"),
            text_color=COLORS["text_subtle"],
        ).pack(side="left")

        ctk.CTkButton(
            dates_top,
            text="Edit Dates →",
            font=font(11, "bold"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=8,
            height=26,
            width=96,
            command=lambda: self.on_navigate("preparation"),
        ).pack(side="right")

        self.dates_list_frame = ctk.CTkFrame(dates_card, fg_color="transparent")
        self.dates_list_frame.pack(fill="x", padx=18, pady=(2, 16))
        self.dates_list_frame.grid_columnconfigure(1, weight=1)

    def _build_status_timeline_card(self) -> None:
        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        card.grid(row=2, column=0, columnspan=2, sticky="ew", padx=4, pady=(0, 14))
        card.grid_columnconfigure(0, weight=1)

        head = ctk.CTkFrame(card, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 8))

        ctk.CTkLabel(
            head,
            text="BOOKING STATUS TIMELINE  (MANUAL UPDATES ONLY)",
            font=font(11, "bold"),
            text_color=COLORS["text_subtle"],
        ).pack(side="left")

        self.status_var = ctk.StringVar(value=self.db.get_setting("booking_status"))
        self.status_menu = ctk.CTkOptionMenu(
            head,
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
            height=30,
            width=235,
            command=self._handle_status_selected,
        )
        self.status_menu.pack(side="right")

        self.timeline_frame = ctk.CTkFrame(card, fg_color="transparent")
        self.timeline_frame.grid(row=1, column=0, sticky="ew", padx=18, pady=(4, 8))

        self.timeline_history_label = ctk.CTkLabel(
            card,
            text="",
            font=font(11, "normal"),
            text_color=COLORS["text_muted"],
            anchor="w",
            justify="left",
            wraplength=790,
        )
        self.timeline_history_label.grid(row=2, column=0, sticky="ew", padx=20, pady=(2, 16))

    def _build_availability_card(self) -> None:
        avail = get_authorized_availability_status()
        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border_strong"],
        )
        card.grid(row=3, column=0, columnspan=2, sticky="ew", padx=4, pady=(0, 14))
        card.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(card, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(14, 4))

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
        ).grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 10))

        link_row = ctk.CTkFrame(card, fg_color="transparent")
        link_row.grid(row=2, column=0, sticky="w", padx=20, pady=(0, 14))

        ctk.CTkButton(
            link_row,
            text=f"Check Booking Portal ({OFFICIAL_PORTAL_URL})",
            font=font(12, "bold"),
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"],
            corner_radius=8,
            height=32,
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
            height=32,
            command=self._open_info,
        ).pack(side="left")

    def _build_bottom_row(self) -> None:
        notif_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        notif_card.grid(row=4, column=0, sticky="nsew", padx=(4, 7), pady=(0, 10))

        ctk.CTkLabel(
            notif_card,
            text="Next Desktop Reminder",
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
            text="Manage Reminders & .ics Sync →",
            font=font(12, "bold"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=8,
            height=32,
            command=lambda: self.on_navigate("reminders"),
        ).pack(anchor="w", padx=18, pady=(0, 16))

        safety_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        safety_card.grid(row=4, column=1, sticky="nsew", padx=(7, 4), pady=(0, 10))

        ctk.CTkLabel(
            safety_card,
            text="Safe, Manual-First Flow",
            font=font(14, "bold"),
            text_color=COLORS["text_main"],
        ).pack(anchor="w", padx=18, pady=(16, 4))

        ctk.CTkLabel(
            safety_card,
            text=(
                "• Focused exclusively on March 2027 ₹300 Special Entry Darshan.\n"
                "• No Aadhaar, passport, OTP, password, or payment data collected.\n"
                "• No automated submission, scraping, or queue/CAPTCHA bypass."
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

    def _render_preferred_dates(self) -> None:
        for child in self.dates_list_frame.winfo_children():
            child.destroy()

        labels = ["#1 Primary", "#2 Backup", "#3 Backup", "#4 Backup"]
        ranked = self.db.get_ranked_dates()
        for idx, item in enumerate(ranked):
            date_s = item.get("date", "") or "Not set"
            slot_s = item.get("slot", "Any Available Slot")
            row_f = ctk.CTkFrame(
                self.dates_list_frame,
                fg_color=COLORS["gold_soft_bg"] if idx == 0 else COLORS["bg_card_alt"],
                corner_radius=8,
            )
            row_f.grid(row=idx, column=0, columnspan=2, sticky="ew", pady=3)
            ctk.CTkLabel(
                row_f,
                text=labels[idx],
                font=font(11, "bold"),
                text_color=COLORS["gold_soft_text"] if idx == 0 else COLORS["text_subtle"],
                width=82,
                anchor="w",
            ).pack(side="left", padx=(10, 6), pady=7)
            ctk.CTkLabel(
                row_f,
                text=f"{date_s}  •  {slot_s}",
                font=font(12, "bold" if idx == 0 else "normal"),
                text_color=COLORS["text_main"],
                anchor="w",
            ).pack(side="left", padx=(0, 10), pady=7)

    def _render_timeline(self) -> None:
        for child in self.timeline_frame.winfo_children():
            child.destroy()

        current_status = self.db.get_setting("booking_status", BOOKING_STATUS_OPTIONS[0])
        is_retrying = current_status == "Slot Unavailable / Retrying"
        step_keys = [s[0] for s in BOOKING_TIMELINE_STEPS]
        active_idx = step_keys.index(current_status) if current_status in step_keys else -1

        for idx, (full_status, short_label) in enumerate(BOOKING_TIMELINE_STEPS):
            self.timeline_frame.grid_columnconfigure(idx, weight=1, uniform="tl")
            if is_retrying:
                fg = COLORS["bg_card_alt"]
                tc = COLORS["text_muted"]
                bc = COLORS["warning_text"] if idx == 0 else COLORS["border"]
                mark = "○"
            elif idx < active_idx:
                fg = COLORS["success_bg"]
                tc = COLORS["success_text"]
                bc = COLORS["success_bar"]
                mark = "✓"
            elif idx == active_idx:
                fg = COLORS["primary"]
                tc = COLORS["text_on_dark"]
                bc = COLORS["gold"]
                mark = "●"
            else:
                fg = COLORS["bg_card_alt"]
                tc = COLORS["text_muted"]
                bc = COLORS["border"]
                mark = str(idx + 1)

            btn = ctk.CTkButton(
                self.timeline_frame,
                text=f"{mark}  {short_label}",
                font=font(12, "bold"),
                fg_color=fg,
                hover_color=COLORS["nav_active"] if idx == active_idx else COLORS["border"],
                text_color=tc,
                border_width=1,
                border_color=bc,
                corner_radius=10,
                height=38,
                command=lambda st=full_status: self._handle_status_selected(st),
            )
            btn.grid(row=0, column=idx, sticky="ew", padx=3)

        history = self.db.get_status_history(limit=3)
        if is_retrying:
            prefix = "Current: Slot Unavailable / Retrying (select a step above to resume).  "
        else:
            prefix = f"Current: {current_status}.  "
        if history:
            recent = "  •  ".join(f"{h['status']} ({h['timestamp']})" for h in history)
            self.timeline_history_label.configure(text=prefix + "Recent: " + recent)
        else:
            self.timeline_history_label.configure(
                text=prefix + "Click any step above or use the dropdown to log your manual progress."
            )

    def _open_portal(self) -> None:
        ok, msg = open_official_portal()
        self.on_feedback(msg, "info" if ok else "error")

    def _open_info(self) -> None:
        ok, msg = open_official_info()
        self.on_feedback(msg, "info" if ok else "error")

    def _handle_status_selected(self, new_status: str) -> None:
        self.on_status_change(new_status)
        self.status_var.set(self.db.get_setting("booking_status", BOOKING_STATUS_OPTIONS[0]))
        self._render_timeline()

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
            for var in self._countdown_vars.values():
                var.set("00")
        else:
            for var in self._countdown_vars.values():
                var.set("--")

        self.hero_headline.configure(text=snapshot.headline)
        self.hero_target_label.configure(text=f"Target Release: {snapshot.target_display}")
        self.current_ist_label.configure(
            text=f"Current IST: {now_ist().strftime('%d %b %Y, %I:%M:%S %p IST')}"
        )
        self.hero_detail.configure(text=snapshot.detail)

    def refresh_data(self) -> None:
        """Refresh all database-backed dashboard widgets."""
        has_date = bool(self.db.get_setting("release_date", "").strip())
        verified = has_date and self.db.get_bool("release_verified", False)
        if not has_date:
            self.verify_badge.configure(
                text="  Schedule Not Set  ",
                text_color=COLORS["neutral_text"],
                fg_color=COLORS["neutral_bg"],
            )
        elif verified:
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

        self.source_note_label.configure(text=self.db.get_setting("release_source_note", ""))
        self.status_var.set(self.db.get_setting("booking_status", BOOKING_STATUS_OPTIONS[0]))

        comp_all, total_all, comp_req, total_req = self.db.get_checklist_progress()
        pct = (comp_req / total_req) if total_req else 0.0
        pct_int = int(round(pct * 100))
        self.readiness_value.configure(text=f"{comp_req} / {total_req} Required Ready")
        self.readiness_bar.set(pct)
        self.readiness_sub.configure(
            text=f"{comp_all} of {total_all} total items checked • {total_req - comp_req} required remaining"
        )
        if pct_int == 100:
            self.readiness_pill.configure(
                text="  READY ✓  ",
                text_color=COLORS["success_text"],
                fg_color=COLORS["success_bg"],
            )
        else:
            self.readiness_pill.configure(
                text=f"  {pct_int}%  ",
                text_color=COLORS["warning_text"],
                fg_color=COLORS["warning_bg"],
            )

        prep = self.db.get_preparation()
        count = int(prep.get("pilgrim_count", 2))
        self.prep_mini_label.configure(
            text=f"Group Plan: {count} Pilgrim{'s' if count != 1 else ''} • ₹{count * 300:,} est. base fee • {prep.get('travel_mode', 'Undecided')}"
        )

        self._render_preferred_dates()
        self._render_timeline()

        nxt = get_next_scheduled_reminder(self.db)
        self.notif_summary.configure(text=f"{nxt.summary}\n{nxt.detail}")

        self.update_countdown()
