"""Privacy guarantees, restrictions compliance, and official links view."""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from app import __version__
from app.config import (
    AVAILABILITY_LIMITATION_TEXT,
    DB_PATH,
    OFFICIAL_INFO_URL,
    OFFICIAL_PORTAL_URL,
    PRIVACY_NOTICE,
)
from app.services import open_official_info, open_official_portal
from app.ui.theme import COLORS, font


class AboutView(ctk.CTkScrollableFrame):
    """Transparently documents compliance, limitations, and local SQLite storage."""

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        *,
        on_feedback: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.on_feedback = on_feedback
        self.grid_columnconfigure(0, weight=1)

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=4, pady=(2, 10))

        ctk.CTkLabel(
            head,
            text="Privacy, Compliance & Official Links",
            font=font(22, "bold"),
            text_color=COLORS["text_main"],
        ).pack(anchor="w")

        ctk.CTkLabel(
            head,
            text=f"TTDBOT 2.0 — TTD ₹300 Special Entry Darshan Companion • Version {__version__} (Windows 11)",
            font=font(13, "normal"),
            text_color=COLORS["text_muted"],
        ).pack(anchor="w", pady=(2, 0))

        self._info_card(
            row=1,
            title="Built-In Safety & Compliance Commitments",
            body=(
                "✓ Focused strictly on March 2027 ₹300 Special Entry Darshan.\n"
                "✓ Uses only official, permitted TTD portals (ttdevasthanams.ap.gov.in and tirumala.org).\n"
                "✓ Does NOT collect or store Aadhaar, passport numbers, passwords, OTPs, or payment details.\n"
                "✓ Does NOT automate copy-paste queues, booking submissions, or protected TTD interactions.\n"
                "✓ Does NOT bypass CAPTCHA, OTP, virtual queues, rate limits, or anti-bot protections.\n"
                "✓ Does NOT fabricate ticket availability or claim unverified release dates are official."
            ),
            accent_color=COLORS["success_bar"],
        )

        self._info_card(
            row=2,
            title="Availability Check Limitation",
            body=AVAILABILITY_LIMITATION_TEXT,
            accent_color=COLORS["info_text"],
        )

        self._info_card(
            row=3,
            title="Local SQLite Data Privacy",
            body=(
                f"{PRIVACY_NOTICE}\n\n"
                f"Local database file:\n{DB_PATH}\n\n"
                "Tables stored:\n"
                "• settings — countdown target, notification flags, theme choice\n"
                "• preparation — pilgrim count, target March 2027 dates, slot & travel mode\n"
                "• checklist_items — completion checkboxes for offline prep items\n"
                "• notification_log — local history of reminders & test notifications"
            ),
            accent_color=COLORS["gold"],
        )

        links_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        links_card.grid(row=4, column=0, sticky="ew", padx=4, pady=(0, 14))

        ctk.CTkLabel(
            links_card,
            text="Official TTD Websites",
            font=font(15, "bold"),
            text_color=COLORS["text_main"],
        ).pack(anchor="w", padx=20, pady=(18, 6))

        ctk.CTkLabel(
            links_card,
            text="This application only launches allowlisted official HTTPS domains via your default browser.",
            font=font(12, "normal"),
            text_color=COLORS["text_muted"],
        ).pack(anchor="w", padx=20, pady=(0, 12))

        row = ctk.CTkFrame(links_card, fg_color="transparent")
        row.pack(anchor="w", padx=20, pady=(0, 18))

        ctk.CTkButton(
            row,
            text=f"Open {OFFICIAL_PORTAL_URL}  ↗",
            font=font(13, "bold"),
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color=COLORS["text_on_dark"],
            corner_radius=9,
            height=38,
            command=self._open_portal,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            row,
            text=f"Open {OFFICIAL_INFO_URL}  ↗",
            font=font(12, "bold"),
            fg_color=COLORS["neutral_bg"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_main"],
            corner_radius=9,
            height=38,
            command=self._open_info,
        ).pack(side="left")

    def _info_card(
        self,
        row: int,
        title: str,
        body: str,
        accent_color: tuple[str, str] | str,
    ) -> None:
        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        card.grid(row=row, column=0, sticky="ew", padx=4, pady=(0, 14))

        ctk.CTkFrame(
            card, fg_color=accent_color, height=4, corner_radius=2
        ).pack(fill="x", padx=2, pady=(2, 0))

        ctk.CTkLabel(
            card,
            text=title,
            font=font(15, "bold"),
            text_color=COLORS["text_main"],
        ).pack(anchor="w", padx=20, pady=(14, 6))

        ctk.CTkLabel(
            card,
            text=body,
            font=font(12, "normal"),
            text_color=COLORS["text_muted"],
            justify="left",
            wraplength=790,
            anchor="w",
        ).pack(anchor="w", padx=20, pady=(0, 16))

    def _open_portal(self) -> None:
        ok, msg = open_official_portal()
        self.on_feedback(msg, "info" if ok else "error")

    def _open_info(self) -> None:
        ok, msg = open_official_info()
        self.on_feedback(msg, "info" if ok else "error")
