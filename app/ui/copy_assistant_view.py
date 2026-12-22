"""Copy-First desktop view: Pilgrim Copy Centre, Date & Slot Manager, and compact Booking Mode."""

from __future__ import annotations

import uuid
from tkinter import messagebox
from typing import Any, Callable

import customtkinter as ctk

from app.config import GENDER_OPTIONS, ID_PROOF_TYPE_LABELS, OFFICIAL_PORTAL_URL, TIME_SLOT_OPTIONS
from app.database import Database, validate_no_sensitive_data
from app.services import open_official_portal
from app.ui.theme import COLORS, font


class CopyAssistantView(ctk.CTkScrollableFrame):
    """Streamlined single-screen copy assistant + compact Booking Mode dock."""

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        db: Database,
        *,
        on_feedback: Callable[[str, str], None],
        on_toggle_booking_mode: Callable[[bool], None],
    ) -> None:
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.db = db
        self.on_feedback = on_feedback
        self.on_toggle_booking_mode = on_toggle_booking_mode

        # STRICTLY IN-MEMORY RAM ONLY — never saved to SQLite or logs.
        self._session_ids: dict[str, str] = {}
        self._editing_id: str | None = None
        self._group_filter = "All"
        self._search_text = ""
        self._active_id: str | None = None
        self._booking_mode = False
        self._form_open = False
        self._form_id_visible = False

        self.grid_columnconfigure(0, weight=1)
        self._build_sections()
        self.refresh_all()

    def _build_sections(self) -> None:
        # Section 1: Pilgrim Copy Centre
        self.pilgrim_card = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=12,
            border_width=1, border_color=COLORS["border"],
        )
        self.pilgrim_card.grid(row=0, column=0, sticky="ew", padx=4, pady=(0, 12))
        self.pilgrim_card.grid_columnconfigure(0, weight=1)

        phead = ctk.CTkFrame(self.pilgrim_card, fg_color="transparent")
        phead.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 10))
        phead.grid_columnconfigure(0, weight=1)

        tcol = ctk.CTkFrame(phead, fg_color="transparent")
        tcol.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(tcol, text="PILGRIM COPY CENTRE", font=font(10, "bold"), text_color=COLORS["gold"]).pack(anchor="w")
        ctk.CTkLabel(tcol, text="Copy pilgrim details quickly", font=font(16, "bold"), text_color=COLORS["text_main"]).pack(anchor="w")

        self.top_btn_row = ctk.CTkFrame(phead, fg_color="transparent")
        self.top_btn_row.grid(row=0, column=1, sticky="e")
        ctk.CTkButton(
            self.top_btn_row, text="+ Add Pilgrim", font=font(12, "bold"),
            fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"], height=32, width=118, corner_radius=8,
            command=lambda: self._open_form(None),
        ).pack(side="left", padx=(0, 6))
        self.clear_ids_top_btn = ctk.CTkButton(
            self.top_btn_row, text="Clear IDs (RAM)", font=font(11, "bold"),
            fg_color=COLORS["danger_bg"], hover_color=COLORS["border"],
            text_color=COLORS["danger_text"], height=32, width=112, corner_radius=8,
            command=self._clear_session_ids,
        )

        # Collapsible Add/Edit Form
        self.form_frame = ctk.CTkFrame(
            self.pilgrim_card, fg_color=COLORS["bg_card_alt"], corner_radius=10,
            border_width=1, border_color=COLORS["border_strong"],
        )
        self.form_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="cf")

        self.form_title = ctk.CTkLabel(self.form_frame, text="Add Pilgrim", font=font(13, "bold"), text_color=COLORS["text_main"])
        self.form_title.grid(row=0, column=0, columnspan=2, sticky="w", padx=14, pady=(12, 8))
        ctk.CTkButton(
            self.form_frame, text="Cancel", font=font(11, "normal"),
            fg_color=COLORS["neutral_bg"], hover_color=COLORS["border"],
            text_color=COLORS["text_main"], height=26, width=68, corner_radius=6,
            command=self._close_form,
        ).grid(row=0, column=2, sticky="e", padx=14, pady=(12, 8))

        self.f_name = ctk.CTkEntry(self.form_frame, placeholder_text="Full Name *", height=34, font=font(12, "normal"), fg_color=COLORS["bg_input"], text_color=COLORS["text_main"])
        self.f_name.grid(row=1, column=0, sticky="ew", padx=(14, 6), pady=(0, 8))

        self.f_age = ctk.CTkEntry(self.form_frame, placeholder_text="Age (1–120) *", height=34, font=font(12, "normal"), fg_color=COLORS["bg_input"], text_color=COLORS["text_main"])
        self.f_age.grid(row=1, column=1, sticky="ew", padx=6, pady=(0, 8))

        self.f_gender = ctk.StringVar(value=GENDER_OPTIONS[0])
        ctk.CTkOptionMenu(
            self.form_frame, variable=self.f_gender, values=GENDER_OPTIONS, height=34,
            font=font(12, "normal"), fg_color=COLORS["bg_input"], button_color=COLORS["primary"],
            text_color=COLORS["text_main"], dropdown_fg_color=COLORS["bg_card"], dropdown_text_color=COLORS["text_main"],
        ).grid(row=1, column=2, sticky="ew", padx=(6, 14), pady=(0, 8))

        self.f_group = ctk.CTkEntry(self.form_frame, placeholder_text="Family Group", height=34, font=font(12, "normal"), fg_color=COLORS["bg_input"], text_color=COLORS["text_main"])
        self.f_group.grid(row=2, column=0, sticky="ew", padx=(14, 6), pady=(0, 8))

        self.f_id_type = ctk.StringVar(value=ID_PROOF_TYPE_LABELS[0])
        ctk.CTkOptionMenu(
            self.form_frame, variable=self.f_id_type, values=ID_PROOF_TYPE_LABELS, height=34,
            font=font(12, "normal"), fg_color=COLORS["bg_input"], button_color=COLORS["primary"],
            text_color=COLORS["text_main"], dropdown_fg_color=COLORS["bg_card"], dropdown_text_color=COLORS["text_main"],
        ).grid(row=2, column=1, sticky="ew", padx=6, pady=(0, 8))

        id_wrap = ctk.CTkFrame(self.form_frame, fg_color="transparent")
        id_wrap.grid(row=2, column=2, sticky="ew", padx=(6, 14), pady=(0, 8))
        id_wrap.grid_columnconfigure(0, weight=1)
        self.f_id_num = ctk.CTkEntry(id_wrap, placeholder_text="ID # (RAM only)", show="•", height=34, font=font(12, "normal"), fg_color=COLORS["bg_input"], text_color=COLORS["text_main"])
        self.f_id_num.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        self.f_id_vis_btn = ctk.CTkButton(id_wrap, text="Show", width=48, height=34, font=font(11, "bold"), fg_color=COLORS["neutral_bg"], text_color=COLORS["text_main"], command=self._toggle_form_id_vis)
        self.f_id_vis_btn.grid(row=0, column=1)

        f_foot = ctk.CTkFrame(self.form_frame, fg_color="transparent")
        f_foot.grid(row=3, column=0, columnspan=3, sticky="ew", padx=14, pady=(2, 12))
        f_foot.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            f_foot, text="ID Number stays in RAM only & is excluded from COPY ALL.",
            font=font(11, "normal"), text_color=COLORS["text_muted"],
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(
            f_foot, text="Save Pilgrim", font=font(12, "bold"),
            fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"], height=32, width=124, corner_radius=8,
            command=self._save_pilgrim,
        ).grid(row=0, column=1, sticky="e")

        # Search + Group Filter Toolbar
        self.toolbar = ctk.CTkFrame(self.pilgrim_card, fg_color="transparent")
        self.toolbar.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 10))
        self.toolbar.grid_columnconfigure(0, weight=1)

        self.search_entry = ctk.CTkEntry(
            self.toolbar, placeholder_text="Search pilgrims by name...", height=34,
            font=font(12, "normal"), fg_color=COLORS["bg_input"], text_color=COLORS["text_main"],
        )
        self.search_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.search_entry.bind("<KeyRelease>", self._on_search_change)

        self.group_var = ctk.StringVar(value="All")
        self.group_menu = ctk.CTkOptionMenu(
            self.toolbar, variable=self.group_var, values=["All"], height=34, width=140,
            font=font(12, "normal"), fg_color=COLORS["bg_input"], button_color=COLORS["primary"],
            text_color=COLORS["text_main"], dropdown_fg_color=COLORS["bg_card"], dropdown_text_color=COLORS["text_main"],
            command=self._on_group_change,
        )
        self.group_menu.grid(row=0, column=1, sticky="e")

        # Active Pilgrim Spotlight
        self.spotlight_box = ctk.CTkFrame(self.pilgrim_card, fg_color="transparent")
        self.spotlight_box.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 10))
        self.spotlight_box.grid_columnconfigure(0, weight=1)

        # Queue list
        self.queue_box = ctk.CTkFrame(self.pilgrim_card, fg_color="transparent")
        self.queue_box.grid(row=4, column=0, sticky="ew", padx=16, pady=(0, 14))
        self.queue_box.grid_columnconfigure(0, weight=1)

        # Section 2: Date & Slot Manager
        self.dates_card = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=12,
            border_width=1, border_color=COLORS["border"],
        )
        self.dates_card.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 12))
        self.dates_card.grid_columnconfigure((0, 1, 2), weight=1, uniform="dc")

        ctk.CTkLabel(self.dates_card, text="DATE & SLOT MANAGER", font=font(10, "bold"), text_color=COLORS["gold"]).grid(row=0, column=0, columnspan=3, sticky="w", padx=16, pady=(14, 2))
        ctk.CTkLabel(self.dates_card, text="No live availability — choose the actual available date & time on ttdevasthanams.ap.gov.in.", font=font(11, "normal"), text_color=COLORS["text_muted"]).grid(row=1, column=0, columnspan=3, sticky="w", padx=16, pady=(0, 10))

        self.date_entries: list[ctk.CTkEntry] = []
        self.date_use_btns: list[ctk.CTkButton] = []
        for idx, lbl in enumerate(("1st Preferred Date", "2nd Preferred Date", "3rd Preferred Date")):
            box = ctk.CTkFrame(self.dates_card, fg_color=COLORS["bg_card_alt"], corner_radius=8, border_width=1, border_color=COLORS["border"])
            box.grid(row=2, column=idx, sticky="ew", padx=(16 if idx == 0 else 5, 16 if idx == 2 else 5), pady=(0, 10))
            ctk.CTkLabel(box, text=lbl, font=font(11, "bold"), text_color=COLORS["text_main"]).pack(anchor="w", padx=10, pady=(8, 4))
            e = ctk.CTkEntry(box, placeholder_text="YYYY-MM-DD", height=32, font=font(12, "normal"), fg_color=COLORS["bg_input"], text_color=COLORS["text_main"])
            e.pack(fill="x", padx=10, pady=(0, 6))
            self.date_entries.append(e)
            brow = ctk.CTkFrame(box, fg_color="transparent")
            brow.pack(fill="x", padx=10, pady=(0, 8))
            ub = ctk.CTkButton(brow, text="Use This", height=26, width=74, font=font(11, "bold"), fg_color=COLORS["neutral_bg"], text_color=COLORS["text_main"], command=lambda i=idx: self._select_date_idx(i))
            ub.pack(side="left", padx=(0, 6))
            self.date_use_btns.append(ub)
            ctk.CTkButton(brow, text="Copy", height=26, width=58, font=font(11, "bold"), fg_color=COLORS["neutral_bg"], text_color=COLORS["text_main"], command=lambda i=idx: self._copy(self.date_entries[i].get().strip(), f"Date #{i + 1}")).pack(side="left")

        self.pref_slot_var = ctk.StringVar(value=TIME_SLOT_OPTIONS[1])
        self.backup_slot_var = ctk.StringVar(value=TIME_SLOT_OPTIONS[0])

        srow = ctk.CTkFrame(self.dates_card, fg_color="transparent")
        srow.grid(row=3, column=0, columnspan=3, sticky="ew", padx=16, pady=(0, 10))
        srow.grid_columnconfigure((0, 1), weight=1, uniform="sl")

        left_s = ctk.CTkFrame(srow, fg_color="transparent")
        left_s.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkLabel(left_s, text="Preferred Time Slot", font=font(11, "bold"), text_color=COLORS["text_muted"]).pack(anchor="w")
        ctk.CTkOptionMenu(left_s, variable=self.pref_slot_var, values=TIME_SLOT_OPTIONS, height=32, font=font(12, "normal"), fg_color=COLORS["bg_input"], button_color=COLORS["primary"], text_color=COLORS["text_main"], dropdown_fg_color=COLORS["bg_card"], dropdown_text_color=COLORS["text_main"]).pack(fill="x", pady=(2, 0))

        right_s = ctk.CTkFrame(srow, fg_color="transparent")
        right_s.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        ctk.CTkLabel(right_s, text="Backup Time Slot", font=font(11, "bold"), text_color=COLORS["text_muted"]).pack(anchor="w")
        ctk.CTkOptionMenu(right_s, variable=self.backup_slot_var, values=TIME_SLOT_OPTIONS, height=32, font=font(12, "normal"), fg_color=COLORS["bg_input"], button_color=COLORS["primary"], text_color=COLORS["text_main"], dropdown_fg_color=COLORS["bg_card"], dropdown_text_color=COLORS["text_main"]).pack(fill="x", pady=(2, 0))

        d_actions = ctk.CTkFrame(self.dates_card, fg_color="transparent")
        d_actions.grid(row=4, column=0, columnspan=3, sticky="w", padx=16, pady=(0, 14))
        ctk.CTkButton(d_actions, text="Save Dates & Slots", height=32, width=150, font=font(12, "bold"), fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"], text_color=COLORS["text_on_dark"], command=self._save_dates_slots).pack(side="left", padx=(0, 8))
        ctk.CTkButton(d_actions, text="Copy Preferred Slot", height=32, width=140, font=font(11, "bold"), fg_color=COLORS["neutral_bg"], text_color=COLORS["text_main"], command=lambda: self._copy(self.pref_slot_var.get(), "Preferred Slot")).pack(side="left")

        # Section 3: Booking Mode & Privacy Footer (hidden in compact mode)
        self.bm_card = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=12,
            border_width=1, border_color=COLORS["border"],
        )
        self.bm_card.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 12))
        self.bm_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self.bm_card, text="BOOKING MODE", font=font(10, "bold"), text_color=COLORS["gold"]).grid(row=0, column=0, sticky="w", padx=16, pady=(14, 2))
        ctk.CTkLabel(self.bm_card, text="Shrink this window beside your browser on ttdevasthanams.ap.gov.in with Previous/Next and quick Copy buttons.", font=font(12, "normal"), text_color=COLORS["text_muted"]).grid(row=1, column=0, sticky="w", padx=16, pady=(0, 10))
        bmb = ctk.CTkFrame(self.bm_card, fg_color="transparent")
        bmb.grid(row=2, column=0, sticky="w", padx=16, pady=(0, 14))
        ctk.CTkButton(bmb, text="Enter Booking Mode", height=36, width=170, font=font(12, "bold"), fg_color=COLORS["gold"], hover_color=COLORS["gold_hover"], text_color=COLORS["text_on_gold"], command=lambda: self.on_toggle_booking_mode(True)).pack(side="left", padx=(0, 8))
        ctk.CTkButton(bmb, text="Open Official TTD ↗", height=36, width=165, font=font(12, "bold"), fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"], text_color=COLORS["text_on_dark"], command=self._open_portal).pack(side="left", padx=(0, 8))
        ctk.CTkButton(bmb, text="Clear All Data", height=36, width=120, font=font(12, "bold"), fg_color=COLORS["danger_bg"], text_color=COLORS["danger_text"], command=self._clear_all_data).pack(side="left")

        ctk.CTkLabel(
            self,
            text="Local storage: Names, ages, genders, groups, ID types, dates & slots are saved unencrypted in SQLite (data/ttd_assistant.db). Optional ID numbers stay in RAM only.",
            font=font(11, "normal"), text_color=COLORS["text_subtle"], wraplength=820, justify="left",
        ).grid(row=3, column=0, sticky="w", padx=8, pady=(0, 10))

    def set_booking_mode(self, enabled: bool) -> None:
        self._booking_mode = enabled
        if enabled:
            self._close_form()
            self.top_btn_row.grid_forget()
            self.search_entry.grid_forget()
            self.queue_box.grid_forget()
            self.dates_card.grid_forget()
            self.bm_card.grid_forget()
        else:
            self.top_btn_row.grid(row=0, column=1, sticky="e")
            self.search_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
            self.queue_box.grid(row=4, column=0, sticky="ew", padx=16, pady=(0, 14))
            self.dates_card.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 12))
            self.bm_card.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 12))
        self.refresh_all()

    def _open_portal(self) -> None:
        ok, msg = open_official_portal(OFFICIAL_PORTAL_URL)
        self.on_feedback(msg, "success" if ok else "warning")

    def _copy(self, text: str, label: str) -> None:
        val = (text or "").strip()
        if not val:
            self.on_feedback(f"{label} is empty.", "warning")
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(val)
            self.update_idletasks()
            self.on_feedback(f"Copied {label} ✓ (paste manually; type if TTD blocks paste).", "success")
        except Exception as exc:
            self.on_feedback(f"Clipboard failed ({exc}) — copy {label} manually.", "error")

    def _copy_all_non_sensitive(self, p: dict[str, Any]) -> None:
        block = f"Name: {p['name']}\nAge: {p['age']}\nGender: {p['gender']}\nID Type: {p['id_type_label']}"
        self._copy(block, f"{p['name']} (non-sensitive)")

    def _toggle_form_id_vis(self) -> None:
        self._form_id_visible = not self._form_id_visible
        self.f_id_num.configure(show="" if self._form_id_visible else "•")
        self.f_id_vis_btn.configure(text="Hide" if self._form_id_visible else "Show")

    def _open_form(self, pilgrim: dict[str, Any] | None) -> None:
        self._form_open = True
        self.form_frame.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 12))
        self._form_id_visible = False
        self.f_id_num.configure(show="•")
        self.f_id_vis_btn.configure(text="Show")
        self.f_name.delete(0, "end")
        self.f_age.delete(0, "end")
        self.f_group.delete(0, "end")
        self.f_id_num.delete(0, "end")
        if pilgrim:
            self._editing_id = str(pilgrim["id"])
            self.form_title.configure(text=f"Edit Pilgrim: {pilgrim['name']}")
            self.f_name.insert(0, str(pilgrim["name"]))
            self.f_age.insert(0, str(pilgrim["age"]))
            self.f_gender.set(pilgrim["gender"] if pilgrim["gender"] in GENDER_OPTIONS else GENDER_OPTIONS[0])
            self.f_group.insert(0, str(pilgrim["group"]))
            self.f_id_type.set(pilgrim["id_type_label"] if pilgrim["id_type_label"] in ID_PROOF_TYPE_LABELS else ID_PROOF_TYPE_LABELS[0])
            self.f_id_num.insert(0, self._session_ids.get(self._editing_id, ""))
        else:
            self._editing_id = None
            self.form_title.configure(text="Add Pilgrim")
            self.f_gender.set(GENDER_OPTIONS[0])
            self.f_group.insert(0, "Family" if self._group_filter == "All" else self._group_filter)
            self.f_id_type.set(ID_PROOF_TYPE_LABELS[0])

    def _close_form(self) -> None:
        self._form_open = False
        self._editing_id = None
        self.f_id_num.delete(0, "end")
        self.form_frame.grid_forget()

    def _save_pilgrim(self) -> None:
        name = self.f_name.get().strip()
        age = self.f_age.get().strip()
        group = self.f_group.get().strip() or "Family"
        id_type = self.f_id_type.get()
        id_raw = self.f_id_num.get().strip()

        if not name:
            self.on_feedback("Enter full name.", "error")
            return
        for lbl, val in (("name", name), ("group", group)):
            ok, msg = validate_no_sensitive_data(val)
            if not ok:
                self.on_feedback(f"Blocked in {lbl}: {msg}", "error")
                return
        if not age.isdigit() or not 1 <= int(age) <= 120:
            self.on_feedback("Age must be a whole number (1–120).", "error")
            return
        if id_raw:
            compact = id_raw.replace(" ", "").replace("-", "")
            if id_type == "Aadhaar" and (not compact.isdigit() or len(compact) != 12 or compact[0] in {"0", "1"}):
                self.on_feedback("Aadhaar must be 12 digits (cannot start with 0 or 1).", "error")
                return
            if id_type != "Aadhaar" and not 5 <= len(compact) <= 20:
                self.on_feedback("Enter a valid ID number (5–20 chars) or leave blank.", "error")
                return

        items = self.db.get_pilgrims()
        pid = self._editing_id or f"p_{uuid.uuid4().hex[:8]}"
        rec = {
            "id": pid,
            "name": name,
            "age": age,
            "gender": self.f_gender.get(),
            "group": group,
            "id_type_label": id_type,
            "id_ready_offline": bool(id_raw),
            "selected": True,
        }
        if self._editing_id:
            for idx, ex in enumerate(items):
                if ex["id"] == self._editing_id:
                    rec["selected"] = ex.get("selected", True)
                    items[idx] = rec
                    break
        else:
            items.append(rec)

        ok, msg = self.db.save_pilgrims(items)
        if not ok:
            self.on_feedback(msg, "error")
            return
        if id_raw:
            self._session_ids[pid] = id_raw.replace(" ", "")
        else:
            self._session_ids.pop(pid, None)
        self._active_id = pid
        self._close_form()
        self.refresh_all()
        self.on_feedback(f"Saved '{name}' (ID in RAM only)." if id_raw else f"Saved '{name}'.", "success")

    def _delete_pilgrim(self, pid: str, name: str) -> None:
        if not messagebox.askyesno("Delete Pilgrim", f"Delete '{name}' from your pilgrim list?"):
            return
        self._session_ids.pop(pid, None)
        items = [p for p in self.db.get_pilgrims() if p["id"] != pid]
        self.db.save_pilgrims(items)
        if self._editing_id == pid:
            self._close_form()
        if self._active_id == pid:
            self._active_id = items[0]["id"] if items else None
        self.refresh_all()
        self.on_feedback(f"Deleted '{name}'.", "warning")

    def _clear_session_ids(self) -> None:
        self._session_ids.clear()
        self.f_id_num.delete(0, "end")
        self.refresh_all()
        self.on_feedback("Cleared all session-RAM ID numbers.", "info")

    def _clear_all_data(self) -> None:
        if not messagebox.askyesno("Clear All Personal Data", "Delete ALL saved pilgrims, dates, slots, and session IDs?"):
            return
        self._session_ids.clear()
        self.db.save_pilgrims([])
        self.db.set_settings({"copy_date_1": "", "copy_date_2": "", "copy_date_3": "", "copy_active_date_idx": "0"})
        self._active_id = None
        self.refresh_all()
        self.on_feedback("Cleared all personal data.", "warning")

    def _on_search_change(self, _event: object = None) -> None:
        self._search_text = self.search_entry.get().strip().lower()
        self._render_pilgrims()

    def _on_group_change(self, grp: str) -> None:
        self._group_filter = grp
        self._render_pilgrims()

    def _filtered_pilgrims(self) -> list[dict[str, Any]]:
        all_p = self.db.get_pilgrims()
        out = []
        for p in all_p:
            if self._group_filter != "All" and p.get("group", "Family") != self._group_filter:
                continue
            if self._search_text and self._search_text not in p.get("name", "").lower() and self._search_text not in p.get("group", "").lower():
                continue
            out.append(p)
        return out

    def _step(self, delta: int) -> None:
        items = self._filtered_pilgrims()
        if not items:
            return
        idx = next((i for i, p in enumerate(items) if p["id"] == self._active_id), 0)
        self._active_id = items[(idx + delta) % len(items)]["id"]
        self._render_pilgrims()

    def _render_pilgrims(self) -> None:
        all_p = self.db.get_pilgrims()
        groups = ["All"] + sorted({str(p.get("group", "Family")) for p in all_p})
        if self._group_filter not in groups:
            self._group_filter = "All"
        self.group_menu.configure(values=groups)
        self.group_var.set(self._group_filter)

        if self._session_ids and not self._booking_mode:
            self.clear_ids_top_btn.pack(side="left")
        else:
            self.clear_ids_top_btn.pack_forget()

        for c in self.spotlight_box.winfo_children():
            c.destroy()
        for c in self.queue_box.winfo_children():
            c.destroy()

        shown = self._filtered_pilgrims()
        if not shown:
            ctk.CTkLabel(
                self.spotlight_box,
                text="No pilgrims yet. Click '+ Add Pilgrim' to start copying details quickly.",
                font=font(12, "normal"), text_color=COLORS["text_muted"],
            ).grid(row=0, column=0, pady=18)
            return

        active = next((p for p in shown if p["id"] == self._active_id), shown[0])
        self._active_id = str(active["id"])
        idx = shown.index(active)
        ram_id = self._session_ids.get(self._active_id, "")
        masked = f"•••• {ram_id[-4:]}" if len(ram_id) >= 4 else ("••••" if ram_id else "Not entered in RAM")

        spot = ctk.CTkFrame(
            self.spotlight_box, fg_color=COLORS["bg_card_alt"], corner_radius=10,
            border_width=2, border_color=COLORS["gold"],
        )
        spot.grid(row=0, column=0, sticky="ew")
        spot.grid_columnconfigure(0, weight=1)

        shead = ctk.CTkFrame(spot, fg_color="transparent")
        shead.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 8))
        ctk.CTkLabel(
            shead, text=f"Pilgrim {idx + 1} of {len(shown)}  •  {active['group']}",
            font=font(12, "bold"), text_color=COLORS["gold"],
        ).pack(side="left")
        nav = ctk.CTkFrame(shead, fg_color="transparent")
        nav.pack(side="right")
        ctk.CTkButton(nav, text="← Prev", width=68, height=28, font=font(11, "bold"), fg_color=COLORS["neutral_bg"], text_color=COLORS["text_main"], command=lambda: self._step(-1)).pack(side="left", padx=(0, 5))
        ctk.CTkButton(nav, text="Next →", width=68, height=28, font=font(11, "bold"), fg_color=COLORS["neutral_bg"], text_color=COLORS["text_main"], command=lambda: self._step(1)).pack(side="left")

        fields = [
            ("Name", str(active["name"]), "Copy Name"),
            ("Age", str(active["age"]), "Copy Age"),
            ("Gender", str(active["gender"]), "Copy Gender"),
            ("ID Type", str(active["id_type_label"]), "Copy ID Type"),
        ]
        for r, (lbl, val, btn_txt) in enumerate(fields, start=1):
            row = ctk.CTkFrame(spot, fg_color=COLORS["bg_card"], corner_radius=8, border_width=1, border_color=COLORS["border"])
            row.grid(row=r, column=0, sticky="ew", padx=12, pady=3)
            row.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(row, text=f"{lbl}:  {val}", font=font(13, "bold"), text_color=COLORS["text_main"], anchor="w").grid(row=0, column=0, sticky="w", padx=10, pady=7)
            ctk.CTkButton(row, text=btn_txt, width=102, height=28, font=font(11, "bold"), fg_color=COLORS["gold"], hover_color=COLORS["gold_hover"], text_color=COLORS["text_on_gold"], command=lambda v=val, l=lbl: self._copy(v, l)).grid(row=0, column=1, padx=8, pady=6)

        id_row = ctk.CTkFrame(spot, fg_color=COLORS["bg_card"], corner_radius=8, border_width=1, border_color=COLORS["border"])
        id_row.grid(row=5, column=0, sticky="ew", padx=12, pady=3)
        id_row.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(id_row, text=f"ID Number (RAM only):  {masked}", font=font(12, "bold"), text_color=COLORS["text_main"] if ram_id else COLORS["text_subtle"], anchor="w").grid(row=0, column=0, sticky="w", padx=10, pady=7)
        ctk.CTkButton(
            id_row, text="Copy ID Number", width=116, height=28, font=font(11, "bold"),
            fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"], text_color=COLORS["text_on_dark"],
            state="normal" if ram_id else "disabled",
            command=lambda v=ram_id: self._copy(v, "ID Number"),
        ).grid(row=0, column=1, padx=8, pady=6)

        foot = ctk.CTkFrame(spot, fg_color="transparent")
        foot.grid(row=6, column=0, sticky="ew", padx=12, pady=(8, 12))
        ctk.CTkButton(foot, text="COPY ALL (Non-Sensitive)", height=34, font=font(12, "bold"), fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"], text_color=COLORS["text_on_dark"], command=lambda p=active: self._copy_all_non_sensitive(p)).pack(side="left", padx=(0, 8))
        if not self._booking_mode:
            ctk.CTkButton(foot, text="Edit", height=32, width=56, font=font(11, "bold"), fg_color=COLORS["neutral_bg"], text_color=COLORS["text_main"], command=lambda p=active: self._open_form(p)).pack(side="left", padx=(0, 6))
            ctk.CTkButton(foot, text="Delete", height=32, width=64, font=font(11, "bold"), fg_color=COLORS["danger_bg"], text_color=COLORS["danger_text"], command=lambda pid=self._active_id, nm=str(active["name"]): self._delete_pilgrim(pid, nm)).pack(side="left")

        if self._booking_mode:
            d1 = self.db.get_setting("copy_date_1", "")
            d2 = self.db.get_setting("copy_date_2", "")
            d3 = self.db.get_setting("copy_date_3", "")
            ps = self.db.get_setting("copy_pref_slot", TIME_SLOT_OPTIONS[1])
            bs = self.db.get_setting("copy_backup_slot", TIME_SLOT_OPTIONS[0])
            bm_dates = ctk.CTkFrame(self.spotlight_box, fg_color=COLORS["bg_card_alt"], corner_radius=10, border_width=1, border_color=COLORS["border"])
            bm_dates.grid(row=1, column=0, sticky="ew", pady=(10, 0))
            ctk.CTkLabel(bm_dates, text=f"Dates:  #1 {d1 or '—'}  |  #2 {d2 or '—'}  |  #3 {d3 or '—'}", font=font(11, "bold"), text_color=COLORS["text_main"]).pack(anchor="w", padx=12, pady=(8, 2))
            ctk.CTkLabel(bm_dates, text=f"Slot:  {ps}  (Backup: {bs})", font=font(11, "normal"), text_color=COLORS["text_muted"]).pack(anchor="w", padx=12, pady=(0, 8))
            return

        # Queue rows
        for i, p in enumerate(shown):
            pid = str(p["id"])
            is_act = pid == self._active_id
            r = ctk.CTkFrame(
                self.queue_box,
                fg_color=COLORS["gold_soft_bg"] if is_act else COLORS["bg_card_alt"],
                corner_radius=8, border_width=1,
                border_color=COLORS["gold"] if is_act else COLORS["border"],
            )
            r.grid(row=i, column=0, sticky="ew", pady=2)
            r.grid_columnconfigure(1, weight=1)
            ctk.CTkButton(r, text=f"{i + 1}", width=28, height=28, font=font(11, "bold"), fg_color=COLORS["gold"] if is_act else COLORS["neutral_bg"], text_color=COLORS["text_on_gold"] if is_act else COLORS["text_main"], command=lambda k=pid: self._set_active(k)).grid(row=0, column=0, padx=(8, 6), pady=6)
            ctk.CTkLabel(r, text=f"{p['name']}  •  Age {p['age']}  •  {p['gender']}  [{p['group']}]", font=font(12, "bold"), text_color=COLORS["text_main"], anchor="w").grid(row=0, column=1, sticky="w", pady=6)
            ctk.CTkButton(r, text="Select", width=56, height=26, font=font(11, "bold"), fg_color=COLORS["neutral_bg"], text_color=COLORS["text_main"], command=lambda k=pid: self._set_active(k)).grid(row=0, column=2, padx=3, pady=6)
            ctk.CTkButton(r, text="Copy Name", width=78, height=26, font=font(11, "bold"), fg_color=COLORS["neutral_bg"], text_color=COLORS["text_main"], command=lambda v=str(p["name"]): self._copy(v, "Name")).grid(row=0, column=3, padx=3, pady=6)
            ctk.CTkButton(r, text="Copy Age", width=70, height=26, font=font(11, "bold"), fg_color=COLORS["neutral_bg"], text_color=COLORS["text_main"], command=lambda v=str(p["age"]): self._copy(v, "Age")).grid(row=0, column=4, padx=(3, 8), pady=6)

    def _set_active(self, pid: str) -> None:
        self._active_id = pid
        self._render_pilgrims()

    def _select_date_idx(self, idx: int) -> None:
        self.db.set_setting("copy_active_date_idx", str(idx))
        self._refresh_date_highlight()

    def _refresh_date_highlight(self) -> None:
        active_idx = int(self.db.get_setting("copy_active_date_idx", "0") or "0")
        for i, btn in enumerate(self.date_use_btns):
            is_act = i == active_idx
            btn.configure(
                text="Selected" if is_act else "Use This",
                fg_color=COLORS["gold"] if is_act else COLORS["neutral_bg"],
                text_color=COLORS["text_on_gold"] if is_act else COLORS["text_main"],
            )

    def _save_dates_slots(self) -> None:
        updates = {
            "copy_date_1": self.date_entries[0].get().strip(),
            "copy_date_2": self.date_entries[1].get().strip(),
            "copy_date_3": self.date_entries[2].get().strip(),
            "copy_pref_slot": self.pref_slot_var.get(),
            "copy_backup_slot": self.backup_slot_var.get(),
        }
        self.db.set_settings(updates)
        self.on_feedback("Dates and slots saved locally.", "success")

    def refresh_all(self) -> None:
        for i, key in enumerate(("copy_date_1", "copy_date_2", "copy_date_3")):
            self.date_entries[i].delete(0, "end")
            self.date_entries[i].insert(0, self.db.get_setting(key, ""))
        ps = self.db.get_setting("copy_pref_slot", TIME_SLOT_OPTIONS[1])
        bs = self.db.get_setting("copy_backup_slot", TIME_SLOT_OPTIONS[0])
        self.pref_slot_var.set(ps if ps in TIME_SLOT_OPTIONS else TIME_SLOT_OPTIONS[0])
        self.backup_slot_var.set(bs if bs in TIME_SLOT_OPTIONS else TIME_SLOT_OPTIONS[0])
        self._refresh_date_highlight()
        self._render_pilgrims()
