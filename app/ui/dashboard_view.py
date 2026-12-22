"""Smart Booking Command Center — TTDBOT 2.0 main dashboard."""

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
from app.services import (
    get_authorized_availability_status,
    open_official_info,
    open_official_portal,
)
from app.ui.theme import COLORS, font


class DashboardView(ctk.CTkScrollableFrame):
    """Smart Booking Command Center prioritizing countdown, portal, readiness, dates & 8-step tracker."""

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        db: Database,
        *,
        on_navigate: Callable[[str], None],
        on_enter_booking_day: Callable[[], None],
        on_status_change: Callable[[str], None],
        on_feedback: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.db = db
        self.on_navigate = on_navigate
        self.on_enter_booking_day = on_enter_booking_day
        self.on_status_change = on_status_change
        self.on_feedback = on_feedback

        self.grid_columnconfigure((0, 1), weight=1, uniform="cmd2")
        self._build_hero()
        self._build_summary_row()
        self._build_timeline_card()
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

        pills = ctk.CTkFrame(left, fg_color="transparent")
        pills.pack(anchor="w", pady=(0, 8))

        ctk.CTkLabel(
            pills,
            text=f"  {TARGET_MONTH.upper()}  ",
            font=font(10, "bold"),
            text_color=COLORS["text_on_gold"],
            fg_color=COLORS["gold"],
            corner_radius=10,
            height=22,
        ).pack(side="left", padx=(0, 8))

        self.verify_badge = ctk.CTkLabel(
            pills,
            text="  Schedule Not Set  ",
            font=font(10, "bold"),
            text_color=COLORS["neutral_text"],
            fg_color=COLORS["neutral_bg"],
            corner_radius=10,
            height=22,
        )
        self.verify_badge.pack(side="left")

        ctk.CTkLabel(
            left,
            text=BOOKING_CATEGORY,
            font=font(23, "bold"),
            text_color=COLORS["text_on_dark"],
            anchor="w",
        ).pack(anchor="w", pady=(2, 2))

        self.hero_headline = ctk.CTkLabel(
            left,
            text="Release Schedule Not Yet Confirmed",
            font=font(13, "bold"),
            text_color=COLORS["gold"],
            anchor="w",
        )
        self.hero_headline.pack(anchor="w")

        self.hero_target_label = ctk.CTkLabel(
            left,
            text="Target Release: Not set",
            font=font(12, "normal"),
            text_color=COLORS["text_on_maroon"],
            anchor="w",
        )
        self.hero_target_label.pack(anchor="w", pady=(3, 1))

        self.current_ist_label = ctk.CTkLabel(
            left,
            text="Current IST: --",
            font=font(11, "normal"),
            text_color=COLORS["text_on_maroon"],
            anchor="w",
        )
        self.current_ist_label.pack(anchor="w", pady=(0, 12))

        btns = ctk.CTkFrame(left, fg_color="transparent")
        btns.pack(anchor="w")

        ctk.CTkButton(
            btns,
            text="Open Official TTD Portal  ↗",
            font=font(12, "bold"),
            fg_color=COLORS["gold"],
            hover_color=COLORS["gold_hover"],
            text_color=COLORS["text_on_gold"],
            corner_radius=10,
            height=38,
            width=210,
            command=self._open_portal,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btns,
            text="Booking Day Mode",
            font=font(12, "bold"),
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"],
            corner_radius=10,
            height=38,
            width=148,
            command=self.on_enter_booking_day,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btns,
            text="Set Schedule",
            font=font(12, "normal"),
            fg_color=COLORS["bg_hero_tile"],
            hover_color=COLORS["nav_active"],
            text_color=COLORS["text_on_dark"],
            border_width=1,
            border_color=COLORS["border_strong"],
            corner_radius=10,
            height=38,
            width=108,
            command=lambda: self.on_navigate("reminders"),
        ).pack(side="left")

        right = ctk.CTkFrame(hero, fg_color="transparent")
        right.grid(row=0, column=1, sticky="e", padx=(0, 24), pady=22)

        tiles = ctk.CTkFrame(right, fg_color="transparent")
        tiles.pack()

        self._countdown_vars: dict[str, ctk.StringVar] = {}
        for idx, (key, caption) in enumerate(
            [("days", "DAYS"), ("hours", "HOURS"), ("minutes", "MINS"), ("seconds", "SECS")]
        ):
            tile = ctk.CTkFrame(
                tiles,
                fg_color=COLORS["bg_hero_tile"],
                corner_radius=12,
                width=72,
                height=84,
                border_width=1,
                border_color=COLORS["border_strong"],
            )
            tile.grid(row=0, column=idx, padx=4)
            tile.grid_propagate(False)
            var = ctk.StringVar(value="--")
            self._countdown_vars[key] = var
            ctk.CTkLabel(tile, textvariable=var, font=font(25, "bold"), text_color=COLORS["text_on_dark"]).place(relx=0.5, rely=0.39, anchor="center")
            ctk.CTkLabel(tile, text=caption, font=font(9, "bold"), text_color=COLORS["gold"]).place(relx=0.5, rely=0.77, anchor="center")

        self.source_note_label = ctk.CTkLabel(
            right,
            text="",
            font=font(11, "normal"),
            text_color=COLORS["text_on_maroon"],
            justify="center",
            wraplength=310,
        )
        self.source_note_label.pack(pady=(10, 0))

    def _build_summary_row(self) -> None:
        # Left: Readiness + Pilgrim summary
        left = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=14,
            border_width=1, border_color=COLORS["border"],
        )
        left.grid(row=1, column=0, sticky="nsew", padx=(4, 7), pady=(0, 14))

        top = ctk.CTkFrame(left, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(16, 4))
        ctk.CTkLabel(top, text="PREPARATION PROGRESS", font=font(10, "bold"), text_color=COLORS["text_subtle"]).pack(side="left")
        self.ready_pill = ctk.CTkLabel(top, text=" 0% ", font=font(10, "bold"), text_color=COLORS["warning_text"], fg_color=COLORS["warning_bg"], corner_radius=8, height=22)
        self.ready_pill.pack(side="right")

        self.ready_title = ctk.CTkLabel(left, text="0 / 9 Required Ready", font=font(17, "bold"), text_color=COLORS["text_main"])
        self.ready_title.pack(anchor="w", padx=18, pady=(2, 8))

        self.ready_bar = ctk.CTkProgressBar(left, progress_color=COLORS["success_bar"], fg_color=COLORS["neutral_bg"], height=10, corner_radius=5)
        self.ready_bar.pack(fill="x", padx=18, pady=(0, 8))

        self.ready_sub = ctk.CTkLabel(left, text="", font=font(12, "normal"), text_color=COLORS["text_muted"])
        self.ready_sub.pack(anchor="w", padx=18, pady=(0, 6))

        self.pilgrim_summary_lbl = ctk.CTkLabel(left, text="", font=font(12, "bold"), text_color=COLORS["gold"])
        self.pilgrim_summary_lbl.pack(anchor="w", padx=18, pady=(0, 12))

        btns = ctk.CTkFrame(left, fg_color="transparent")
        btns.pack(anchor="w", padx=18, pady=(0, 16))
        ctk.CTkButton(btns, text="Checklist →", font=font(12, "bold"), fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"], text_color=COLORS["text_on_dark"], corner_radius=8, height=32, width=116, command=lambda: self.on_navigate("checklist")).pack(side="left", padx=(0, 8))
        ctk.CTkButton(btns, text="Pilgrims →", font=font(12, "bold"), fg_color=COLORS["neutral_bg"], hover_color=COLORS["border"], text_color=COLORS["text_main"], corner_radius=8, height=32, width=112, command=lambda: self.on_navigate("pilgrims")).pack(side="left")

        # Right: Ordered Acceptable Dates
        right = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=14,
            border_width=1, border_color=COLORS["border"],
        )
        right.grid(row=1, column=1, sticky="nsew", padx=(7, 4), pady=(0, 14))

        rtop = ctk.CTkFrame(right, fg_color="transparent")
        rtop.pack(fill="x", padx=18, pady=(16, 8))
        ctk.CTkLabel(rtop, text="PREFERRED & BACKUP DATES", font=font(10, "bold"), text_color=COLORS["text_subtle"]).pack(side="left")
        ctk.CTkButton(rtop, text="Manage →", font=font(11, "bold"), fg_color=COLORS["neutral_bg"], hover_color=COLORS["border"], text_color=COLORS["text_main"], corner_radius=8, height=26, width=88, command=lambda: self.on_navigate("dates")).pack(side="right")

        self.dates_box = ctk.CTkFrame(right, fg_color="transparent")
        self.dates_box.pack(fill="x", padx=18, pady=(0, 16))

    def _build_timeline_card(self) -> None:
        card = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=14,
            border_width=1, border_color=COLORS["border"],
        )
        card.grid(row=2, column=0, columnspan=2, sticky="ew", padx=4, pady=(0, 14))
        card.grid_columnconfigure(0, weight=1)

        head = ctk.CTkFrame(card, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 8))
        ctk.CTkLabel(head, text="BOOKING PROGRESS TRACKER  (MANUAL ONLY)", font=font(10, "bold"), text_color=COLORS["text_subtle"]).pack(side="left")

        self.status_var = ctk.StringVar(value=self.db.get_setting("booking_status"))
        ctk.CTkOptionMenu(
            head,
            variable=self.status_var,
            values=BOOKING_STATUS_OPTIONS,
            font=font(11, "normal"),
            dropdown_font=font(11, "normal"),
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
            command=self._handle_status,
        ).pack(side="right")

        self.timeline_grid = ctk.CTkFrame(card, fg_color="transparent")
        self.timeline_grid.grid(row=1, column=0, sticky="ew", padx=16, pady=(2, 8))

        ref_row = ctk.CTkFrame(card, fg_color="transparent")
        ref_row.grid(row=2, column=0, sticky="ew", padx=18, pady=(2, 14))
        ref_row.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(ref_row, text="Confirmation Ref (non-sensitive):", font=font(11, "bold"), text_color=COLORS["text_muted"]).grid(row=0, column=0, padx=(0, 8))
        self.conf_ref_entry = ctk.CTkEntry(
            ref_row, placeholder_text="Optional booking label only (never paste OTP/card/Aadhaar)",
            font=font(12, "normal"), fg_color=COLORS["bg_input"], text_color=COLORS["text_main"],
            border_color=COLORS["border_strong"], height=32, corner_radius=8,
        )
        self.conf_ref_entry.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ctk.CTkButton(
            ref_row, text="Save Ref", font=font(11, "bold"), fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"], text_color=COLORS["text_main"], height=32, width=84,
            corner_radius=8, command=self._save_conf_ref,
        ).grid(row=0, column=2)

    def _build_bottom_row(self) -> None:
        avail = get_authorized_availability_status()
        notif = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=14,
            border_width=1, border_color=COLORS["border"],
        )
        notif.grid(row=3, column=0, sticky="nsew", padx=(4, 7), pady=(0, 12))
        ctk.CTkLabel(notif, text="DESKTOP NOTIFICATION STATUS", font=font(10, "bold"), text_color=COLORS["text_subtle"]).pack(anchor="w", padx=18, pady=(16, 4))
        self.notif_summary = ctk.CTkLabel(notif, text="", font=font(12, "normal"), text_color=COLORS["text_muted"], justify="left", wraplength=360)
        self.notif_summary.pack(anchor="w", padx=18, pady=(0, 12))
        ctk.CTkButton(notif, text="Configure Reminders →", font=font(12, "bold"), fg_color=COLORS["neutral_bg"], hover_color=COLORS["border"], text_color=COLORS["text_main"], corner_radius=8, height=30, command=lambda: self.on_navigate("reminders")).pack(anchor="w", padx=18, pady=(0, 16))

        av_card = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=14,
            border_width=1, border_color=COLORS["border"],
        )
        av_card.grid(row=3, column=1, sticky="nsew", padx=(7, 4), pady=(0, 12))
        ctk.CTkLabel(av_card, text="AVAILABILITY LIMITATION", font=font(10, "bold"), text_color=COLORS["info_text"]).pack(anchor="w", padx=18, pady=(16, 4))
        ctk.CTkLabel(av_card, text=avail.headline, font=font(12, "bold"), text_color=COLORS["text_main"]).pack(anchor="w", padx=18, pady=(0, 3))
        ctk.CTkLabel(av_card, text="No public API exists for live availability checks. Always verify directly on ttdevasthanams.ap.gov.in.", font=font(12, "normal"), text_color=COLORS["text_muted"], justify="left", wraplength=360).pack(anchor="w", padx=18, pady=(0, 10))
        brow = ctk.CTkFrame(av_card, fg_color="transparent")
        brow.pack(anchor="w", padx=18, pady=(0, 16))
        ctk.CTkButton(brow, text="Portal ↗", font=font(11, "bold"), fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"], text_color=COLORS["text_on_dark"], height=30, width=90, corner_radius=8, command=self._open_portal).pack(side="left", padx=(0, 8))
        ctk.CTkButton(brow, text="tirumala.org ↗", font=font(11, "bold"), fg_color=COLORS["neutral_bg"], hover_color=COLORS["border"], text_color=COLORS["text_main"], height=30, width=116, corner_radius=8, command=self._open_info).pack(side="left")

    def _render_dates(self) -> None:
        for child in self.dates_box.winfo_children():
            child.destroy()
        items = [d for d in self.db.get_date_priorities() if d.get("acceptable", True)][:4]
        if not items:
            ctk.CTkLabel(
                self.dates_box,
                text="No preferred dates added yet. Click 'Manage →' to rank March 2027 dates.",
                font=font(12, "normal"), text_color=COLORS["text_subtle"], wraplength=360, justify="left",
            ).pack(anchor="w", pady=8)
            return
        for idx, d in enumerate(items):
            row = ctk.CTkFrame(
                self.dates_box,
                fg_color=COLORS["gold_soft_bg"] if idx == 0 else COLORS["bg_card_alt"],
                corner_radius=8,
            )
            row.pack(fill="x", pady=3)
            ctk.CTkLabel(
                row, text=f"#{idx + 1} {d['kind']}", font=font(10, "bold"),
                text_color=COLORS["gold_soft_text"] if idx == 0 else COLORS["text_subtle"], width=82, anchor="w",
            ).pack(side="left", padx=(10, 6), pady=7)
            ctk.CTkLabel(
                row, text=f"{d['date']}  •  {d['slot']}",
                font=font(12, "bold" if idx == 0 else "normal"),
                text_color=COLORS["text_main"], anchor="w",
            ).pack(side="left", pady=7)

    def _render_timeline(self) -> None:
        for child in self.timeline_grid.winfo_children():
            child.destroy()
        current = self.db.get_setting("booking_status", BOOKING_STATUS_OPTIONS[0])
        active_idx = BOOKING_STATUS_OPTIONS.index(current) if current in BOOKING_STATUS_OPTIONS else 0
        for idx, (full_label, short_label) in enumerate(BOOKING_TIMELINE_STEPS):
            self.timeline_grid.grid_columnconfigure(idx % 4, weight=1, uniform="tl4")
            if idx < active_idx:
                fg, tc, bc, mark = COLORS["success_bg"], COLORS["success_text"], COLORS["success_bar"], "✓"
            elif idx == active_idx:
                fg, tc, bc, mark = COLORS["primary"], COLORS["text_on_dark"], COLORS["gold"], "●"
            else:
                fg, tc, bc, mark = COLORS["bg_card_alt"], COLORS["text_muted"], COLORS["border"], str(idx + 1)
            ctk.CTkButton(
                self.timeline_grid,
                text=f"{mark}  {short_label}",
                font=font(11, "bold"),
                fg_color=fg, hover_color=COLORS["nav_active"] if idx == active_idx else COLORS["border"],
                text_color=tc, border_width=1, border_color=bc, corner_radius=9, height=34,
                command=lambda st=full_label: self._handle_status(st),
            ).grid(row=idx // 4, column=idx % 4, sticky="ew", padx=3, pady=3)

    def _handle_status(self, status: str) -> None:
        self.on_status_change(status)
        self.status_var.set(self.db.get_setting("booking_status", BOOKING_STATUS_OPTIONS[0]))
        self._render_timeline()

    def _save_conf_ref(self) -> None:
        ok, msg = self.db.save_confirmation_ref(self.conf_ref_entry.get())
        self.on_feedback(msg, "success" if ok else "error")

    def _open_portal(self) -> None:
        ok, msg = open_official_portal()
        self.on_feedback(msg, "info" if ok else "error")

    def _open_info(self) -> None:
        ok, msg = open_official_info()
        self.on_feedback(msg, "info" if ok else "error")

    def update_countdown(self, snapshot: CountdownSnapshot | None = None) -> None:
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
            for v in self._countdown_vars.values():
                v.set("00")
        else:
            for v in self._countdown_vars.values():
                v.set("--")
        self.hero_headline.configure(text=snapshot.headline)
        self.hero_target_label.configure(text=f"Target Release: {snapshot.target_display}")
        self.current_ist_label.configure(text=f"Current IST: {now_ist().strftime('%d %b %Y, %I:%M:%S %p IST')}")

    def refresh_data(self) -> None:
        has_date = bool(self.db.get_setting("release_date", "").strip())
        verified = has_date and self.db.get_bool("release_verified", False)
        if not has_date:
            self.verify_badge.configure(text="  Schedule Not Set  ", text_color=COLORS["neutral_text"], fg_color=COLORS["neutral_bg"])
        elif verified:
            self.verify_badge.configure(text="  Officially Verified  ", text_color=COLORS["success_text"], fg_color=COLORS["success_bg"])
        else:
            self.verify_badge.configure(text="  Unverified (Alerts Held)  ", text_color=COLORS["warning_text"], fg_color=COLORS["warning_bg"])

        self.source_note_label.configure(text=self.db.get_setting("release_source_note", ""))
        self.status_var.set(self.db.get_setting("booking_status", BOOKING_STATUS_OPTIONS[0]))
        self.conf_ref_entry.delete(0, "end")
        self.conf_ref_entry.insert(0, self.db.get_setting("confirmation_ref", ""))

        comp_all, total_all, comp_req, total_req = self.db.get_checklist_progress()
        pct = (comp_req / total_req) if total_req else 0.0
        pct_i = int(round(pct * 100))
        self.ready_title.configure(text=f"{comp_req} / {total_req} Required Ready")
        self.ready_bar.set(pct)
        self.ready_sub.configure(text=f"{comp_all} of {total_all} total checklist items complete")
        self.ready_pill.configure(
            text=" READY ✓ " if pct_i == 100 else f" {pct_i}% ",
            text_color=COLORS["success_text"] if pct_i == 100 else COLORS["warning_text"],
            fg_color=COLORS["success_bg"] if pct_i == 100 else COLORS["warning_bg"],
        )

        selected = [p for p in self.db.get_pilgrims() if p.get("selected", True)]
        count_display = len(selected) if selected else int(self.db.get_preparation().get("pilgrim_count", 2))
        self.pilgrim_summary_lbl.configure(
            text=f"{len(selected)} selected in Pilgrim Manager  •  Est. base fee: ₹{count_display * 300:,}"
        )

        self._render_dates()
        self._render_timeline()

        nxt = get_next_scheduled_reminder(self.db)
        self.notif_summary.configure(text=f"{nxt.summary}\n{nxt.detail}")
        self.update_countdown()
