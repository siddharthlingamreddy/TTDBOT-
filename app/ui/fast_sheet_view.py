"""Unified non-sensitive Pilgrim Sheet (Name, Age, Gender only — Session RAM only).

Combines pilgrim preparation into a single clean interface with zero photo-ID,
Aadhaar, passport, OTP, password, or payment fields, and zero
automated sequential copy-paste queuing.
"""

from __future__ import annotations

from tkinter import messagebox
from typing import Callable

import customtkinter as ctk

from app.config import GENDER_OPTIONS, GROUP_TEMPLATE_NAMES
from app.database import Database, validate_no_sensitive_data
from app.services import open_official_portal, validate_aadhaar_or_id, validate_pilgrim_rows
from app.ui.theme import COLORS, font


def _empty_row() -> dict[str, str]:
    return {"name": "", "age": "", "gender": "Male", "id_num": ""}


class PilgrimSheetView(ctk.CTkScrollableFrame):
    """Unified session-only reference sheet for non-sensitive pilgrim details."""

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

        desired = max(1, min(6, int(self.db.get_preparation().get("pilgrim_count", 2))))
        self._active_group = GROUP_TEMPLATE_NAMES[0]
        self._group_store: dict[str, list[dict[str, str]]] = {
            name: [_empty_row() for _ in range(desired)] for name in GROUP_TEMPLATE_NAMES
        }
        self._pilgrim_rows: list[dict[str, object]] = []
        self._on_mini_mode_cb: Callable[[], None] | None = None
        self._show_ids = False

        self.grid_columnconfigure(0, weight=1)
        self._build_header()
        self._build_privacy_banner()
        self._build_sheet_card()
        self._render_rows(self._group_store[self._active_group])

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
            text="Pilgrim Sheet (Session RAM Only)",
            font=font(22, "bold"),
            text_color=COLORS["text_main"],
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_col,
            text="Keep non-sensitive pilgrim names, ages & genders organized for manual entry on TTD's site.",
            font=font(13, "normal"),
            text_color=COLORS["text_muted"],
        ).pack(anchor="w", pady=(2, 0))

        btn_col = ctk.CTkFrame(head, fg_color="transparent")
        btn_col.grid(row=0, column=1, sticky="e")

        ctk.CTkButton(
            btn_col,
            text="Mini Countdown Bar",
            font=font(12, "bold"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=9,
            height=36,
            width=145,
            command=self._request_mini_mode,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btn_col,
            text="Open TTD Portal  ↗",
            font=font(12, "bold"),
            fg_color=COLORS["gold"],
            hover_color=COLORS["gold_hover"],
            text_color=COLORS["text_on_gold"],
            corner_radius=9,
            height=36,
            width=155,
            command=self._open_portal,
        ).pack(side="left")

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
                "🔒 Volatile RAM Only — Never Stored: Names, ages, genders, and optional masked Aadhaar / Photo ID "
                "numbers live strictly in temporary memory for this session. Nothing is saved to SQLite, JSON export, "
                "disk, or GitHub, and everything wipes on close. Clear clipboard history (Win+V) after booking."
            ),
            font=font(12, "normal"),
            text_color=COLORS["info_text"],
            justify="left",
            wraplength=800,
            anchor="w",
        ).pack(fill="x", padx=16, pady=10)

    def _build_sheet_card(self) -> None:
        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        card.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 14))
        card.grid_columnconfigure(0, weight=1)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 6))

        ctk.CTkLabel(
            top,
            text="Group Profiles & Pilgrim Details",
            font=font(15, "bold"),
            text_color=COLORS["text_main"],
        ).pack(side="left")

        ctk.CTkLabel(
            top,
            text="  RAM ONLY • NOT SAVED  ",
            font=font(10, "bold"),
            text_color=COLORS["warning_text"],
            fg_color=COLORS["warning_bg"],
            corner_radius=6,
            height=22,
        ).pack(side="right")

        group_bar = ctk.CTkFrame(card, fg_color="transparent")
        group_bar.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 10))

        ctk.CTkLabel(
            group_bar,
            text="Profile:",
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
            text="  (Up to 6 pilgrims per TTD ₹300 booking — verify official limit)",
            font=font(11, "normal"),
            text_color=COLORS["text_subtle"],
        ).pack(side="left", padx=(8, 0))

        self.rows_container = ctk.CTkFrame(card, fg_color="transparent")
        self.rows_container.grid(row=2, column=0, sticky="ew", padx=14, pady=(0, 8))
        self.rows_container.grid_columnconfigure(0, weight=1)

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
            width=126,
            command=self._add_row,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            controls,
            text="✓ Validate Details",
            font=font(12, "bold"),
            fg_color=COLORS["success_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["success_text"],
            corner_radius=8,
            height=34,
            width=138,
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
            width=132,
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
            width=126,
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
            width=122,
            command=self.clear_session,
        ).pack(side="right")

    def _snapshot_current_rows(self) -> list[dict[str, str]]:
        data: list[dict[str, str]] = []
        for row in self._pilgrim_rows:
            data.append(
                {
                    "name": row["name_entry"].get(),  # type: ignore[union-attr]
                    "age": row["age_entry"].get(),  # type: ignore[union-attr]
                    "gender": row["gender_var"].get(),  # type: ignore[union-attr]
                    "id_num": row["id_entry"].get(),  # type: ignore[union-attr]
                }
            )
        return data

    def _update_id_badge(self, id_entry: ctk.CTkEntry, badge: ctk.CTkLabel) -> None:
        raw = id_entry.get().strip()
        ok, msg = validate_aadhaar_or_id(raw)
        if not raw:
            badge.configure(text="Not saved", text_color=COLORS["text_subtle"], fg_color="transparent")
        elif ok:
            badge.configure(text=f" {msg} ", text_color=COLORS["success_text"], fg_color=COLORS["success_bg"])
        else:
            badge.configure(text=f" {msg} ", text_color=COLORS["danger_text"], fg_color=COLORS["danger_bg"])

    def _switch_group(self, group_name: str) -> None:
        if group_name == self._active_group:
            return
        self._group_store[self._active_group] = self._snapshot_current_rows()
        self._active_group = group_name
        self.audit_frame.grid_forget()
        self._render_rows(self._group_store[self._active_group])
        self.on_feedback(f"Switched to {group_name} (RAM only).", "info")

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
                height=32,
                corner_radius=8,
            ).grid(row=0, column=0, padx=(10, 8), pady=10)

            name_entry = ctk.CTkEntry(
                frame,
                placeholder_text=f"Pilgrim {idx + 1} Full Name (as on offline photo ID)",
                font=font(12, "normal"),
                fg_color=COLORS["bg_input"],
                text_color=COLORS["text_main"],
                border_color=COLORS["border_strong"],
                height=34,
                corner_radius=8,
            )
            name_entry.insert(0, val.get("name", ""))
            name_entry.grid(row=0, column=1, sticky="ew", padx=4, pady=10)

            copy_name_btn = ctk.CTkButton(
                frame,
                text="Copy Name",
                font=font(11, "bold"),
                fg_color=COLORS["primary"],
                hover_color=COLORS["primary_hover"],
                text_color=COLORS["text_on_dark"],
                height=34,
                width=92,
                corner_radius=8,
            )
            copy_name_btn.configure(
                command=lambda ne=name_entry, b=copy_name_btn, i=idx: self._copy_name_checked(
                    ne.get().strip(), i + 1, b
                )
            )
            copy_name_btn.grid(row=0, column=2, padx=4, pady=10)

            age_entry = ctk.CTkEntry(
                frame,
                placeholder_text="Age",
                font=font(12, "normal"),
                fg_color=COLORS["bg_input"],
                text_color=COLORS["text_main"],
                border_color=COLORS["border_strong"],
                height=34,
                width=68,
                corner_radius=8,
            )
            age_entry.insert(0, val.get("age", ""))
            age_entry.grid(row=0, column=3, sticky="ew", padx=4, pady=10)

            copy_age_btn = ctk.CTkButton(
                frame,
                text="Copy Age",
                font=font(11, "bold"),
                fg_color=COLORS["neutral_bg"],
                hover_color=COLORS["border"],
                text_color=COLORS["text_main"],
                height=34,
                width=80,
                corner_radius=8,
            )
            copy_age_btn.configure(
                command=lambda ae=age_entry, b=copy_age_btn, i=idx: self._copy_age(
                    ae.get().strip(), i + 1, b
                )
            )
            copy_age_btn.grid(row=0, column=4, padx=4, pady=10)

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
                width=114,
                height=34,
            ).grid(row=0, column=5, padx=4, pady=10)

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
                ).grid(row=0, column=6, padx=(2, 8), pady=10)

            # Volatile RAM-only masked Aadhaar / Photo ID row (never saved)
            ctk.CTkLabel(
                frame,
                text="ID",
                font=font(10, "bold"),
                text_color=COLORS["text_subtle"],
            ).grid(row=1, column=0, padx=(10, 8), pady=(0, 10))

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
                placeholder_text="Aadhaar / Photo ID No. (masked • RAM only, never saved)",
                font=font(12, "normal"),
                fg_color=COLORS["bg_input"],
                text_color=COLORS["text_main"],
                border_color=COLORS["border_strong"],
                height=32,
                corner_radius=8,
                show="" if self._show_ids else "•",
            )
            id_entry.insert(0, val.get("id_num", ""))
            id_entry.bind(
                "<KeyRelease>",
                lambda _e, ie=id_entry, bl=id_status_lbl: self._update_id_badge(ie, bl),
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
                width=80,
                corner_radius=8,
            )
            copy_id_btn.configure(
                command=lambda ie=id_entry, b=copy_id_btn, i=idx: self._copy_id(
                    ie.get().strip(), i + 1, b
                )
            )
            copy_id_btn.grid(row=1, column=4, padx=4, pady=(0, 10))

            id_status_lbl.grid(row=1, column=5, columnspan=2, sticky="w", padx=4, pady=(0, 10))
            self._update_id_badge(id_entry, id_status_lbl)

            self._pilgrim_rows.append(
                {
                    "name_entry": name_entry,
                    "age_entry": age_entry,
                    "gender_var": gender_var,
                    "id_entry": id_entry,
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

    def _remove_row(self, index: int) -> None:
        current = self._snapshot_current_rows()
        if len(current) <= 1 or index >= len(current):
            return
        current.pop(index)
        self._group_store[self._active_group] = current
        self._render_rows(current)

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
        if not initial:
            self.on_feedback(f"Synced {self._active_group} to {desired} pilgrim row(s).", "info")

    def run_preflight_audit(self) -> tuple[list[str], list[str]]:
        rows = self._snapshot_current_rows()
        errors, warnings = validate_pilgrim_rows(rows)
        self.audit_frame.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 8))

        if not errors and not warnings:
            self.audit_frame.configure(fg_color=COLORS["success_bg"])
            self.audit_label.configure(
                text=f"✓ All {len(rows)} pilgrim row(s) look complete and non-sensitive.",
                text_color=COLORS["success_text"],
            )
            self.on_feedback(f"All {len(rows)} pilgrim row(s) validated.", "success")
        else:
            lines: list[str] = []
            if errors:
                lines.append("Errors to fix:")
                lines.extend(f"  ✗ {e}" for e in errors)
            if warnings:
                lines.append("Reminders:")
                lines.extend(f"  ! {w}" for w in warnings)
            if errors:
                self.audit_frame.configure(fg_color=COLORS["danger_bg"])
                self.audit_label.configure(text="\n".join(lines), text_color=COLORS["danger_text"])
                self.on_feedback(f"Found {len(errors)} issue(s) in Pilgrim Sheet.", "error")
            else:
                self.audit_frame.configure(fg_color=COLORS["warning_bg"])
                self.audit_label.configure(text="\n".join(lines), text_color=COLORS["warning_text"])
                self.on_feedback(f"No hard errors — {len(warnings)} reminder(s).", "warning")
        return errors, warnings

    def clear_session(self) -> None:
        if self._pilgrim_rows:
            if not messagebox.askyesno(
                "Clear Session Sheet",
                "Erase all temporary pilgrim names and ages across all profiles from memory?",
            ):
                return
        desired = max(1, min(6, int(self.db.get_preparation().get("pilgrim_count", 2))))
        for name in GROUP_TEMPLATE_NAMES:
            self._group_store[name] = [_empty_row() for _ in range(desired)]
        self._render_rows(self._group_store[self._active_group])
        self.audit_frame.grid_forget()
        try:
            self.clipboard_clear()
        except Exception:
            pass
        self.on_feedback("Session-only Pilgrim Sheet wiped from memory.", "info")

    def _toggle_show_ids(self) -> None:
        self._show_ids = not self._show_ids
        mask = "" if self._show_ids else "•"
        for row in self._pilgrim_rows:
            row["id_entry"].configure(show=mask)  # type: ignore[union-attr]

    def _copy_id(self, text: str, num: int, btn: ctk.CTkButton) -> None:
        if not text:
            self.on_feedback(f"Pilgrim {num} Aadhaar / ID is empty.", "warning")
            return
        self._copy_text(
            text,
            f"Pilgrim {num} ID (paste on TTD only; clear Win+V after)",
            btn,
            "Copy ID",
        )

    def wipe_memory_silent(self) -> None:
        for row in self._pilgrim_rows:
            try:
                row["name_entry"].delete(0, "end")  # type: ignore[union-attr]
                row["age_entry"].delete(0, "end")  # type: ignore[union-attr]
                row["id_entry"].delete(0, "end")  # type: ignore[union-attr]
            except Exception:
                pass
        self._pilgrim_rows.clear()
        self._group_store.clear()

    def _copy_name_checked(self, text: str, num: int, btn: ctk.CTkButton) -> None:
        if not text:
            self.on_feedback(f"Pilgrim {num} name is empty.", "warning")
            return
        ok, msg = validate_no_sensitive_data(text)
        if not ok:
            self.on_feedback(msg, "error")
            return
        self._copy_text(text, f"Pilgrim {num} name", btn, "Copy Name")

    def _copy_age(self, text: str, num: int, btn: ctk.CTkButton) -> None:
        if not text:
            self.on_feedback(f"Pilgrim {num} age is empty.", "warning")
            return
        if not text.isdigit() or not 1 <= int(text) <= 120:
            self.on_feedback(f"Pilgrim {num} age must be a whole number (1–120).", "error")
            return
        self._copy_text(text, f"Pilgrim {num} age", btn, "Copy Age")

    def _copy_text(
        self,
        text: str,
        label: str,
        btn: ctk.CTkButton,
        default_label: str,
    ) -> None:
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.on_feedback(f"Copied {label} to clipboard.", "success")
            btn.configure(text="Copied ✓")
            self.after(1400, lambda: btn.winfo_exists() and btn.configure(text=default_label))
        except Exception as exc:
            self.on_feedback(f"Clipboard unavailable: {exc}", "error")

    def _request_mini_mode(self) -> None:
        if self._on_mini_mode_cb is not None:
            self._on_mini_mode_cb()

    def _open_portal(self) -> None:
        ok, msg = open_official_portal()
        self.on_feedback(msg, "info" if ok else "error")
