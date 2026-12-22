"""Dedicated distraction-free Booking Day Mode view (TTDBOT 2.0)."""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from app.config import BOOKING_TIMELINE_STEPS, TARGET_MONTH
from app.database import Database
from app.scheduler import (
    CountdownSnapshot,
    compute_countdown,
    get_next_scheduled_reminder,
    parse_release_datetime,
)
from app.services import open_official_portal
from app.ui.theme import COLORS, font


class BookingDayView(ctk.CTkScrollableFrame):
    """High-contrast, zero-clutter Booking Day command view."""

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        db: Database,
        *,
        on_exit: Callable[[], None],
        on_status_change: Callable[[str], None],
        on_feedback: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.db = db
        self.on_exit = on_exit
        self.on_status_change = on_status_change
        self.on_feedback = on_feedback

        self.grid_columnconfigure((0, 1), weight=1, uniform="bd")
        self._build_top_bar()
        self._build_big_countdown()
        self._build_panels()
        self._build_tracker()
        self.refresh_data()

    def _build_top_bar(self) -> None:
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=4, pady=(2, 10))
        ctk.CTkLabel(
            bar, text=f"BOOKING DAY MODE  •  {TARGET_MONTH.upper()}",
            font=font(15, "bold"), text_color=COLORS["gold"],
        ).pack(side="left")
        ctk.CTkButton(
            bar, text="Exit Booking Day Mode", font=font(12, "bold"),
            fg_color=COLORS["neutral_bg"], hover_color=COLORS["border"],
            text_color=COLORS["text_main"], corner_radius=8, height=34, width=180,
            command=self.on_exit,
        ).pack(side="right")

    def _build_big_countdown(self) -> None:
        hero = ctk.CTkFrame(
            self, fg_color=COLORS["bg_hero"], corner_radius=18,
            border_width=2, border_color=COLORS["gold"],
        )
        hero.grid(row=1, column=0, columnspan=2, sticky="ew", padx=4, pady=(0, 14))
        hero.grid_columnconfigure(0, weight=1)

        self.status_badge = ctk.CTkLabel(
            hero, text="  Schedule Not Set  ", font=font(11, "bold"),
            text_color=COLORS["neutral_text"], fg_color=COLORS["neutral_bg"],
            corner_radius=10, height=24,
        )
        self.status_badge.pack(pady=(20, 6))

        self.big_clock = ctk.CTkLabel(
            hero, text="-- : -- : -- : --", font=font(44, "bold"),
            text_color=COLORS["text_on_dark"],
        )
        self.big_clock.pack(pady=(0, 4))

        self.clock_sub = ctk.CTkLabel(
            hero, text="", font=font(13, "normal"), text_color=COLORS["text_on_maroon"],
        )
        self.clock_sub.pack(pady=(0, 16))

        ctk.CTkButton(
            hero, text="OPEN OFFICIAL TTD PORTAL  ↗", font=font(15, "bold"),
            fg_color=COLORS["gold"], hover_color=COLORS["gold_hover"],
            text_color=COLORS["text_on_gold"], corner_radius=12, height=48, width=320,
            command=self._open_portal,
        ).pack(pady=(0, 22))

    def _build_panels(self) -> None:
        # Left: Ordered acceptable dates
        left = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=14,
            border_width=1, border_color=COLORS["border"],
        )
        left.grid(row=2, column=0, sticky="nsew", padx=(4, 7), pady=(0, 14))
        ctk.CTkLabel(left, text="ORDERED PREFERRED & BACKUP DATES", font=font(11, "bold"), text_color=COLORS["gold"]).pack(anchor="w", padx=18, pady=(16, 8))
        self.dates_lbl = ctk.CTkLabel(left, text="", font=font(13, "normal"), text_color=COLORS["text_main"], justify="left", anchor="w")
        self.dates_lbl.pack(anchor="w", padx=18, pady=(0, 16))

        # Right: Selected pilgrims + readiness + reminder
        right = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=14,
            border_width=1, border_color=COLORS["border"],
        )
        right.grid(row=2, column=1, sticky="nsew", padx=(7, 4), pady=(0, 14))
        ctk.CTkLabel(right, text="BOOKING READINESS & PILGRIMS", font=font(11, "bold"), text_color=COLORS["gold"]).pack(anchor="w", padx=18, pady=(16, 8))
        self.summary_lbl = ctk.CTkLabel(right, text="", font=font(13, "normal"), text_color=COLORS["text_main"], justify="left", anchor="w", wraplength=380)
        self.summary_lbl.pack(anchor="w", padx=18, pady=(0, 16))

    def _build_tracker(self) -> None:
        card = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=14,
            border_width=1, border_color=COLORS["border"],
        )
        card.grid(row=3, column=0, columnspan=2, sticky="ew", padx=4, pady=(0, 14))
        card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(card, text="MANUAL BOOKING PROGRESS TRACKER", font=font(11, "bold"), text_color=COLORS["text_subtle"]).grid(row=0, column=0, sticky="w", padx=18, pady=(16, 8))
        self.tracker_grid = ctk.CTkFrame(card, fg_color="transparent")
        self.tracker_grid.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 16))

    def _open_portal(self) -> None:
        ok, msg = open_official_portal()
        self.on_feedback(msg, "info" if ok else "error")

    def update_countdown(self, snapshot: CountdownSnapshot | None = None) -> None:
        if snapshot is None:
            target = parse_release_datetime(
                self.db.get_setting("release_date", ""),
                self.db.get_setting("release_time", ""),
            )
            snapshot = compute_countdown(target)
        if snapshot.state in {"upcoming", "imminent"}:
            self.big_clock.configure(text=f"{snapshot.days:02d}d : {snapshot.hours:02d}h : {snapshot.minutes:02d}m : {snapshot.seconds:02d}s")
        elif snapshot.state == "release_window":
            self.big_clock.configure(text="RELEASE WINDOW OPEN")
        else:
            self.big_clock.configure(text="-- : -- : -- : --")
        self.clock_sub.configure(text=f"{snapshot.headline}  •  Target: {snapshot.target_display}")

    def refresh_data(self) -> None:
        has_date = bool(self.db.get_setting("release_date", "").strip())
        verified = has_date and self.db.get_bool("release_verified", False)
        if not has_date:
            self.status_badge.configure(text="  Schedule Not Set  ", text_color=COLORS["neutral_text"], fg_color=COLORS["neutral_bg"])
        elif verified:
            self.status_badge.configure(text="  Officially Verified Schedule  ", text_color=COLORS["success_text"], fg_color=COLORS["success_bg"])
        else:
            self.status_badge.configure(text="  Unverified Schedule (Confirm Officially)  ", text_color=COLORS["warning_text"], fg_color=COLORS["warning_bg"])

        dates = [d for d in self.db.get_date_priorities() if d.get("acceptable", True)]
        if dates:
            self.dates_lbl.configure(
                text="\n".join(
                    f"{i}.  {d['date']}  •  {d['slot']}  [{d['kind']}]"
                    for i, d in enumerate(dates, start=1)
                )
            )
        else:
            self.dates_lbl.configure(text="No acceptable dates configured yet.")

        pilgrims = [p for p in self.db.get_pilgrims() if p.get("selected", True)]
        comp_all, total_all, comp_req, total_req = self.db.get_checklist_progress()
        nxt = get_next_scheduled_reminder(self.db)
        p_names = ", ".join(p["name"] for p in pilgrims[:6] if p.get("name")) or "Add pilgrims in Pilgrim Manager"
        self.summary_lbl.configure(
            text=(
                f"Selected Pilgrims: {len(pilgrims)}\n"
                f"Names: {p_names}\n\n"
                f"Checklist: {comp_req} / {total_req} required ({comp_all} / {total_all} total)\n"
                f"Reminder: {nxt.summary}"
            )
        )

        for c in self.tracker_grid.winfo_children():
            c.destroy()
        cur = self.db.get_setting("booking_status", BOOKING_TIMELINE_STEPS[0][0])
        keys = [s[0] for s in BOOKING_TIMELINE_STEPS]
        active_idx = keys.index(cur) if cur in keys else 0
        for idx, (full_l, short_l) in enumerate(BOOKING_TIMELINE_STEPS):
            self.tracker_grid.grid_columnconfigure(idx % 4, weight=1, uniform="bdt")
            if idx < active_idx:
                fg, tc, bc, mk = COLORS["success_bg"], COLORS["success_text"], COLORS["success_bar"], "✓"
            elif idx == active_idx:
                fg, tc, bc, mk = COLORS["primary"], COLORS["text_on_dark"], COLORS["gold"], "●"
            else:
                fg, tc, bc, mk = COLORS["bg_card_alt"], COLORS["text_muted"], COLORS["border"], str(idx + 1)
            ctk.CTkButton(
                self.tracker_grid, text=f"{mk}  {short_l}", font=font(12, "bold"),
                fg_color=fg, text_color=tc, border_width=1, border_color=bc,
                corner_radius=10, height=40,
                command=lambda st=full_l: self._set_status(st),
            ).grid(row=idx // 4, column=idx % 4, sticky="ew", padx=4, pady=4)

        self.update_countdown()

    def _set_status(self, status: str) -> None:
        self.on_status_change(status)
        self.refresh_data()
