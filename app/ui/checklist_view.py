"""Interactive checklist view for required offline booking information."""

from __future__ import annotations

from tkinter import messagebox
from typing import Callable

import customtkinter as ctk

from app.database import Database
from app.ui.theme import COLORS, font


class ChecklistView(ctk.CTkScrollableFrame):
    """Displays categorized booking readiness items persisted in SQLite."""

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
        self._active_category = "All"

        self.grid_columnconfigure(0, weight=1)
        self._build_header()
        self._build_progress_card()
        self._build_filter_bar()

        self.items_container = ctk.CTkFrame(self, fg_color="transparent")
        self.items_container.grid(row=3, column=0, sticky="ew", padx=4, pady=(0, 12))
        self.items_container.grid_columnconfigure(0, weight=1)

        self.render_items()

    def _build_header(self) -> None:
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=4, pady=(2, 8))
        head.grid_columnconfigure(0, weight=1)

        title_col = ctk.CTkFrame(head, fg_color="transparent")
        title_col.grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            title_col,
            text="Required Booking Information Checklist",
            font=font(22, "bold"),
            text_color=COLORS["text_main"],
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_col,
            text="Check off each item you have prepared offline before the quota release opens.",
            font=font(13, "normal"),
            text_color=COLORS["text_muted"],
        ).pack(anchor="w", pady=(2, 0))

        ctk.CTkButton(
            head,
            text="Reset Checklist",
            font=font(12, "bold"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=8,
            height=34,
            width=130,
            command=self._reset_checklist,
        ).grid(row=0, column=1, sticky="e")

    def _build_progress_card(self) -> None:
        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        card.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 12))
        card.grid_columnconfigure(0, weight=1)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 8))

        self.progress_headline = ctk.CTkLabel(
            top,
            text="0 / 9 Required Items Ready",
            font=font(15, "bold"),
            text_color=COLORS["text_main"],
        )
        self.progress_headline.pack(side="left")

        self.progress_badge = ctk.CTkLabel(
            top,
            text="  0%  ",
            font=font(12, "bold"),
            text_color=COLORS["gold_soft_text"],
            fg_color=COLORS["gold_soft_bg"],
            corner_radius=8,
            height=24,
        )
        self.progress_badge.pack(side="right")

        self.progress_bar = ctk.CTkProgressBar(
            card,
            progress_color=COLORS["success_bar"],
            fg_color=COLORS["neutral_bg"],
            height=12,
            corner_radius=6,
        )
        self.progress_bar.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 8))

        self.progress_sub = ctk.CTkLabel(
            card,
            text="",
            font=font(12, "normal"),
            text_color=COLORS["text_muted"],
        )
        self.progress_sub.grid(row=2, column=0, sticky="w", padx=20, pady=(0, 14))

    def _build_filter_bar(self) -> None:
        items = self.db.get_checklist()
        categories = ["All"]
        for item in items:
            cat = str(item["category"])
            if cat not in categories:
                categories.append(cat)

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 10))

        self._filter_buttons: dict[str, ctk.CTkButton] = {}
        for cat in categories:
            btn = ctk.CTkButton(
                bar,
                text=cat,
                font=font(11, "bold"),
                height=30,
                corner_radius=15,
                command=lambda c=cat: self._select_filter(c),
            )
            btn.pack(side="left", padx=(0, 6), pady=2)
            self._filter_buttons[cat] = btn
        self._style_filter_buttons()

    def _style_filter_buttons(self) -> None:
        for cat, btn in self._filter_buttons.items():
            if cat == self._active_category:
                btn.configure(
                    fg_color=COLORS["primary"],
                    hover_color=COLORS["primary_hover"],
                    text_color=COLORS["text_on_dark"],
                )
            else:
                btn.configure(
                    fg_color=COLORS["neutral_bg"],
                    hover_color=COLORS["border"],
                    text_color=COLORS["text_main"],
                )

    def _select_filter(self, category: str) -> None:
        self._active_category = category
        self._style_filter_buttons()
        self.render_items()

    def _update_progress_widgets(self) -> None:
        comp_all, total_all, comp_req, total_req = self.db.get_checklist_progress()
        pct = (comp_req / total_req) if total_req else 0.0
        pct_int = int(round(pct * 100))
        self.progress_headline.configure(
            text=f"{comp_req} / {total_req} Required Items Ready"
        )
        self.progress_bar.set(pct)
        self.progress_sub.configure(
            text=f"Overall checklist completion: {comp_all} of {total_all} items checked."
        )
        if pct_int == 100:
            self.progress_badge.configure(
                text="  All Required Ready ✓  ",
                text_color=COLORS["success_text"],
                fg_color=COLORS["success_bg"],
            )
        else:
            self.progress_badge.configure(
                text=f"  {pct_int}% Required  ",
                text_color=COLORS["gold_soft_text"],
                fg_color=COLORS["gold_soft_bg"],
            )

    def render_items(self) -> None:
        for child in self.items_container.winfo_children():
            child.destroy()

        self._update_progress_widgets()
        items = self.db.get_checklist()
        if self._active_category != "All":
            items = [i for i in items if i["category"] == self._active_category]

        grouped: dict[str, list[dict[str, object]]] = {}
        for item in items:
            grouped.setdefault(str(item["category"]), []).append(item)

        row_idx = 0
        for category, cat_items in grouped.items():
            group_card = ctk.CTkFrame(
                self.items_container,
                fg_color=COLORS["bg_card"],
                corner_radius=14,
                border_width=1,
                border_color=COLORS["border"],
            )
            group_card.grid(row=row_idx, column=0, sticky="ew", pady=(0, 12))
            group_card.grid_columnconfigure(0, weight=1)
            row_idx += 1

            ctk.CTkLabel(
                group_card,
                text=category.upper(),
                font=font(11, "bold"),
                text_color=COLORS["primary"],
            ).grid(row=0, column=0, sticky="w", padx=18, pady=(14, 6))

            for i, item in enumerate(cat_items):
                item_row = ctk.CTkFrame(
                    group_card,
                    fg_color=COLORS["bg_card_alt"],
                    corner_radius=10,
                )
                item_row.grid(
                    row=i + 1,
                    column=0,
                    sticky="ew",
                    padx=14,
                    pady=(0, 12 if i == len(cat_items) - 1 else 6),
                )
                item_row.grid_columnconfigure(0, weight=1)

                var = ctk.BooleanVar(value=bool(item["completed"]))
                item_id = str(item["item_id"])

                chk = ctk.CTkCheckBox(
                    item_row,
                    text=str(item["title"]),
                    variable=var,
                    font=font(13, "bold"),
                    text_color=COLORS["text_main"],
                    fg_color=COLORS["success_bar"],
                    hover_color=COLORS["primary"],
                    border_color=COLORS["border_strong"],
                    command=lambda iid=item_id, v=var: self._toggle_item(iid, v.get()),
                )
                chk.grid(row=0, column=0, sticky="w", padx=14, pady=(10, 2))

                is_req = bool(item["required"])
                ctk.CTkLabel(
                    item_row,
                    text="  REQUIRED  " if is_req else "  OPTIONAL  ",
                    font=font(10, "bold"),
                    text_color=COLORS["danger_text"] if is_req else COLORS["neutral_text"],
                    fg_color=COLORS["danger_bg"] if is_req else COLORS["neutral_bg"],
                    corner_radius=6,
                    height=20,
                ).grid(row=0, column=1, sticky="e", padx=14, pady=(10, 2))

                ctk.CTkLabel(
                    item_row,
                    text=str(item["description"]),
                    font=font(12, "normal"),
                    text_color=COLORS["text_muted"],
                    justify="left",
                    wraplength=690,
                    anchor="w",
                ).grid(row=1, column=0, columnspan=2, sticky="ew", padx=(44, 14), pady=(0, 10))

    def _toggle_item(self, item_id: str, checked: bool) -> None:
        self.db.set_checklist_completed(item_id, checked)
        self._update_progress_widgets()
        self.on_changed()

    def _reset_checklist(self) -> None:
        if messagebox.askyesno(
            "Reset Checklist",
            "Uncheck all items in the booking readiness checklist?",
        ):
            self.db.reset_checklist()
            self.render_items()
            self.on_changed()
            self.on_feedback("Checklist reset. All items unchecked.", "info")
