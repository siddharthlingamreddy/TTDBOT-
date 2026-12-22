"""Interactive booking readiness checklist view with live counts and completion indicators."""

from __future__ import annotations

from tkinter import messagebox
from typing import Callable

import customtkinter as ctk

from app.database import Database
from app.ui.theme import COLORS, font


class ChecklistView(ctk.CTkScrollableFrame):
    """Displays categorized booking readiness items with clear completion indicators."""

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
        self._active_filter = "All"

        self.grid_columnconfigure(0, weight=1)
        self._build_header()
        self._build_progress_card()

        self.filter_bar = ctk.CTkFrame(self, fg_color="transparent")
        self.filter_bar.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 10))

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
            text="Booking Readiness Checklist",
            font=font(22, "bold"),
            text_color=COLORS["text_main"],
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_col,
            text="Verify everything you need offline before the March 2027 ₹300 quota opens.",
            font=font(13, "normal"),
            text_color=COLORS["text_muted"],
        ).pack(anchor="w", pady=(2, 0))

        actions = ctk.CTkFrame(head, fg_color="transparent")
        actions.grid(row=0, column=1, sticky="e")

        ctk.CTkButton(
            actions,
            text="Mark All Ready",
            font=font(12, "bold"),
            fg_color=COLORS["success_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["success_text"],
            corner_radius=8,
            height=34,
            width=126,
            command=self._mark_all_complete,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            actions,
            text="Reset",
            font=font(12, "bold"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=8,
            height=34,
            width=82,
            command=self._reset_checklist,
        ).pack(side="left")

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
            text="  0% Required  ",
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

    def _render_filter_bar(self, all_items: list[dict[str, object]]) -> None:
        for child in self.filter_bar.winfo_children():
            child.destroy()

        req_count = sum(1 for i in all_items if i["required"])
        rem_count = sum(1 for i in all_items if not i["completed"])
        filters: list[tuple[str, str]] = [
            ("All", f"All ({len(all_items)})"),
            ("Required", f"Required ({req_count})"),
            ("Remaining", f"Remaining ({rem_count})"),
        ]
        seen: set[str] = set()
        for item in all_items:
            cat = str(item["category"])
            if cat not in seen:
                seen.add(cat)
                cat_items = [x for x in all_items if x["category"] == cat]
                cat_done = sum(1 for x in cat_items if x["completed"])
                filters.append((cat, f"{cat} ({cat_done}/{len(cat_items)})"))

        for idx, (key, caption) in enumerate(filters):
            active = key == self._active_filter
            btn = ctk.CTkButton(
                self.filter_bar,
                text=caption,
                font=font(11, "bold"),
                height=30,
                corner_radius=15,
                fg_color=COLORS["primary"] if active else COLORS["neutral_bg"],
                hover_color=COLORS["primary_hover"] if active else COLORS["border"],
                text_color=COLORS["text_on_dark"] if active else COLORS["text_main"],
                command=lambda k=key: self._select_filter(k),
            )
            btn.grid(row=idx // 4, column=idx % 4, padx=(0, 6), pady=3, sticky="w")

    def _select_filter(self, filter_key: str) -> None:
        self._active_filter = filter_key
        self.render_items()

    def _update_progress_widgets(self) -> None:
        comp_all, total_all, comp_req, total_req = self.db.get_checklist_progress()
        pct = (comp_req / total_req) if total_req else 0.0
        pct_int = int(round(pct * 100))
        remaining_req = total_req - comp_req
        self.progress_headline.configure(
            text=f"{comp_req} / {total_req} Required Items Ready"
        )
        self.progress_bar.set(pct)
        self.progress_sub.configure(
            text=f"Overall: {comp_all} / {total_all} complete  •  Required remaining: {remaining_req}"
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

        all_items = self.db.get_checklist()
        self._update_progress_widgets()
        self._render_filter_bar(all_items)

        if self._active_filter == "All":
            items = all_items
        elif self._active_filter == "Required":
            items = [i for i in all_items if i["required"]]
        elif self._active_filter == "Remaining":
            items = [i for i in all_items if not i["completed"]]
        else:
            items = [i for i in all_items if i["category"] == self._active_filter]

        if not items:
            empty = ctk.CTkFrame(
                self.items_container,
                fg_color=COLORS["success_bg"],
                corner_radius=12,
            )
            empty.grid(row=0, column=0, sticky="ew", pady=4)
            ctk.CTkLabel(
                empty,
                text="✓ No items left in this filter — you are all caught up!",
                font=font(13, "bold"),
                text_color=COLORS["success_text"],
            ).pack(padx=18, pady=18)
            return

        grouped: dict[str, list[dict[str, object]]] = {}
        for item in items:
            grouped.setdefault(str(item["category"]), []).append(item)

        row_idx = 0
        for category, cat_items in grouped.items():
            done_in_cat = sum(1 for i in cat_items if i["completed"])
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

            cat_head = ctk.CTkFrame(group_card, fg_color="transparent")
            cat_head.grid(row=0, column=0, sticky="ew", padx=18, pady=(14, 6))

            ctk.CTkLabel(
                cat_head,
                text=category.upper(),
                font=font(11, "bold"),
                text_color=COLORS["primary"],
            ).pack(side="left")

            ctk.CTkLabel(
                cat_head,
                text=f"  {done_in_cat} / {len(cat_items)} done  ",
                font=font(10, "bold"),
                text_color=COLORS["success_text"] if done_in_cat == len(cat_items) else COLORS["neutral_text"],
                fg_color=COLORS["success_bg"] if done_in_cat == len(cat_items) else COLORS["neutral_bg"],
                corner_radius=6,
                height=20,
            ).pack(side="right")

            for i, item in enumerate(cat_items):
                completed = bool(item["completed"])
                is_req = bool(item["required"])
                item_row = ctk.CTkFrame(
                    group_card,
                    fg_color=COLORS["success_bg"] if completed else COLORS["bg_card_alt"],
                    corner_radius=10,
                    border_width=1,
                    border_color=COLORS["success_bar"] if completed else COLORS["border"],
                )
                item_row.grid(
                    row=i + 1,
                    column=0,
                    sticky="ew",
                    padx=14,
                    pady=(0, 12 if i == len(cat_items) - 1 else 6),
                )
                item_row.grid_columnconfigure(0, weight=1)

                var = ctk.BooleanVar(value=completed)
                item_id = str(item["item_id"])

                ctk.CTkCheckBox(
                    item_row,
                    text=str(item["title"]),
                    variable=var,
                    font=font(13, "bold"),
                    text_color=COLORS["success_text"] if completed else COLORS["text_main"],
                    fg_color=COLORS["success_bar"],
                    hover_color=COLORS["primary"],
                    border_color=COLORS["border_strong"],
                    command=lambda iid=item_id, v=var: self._toggle_item(iid, v.get()),
                ).grid(row=0, column=0, sticky="w", padx=14, pady=(10, 2))

                badge_text = "  DONE ✓  " if completed else ("  REQUIRED  " if is_req else "  OPTIONAL  ")
                badge_fg = (
                    COLORS["success_text"]
                    if completed
                    else (COLORS["danger_text"] if is_req else COLORS["neutral_text"])
                )
                badge_bg = (
                    COLORS["bg_card"]
                    if completed
                    else (COLORS["danger_bg"] if is_req else COLORS["neutral_bg"])
                )
                ctk.CTkLabel(
                    item_row,
                    text=badge_text,
                    font=font(10, "bold"),
                    text_color=badge_fg,
                    fg_color=badge_bg,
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
        self.render_items()
        self.on_changed()

    def _mark_all_complete(self) -> None:
        self.db.mark_all_checklist(True)
        self.render_items()
        self.on_changed()
        self.on_feedback("All checklist items marked ready.", "success")

    def _reset_checklist(self) -> None:
        if messagebox.askyesno(
            "Reset Checklist",
            "Uncheck all items in the booking readiness checklist?",
        ):
            self.db.reset_checklist()
            self.render_items()
            self.on_changed()
            self.on_feedback("Checklist reset. All items unchecked.", "info")
