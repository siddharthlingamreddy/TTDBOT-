"""Minimal Copy-First main window for TTDBOT (with compact side-by-side Booking Mode)."""

from __future__ import annotations

import customtkinter as ctk

from app.config import APP_ICON_PATH, OFFICIAL_PORTAL_URL
from app.database import Database
from app.services import open_official_portal
from app.ui.copy_assistant_view import CopyAssistantView
from app.ui.theme import COLORS, font


class TTDAssistantApp(ctk.CTk):
    """Focused Copy-First desktop companion for TTD ₹300 Special Entry Darshan."""

    def __init__(self, db: Database | None = None) -> None:
        self.db = db or Database()
        saved_mode = self.db.get_setting("appearance_mode", "Dark")
        ctk.set_appearance_mode(saved_mode if saved_mode in {"Light", "Dark"} else "Dark")
        ctk.set_default_color_theme("blue")

        super().__init__()
        self.title("TTDBOT — Copy-First Booking Assistant")
        self.geometry("1040x760")
        self.minsize(420, 600)
        self.configure(fg_color=COLORS["bg_app"])

        if APP_ICON_PATH.exists():
            try:
                self.iconbitmap(str(APP_ICON_PATH))
            except Exception:
                pass

        self._banner_clear_id: str | None = None
        self._booking_mode = False

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_topbar()
        self._build_banner()
        self.copy_view = CopyAssistantView(
            self,
            self.db,
            on_feedback=self.show_banner,
            on_toggle_booking_mode=self.set_booking_mode,
        )
        self.copy_view.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 10))
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_topbar(self) -> None:
        bar = ctk.CTkFrame(self, fg_color=COLORS["bg_sidebar"], corner_radius=0, height=58)
        bar.grid(row=0, column=0, sticky="ew")
        bar.grid_columnconfigure(1, weight=1)

        brand = ctk.CTkFrame(bar, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="w", padx=14, pady=10)
        ctk.CTkLabel(
            brand, text="ॐ", font=("Segoe UI Symbol", 16, "bold"),
            text_color=COLORS["text_on_gold"], fg_color=COLORS["gold"],
            width=32, height=32, corner_radius=8,
        ).pack(side="left", padx=(0, 9))
        ctk.CTkLabel(brand, text="TTDBOT", font=font(15, "bold"), text_color=COLORS["text_on_dark"]).pack(side="left")

        actions = ctk.CTkFrame(bar, fg_color="transparent")
        actions.grid(row=0, column=2, sticky="e", padx=14, pady=10)

        self.bm_btn = ctk.CTkButton(
            actions, text="Booking Mode", height=32, width=116, font=font(11, "bold"),
            fg_color=COLORS["gold"], hover_color=COLORS["gold_hover"], text_color=COLORS["text_on_gold"],
            command=lambda: self.set_booking_mode(not self._booking_mode),
        )
        self.bm_btn.pack(side="left", padx=(0, 6))

        self.pin_var = ctk.BooleanVar(value=self.db.get_bool("always_on_top", False))
        if self.pin_var.get():
            try:
                self.attributes("-topmost", True)
            except Exception:
                pass
        ctk.CTkSwitch(
            actions, text="Pin", variable=self.pin_var, width=54,
            font=font(11, "bold"), text_color=COLORS["text_on_maroon"],
            progress_color=COLORS["gold"], command=self._toggle_pin,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            actions, text="Official TTD ↗", height=32, width=112, font=font(11, "bold"),
            fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"], text_color=COLORS["text_on_dark"],
            command=self._open_portal,
        ).pack(side="left", padx=(0, 6))

        self.theme_btn = ctk.CTkButton(
            actions, text="Light" if ctk.get_appearance_mode() == "Dark" else "Dark",
            height=32, width=58, font=font(11, "bold"),
            fg_color=COLORS["bg_hero_tile"], hover_color=COLORS["nav_hover"], text_color=COLORS["text_on_dark"],
            command=self._toggle_theme,
        )
        self.theme_btn.pack(side="left")

    def _build_banner(self) -> None:
        self.banner_frame = ctk.CTkFrame(
            self, fg_color=COLORS["info_bg"], corner_radius=8,
            border_width=1, border_color=COLORS["border"],
        )
        self.banner_label = ctk.CTkLabel(
            self.banner_frame, text="", font=font(12, "bold"),
            text_color=COLORS["info_text"], anchor="w", wraplength=680,
        )
        self.banner_label.pack(side="left", fill="x", expand=True, padx=12, pady=7)
        ctk.CTkButton(
            self.banner_frame, text="✕", width=24, height=24, font=font(11, "bold"),
            fg_color="transparent", text_color=COLORS["text_main"], command=self._hide_banner,
        ).pack(side="right", padx=(0, 6))

    def set_booking_mode(self, enabled: bool) -> None:
        self._booking_mode = enabled
        self.bm_btn.configure(
            text="Exit Mode" if enabled else "Booking Mode",
            fg_color=COLORS["bg_hero_tile"] if enabled else COLORS["gold"],
            text_color=COLORS["text_on_dark"] if enabled else COLORS["text_on_gold"],
        )
        if enabled:
            self.geometry("460x720")
        else:
            self.geometry("1040x760")
        self.copy_view.set_booking_mode(enabled)

    def _open_portal(self) -> None:
        ok, msg = open_official_portal(OFFICIAL_PORTAL_URL)
        self.show_banner(msg, "success" if ok else "warning")

    def _toggle_pin(self) -> None:
        pinned = bool(self.pin_var.get())
        self.db.set_setting("always_on_top", "1" if pinned else "0")
        try:
            self.attributes("-topmost", pinned)
        except Exception:
            pass

    def _toggle_theme(self) -> None:
        nxt = "Light" if ctk.get_appearance_mode() == "Dark" else "Dark"
        ctk.set_appearance_mode(nxt)
        self.db.set_setting("appearance_mode", nxt)
        self.theme_btn.configure(text="Dark" if nxt == "Light" else "Light")

    def show_banner(self, message: str, level: str = "info", auto_hide_ms: int = 4500) -> None:
        palette = {
            "success": (COLORS["success_bg"], COLORS["success_text"]),
            "warning": (COLORS["warning_bg"], COLORS["warning_text"]),
            "error": (COLORS["danger_bg"], COLORS["danger_text"]),
            "info": (COLORS["info_bg"], COLORS["info_text"]),
        }
        bg, fg = palette.get(level, palette["info"])
        self.banner_frame.configure(fg_color=bg)
        self.banner_label.configure(text=message, text_color=fg)
        self.banner_frame.grid(row=1, column=0, sticky="ew", padx=16, pady=(8, 4))
        if self._banner_clear_id is not None:
            try:
                self.after_cancel(self._banner_clear_id)
            except Exception:
                pass
        if auto_hide_ms > 0:
            self._banner_clear_id = self.after(auto_hide_ms, self._hide_banner)

    def _hide_banner(self) -> None:
        self.banner_frame.grid_forget()
        self._banner_clear_id = None

    def _on_close(self) -> None:
        if self._banner_clear_id is not None:
            try:
                self.after_cancel(self._banner_clear_id)
            except Exception:
                pass
        self.destroy()
