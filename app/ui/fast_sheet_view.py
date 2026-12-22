"""Session-only Fast Copy Sheet + best safe UX helpers inspired by TTD helper tools.

Features:
- Guided 1-click Copy Next queue (Name -> Age [-> masked Photo ID if enabled])
- Multi-group session RAM profiles (Group 1 / Group 2 / Group 3)
- ID Proof Type selector (Aadhaar / Passport / Voter ID / Other) + live Verhoeff checksum
- Pre-flight Validate All auditor (duplicate IDs, typos, missing fields, <18 reminder)
- Contact / Gotram / Address quick-copy helper (RAM only)
- Ranked March 2027 fallback dates (#1 Primary - #4 Backup, saved locally)

Pilgrim names, ages, ID numbers, and contact fields live ONLY in volatile RAM and are
NEVER written to SQLite, disk, or any network endpoint.
"""

from __future__ import annotations

from tkinter import messagebox
from typing import Callable

import customtkinter as ctk

from app.config import (
    GENDER_OPTIONS,
    GROUP_TEMPLATE_NAMES,
    ID_TYPE_OPTIONS,
    TARGET_MONTH,
    TIME_SLOT_OPTIONS,
)
from app.database import Database, validate_no_sensitive_data
from app.services import (
    build_copy_queue,
    open_official_portal,
    validate_id_proof,
    validate_pilgrim_rows,
)
from app.ui.theme import COLORS, font


def _empty_row() -> dict[str, str]:
    return {
        "name": "",
        "age": "",
        "gender": "Male",
        "id_type": "Aadhaar",
        "id_num": "",
    }


class FastSheetView(ctk.CTkScrollableFrame):
    """Side-by-side manual booking helper with 1-click copy, ID checksum, and group tabs."""

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        db: Database,
        *,
        on_feedback: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.db = db
        self.on_feedback = on_feedback

        # Purely in-memory session state — NEVER saved to SQLite or disk
        desired = max(1, min(6, int(self.db.get_preparation().get("pilgrim_count", 2))))
        self._active_group = GROUP_TEMPLATE_NAMES[0]
        self._group_store: dict[str, list[dict[str, str]]] = {
            name: [_empty_row() for _ in range(desired)] for name in GROUP_TEMPLATE_NAMES
        }
        self._pilgrim_rows: list[dict[str, object]] = []
        self._copied_count = 0
        self._queue_index = 0
        self._on_mini_mode_cb: Callable[[], None] | None = None
        self._include_ids_var = ctk.BooleanVar(value=False)
        self._show_ids = False

        self.grid_columnconfigure(0, weight=1)
        self._build_header()
        self._build_privacy_banner()
        self._build_queue_card()
        self._build_ranked_dates_card()
        self._build_pilgrim_sheet_card()
        self._build_contact_helper_card()
        self._render_rows(self._group_store[self._active_group])
        self.refresh_queue_banner()

    def set_mini_mode_callback(self, cb: Callable[[], None]) -> None:
        self._on_mini_mode_cb = cb

    def _build_header(self) -> None:
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=4, pady=(2, 8))
        head.grid_columnconfigure(0, weight=1)

        title_col = ctk.CTkFrame(head, fg_color="transparent")
        title_col.grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            title_col,
            text="Fast Copy Sheet (Session RAM Only)",
            font=font(22, "bold"),
            text_color=COLORS["text_main"],
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_col,
            text="Includes ID checksum check, multi-group tabs, Copy Next queue, contact helper & fallback dates.",
            font=font(13, "normal"),
            text_color=COLORS["text_muted"],
        ).pack(anchor="w", pady=(2, 0))

        ctk.CTkButton(
            head,
            text="Open Official TTD Portal  ↗",
            font=font(12, "bold"),
            fg_color=COLORS["gold"],
            hover_color=COLORS["gold_hover"],
            text_color=COLORS["text_on_gold"],
            corner_radius=9,
            height=38,
            width=210,
            command=self._open_portal,
        ).grid(row=0, column=1, sticky="e")

    def _build_privacy_banner(self) -> None:
        banner = ctk.CTkFrame(
            self,
            fg_color=COLORS["info_bg"],
            corner_radius=12,
            border_width=1,
            border_color=COLORS["border_strong"],
        )
        banner.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 12))

        ctk.CTkLabel(
            banner,
            text=(
                "🧠 Volatile RAM Only — Never Stored: Pilgrim names, ages, masked Photo IDs (Aadhaar/Passport/Voter ID), "
                "and Contact/Gotram details stay strictly in memory for this session. Nothing is written to SQLite, disk, "
                "or GitHub, and everything wipes when closed. Clear Windows Clipboard History (Win+V) after booking."
            ),
            font=font(12, "normal"),
            text_color=COLORS["info_text"],
            justify="left",
            wraplength=800,
            anchor="w",
        ).pack(fill="x", padx=16, pady=10)

    def _build_queue_card(self) -> None:
        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_hero"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["gold"],
        )
        card.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 12))
        card.grid_columnconfigure(0, weight=1)

        info_col = ctk.CTkFrame(card, fg_color="transparent")
        info_col.grid(row=0, column=0, sticky="w", padx=18, pady=14)

        ctk.CTkLabel(
            info_col,
            text="GUIDED 1-CLICK PASTE QUEUE",
            font=font(10, "bold"),
            text_color=COLORS["gold"],
        ).pack(anchor="w")

        self.queue_status_label = ctk.CTkLabel(
            info_col,
            text="Fill Pilgrim Names & Ages below, then tap Copy Next → Ctrl+V repeatedly.",
            font=font(13, "bold"),
            text_color=COLORS["text_on_dark"],
            anchor="w",
        )
        self.queue_status_label.pack(anchor="w", pady=(2, 0))

        self.queue_sub_label = ctk.CTkLabel(
            info_col,
            text="Copies in order: P1 Name → P1 Age (→ P1 ID if enabled) → P2 Name → …",
            font=font(11, "normal"),
            text_color=COLORS["text_on_maroon"],
            anchor="w",
        )
        self.queue_sub_label.pack(anchor="w", pady=(1, 4))

        ctk.CTkCheckBox(
            info_col,
            text="Include masked Photo IDs in Copy Next queue (RAM only)",
            variable=self._include_ids_var,
            font=font(11, "normal"),
            text_color=COLORS["text_on_maroon"],
            fg_color=COLORS["gold"],
            hover_color=COLORS["gold_hover"],
            checkbox_width=16,
            checkbox_height=16,
            command=self._on_include_ids_toggled,
        ).pack(anchor="w")

        btns = ctk.CTkFrame(card, fg_color="transparent")
        btns.grid(row=0, column=1, sticky="e", padx=18, pady=14)

        self.copy_next_btn = ctk.CTkButton(
            btns,
            text="Copy Next  ▸",
            font=font(13, "bold"),
            fg_color=COLORS["gold"],
            hover_color=COLORS["gold_hover"],
            text_color=COLORS["text_on_gold"],
            corner_radius=10,
            height=40,
            width=150,
            command=self.copy_next_in_queue,
        )
        self.copy_next_btn.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btns,
            text="↺ Reset",
            font=font(12, "bold"),
            fg_color=COLORS["bg_hero_tile"],
            hover_color=COLORS["nav_active"],
            text_color=COLORS["text_on_dark"],
            border_width=1,
            border_color=COLORS["gold"],
            corner_radius=10,
            height=40,
            width=76,
            command=self.reset_queue,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btns,
            text="Mini Bar",
            font=font(12, "bold"),
            fg_color=COLORS["bg_hero_tile"],
            hover_color=COLORS["nav_active"],
            text_color=COLORS["text_on_dark"],
            corner_radius=10,
            height=40,
            width=84,
            command=self._request_mini_mode,
        ).pack(side="left")

    def _build_ranked_dates_card(self) -> None:
        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        card.grid(row=3, column=0, sticky="ew", padx=4, pady=(0, 12))
        card.grid_columnconfigure(1, weight=1)
        card.grid_columnconfigure(2, weight=2)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.grid(row=0, column=0, columnspan=4, sticky="ew", padx=18, pady=(16, 4))

        ctk.CTkLabel(
            top,
            text=f"Ranked Fallback Dates — {TARGET_MONTH}",
            font=font(15, "bold"),
            text_color=COLORS["text_main"],
        ).pack(side="left")

        ctk.CTkLabel(
            top,
            text="  SAVED LOCALLY (NON-SENSITIVE)  ",
            font=font(10, "bold"),
            text_color=COLORS["success_text"],
            fg_color=COLORS["success_bg"],
            corner_radius=6,
            height=22,
        ).pack(side="right")

        ctk.CTkLabel(
            card,
            text="If #1 fills up on the TTD portal, switch immediately to #2, #3, or #4 without wasting time.",
            font=font(12, "normal"),
            text_color=COLORS["text_muted"],
        ).grid(row=1, column=0, columnspan=4, sticky="w", padx=18, pady=(0, 10))

        self._ranked_widgets: list[tuple[ctk.CTkEntry, ctk.StringVar]] = []
        ranked = self.db.get_ranked_dates()
        labels = ["#1 Primary", "#2 Backup", "#3 Backup", "#4 Backup"]

        for idx, entry_data in enumerate(ranked):
            r = idx + 2
            badge_bg = COLORS["gold_soft_bg"] if idx == 0 else COLORS["neutral_bg"]
            badge_fg = COLORS["gold_soft_text"] if idx == 0 else COLORS["neutral_text"]

            ctk.CTkLabel(
                card,
                text=f"  {labels[idx]}  ",
                font=font(11, "bold"),
                text_color=badge_fg,
                fg_color=badge_bg,
                corner_radius=8,
                width=92,
                height=32,
            ).grid(row=r, column=0, sticky="w", padx=(18, 8), pady=4)

            date_entry = ctk.CTkEntry(
                card,
                placeholder_text="YYYY-MM-DD",
                font=font(12, "normal"),
                fg_color=COLORS["bg_input"],
                text_color=COLORS["text_main"],
                border_color=COLORS["border_strong"],
                height=34,
                corner_radius=8,
            )
            date_entry.insert(0, entry_data.get("date", ""))
            date_entry.grid(row=r, column=1, sticky="ew", padx=6, pady=4)

            slot_var = ctk.StringVar(
                value=entry_data.get("slot", TIME_SLOT_OPTIONS[0])
                if entry_data.get("slot") in TIME_SLOT_OPTIONS
                else TIME_SLOT_OPTIONS[0]
            )
            ctk.CTkOptionMenu(
                card,
                variable=slot_var,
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
            ).grid(row=r, column=2, sticky="ew", padx=6, pady=4)

            ctk.CTkButton(
                card,
                text="Copy Date",
                font=font(11, "bold"),
                fg_color=COLORS["neutral_bg"],
                hover_color=COLORS["border"],
                text_color=COLORS["text_main"],
                height=34,
                width=88,
                corner_radius=8,
                command=lambda de=date_entry, lbl=labels[idx]: self._copy_text(
                    de.get().strip(), f"{lbl} date"
                ),
            ).grid(row=r, column=3, sticky="e", padx=(6, 18), pady=4)

            self._ranked_widgets.append((date_entry, slot_var))

        ctk.CTkButton(
            card,
            text="Save Fallback Dates",
            font=font(12, "bold"),
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"],
            corner_radius=9,
            height=34,
            width=168,
            command=self._save_ranked_dates,
        ).grid(row=6, column=0, columnspan=2, sticky="w", padx=18, pady=(8, 16))

    def _build_pilgrim_sheet_card(self) -> None:
        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        card.grid(row=4, column=0, sticky="ew", padx=4, pady=(0, 12))
        card.grid_columnconfigure(0, weight=1)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 6))

        ctk.CTkLabel(
            top,
            text="Pilgrim 1-Click Copy Helper",
            font=font(15, "bold"),
            text_color=COLORS["text_main"],
        ).pack(side="left")

        ctk.CTkLabel(
            top,
            text="  SESSION RAM ONLY • NOT SAVED  ",
            font=font(10, "bold"),
            text_color=COLORS["warning_text"],
            fg_color=COLORS["warning_bg"],
            corner_radius=6,
            height=22,
        ).pack(side="right")

        # Multi-group RAM template switcher
        group_bar = ctk.CTkFrame(card, fg_color="transparent")
        group_bar.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 8))

        ctk.CTkLabel(
            group_bar,
            text="Session Profile:",
            font=font(11, "bold"),
            text_color=COLORS["text_muted"],
        ).pack(side="left", padx=(0, 8))

        self.group_selector = ctk.CTkSegmentedButton(
            group_bar,
            values=GROUP_TEMPLATE_NAMES,
            font=font(11, "bold"),
            selected_color=("#E8CFA0", "#8A282E"),
            selected_hover_color=("#DEC084", "#A4333B"),
            unselected_color=COLORS["neutral_bg"],
            unselected_hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            height=30,
            command=self._switch_group,
        )
        self.group_selector.set(self._active_group)
        self.group_selector.pack(side="left")

        ctk.CTkLabel(
            group_bar,
            text="  (Separate groups kept in RAM for fast switching)",
            font=font(11, "normal"),
            text_color=COLORS["text_subtle"],
        ).pack(side="left", padx=(6, 0))

        self.rows_container = ctk.CTkFrame(card, fg_color="transparent")
        self.rows_container.grid(row=2, column=0, sticky="ew", padx=14, pady=(0, 8))
        self.rows_container.grid_columnconfigure(0, weight=1)

        # Validation audit result panel (hidden until user clicks Validate All)
        self.audit_frame = ctk.CTkFrame(
            card,
            fg_color=COLORS["neutral_bg"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        self.audit_label = ctk.CTkLabel(
            self.audit_frame,
            text="",
            font=font(12, "normal"),
            text_color=COLORS["text_main"],
            justify="left",
            wraplength=780,
            anchor="w",
        )
        self.audit_label.pack(fill="x", padx=14, pady=9)

        controls = ctk.CTkFrame(card, fg_color="transparent")
        controls.grid(row=4, column=0, sticky="ew", padx=18, pady=(4, 16))

        ctk.CTkButton(
            controls,
            text="+ Add Pilgrim",
            font=font(12, "bold"),
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"],
            corner_radius=8,
            height=34,
            width=120,
            command=self._add_row,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            controls,
            text="✓ Validate All",
            font=font(12, "bold"),
            fg_color=COLORS["success_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["success_text"],
            corner_radius=8,
            height=34,
            width=120,
            command=self.run_preflight_audit,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            controls,
            text="Sync Prep Count",
            font=font(12, "normal"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=8,
            height=34,
            width=130,
            command=lambda: self.sync_row_count_from_prep(initial=False),
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            controls,
            text="Show / Hide IDs",
            font=font(12, "normal"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=8,
            height=34,
            width=122,
            command=self._toggle_show_ids,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            controls,
            text="Clear Session",
            font=font(12, "bold"),
            fg_color=COLORS["danger_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["danger_text"],
            corner_radius=8,
            height=34,
            width=120,
            command=self.clear_session,
        ).pack(side="right")

    def _build_contact_helper_card(self) -> None:
        """Optional RAM-only contact / Gotram / address quick-copy strip (for Seva/SED forms)."""
        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        card.grid(row=5, column=0, sticky="ew", padx=4, pady=(0, 14))
        card.grid_columnconfigure((1, 3), weight=1)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.grid(row=0, column=0, columnspan=4, sticky="ew", padx=18, pady=(16, 4))

        ctk.CTkLabel(
            top,
            text="Contact, Address & Gotram Quick-Copy",
            font=font(15, "bold"),
            text_color=COLORS["text_main"],
        ).pack(side="left")

        ctk.CTkLabel(
            top,
            text="  OPTIONAL • RAM ONLY  ",
            font=font(10, "bold"),
            text_color=COLORS["neutral_text"],
            fg_color=COLORS["neutral_bg"],
            corner_radius=6,
            height=22,
        ).pack(side="right")

        ctk.CTkLabel(
            card,
            text="Helpful for TTD Arjitha Seva, Virtual Seva, Homam, and contact forms requiring Gotram / Email / PIN Code.",
            font=font(12, "normal"),
            text_color=COLORS["text_muted"],
        ).grid(row=1, column=0, columnspan=4, sticky="w", padx=18, pady=(0, 10))

        self._contact_entries: dict[str, ctk.CTkEntry] = {}
        fields = [
            ("Email", "name@example.com", 2, 0),
            ("Gotram", "Optional (for Sevas/Homams)", 2, 2),
            ("City", "e.g., Bengaluru / Hyderabad", 3, 0),
            ("State", "e.g., Andhra Pradesh / Karnataka", 3, 2),
            ("PIN Code", "e.g., 517501", 4, 0),
        ]
        for label, placeholder, r, c in fields:
            entry = ctk.CTkEntry(
                card,
                placeholder_text=f"{label}: {placeholder}",
                font=font(12, "normal"),
                fg_color=COLORS["bg_input"],
                text_color=COLORS["text_main"],
                border_color=COLORS["border_strong"],
                height=34,
                corner_radius=8,
            )
            entry.grid(row=r, column=c, sticky="ew", padx=(18 if c == 0 else 8, 6), pady=4)
            ctk.CTkButton(
                card,
                text=f"Copy {label}",
                font=font(11, "bold"),
                fg_color=COLORS["neutral_bg"],
                hover_color=COLORS["border"],
                text_color=COLORS["text_main"],
                height=34,
                width=102,
                corner_radius=8,
                command=lambda e=entry, lbl=label: self._copy_text(e.get().strip(), lbl),
            ).grid(row=r, column=c + 1, sticky="w", padx=(0, 18 if c == 2 else 10), pady=4)
            self._contact_entries[label] = entry

        ctk.CTkLabel(card, text="").grid(row=5, column=0, pady=2)

    def _snapshot_current_rows(self) -> list[dict[str, str]]:
        data: list[dict[str, str]] = []
        for row in self._pilgrim_rows:
            name_e: ctk.CTkEntry = row["name_entry"]  # type: ignore[assignment]
            age_e: ctk.CTkEntry = row["age_entry"]  # type: ignore[assignment]
            gender_v: ctk.StringVar = row["gender_var"]  # type: ignore[assignment]
            id_type_v: ctk.StringVar = row["id_type_var"]  # type: ignore[assignment]
            id_e: ctk.CTkEntry = row["id_entry"]  # type: ignore[assignment]
            data.append(
                {
                    "name": name_e.get(),
                    "age": age_e.get(),
                    "gender": gender_v.get(),
                    "id_type": id_type_v.get(),
                    "id_num": id_e.get(),
                }
            )
        return data

    def _switch_group(self, group_name: str) -> None:
        if group_name == self._active_group:
            return
        self._group_store[self._active_group] = self._snapshot_current_rows()
        self._active_group = group_name
        self._queue_index = 0
        self.audit_frame.grid_forget()
        self._render_rows(self._group_store[self._active_group])
        self.refresh_queue_banner()
        self.on_feedback(f"Switched to {group_name} (RAM only).", "info")

    def _update_row_id_status(
        self,
        id_type_var: ctk.StringVar,
        id_entry: ctk.CTkEntry,
        status_lbl: ctk.CTkLabel,
    ) -> None:
        raw = id_entry.get().strip()
        ok, msg = validate_id_proof(id_type_var.get(), raw)
        if not raw:
            status_lbl.configure(
                text="Not saved",
                text_color=COLORS["text_subtle"],
                fg_color="transparent",
            )
        elif ok:
            status_lbl.configure(
                text=f" {msg} ",
                text_color=COLORS["success_text"],
                fg_color=COLORS["success_bg"],
            )
        else:
            status_lbl.configure(
                text=f" {msg} ",
                text_color=COLORS["danger_text"],
                fg_color=COLORS["danger_bg"],
            )

    def _render_rows(self, values: list[dict[str, str]]) -> None:
        for child in self.rows_container.winfo_children():
            child.destroy()
        self._pilgrim_rows.clear()

        for idx, val in enumerate(values):
            frame = ctk.CTkFrame(
                self.rows_container,
                fg_color=COLORS["bg_card_alt"],
                corner_radius=10,
                border_width=1,
                border_color=COLORS["border"],
            )
            frame.grid(row=idx, column=0, sticky="ew", pady=(0, 8))
            frame.grid_columnconfigure(1, weight=3)
            frame.grid_columnconfigure(3, weight=1)

            ctk.CTkLabel(
                frame,
                text=f"P{idx + 1}",
                font=font(12, "bold"),
                text_color=COLORS["text_on_gold"],
                fg_color=COLORS["gold"],
                width=34,
                height=30,
                corner_radius=8,
            ).grid(row=0, column=0, padx=(10, 6), pady=(10, 4))

            name_entry = ctk.CTkEntry(
                frame,
                placeholder_text=f"Pilgrim {idx + 1} Full Name (as on photo ID)",
                font=font(12, "normal"),
                fg_color=COLORS["bg_input"],
                text_color=COLORS["text_main"],
                border_color=COLORS["border_strong"],
                height=34,
                corner_radius=8,
            )
            name_entry.insert(0, val.get("name", ""))
            name_entry.bind("<KeyRelease>", lambda _e: self.refresh_queue_banner())
            name_entry.grid(row=0, column=1, sticky="ew", padx=4, pady=(10, 4))

            copy_name_btn = ctk.CTkButton(
                frame,
                text="Copy Name",
                font=font(11, "bold"),
                fg_color=COLORS["primary"],
                hover_color=COLORS["primary_hover"],
                text_color=COLORS["text_on_dark"],
                height=34,
                width=90,
                corner_radius=8,
            )
            copy_name_btn.configure(
                command=lambda ne=name_entry, b=copy_name_btn, i=idx: self._copy_sensitive_checked(
                    ne.get().strip(), f"Pilgrim {i + 1} name", b, "Copy Name"
                )
            )
            copy_name_btn.grid(row=0, column=2, padx=4, pady=(10, 4))

            age_entry = ctk.CTkEntry(
                frame,
                placeholder_text="Age",
                font=font(12, "normal"),
                fg_color=COLORS["bg_input"],
                text_color=COLORS["text_main"],
                border_color=COLORS["border_strong"],
                height=34,
                width=64,
                corner_radius=8,
            )
            age_entry.insert(0, val.get("age", ""))
            age_entry.bind("<KeyRelease>", lambda _e: self.refresh_queue_banner())
            age_entry.grid(row=0, column=3, sticky="ew", padx=4, pady=(10, 4))

            copy_age_btn = ctk.CTkButton(
                frame,
                text="Copy Age",
                font=font(11, "bold"),
                fg_color=COLORS["neutral_bg"],
                hover_color=COLORS["border"],
                text_color=COLORS["text_main"],
                height=34,
                width=78,
                corner_radius=8,
            )
            copy_age_btn.configure(
                command=lambda ae=age_entry, b=copy_age_btn, i=idx: self._copy_age(
                    ae.get().strip(), i + 1, b
                )
            )
            copy_age_btn.grid(row=0, column=4, padx=4, pady=(10, 4))

            gender_var = ctk.StringVar(
                value=val.get("gender", "Male")
                if val.get("gender") in GENDER_OPTIONS
                else "Male"
            )
            ctk.CTkOptionMenu(
                frame,
                variable=gender_var,
                values=GENDER_OPTIONS,
                font=font(11, "normal"),
                dropdown_font=font(11, "normal"),
                fg_color=COLORS["bg_input"],
                button_color=COLORS["primary"],
                button_hover_color=COLORS["primary_hover"],
                text_color=COLORS["text_main"],
                dropdown_fg_color=COLORS["bg_card"],
                dropdown_text_color=COLORS["text_main"],
                dropdown_hover_color=COLORS["neutral_bg"],
                corner_radius=8,
                width=112,
                height=34,
            ).grid(row=0, column=5, padx=4, pady=(10, 4))

            if len(values) > 1:
                ctk.CTkButton(
                    frame,
                    text="✕",
                    font=font(12, "bold"),
                    fg_color="transparent",
                    hover_color=COLORS["danger_bg"],
                    text_color=COLORS["danger_text"],
                    width=30,
                    height=30,
                    corner_radius=6,
                    command=lambda i=idx: self._remove_row(i),
                ).grid(row=0, column=6, padx=(2, 8), pady=(10, 4))

            # Second row: ID Type + Masked Photo ID (RAM only) + Live Checksum Pill
            id_type_var = ctk.StringVar(
                value=val.get("id_type", "Aadhaar")
                if val.get("id_type") in ID_TYPE_OPTIONS
                else "Aadhaar"
            )

            id_status_lbl = ctk.CTkLabel(
                frame,
                text="Not saved",
                font=font(10, "bold"),
                text_color=COLORS["text_subtle"],
                corner_radius=6,
                height=24,
            )

            id_entry = ctk.CTkEntry(
                frame,
                placeholder_text="Photo ID No. (masked • RAM only, Verhoeff validated)",
                font=font(12, "normal"),
                fg_color=COLORS["bg_input"],
                text_color=COLORS["text_main"],
                border_color=COLORS["border_strong"],
                height=32,
                corner_radius=8,
                show="" if self._show_ids else "•",
            )
            id_entry.insert(0, val.get("id_num", ""))

            id_type_menu = ctk.CTkOptionMenu(
                frame,
                variable=id_type_var,
                values=ID_TYPE_OPTIONS,
                font=font(10, "bold"),
                dropdown_font=font(11, "normal"),
                fg_color=COLORS["bg_input"],
                button_color=COLORS["gold"],
                button_hover_color=COLORS["gold_hover"],
                text_color=COLORS["text_main"],
                dropdown_fg_color=COLORS["bg_card"],
                dropdown_text_color=COLORS["text_main"],
                dropdown_hover_color=COLORS["neutral_bg"],
                corner_radius=7,
                width=112,
                height=32,
                command=lambda _v, tv=id_type_var, ie=id_entry, sl=id_status_lbl: self._update_row_id_status(
                    tv, ie, sl
                ),
            )
            id_type_menu.grid(row=1, column=0, columnspan=1, padx=(10, 4), pady=(0, 10))
            id_type_menu.configure(width=82)

            id_entry.bind(
                "<KeyRelease>",
                lambda _e, tv=id_type_var, ie=id_entry, sl=id_status_lbl: (
                    self._update_row_id_status(tv, ie, sl),
                    self.refresh_queue_banner(),
                ),
            )
            id_entry.grid(row=1, column=1, columnspan=3, sticky="ew", padx=4, pady=(0, 10))

            copy_id_btn = ctk.CTkButton(
                frame,
                text="Copy ID",
                font=font(11, "bold"),
                fg_color=COLORS["gold_soft_bg"],
                hover_color=COLORS["border"],
                text_color=COLORS["gold_soft_text"],
                height=32,
                width=78,
                corner_radius=8,
            )
            copy_id_btn.configure(
                command=lambda ie=id_entry, b=copy_id_btn, i=idx: self._copy_id(
                    ie.get().strip(), i + 1, b
                )
            )
            copy_id_btn.grid(row=1, column=4, padx=4, pady=(0, 10))

            id_status_lbl.grid(row=1, column=5, columnspan=2, sticky="w", padx=4, pady=(0, 10))
            self._update_row_id_status(id_type_var, id_entry, id_status_lbl)

            self._pilgrim_rows.append(
                {
                    "name_entry": name_entry,
                    "age_entry": age_entry,
                    "gender_var": gender_var,
                    "id_type_var": id_type_var,
                    "id_entry": id_entry,
                    "id_status_lbl": id_status_lbl,
                }
            )

    def _add_row(self) -> None:
        current = self._snapshot_current_rows()
        if len(current) >= 6:
            self.on_feedback(
                "Maximum 6 pilgrim rows shown (verify current TTD per-booking limit).",
                "warning",
            )
            return
        current.append(_empty_row())
        self._group_store[self._active_group] = current
        self._render_rows(current)
        self.refresh_queue_banner()

    def _remove_row(self, index: int) -> None:
        current = self._snapshot_current_rows()
        if len(current) <= 1 or index >= len(current):
            return
        current.pop(index)
        self._group_store[self._active_group] = current
        self._queue_index = 0
        self._render_rows(current)
        self.refresh_queue_banner()

    def sync_row_count_from_prep(self, *, initial: bool = False) -> None:
        prep = self.db.get_preparation()
        desired = max(1, min(6, int(prep.get("pilgrim_count", 2))))
        current = [] if initial else self._snapshot_current_rows()
        while len(current) < desired:
            current.append(_empty_row())
        if len(current) > desired:
            current = current[:desired]
        self._group_store[self._active_group] = current
        self._render_rows(current)
        self.refresh_queue_banner()
        if not initial:
            self.on_feedback(f"Synced {self._active_group} to {desired} pilgrim row(s).", "info")

    def run_preflight_audit(self) -> tuple[list[str], list[str]]:
        rows = self._snapshot_current_rows()
        errors, warnings = validate_pilgrim_rows(rows)
        self.audit_frame.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 8))

        if not errors and not warnings:
            self.audit_frame.configure(fg_color=COLORS["success_bg"])
            self.audit_label.configure(
                text=f"✓ All {len(rows)} pilgrim row(s) look ready (valid names, ages, ID checksums & no duplicates).",
                text_color=COLORS["success_text"],
            )
            self.on_feedback(f"Pre-flight check passed for all {len(rows)} pilgrim(s)!", "success")
        else:
            lines: list[str] = []
            if errors:
                lines.append("Errors to fix before booking:")
                lines.extend(f"  ✗ {e}" for e in errors)
            if warnings:
                lines.append("Reminders / Warnings:")
                lines.extend(f"  ! {w}" for w in warnings)
            if errors:
                self.audit_frame.configure(fg_color=COLORS["danger_bg"])
                self.audit_label.configure(text="\n".join(lines), text_color=COLORS["danger_text"])
                self.on_feedback(f"Pre-flight found {len(errors)} error(s) to fix.", "error")
            else:
                self.audit_frame.configure(fg_color=COLORS["warning_bg"])
                self.audit_label.configure(text="\n".join(lines), text_color=COLORS["warning_text"])
                self.on_feedback(f"No hard errors — {len(warnings)} reminder(s) shown.", "warning")
        return errors, warnings

    def clear_session(self) -> None:
        if self._pilgrim_rows:
            if not messagebox.askyesno(
                "Clear Session Sheet",
                "Erase all temporary pilgrim names, ages, Photo IDs, and contact fields across all groups from memory?",
            ):
                return
        prep = self.db.get_preparation()
        desired = max(1, min(6, int(prep.get("pilgrim_count", 2))))
        for name in GROUP_TEMPLATE_NAMES:
            self._group_store[name] = [_empty_row() for _ in range(desired)]
        for entry in self._contact_entries.values():
            entry.delete(0, "end")
        self._render_rows(self._group_store[self._active_group])
        self._queue_index = 0
        self.audit_frame.grid_forget()
        self.refresh_queue_banner()
        try:
            self.clipboard_clear()
        except Exception:
            pass
        self.on_feedback("All session-only RAM groups and contact fields wiped.", "info")

    def _on_include_ids_toggled(self) -> None:
        self._queue_index = 0
        self.refresh_queue_banner()

    def _toggle_show_ids(self) -> None:
        self._show_ids = not self._show_ids
        mask = "" if self._show_ids else "•"
        for row in self._pilgrim_rows:
            id_e: ctk.CTkEntry = row["id_entry"]  # type: ignore[assignment]
            id_e.configure(show=mask)

    def _copy_id(self, text: str, num: int, btn: ctk.CTkButton) -> None:
        if not text:
            self.on_feedback(f"Pilgrim {num} Photo ID is empty.", "warning")
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self._copied_count += 1
            self.on_feedback(
                f"Copied Pilgrim {num} ID — paste on ttdevasthanams.ap.gov.in only (clear Win+V after booking).",
                "success",
            )
            self._flash_copied(btn, "Copy ID")
        except Exception as exc:
            self.on_feedback(f"Clipboard unavailable: {exc}", "error")

    def wipe_memory_silent(self) -> None:
        """Called on app close to clear widgets immediately."""
        for row in self._pilgrim_rows:
            try:
                row["name_entry"].delete(0, "end")  # type: ignore[union-attr]
                row["age_entry"].delete(0, "end")  # type: ignore[union-attr]
                row["id_entry"].delete(0, "end")  # type: ignore[union-attr]
            except Exception:
                pass
        for entry in self._contact_entries.values():
            try:
                entry.delete(0, "end")
            except Exception:
                pass
        self._pilgrim_rows.clear()
        self._group_store.clear()

    def _copy_sensitive_checked(
        self,
        text: str,
        label: str,
        btn: ctk.CTkButton,
        default_label: str,
    ) -> None:
        if not text:
            self.on_feedback(f"{label} is empty — enter it first.", "warning")
            return
        ok, msg = validate_no_sensitive_data(text)
        if not ok:
            self.on_feedback(msg, "error")
            return
        self._copy_text(text, label)
        self._flash_copied(btn, default_label)

    def _copy_age(self, text: str, num: int, btn: ctk.CTkButton) -> None:
        if not text:
            self.on_feedback(f"Pilgrim {num} age is empty.", "warning")
            return
        if not text.isdigit() or not 1 <= int(text) <= 120:
            self.on_feedback(f"Pilgrim {num} age should be a whole number (1–120).", "error")
            return
        self._copy_text(text, f"Pilgrim {num} age")
        self._flash_copied(btn, "Copy Age")

    def _copy_text(self, text: str, label: str) -> None:
        if not text:
            self.on_feedback(f"{label} is empty.", "warning")
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self._copied_count += 1
            self.on_feedback(f"Copied {label} — press Ctrl+V on ttdevasthanams.ap.gov.in.", "success")
        except Exception as exc:
            self.on_feedback(f"Clipboard unavailable: {exc}", "error")

    def _flash_copied(self, btn: ctk.CTkButton, default_label: str) -> None:
        btn.configure(text="Copied ✓")
        try:
            self.after(1400, lambda: btn.winfo_exists() and btn.configure(text=default_label))
        except Exception:
            pass

    def _request_mini_mode(self) -> None:
        if self._on_mini_mode_cb is not None:
            self._on_mini_mode_cb()

    def get_queue(self) -> list[tuple[str, str]]:
        return build_copy_queue(
            self._snapshot_current_rows(),
            include_ids=bool(self._include_ids_var.get()),
        )

    def get_next_queue_label(self) -> str:
        queue = self.get_queue()
        if not queue:
            return "Queue empty"
        if self._queue_index >= len(queue):
            return "Done ✓ (↺ Reset)"
        lbl, _ = queue[self._queue_index]
        return f"Copy {lbl} ({self._queue_index + 1}/{len(queue)})"

    def refresh_queue_banner(self) -> None:
        queue = self.get_queue()
        if not queue:
            self.queue_status_label.configure(
                text="Fill Pilgrim Names & Ages below, then tap Copy Next → Ctrl+V repeatedly."
            )
            self.queue_sub_label.configure(
                text="Copies in order: P1 Name → P1 Age (→ P1 ID if enabled) → P2 Name → …"
            )
            self.copy_next_btn.configure(text="Copy Next  ▸")
            return
        if self._queue_index >= len(queue):
            self.queue_status_label.configure(text=f"All {len(queue)} fields copied ✓")
            self.queue_sub_label.configure(
                text="Tap ↺ Reset to start over, or complete OTP / CAPTCHA / payment manually on TTD portal."
            )
            self.copy_next_btn.configure(text="All Done ✓")
            return
        lbl, val = queue[self._queue_index]
        if lbl.endswith("ID"):
            tail = val[-4:] if len(val) >= 4 else "••"
            preview = f"•••• •••• {tail}"
        else:
            preview = val if len(val) <= 28 else val[:25] + "…"
        self.queue_status_label.configure(
            text=f"Ready ({self._queue_index + 1}/{len(queue)}): {lbl} — {preview}"
        )
        self.queue_sub_label.configure(
            text="Tap Copy Next (or press Ctrl+Shift+C here), then press Ctrl+V on ttdevasthanams.ap.gov.in."
        )
        self.copy_next_btn.configure(text=f"Copy {lbl}  ▸")

    def copy_next_in_queue(self) -> str:
        queue = self.get_queue()
        if not queue:
            self.on_feedback(
                "Add at least one valid Pilgrim Name or Age below first (no IDs/Aadhaar).",
                "warning",
            )
            self.refresh_queue_banner()
            return "empty"
        if self._queue_index >= len(queue):
            self._queue_index = 0
        lbl, val = queue[self._queue_index]
        self._copy_text(val, lbl)
        self._queue_index += 1
        self.refresh_queue_banner()
        return f"Copied {lbl}"

    def reset_queue(self) -> None:
        self._queue_index = 0
        self.refresh_queue_banner()
        self.on_feedback("Guided copy queue reset to P1 Name.", "info")

    def _save_ranked_dates(self) -> None:
        entries = [
            {"date": de.get().strip(), "slot": sv.get()}
            for de, sv in self._ranked_widgets
        ]
        ok, msg = self.db.save_ranked_dates(entries)
        self.on_feedback(msg, "success" if ok else "error")

    def _open_portal(self) -> None:
        ok, msg = open_official_portal()
        self.on_feedback(msg, "info" if ok else "error")
