"""Booking preparation view for non-sensitive pilgrim count and travel preferences."""

from __future__ import annotations

from datetime import datetime
from typing import Callable

import customtkinter as ctk

from app.config import (
    ACCOMMODATION_OPTIONS,
    TARGET_MONTH,
    TARGET_MONTH_END,
    TARGET_MONTH_START,
    TIME_SLOT_OPTIONS,
    TRAVEL_MODE_OPTIONS,
)
from app.database import Database
from app.scheduler import validate_date_str
from app.ui.theme import COLORS, font


class PreparationView(ctk.CTkScrollableFrame):
    """Stores pilgrim count and travel preferences locally (no sensitive IDs)."""

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        db: Database,
        *,
        on_saved: Callable[[], None],
        on_feedback: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.db = db
        self.on_saved = on_saved
        self.on_feedback = on_feedback

        self.grid_columnconfigure(0, weight=1)
        self._build_header()
        self._build_privacy_banner()
        self._build_form()
        self._build_ranked_dates_card()
        self.load_values()

    def _build_header(self) -> None:
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=4, pady=(2, 8))

        ctk.CTkLabel(
            head,
            text=f"Booking Preparation — {TARGET_MONTH}",
            font=font(22, "bold"),
            text_color=COLORS["text_main"],
        ).pack(anchor="w")

        ctk.CTkLabel(
            head,
            text="Plan your group size, preferred March 2027 dates, darshan slot, and travel details in advance.",
            font=font(13, "normal"),
            text_color=COLORS["text_muted"],
        ).pack(anchor="w", pady=(2, 0))

    def _build_privacy_banner(self) -> None:
        banner = ctk.CTkFrame(
            self,
            fg_color=COLORS["gold_soft_bg"],
            corner_radius=12,
            border_width=1,
            border_color=COLORS["gold"],
        )
        banner.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 14))

        ctk.CTkLabel(
            banner,
            text=(
                "🔒 Privacy safeguard: Do NOT enter Aadhaar numbers, passport numbers, passwords, "
                "OTPs, or payment card details here. Keep official photo IDs offline and type them "
                "directly on ttdevasthanams.ap.gov.in only."
            ),
            font=font(12, "normal"),
            text_color=COLORS["gold_soft_text"],
            justify="left",
            wraplength=780,
            anchor="w",
        ).pack(fill="x", padx=16, pady=12)

    def _build_form(self) -> None:
        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        card.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 14))
        card.grid_columnconfigure((0, 1), weight=1, uniform="form")

        # Pilgrim count row (full width)
        ctk.CTkLabel(
            card,
            text="Number of Pilgrims (₹300 Special Entry Darshan)",
            font=font(13, "bold"),
            text_color=COLORS["text_main"],
        ).grid(row=0, column=0, sticky="w", padx=20, pady=(20, 6))

        self.cost_badge = ctk.CTkLabel(
            card,
            text="Estimated Base Ticket Fee: ₹600",
            font=font(12, "bold"),
            text_color=COLORS["success_text"],
            fg_color=COLORS["success_bg"],
            corner_radius=8,
            height=26,
        )
        self.cost_badge.grid(row=0, column=1, sticky="e", padx=20, pady=(20, 6))

        self.pilgrim_var = ctk.StringVar(value="2")
        self.pilgrim_selector = ctk.CTkSegmentedButton(
            card,
            values=["1", "2", "3", "4", "5", "6"],
            variable=self.pilgrim_var,
            font=font(13, "bold"),
            selected_color=("#E8CFA0", "#8A282E"),
            selected_hover_color=("#DEC084", "#A4333B"),
            unselected_color=COLORS["neutral_bg"],
            unselected_hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            height=38,
            command=self._update_cost_badge,
        )
        self.pilgrim_selector.grid(row=1, column=0, columnspan=2, sticky="ew", padx=20, pady=(0, 4))

        ctk.CTkLabel(
            card,
            text="Verify the current maximum pilgrims allowed per transaction on the official TTD portal before booking.",
            font=font(11, "normal"),
            text_color=COLORS["text_subtle"],
        ).grid(row=2, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 14))

        # Date inputs
        self._add_field_label(card, "Preferred Start Date (YYYY-MM-DD)", 3, 0)
        self.start_date_entry = self._add_field_entry(card, "e.g., 2027-03-05", 4, 0)

        self._add_field_label(card, "Preferred End Date (YYYY-MM-DD)", 3, 1)
        self.end_date_entry = self._add_field_entry(card, "e.g., 2027-03-10", 4, 1)

        self._add_field_label(card, "Backup Date (YYYY-MM-DD)", 5, 0)
        self.backup_date_entry = self._add_field_entry(card, "e.g., 2027-03-15", 6, 0)

        self._add_field_label(card, "Preferred Darshan Time Slot", 5, 1)
        self.slot_var = ctk.StringVar(value=TIME_SLOT_OPTIONS[0])
        ctk.CTkOptionMenu(
            card,
            variable=self.slot_var,
            values=TIME_SLOT_OPTIONS,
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
            height=36,
        ).grid(row=6, column=1, sticky="ew", padx=20, pady=(0, 12))

        # Accommodation & Travel
        self._add_field_label(card, "Accommodation Preference", 7, 0)
        self.accom_var = ctk.StringVar(value=ACCOMMODATION_OPTIONS[0])
        ctk.CTkOptionMenu(
            card,
            variable=self.accom_var,
            values=ACCOMMODATION_OPTIONS,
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
            height=36,
        ).grid(row=8, column=0, sticky="ew", padx=20, pady=(0, 12))

        self._add_field_label(card, "Travel Mode", 7, 1)
        self.travel_var = ctk.StringVar(value=TRAVEL_MODE_OPTIONS[0])
        ctk.CTkOptionMenu(
            card,
            variable=self.travel_var,
            values=TRAVEL_MODE_OPTIONS,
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
            height=36,
        ).grid(row=8, column=1, sticky="ew", padx=20, pady=(0, 12))

        # Origin City & Special assistance note
        self._add_field_label(card, "Origin City (Optional)", 9, 0)
        self.city_entry = self._add_field_entry(card, "e.g., Bengaluru / Hyderabad / Chennai", 10, 0)

        self._add_field_label(card, "Senior / Infant / Mobility Notes (Optional)", 9, 1)
        self.access_entry = self._add_field_entry(card, "e.g., Travelling with 1 senior citizen", 10, 1)

        # Notes
        ctk.CTkLabel(
            card,
            text="Planning Notes (Non-sensitive only — no ID numbers, passwords, or OTPs)",
            font=font(12, "bold"),
            text_color=COLORS["text_main"],
        ).grid(row=11, column=0, columnspan=2, sticky="w", padx=20, pady=(4, 6))

        self.notes_box = ctk.CTkTextbox(
            card,
            height=96,
            font=font(12, "normal"),
            fg_color=COLORS["bg_input"],
            text_color=COLORS["text_main"],
            border_width=1,
            border_color=COLORS["border_strong"],
            corner_radius=8,
        )
        self.notes_box.grid(row=12, column=0, columnspan=2, sticky="ew", padx=20, pady=(0, 16))

        # Buttons + feedback
        action_row = ctk.CTkFrame(card, fg_color="transparent")
        action_row.grid(row=13, column=0, columnspan=2, sticky="ew", padx=20, pady=(0, 20))

        ctk.CTkButton(
            action_row,
            text="Save Preferences",
            font=font(13, "bold"),
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"],
            corner_radius=10,
            height=40,
            width=180,
            command=self._save,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            action_row,
            text="Copy Prep Summary",
            font=font(12, "bold"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=10,
            height=40,
            width=165,
            command=self._copy_summary,
        ).pack(side="left")

        self.updated_label = ctk.CTkLabel(
            action_row,
            text="",
            font=font(11, "normal"),
            text_color=COLORS["text_subtle"],
        )
        self.updated_label.pack(side="right")

    def _build_ranked_dates_card(self) -> None:
        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        card.grid(row=3, column=0, sticky="ew", padx=4, pady=(0, 14))
        card.grid_columnconfigure(1, weight=1)
        card.grid_columnconfigure(2, weight=2)

        ctk.CTkLabel(
            card,
            text=f"Ranked Preferred Dates — {TARGET_MONTH}",
            font=font(15, "bold"),
            text_color=COLORS["text_main"],
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=20, pady=(16, 4))

        ctk.CTkLabel(
            card,
            text="Displayed prominently on your Dashboard so you can switch immediately if #1 fills up.",
            font=font(12, "normal"),
            text_color=COLORS["text_muted"],
        ).grid(row=1, column=0, columnspan=3, sticky="w", padx=20, pady=(0, 10))

        self._ranked_widgets: list[tuple[ctk.CTkEntry, ctk.StringVar]] = []
        labels = ["#1 Primary", "#2 Backup", "#3 Backup", "#4 Backup"]
        for idx, lbl in enumerate(labels):
            r = idx + 2
            ctk.CTkLabel(
                card,
                text=f"  {lbl}  ",
                font=font(11, "bold"),
                text_color=COLORS["gold_soft_text"] if idx == 0 else COLORS["neutral_text"],
                fg_color=COLORS["gold_soft_bg"] if idx == 0 else COLORS["neutral_bg"],
                corner_radius=8,
                width=94,
                height=34,
            ).grid(row=r, column=0, sticky="w", padx=(20, 8), pady=4)

            de = ctk.CTkEntry(
                card,
                placeholder_text="YYYY-MM-DD",
                font=font(12, "normal"),
                fg_color=COLORS["bg_input"],
                text_color=COLORS["text_main"],
                border_color=COLORS["border_strong"],
                height=34,
                corner_radius=8,
            )
            de.grid(row=r, column=1, sticky="ew", padx=6, pady=4)

            sv = ctk.StringVar(value=TIME_SLOT_OPTIONS[0])
            ctk.CTkOptionMenu(
                card,
                variable=sv,
                values=TIME_SLOT_OPTIONS,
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
            ).grid(row=r, column=2, sticky="ew", padx=(6, 20), pady=4)

            self._ranked_widgets.append((de, sv))

        ctk.CTkButton(
            card,
            text="Save Preferred Dates",
            font=font(13, "bold"),
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"],
            corner_radius=10,
            height=38,
            width=190,
            command=self._save_ranked_dates,
        ).grid(row=6, column=0, columnspan=2, sticky="w", padx=20, pady=(10, 18))

    def _save_ranked_dates(self) -> None:
        entries = [
            {"date": de.get().strip(), "slot": sv.get()}
            for de, sv in self._ranked_widgets
        ]
        ok, msg = self.db.save_ranked_dates(entries)
        if not ok:
            self.on_feedback(msg, "error")
            return
        self.on_saved()
        self.on_feedback(msg, "success")

    def _add_field_label(self, parent: ctk.CTkBaseClass, text: str, row: int, col: int) -> None:
        ctk.CTkLabel(
            parent,
            text=text,
            font=font(12, "bold"),
            text_color=COLORS["text_main"],
        ).grid(row=row, column=col, sticky="w", padx=20, pady=(2, 5))

    def _add_field_entry(self, parent: ctk.CTkBaseClass, placeholder: str, row: int, col: int) -> ctk.CTkEntry:
        entry = ctk.CTkEntry(
            parent,
            placeholder_text=placeholder,
            font=font(12, "normal"),
            fg_color=COLORS["bg_input"],
            text_color=COLORS["text_main"],
            border_color=COLORS["border_strong"],
            corner_radius=8,
            height=36,
        )
        entry.grid(row=row, column=col, sticky="ew", padx=20, pady=(0, 12))
        return entry

    def _update_cost_badge(self, value: str) -> None:
        try:
            count = int(value)
        except ValueError:
            count = 1
        self.cost_badge.configure(text=f"  Estimated Base Ticket Fee: ₹{count * 300:,}  ")

    def load_values(self) -> None:
        prep = self.db.get_preparation()
        count_str = str(prep.get("pilgrim_count", 2))
        if count_str not in {"1", "2", "3", "4", "5", "6"}:
            count_str = "2"
        self.pilgrim_var.set(count_str)
        self._update_cost_badge(count_str)

        for entry, key in [
            (self.start_date_entry, "preferred_date_start"),
            (self.end_date_entry, "preferred_date_end"),
            (self.backup_date_entry, "backup_date"),
            (self.city_entry, "origin_city"),
            (self.access_entry, "accessibility_note"),
        ]:
            entry.delete(0, "end")
            entry.insert(0, str(prep.get(key, "")))

        slot = str(prep.get("time_slot", TIME_SLOT_OPTIONS[0]))
        self.slot_var.set(slot if slot in TIME_SLOT_OPTIONS else TIME_SLOT_OPTIONS[0])

        accom = str(prep.get("accommodation_pref", ACCOMMODATION_OPTIONS[0]))
        self.accom_var.set(accom if accom in ACCOMMODATION_OPTIONS else ACCOMMODATION_OPTIONS[0])

        travel = str(prep.get("travel_mode", TRAVEL_MODE_OPTIONS[0]))
        self.travel_var.set(travel if travel in TRAVEL_MODE_OPTIONS else TRAVEL_MODE_OPTIONS[0])

        self.notes_box.delete("1.0", "end")
        self.notes_box.insert("1.0", str(prep.get("notes", "")))

        updated = prep.get("updated_at", "")
        self.updated_label.configure(text=f"Last saved: {updated}" if updated else "")

        ranked = self.db.get_ranked_dates()
        for idx, (de, sv) in enumerate(self._ranked_widgets):
            de.delete(0, "end")
            de.insert(0, ranked[idx].get("date", ""))
            slot_r = ranked[idx].get("slot", TIME_SLOT_OPTIONS[0])
            sv.set(slot_r if slot_r in TIME_SLOT_OPTIONS else TIME_SLOT_OPTIONS[0])

    def _save(self) -> None:
        start_s = self.start_date_entry.get().strip()
        end_s = self.end_date_entry.get().strip()
        backup_s = self.backup_date_entry.get().strip()

        for label, d_str in [
            ("Preferred Start Date", start_s),
            ("Preferred End Date", end_s),
            ("Backup Date", backup_s),
        ]:
            if d_str and not validate_date_str(d_str):
                self.on_feedback(f"{label} must use YYYY-MM-DD format (e.g., 2027-03-08).", "error")
                return

        if start_s and end_s and start_s > end_s:
            self.on_feedback("Preferred Start Date cannot be after Preferred End Date.", "error")
            return

        payload = {
            "pilgrim_count": int(self.pilgrim_var.get()),
            "preferred_date_start": start_s,
            "preferred_date_end": end_s,
            "backup_date": backup_s,
            "time_slot": self.slot_var.get(),
            "accommodation_pref": self.accom_var.get(),
            "travel_mode": self.travel_var.get(),
            "origin_city": self.city_entry.get().strip(),
            "accessibility_note": self.access_entry.get().strip(),
            "notes": self.notes_box.get("1.0", "end").strip(),
        }

        ok, msg = self.db.save_preparation(payload)
        if not ok:
            self.on_feedback(msg, "error")
            return

        # Warn gently if user picked dates outside March 2027
        outside = any(
            d and not (TARGET_MONTH_START <= d <= TARGET_MONTH_END)
            for d in (start_s, end_s, backup_s)
        )
        if outside:
            self.on_feedback(
                "Saved! Note: one or more selected dates fall outside March 2027.",
                "warning",
            )
        else:
            self.on_feedback(msg, "success")

        self.load_values()
        self.on_saved()

    def _copy_summary(self) -> None:
        prep = self.db.get_preparation()
        count = int(prep.get("pilgrim_count", 1))
        summary = (
            f"TTD ₹300 Special Entry Darshan — Preparation Summary ({TARGET_MONTH})\n"
            f"Generated: {datetime.now().strftime('%d %b %Y, %I:%M %p')}\n"
            f"Pilgrims: {count} (Estimated base ticket fee: ₹{count * 300:,})\n"
            f"Preferred Dates: {prep.get('preferred_date_start')} to {prep.get('preferred_date_end')}\n"
            f"Backup Date: {prep.get('backup_date') or 'Not set'}\n"
            f"Preferred Slot: {prep.get('time_slot')}\n"
            f"Accommodation: {prep.get('accommodation_pref')}\n"
            f"Travel Mode: {prep.get('travel_mode')}\n"
            f"Origin City: {prep.get('origin_city') or 'Not set'}\n"
            f"Accessibility Note: {prep.get('accessibility_note') or 'None'}\n"
            f"Notes: {prep.get('notes') or 'None'}\n"
            f"(Non-sensitive summary only. Official portal: https://ttdevasthanams.ap.gov.in/)"
        )
        try:
            self.clipboard_clear()
            self.clipboard_append(summary)
            self.on_feedback("Non-sensitive preparation summary copied to clipboard.", "info")
        except Exception as exc:
            self.on_feedback(f"Could not access clipboard: {exc}", "error")
