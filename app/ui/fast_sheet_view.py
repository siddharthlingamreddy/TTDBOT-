"""Smart Pilgrim Manager (TTDBOT 2.0) — strictly non-sensitive profiles, zero ID numbers."""

from __future__ import annotations

import uuid
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any, Callable

import customtkinter as ctk

from app.config import GENDER_OPTIONS, ID_PROOF_TYPE_LABELS
from app.database import Database, validate_no_sensitive_data
from app.services import (
    build_printable_prep_sheet,
    get_pilgrim_missing_fields,
    validate_pilgrim_list,
)
from app.ui.theme import COLORS, font


class PilgrimManagerView(ctk.CTkScrollableFrame):
    """Add, edit, delete, select, group, validate, and export printable non-sensitive pilgrim lists."""

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        db: Database,
        *,
        on_changed: Callable[[], None],
        on_feedback: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.db = db
        self.on_changed = on_changed
        self.on_feedback = on_feedback
        self._editing_id: str | None = None
        self._group_filter = "All"

        self.grid_columnconfigure(0, weight=1)
        self._build_header()
        self._build_form_card()
        self._build_list_card()
        self.refresh_list()

    def _build_header(self) -> None:
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=4, pady=(2, 10))
        head.grid_columnconfigure(0, weight=1)

        tc = ctk.CTkFrame(head, fg_color="transparent")
        tc.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(tc, text="Smart Pilgrim Manager", font=font(22, "bold"), text_color=COLORS["text_main"]).pack(anchor="w")
        ctk.CTkLabel(
            tc,
            text="Manage non-sensitive family groups. Zero Aadhaar, passport, OTP, password, or payment numbers stored.",
            font=font(12, "normal"), text_color=COLORS["text_muted"],
        ).pack(anchor="w", pady=(2, 0))

        btns = ctk.CTkFrame(head, fg_color="transparent")
        btns.grid(row=0, column=1, sticky="e")
        ctk.CTkButton(
            btns, text="Validate Selected", font=font(12, "bold"),
            fg_color=COLORS["success_bg"], hover_color=COLORS["border"],
            text_color=COLORS["success_text"], corner_radius=8, height=34, width=136,
            command=self._validate_all,
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            btns, text="Export Prep Sheet", font=font(12, "bold"),
            fg_color=COLORS["gold"], hover_color=COLORS["gold_hover"],
            text_color=COLORS["text_on_gold"], corner_radius=8, height=34, width=140,
            command=self._export_printable,
        ).pack(side="left")

    def _build_form_card(self) -> None:
        card = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=14,
            border_width=1, border_color=COLORS["border"],
        )
        card.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 14))
        card.grid_columnconfigure((0, 1, 2), weight=1, uniform="pf")

        self.form_title = ctk.CTkLabel(card, text="Add Pilgrim (Non-Sensitive)", font=font(14, "bold"), text_color=COLORS["text_main"])
        self.form_title.grid(row=0, column=0, columnspan=3, sticky="w", padx=18, pady=(16, 8))

        self.name_entry = self._entry(card, "Full Name (as on offline ID)", 1, 0)
        self.age_entry = self._entry(card, "Age (1–120)", 1, 1)
        self.group_entry = self._entry(card, "Family Group (e.g., Parents, Friends)", 1, 2)
        self.group_entry.insert(0, "Family")

        self.gender_var = ctk.StringVar(value=GENDER_OPTIONS[0])
        ctk.CTkOptionMenu(
            card, variable=self.gender_var, values=GENDER_OPTIONS,
            font=font(12, "normal"), dropdown_font=font(12, "normal"),
            fg_color=COLORS["bg_input"], button_color=COLORS["primary"],
            button_hover_color=COLORS["primary_hover"], text_color=COLORS["text_main"],
            dropdown_fg_color=COLORS["bg_card"], dropdown_text_color=COLORS["text_main"],
            dropdown_hover_color=COLORS["neutral_bg"], height=36, corner_radius=8,
        ).grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 10))

        self.id_type_var = ctk.StringVar(value=ID_PROOF_TYPE_LABELS[0])
        ctk.CTkOptionMenu(
            card, variable=self.id_type_var, values=ID_PROOF_TYPE_LABELS,
            font=font(12, "normal"), dropdown_font=font(12, "normal"),
            fg_color=COLORS["bg_input"], button_color=COLORS["primary"],
            button_hover_color=COLORS["primary_hover"], text_color=COLORS["text_main"],
            dropdown_fg_color=COLORS["bg_card"], dropdown_text_color=COLORS["text_main"],
            dropdown_hover_color=COLORS["neutral_bg"], height=36, corner_radius=8,
        ).grid(row=2, column=1, sticky="ew", padx=10, pady=(0, 10))

        self.id_ready_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            card, text="Original photo ID ready offline (no number stored)",
            variable=self.id_ready_var, font=font(11, "bold"),
            text_color=COLORS["text_main"], fg_color=COLORS["success_bar"],
            hover_color=COLORS["primary"],
        ).grid(row=2, column=2, sticky="w", padx=10, pady=(0, 10))

        brow = ctk.CTkFrame(card, fg_color="transparent")
        brow.grid(row=3, column=0, columnspan=3, sticky="w", padx=18, pady=(2, 16))
        self.save_btn = ctk.CTkButton(
            brow, text="Add Pilgrim", font=font(12, "bold"),
            fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"], corner_radius=8, height=34, width=136,
            command=self._save_pilgrim,
        )
        self.save_btn.pack(side="left", padx=(0, 8))
        self.cancel_btn = ctk.CTkButton(
            brow, text="Cancel Edit", font=font(12, "normal"),
            fg_color=COLORS["neutral_bg"], hover_color=COLORS["border"],
            text_color=COLORS["text_main"], corner_radius=8, height=34, width=110,
            command=self._reset_form,
        )

    def _entry(self, parent: ctk.CTkBaseClass, placeholder: str, r: int, c: int) -> ctk.CTkEntry:
        pad_l = 18 if c == 0 else 10
        pad_r = 18 if c == 2 else 10
        e = ctk.CTkEntry(
            parent, placeholder_text=placeholder, font=font(12, "normal"),
            fg_color=COLORS["bg_input"], text_color=COLORS["text_main"],
            border_color=COLORS["border_strong"], height=36, corner_radius=8,
        )
        e.grid(row=r, column=c, sticky="ew", padx=(pad_l, pad_r), pady=(0, 10))
        return e

    def _build_list_card(self) -> None:
        self.list_card = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=14,
            border_width=1, border_color=COLORS["border"],
        )
        self.list_card.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 14))
        self.list_card.grid_columnconfigure(0, weight=1)

        head = ctk.CTkFrame(self.list_card, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 8))
        self.count_label = ctk.CTkLabel(head, text="0 Pilgrims (0 Selected)", font=font(14, "bold"), text_color=COLORS["text_main"])
        self.count_label.pack(side="left")

        self.filter_bar = ctk.CTkFrame(head, fg_color="transparent")
        self.filter_bar.pack(side="right")

        self.rows_box = ctk.CTkFrame(self.list_card, fg_color="transparent")
        self.rows_box.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 14))
        self.rows_box.grid_columnconfigure(0, weight=1)

    def _reset_form(self) -> None:
        self._editing_id = None
        self.form_title.configure(text="Add Pilgrim (Non-Sensitive)")
        self.save_btn.configure(text="Add Pilgrim")
        self.cancel_btn.pack_forget()
        self.name_entry.delete(0, "end")
        self.age_entry.delete(0, "end")
        self.group_entry.delete(0, "end")
        self.group_entry.insert(0, "Family")
        self.gender_var.set(GENDER_OPTIONS[0])
        self.id_type_var.set(ID_PROOF_TYPE_LABELS[0])
        self.id_ready_var.set(False)

    def _save_pilgrim(self) -> None:
        name = self.name_entry.get().strip()
        age = self.age_entry.get().strip()
        group = self.group_entry.get().strip() or "Family"
        if not name:
            self.on_feedback("Enter the pilgrim's full name.", "error")
            return
        for lbl, val in (("name", name), ("group", group)):
            ok, msg = validate_no_sensitive_data(val)
            if not ok:
                self.on_feedback(f"Blocked in {lbl}: {msg}", "error")
                return
        if age and (not age.isdigit() or not 1 <= int(age) <= 120):
            self.on_feedback("Age must be a whole number (1–120).", "error")
            return

        items = self.db.get_pilgrims()
        record: dict[str, Any] = {
            "id": self._editing_id or f"p_{uuid.uuid4().hex[:8]}",
            "name": name,
            "age": age,
            "gender": self.gender_var.get(),
            "group": group,
            "id_type_label": self.id_type_var.get(),
            "id_ready_offline": bool(self.id_ready_var.get()),
            "selected": True,
        }
        if self._editing_id:
            for idx, existing in enumerate(items):
                if existing["id"] == self._editing_id:
                    record["selected"] = existing.get("selected", True)
                    items[idx] = record
                    break
        else:
            items.append(record)

        ok, msg = self.db.save_pilgrims(items)
        if not ok:
            self.on_feedback(msg, "error")
            return
        self._reset_form()
        self.refresh_list()
        self.on_changed()
        self.on_feedback(msg, "success")

    def _edit_pilgrim(self, pilgrim_id: str) -> None:
        for p in self.db.get_pilgrims():
            if p["id"] == pilgrim_id:
                self._editing_id = pilgrim_id
                self.form_title.configure(text=f"Edit Pilgrim: {p['name']}")
                self.save_btn.configure(text="Save Changes")
                self.cancel_btn.pack(side="left")
                self.name_entry.delete(0, "end")
                self.name_entry.insert(0, str(p["name"]))
                self.age_entry.delete(0, "end")
                self.age_entry.insert(0, str(p["age"]))
                self.group_entry.delete(0, "end")
                self.group_entry.insert(0, str(p["group"]))
                self.gender_var.set(p["gender"] if p["gender"] in GENDER_OPTIONS else GENDER_OPTIONS[0])
                self.id_type_var.set(p["id_type_label"] if p["id_type_label"] in ID_PROOF_TYPE_LABELS else ID_PROOF_TYPE_LABELS[0])
                self.id_ready_var.set(bool(p.get("id_ready_offline", False)))
                return

    def _delete_pilgrim(self, pilgrim_id: str) -> None:
        if not messagebox.askyesno("Delete Pilgrim", "Remove this pilgrim profile from your local list?"):
            return
        items = [p for p in self.db.get_pilgrims() if p["id"] != pilgrim_id]
        self.db.save_pilgrims(items)
        if self._editing_id == pilgrim_id:
            self._reset_form()
        self.refresh_list()
        self.on_changed()
        self.on_feedback("Pilgrim removed.", "info")

    def _toggle_selected(self, pilgrim_id: str, val: bool) -> None:
        items = self.db.get_pilgrims()
        for p in items:
            if p["id"] == pilgrim_id:
                p["selected"] = val
        self.db.save_pilgrims(items)
        self.refresh_list()
        self.on_changed()

    def _select_group(self, grp: str) -> None:
        self._group_filter = grp
        self.refresh_list()

    def refresh_list(self) -> None:
        all_items = self.db.get_pilgrims()
        selected_count = sum(1 for p in all_items if p.get("selected", True))
        self.count_label.configure(
            text=f"{len(all_items)} Pilgrim{'s' if len(all_items) != 1 else ''}  •  {selected_count} Selected"
        )

        for c in self.filter_bar.winfo_children():
            c.destroy()
        groups = ["All"] + sorted({str(p.get("group", "Family")) for p in all_items})
        if self._group_filter not in groups:
            self._group_filter = "All"
        for g in groups:
            active = g == self._group_filter
            ctk.CTkButton(
                self.filter_bar, text=g, font=font(11, "bold"), height=26, corner_radius=12,
                fg_color=COLORS["primary"] if active else COLORS["neutral_bg"],
                hover_color=COLORS["primary_hover"] if active else COLORS["border"],
                text_color=COLORS["text_on_dark"] if active else COLORS["text_main"],
                command=lambda grp=g: self._select_group(grp),
            ).pack(side="left", padx=3)

        for c in self.rows_box.winfo_children():
            c.destroy()
        shown = all_items if self._group_filter == "All" else [p for p in all_items if p.get("group") == self._group_filter]

        if not shown:
            empty = ctk.CTkFrame(self.rows_box, fg_color=COLORS["bg_card_alt"], corner_radius=10)
            empty.grid(row=0, column=0, sticky="ew", pady=4)
            ctk.CTkLabel(
                empty,
                text="No pilgrims added yet. Add family or group members above (never enter ID numbers).",
                font=font(12, "normal"), text_color=COLORS["text_subtle"],
            ).pack(padx=16, pady=20)
            return

        for idx, p in enumerate(shown):
            missing = get_pilgrim_missing_fields(p)
            row = ctk.CTkFrame(
                self.rows_box, fg_color=COLORS["bg_card_alt"], corner_radius=10,
                border_width=1, border_color=COLORS["success_bar"] if not missing else COLORS["border"],
            )
            row.grid(row=idx, column=0, sticky="ew", pady=(0, 7))
            row.grid_columnconfigure(1, weight=1)

            sel_var = ctk.BooleanVar(value=bool(p.get("selected", True)))
            pid = str(p["id"])
            ctk.CTkCheckBox(
                row, text="", variable=sel_var, width=24, fg_color=COLORS["primary"],
                command=lambda i=pid, v=sel_var: self._toggle_selected(i, v.get()),
            ).grid(row=0, column=0, padx=(12, 4), pady=10)

            info = f"{p['name'] or '(Unnamed)'}  •  Age {p['age'] or '?'}  •  {p['gender']}  •  [{p['group']}]  •  {p['id_type_label']}"
            ctk.CTkLabel(row, text=info, font=font(12, "bold"), text_color=COLORS["text_main"], anchor="w").grid(row=0, column=1, sticky="w", padx=4, pady=10)

            badge_text = " READY ✓ " if not missing else f" Missing: {', '.join(missing)} "
            ctk.CTkLabel(
                row, text=badge_text, font=font(10, "bold"),
                text_color=COLORS["success_text"] if not missing else COLORS["warning_text"],
                fg_color=COLORS["success_bg"] if not missing else COLORS["warning_bg"],
                corner_radius=6, height=22,
            ).grid(row=0, column=2, padx=6, pady=10)

            ctk.CTkButton(
                row, text="Edit", font=font(11, "bold"), fg_color=COLORS["neutral_bg"],
                hover_color=COLORS["border"], text_color=COLORS["text_main"], height=28, width=54,
                corner_radius=7, command=lambda i=pid: self._edit_pilgrim(i),
            ).grid(row=0, column=3, padx=3, pady=10)

            ctk.CTkButton(
                row, text="Delete", font=font(11, "bold"), fg_color=COLORS["danger_bg"],
                hover_color=COLORS["border"], text_color=COLORS["danger_text"], height=28, width=62,
                corner_radius=7, command=lambda i=pid: self._delete_pilgrim(i),
            ).grid(row=0, column=4, padx=(3, 12), pady=10)

    def _validate_all(self) -> None:
        errors, warnings = validate_pilgrim_list(self.db.get_pilgrims())
        if not errors and not warnings:
            self.on_feedback("All selected pilgrims are complete and ready!", "success")
        elif errors:
            self.on_feedback(errors[0] + (f" (+{len(errors) - 1} more)" if len(errors) > 1 else ""), "error")
        else:
            self.on_feedback(warnings[0], "warning")

    def _export_printable(self) -> None:
        sheet = build_printable_prep_sheet(self.db)
        path = filedialog.asksaveasfilename(
            title="Save Printable Preparation Sheet",
            defaultextension=".txt",
            initialfile="ttd-march-2027-prep-sheet.txt",
            filetypes=[("Text file", "*.txt")],
        )
        if not path:
            return
        try:
            Path(path).write_text(sheet, encoding="utf-8")
            self.on_feedback("Printable preparation sheet saved (non-sensitive only).", "success")
        except Exception as exc:
            self.on_feedback(f"Failed to save prep sheet: {exc}", "error")
