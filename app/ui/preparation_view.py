"""Intelligent Date Priority System & Trip Preferences view (TTDBOT 2.0)."""

from __future__ import annotations

import uuid
from tkinter import messagebox
from typing import Any, Callable

import customtkinter as ctk

from app.config import (
    ACCOMMODATION_OPTIONS,
    TARGET_MONTH,
    TARGET_MONTH_END,
    TARGET_MONTH_START,
    TIME_SLOT_OPTIONS,
    TRAVEL_MODE_OPTIONS,
)
from app.database import Database, validate_no_sensitive_data
from app.scheduler import validate_date_str
from app.ui.theme import COLORS, font


class DatePriorityView(ctk.CTkScrollableFrame):
    """Rank, reorder, add/remove preferred & backup March 2027 dates + trip preferences."""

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
        self._build_add_date_card()
        self._build_priority_list_card()
        self._build_trip_prefs_card()
        self.refresh_all()

    def _build_header(self) -> None:
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=4, pady=(2, 10))
        ctk.CTkLabel(head, text=f"Date Priority System — {TARGET_MONTH}", font=font(22, "bold"), text_color=COLORS["text_main"]).pack(anchor="w")
        ctk.CTkLabel(
            head,
            text="Order your preferred and backup dates. TTDBOT never claims availability without an authorized source.",
            font=font(12, "normal"), text_color=COLORS["text_muted"],
        ).pack(anchor="w", pady=(2, 0))

    def _build_add_date_card(self) -> None:
        card = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=14,
            border_width=1, border_color=COLORS["border"],
        )
        card.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 14))
        card.grid_columnconfigure((0, 1, 2), weight=1, uniform="dp")

        ctk.CTkLabel(card, text="Add Preferred / Backup Date", font=font(14, "bold"), text_color=COLORS["text_main"]).grid(row=0, column=0, columnspan=3, sticky="w", padx=18, pady=(16, 8))

        self.new_date_entry = ctk.CTkEntry(
            card, placeholder_text="YYYY-MM-DD (e.g., 2027-03-08)",
            font=font(12, "normal"), fg_color=COLORS["bg_input"], text_color=COLORS["text_main"],
            border_color=COLORS["border_strong"], height=36, corner_radius=8,
        )
        self.new_date_entry.grid(row=1, column=0, sticky="ew", padx=(18, 8), pady=(0, 10))

        self.new_slot_var = ctk.StringVar(value=TIME_SLOT_OPTIONS[0])
        ctk.CTkOptionMenu(
            card, variable=self.new_slot_var, values=TIME_SLOT_OPTIONS,
            font=font(12, "normal"), dropdown_font=font(12, "normal"),
            fg_color=COLORS["bg_input"], button_color=COLORS["primary"],
            button_hover_color=COLORS["primary_hover"], text_color=COLORS["text_main"],
            dropdown_fg_color=COLORS["bg_card"], dropdown_text_color=COLORS["text_main"],
            dropdown_hover_color=COLORS["neutral_bg"], height=36, corner_radius=8,
        ).grid(row=1, column=1, sticky="ew", padx=8, pady=(0, 10))

        self.new_kind_var = ctk.StringVar(value="Preferred")
        ctk.CTkSegmentedButton(
            card, values=["Preferred", "Backup"], variable=self.new_kind_var,
            font=font(12, "bold"), height=36,
            selected_color=COLORS["primary"], selected_hover_color=COLORS["primary_hover"],
            unselected_color=COLORS["neutral_bg"], unselected_hover_color=COLORS["border"],
            text_color=COLORS["text_on_dark"],
        ).grid(row=1, column=2, sticky="ew", padx=(8, 18), pady=(0, 10))

        self.new_note_entry = ctk.CTkEntry(
            card, placeholder_text="Optional note (e.g., Weekend with family — no sensitive info)",
            font=font(12, "normal"), fg_color=COLORS["bg_input"], text_color=COLORS["text_main"],
            border_color=COLORS["border_strong"], height=36, corner_radius=8,
        )
        self.new_note_entry.grid(row=2, column=0, columnspan=2, sticky="ew", padx=(18, 8), pady=(0, 16))

        ctk.CTkButton(
            card, text="+ Add Date to Priority List", font=font(12, "bold"),
            fg_color=COLORS["gold"], hover_color=COLORS["gold_hover"],
            text_color=COLORS["text_on_gold"], height=36, corner_radius=8,
            command=self._add_date,
        ).grid(row=2, column=2, sticky="ew", padx=(8, 18), pady=(0, 16))

    def _build_priority_list_card(self) -> None:
        card = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=14,
            border_width=1, border_color=COLORS["border"],
        )
        card.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 14))
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(card, text="Ordered Priority List (Displayed in Booking Day Mode)", font=font(14, "bold"), text_color=COLORS["text_main"]).grid(row=0, column=0, sticky="w", padx=18, pady=(16, 8))
        self.list_box = ctk.CTkFrame(card, fg_color="transparent")
        self.list_box.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 14))
        self.list_box.grid_columnconfigure(0, weight=1)

    def _build_trip_prefs_card(self) -> None:
        card = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=14,
            border_width=1, border_color=COLORS["border"],
        )
        card.grid(row=3, column=0, sticky="ew", padx=4, pady=(0, 14))
        card.grid_columnconfigure((0, 1), weight=1, uniform="tp")

        ctk.CTkLabel(card, text="General Trip Preferences", font=font(14, "bold"), text_color=COLORS["text_main"]).grid(row=0, column=0, columnspan=2, sticky="w", padx=18, pady=(16, 8))

        self.accom_var = ctk.StringVar(value=ACCOMMODATION_OPTIONS[0])
        ctk.CTkOptionMenu(
            card, variable=self.accom_var, values=ACCOMMODATION_OPTIONS,
            font=font(12, "normal"), dropdown_font=font(12, "normal"),
            fg_color=COLORS["bg_input"], button_color=COLORS["primary"],
            button_hover_color=COLORS["primary_hover"], text_color=COLORS["text_main"],
            dropdown_fg_color=COLORS["bg_card"], dropdown_text_color=COLORS["text_main"],
            dropdown_hover_color=COLORS["neutral_bg"], height=36, corner_radius=8,
        ).grid(row=1, column=0, sticky="ew", padx=(18, 8), pady=(0, 10))

        self.travel_var = ctk.StringVar(value=TRAVEL_MODE_OPTIONS[0])
        ctk.CTkOptionMenu(
            card, variable=self.travel_var, values=TRAVEL_MODE_OPTIONS,
            font=font(12, "normal"), dropdown_font=font(12, "normal"),
            fg_color=COLORS["bg_input"], button_color=COLORS["primary"],
            button_hover_color=COLORS["primary_hover"], text_color=COLORS["text_main"],
            dropdown_fg_color=COLORS["bg_card"], dropdown_text_color=COLORS["text_main"],
            dropdown_hover_color=COLORS["neutral_bg"], height=36, corner_radius=8,
        ).grid(row=1, column=1, sticky="ew", padx=(8, 18), pady=(0, 10))

        self.city_entry = ctk.CTkEntry(card, placeholder_text="Origin City (optional)", font=font(12, "normal"), fg_color=COLORS["bg_input"], text_color=COLORS["text_main"], border_color=COLORS["border_strong"], height=36, corner_radius=8)
        self.city_entry.grid(row=2, column=0, sticky="ew", padx=(18, 8), pady=(0, 10))

        self.notes_entry = ctk.CTkEntry(card, placeholder_text="General travel note (non-sensitive)", font=font(12, "normal"), fg_color=COLORS["bg_input"], text_color=COLORS["text_main"], border_color=COLORS["border_strong"], height=36, corner_radius=8)
        self.notes_entry.grid(row=2, column=1, sticky="ew", padx=(8, 18), pady=(0, 10))

        ctk.CTkButton(
            card, text="Save Trip Preferences", font=font(12, "bold"),
            fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"], height=36, width=180, corner_radius=8,
            command=self._save_trip_prefs,
        ).grid(row=3, column=0, sticky="w", padx=18, pady=(0, 16))

    def _add_date(self) -> None:
        date_s = self.new_date_entry.get().strip()
        note_s = self.new_note_entry.get().strip()
        if not date_s or not validate_date_str(date_s):
            self.on_feedback("Enter a valid date in YYYY-MM-DD format.", "error")
            return
        ok, msg = validate_no_sensitive_data(note_s)
        if not ok:
            self.on_feedback(msg, "error")
            return

        items = self.db.get_date_priorities()
        items.append(
            {
                "id": f"dp_{uuid.uuid4().hex[:8]}",
                "date": date_s,
                "slot": self.new_slot_var.get(),
                "kind": self.new_kind_var.get(),
                "acceptable": True,
                "note": note_s,
            }
        )
        ok_s, msg_s = self.db.save_date_priorities(items)
        if not ok_s:
            self.on_feedback(msg_s, "error")
            return
        self.new_date_entry.delete(0, "end")
        self.new_note_entry.delete(0, "end")
        self.refresh_all()
        self.on_saved()
        if not (TARGET_MONTH_START <= date_s <= TARGET_MONTH_END):
            self.on_feedback("Date added (note: outside March 2027).", "warning")
        else:
            self.on_feedback("Date added to priority list.", "success")

    def _move(self, index: int, delta: int) -> None:
        items = self.db.get_date_priorities()
        target = index + delta
        if not 0 <= target < len(items):
            return
        items[index], items[target] = items[target], items[index]
        self.db.save_date_priorities(items)
        self.refresh_all()
        self.on_saved()

    def _toggle_acceptable(self, index: int, val: bool) -> None:
        items = self.db.get_date_priorities()
        if 0 <= index < len(items):
            items[index]["acceptable"] = val
            self.db.save_date_priorities(items)
            self.refresh_all()
            self.on_saved()

    def _delete(self, index: int) -> None:
        if not messagebox.askyesno("Remove Date", "Remove this date from your priority list?"):
            return
        items = self.db.get_date_priorities()
        if 0 <= index < len(items):
            items.pop(index)
            self.db.save_date_priorities(items)
            self.refresh_all()
            self.on_saved()
            self.on_feedback("Date removed.", "info")

    def _save_trip_prefs(self) -> None:
        prep = self.db.get_preparation()
        prep["accommodation_pref"] = self.accom_var.get()
        prep["travel_mode"] = self.travel_var.get()
        prep["origin_city"] = self.city_entry.get().strip()
        prep["notes"] = self.notes_entry.get().strip()
        ok, msg = self.db.save_preparation(prep)
        self.on_feedback(msg, "success" if ok else "error")
        if ok:
            self.on_saved()

    def refresh_all(self) -> None:
        for c in self.list_box.winfo_children():
            c.destroy()
        items = self.db.get_date_priorities()
        if not items:
            empty = ctk.CTkFrame(self.list_box, fg_color=COLORS["bg_card_alt"], corner_radius=10)
            empty.grid(row=0, column=0, sticky="ew", pady=4)
            ctk.CTkLabel(empty, text="No preferred or backup dates added yet.", font=font(12, "normal"), text_color=COLORS["text_subtle"]).pack(padx=16, pady=18)
        else:
            for idx, d in enumerate(items):
                row = ctk.CTkFrame(
                    self.list_box,
                    fg_color=COLORS["gold_soft_bg"] if idx == 0 and d["acceptable"] else COLORS["bg_card_alt"],
                    corner_radius=10,
                    border_width=1,
                    border_color=COLORS["gold"] if idx == 0 and d["acceptable"] else COLORS["border"],
                )
                row.grid(row=idx, column=0, sticky="ew", pady=(0, 6))
                row.grid_columnconfigure(2, weight=1)

                ctk.CTkLabel(
                    row, text=f"#{idx + 1}", font=font(12, "bold"),
                    text_color=COLORS["text_on_gold"] if idx == 0 else COLORS["text_main"],
                    fg_color=COLORS["gold"] if idx == 0 else COLORS["neutral_bg"],
                    width=34, height=30, corner_radius=8,
                ).grid(row=0, column=0, padx=(10, 6), pady=9)

                acc_var = ctk.BooleanVar(value=bool(d.get("acceptable", True)))
                ctk.CTkCheckBox(
                    row, text="Acceptable", variable=acc_var, font=font(11, "normal"),
                    text_color=COLORS["text_main"], width=92, fg_color=COLORS["success_bar"],
                    command=lambda i=idx, v=acc_var: self._toggle_acceptable(i, v.get()),
                ).grid(row=0, column=1, padx=4, pady=9)

                note_part = f"  —  {d['note']}" if d.get("note") else ""
                ctk.CTkLabel(
                    row, text=f"{d['date']}  •  {d['slot']}  [{d['kind']}]{note_part}",
                    font=font(12, "bold" if idx == 0 else "normal"),
                    text_color=COLORS["text_main"], anchor="w",
                ).grid(row=0, column=2, sticky="w", padx=6, pady=9)

                ctk.CTkButton(row, text="▲", width=30, height=28, font=font(11, "bold"), fg_color=COLORS["neutral_bg"], text_color=COLORS["text_main"], command=lambda i=idx: self._move(i, -1)).grid(row=0, column=3, padx=2, pady=9)
                ctk.CTkButton(row, text="▼", width=30, height=28, font=font(11, "bold"), fg_color=COLORS["neutral_bg"], text_color=COLORS["text_main"], command=lambda i=idx: self._move(i, 1)).grid(row=0, column=4, padx=2, pady=9)
                ctk.CTkButton(row, text="✕", width=30, height=28, font=font(11, "bold"), fg_color=COLORS["danger_bg"], text_color=COLORS["danger_text"], command=lambda i=idx: self._delete(i)).grid(row=0, column=5, padx=(2, 10), pady=9)

        prep = self.db.get_preparation()
        self.accom_var.set(prep.get("accommodation_pref", ACCOMMODATION_OPTIONS[0]))
        self.travel_var.set(prep.get("travel_mode", TRAVEL_MODE_OPTIONS[0]))
        self.city_entry.delete(0, "end")
        self.city_entry.insert(0, str(prep.get("origin_city", "")))
        self.notes_entry.delete(0, "end")
        self.notes_entry.insert(0, str(prep.get("notes", "")))
