"""Official portal launcher, safe non-sensitive sync/ICS helpers, and pilgrim checks."""

from __future__ import annotations

import webbrowser
from dataclasses import dataclass
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

from app.config import (
    ALLOWED_HOSTS,
    AVAILABILITY_LIMITATION_TEXT,
    BOOKING_CATEGORY,
    BOOKING_STATUS_OPTIONS,
    OFFICIAL_INFO_URL,
    OFFICIAL_PORTAL_URL,
    SAFE_SYNC_SETTING_KEYS,
    TARGET_MONTH,
)
from app.database import Database, validate_no_sensitive_data


@dataclass(frozen=True)
class AvailabilityStatus:
    live_check_supported: bool
    badge_text: str
    headline: str
    detail: str
    official_url: str


def is_allowed_official_url(url: str) -> bool:
    """Allow opening only official, permitted TTD HTTPS domains."""
    try:
        parsed = urlparse(url)
    except Exception:
        return False
    return parsed.scheme == "https" and (parsed.hostname or "").lower() in ALLOWED_HOSTS


def open_official_portal(url: str = OFFICIAL_PORTAL_URL) -> tuple[bool, str]:
    """Open an allowlisted official TTD URL in the default browser."""
    if not is_allowed_official_url(url):
        return (
            False,
            "Blocked URL: only official HTTPS TTD portals (ttdevasthanams.ap.gov.in / www.tirumala.org) may be opened.",
        )
    try:
        opened = webbrowser.open(url, new=2, autoraise=True)
        if opened:
            return True, f"Opened official portal in your default browser: {url}"
        return (
            False,
            f"Browser launch returned False. Please open {url} manually in your browser.",
        )
    except Exception as exc:
        return (
            False,
            f"Unable to open browser automatically ({type(exc).__name__}: {exc}). Visit {url} manually.",
        )


def open_official_info() -> tuple[bool, str]:
    """Open the official Tirumala Tirupati Devasthanams information portal."""
    return open_official_portal(OFFICIAL_INFO_URL)


def get_authorized_availability_status() -> AvailabilityStatus:
    """Return honest status describing the lack of an authorized public availability API."""
    return AvailabilityStatus(
        live_check_supported=False,
        badge_text="Manual Verification Required",
        headline="Live Availability Check Unavailable (No Authorized API)",
        detail=AVAILABILITY_LIMITATION_TEXT,
        official_url=OFFICIAL_PORTAL_URL,
    )


# --- Local RAM-only Aadhaar Verhoeff typo checker (never stored or transmitted) ---

_VERHOEFF_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)

_VERHOEFF_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)


def verhoeff_check(digits: str) -> bool:
    """Return True if a numeric string satisfies the Verhoeff checksum."""
    if not digits.isdigit():
        return False
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[i % 8][int(ch)]]
    return c == 0


def validate_aadhaar_or_id(raw_value: str) -> tuple[bool, str]:
    """Validate optional RAM-only Aadhaar/ID locally without storing it."""
    cleaned = re.sub(r"[\s-]+", "", (raw_value or "").strip()).upper()
    if not cleaned:
        return True, "Not saved"
    if cleaned.isdigit():
        if len(cleaned) != 12:
            return False, f"Need 12 digits ({len(cleaned)})"
        if cleaned[0] in {"0", "1"}:
            return False, "Cannot start with 0/1"
        if not verhoeff_check(cleaned):
            return False, "Typo? Checksum invalid"
        return True, "Valid Aadhaar ✓"
    if re.fullmatch(r"[A-Z0-9]{6,12}", cleaned):
        return True, "Format OK ✓"
    return False, "Check ID format"


def validate_pilgrim_rows(rows: list[dict[str, str]]) -> tuple[list[str], list[str]]:
    """Pre-flight audit for non-sensitive Pilgrim Sheet rows (Name, Age, Gender only).

    Blocks Aadhaar/card/password/OTP patterns accidentally typed into Name fields.
    """
    errors: list[str] = []
    warnings: list[str] = []

    for idx, row in enumerate(rows, start=1):
        name = str(row.get("name", "")).strip()
        age_s = str(row.get("age", "")).strip()

        if not name:
            errors.append(f"P{idx}: Missing full name.")
        else:
            ok, msg = validate_no_sensitive_data(name)
            if not ok:
                errors.append(f"P{idx}: {msg}")
            elif any(ch.isdigit() for ch in name):
                warnings.append(f"P{idx}: Name contains digits — confirm it matches your offline photo ID.")

        if not age_s:
            errors.append(f"P{idx}: Missing age.")
        elif not age_s.isdigit() or not 1 <= int(age_s) <= 120:
            errors.append(f"P{idx}: Age must be a whole number (1–120).")
        elif int(age_s) < 18:
            warnings.append(
                f"P{idx}: Age {age_s} (under 18) — verify adult account-holder rules on TTD portal."
            )

    return errors, warnings


def generate_ics_calendar(
    target_dt: datetime,
    *,
    alarm_minutes: list[int] | None = None,
    verified: bool = False,
) -> str:
    """Generate a standard RFC 5545 .ics calendar file for quota release reminders."""
    offsets = sorted({int(m) for m in (alarm_minutes or [1440, 60, 15, 0]) if m >= 0}, reverse=True)
    start_utc = target_dt.astimezone(timezone.utc)
    end_utc = start_utc + timedelta(minutes=30)
    stamp = datetime.now(tz=timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dt_start = start_utc.strftime("%Y%m%dT%H%M%SZ")
    dt_end = end_utc.strftime("%Y%m%dT%H%M%SZ")
    ver_label = "User-Verified Schedule" if verified else "Unverified Reference — Confirm Officially"

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//TTD 300 Darshan Assistant//March 2027//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:ttd-sed-march-2027-{dt_start}@local-assistant",
        f"DTSTAMP:{stamp}",
        f"DTSTART:{dt_start}",
        f"DTEND:{dt_end}",
        f"SUMMARY:TTD {BOOKING_CATEGORY} — {TARGET_MONTH} Target Release",
        (
            f"DESCRIPTION:Official Portal: {OFFICIAL_PORTAL_URL}\\n"
            f"Status: {ver_label}\\n"
            "Complete login\\, OTP\\, CAPTCHA\\, ID entry\\, and payment manually on TTD portal."
        ),
        f"URL:{OFFICIAL_PORTAL_URL}",
    ]
    for mins in offsets:
        trigger = "PT0M" if mins == 0 else f"-PT{mins}M"
        lines.extend(
            [
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                f"DESCRIPTION:TTD {TARGET_MONTH} Darshan reminder ({mins} min before)",
                f"TRIGGER:{trigger}",
                "END:VALARM",
            ]
        )
    lines.extend(["END:VEVENT", "END:VCALENDAR", ""])
    return "\r\n".join(lines)


def export_safe_config_dict(db: Database) -> dict[str, Any]:
    """Export strictly non-sensitive settings, checklist, and ranked dates for web/desktop sync."""
    settings = {
        key: db.get_setting(key, "")
        for key in sorted(SAFE_SYNC_SETTING_KEYS)
    }
    checklist_map = {
        str(item["item_id"]): bool(item["completed"])
        for item in db.get_checklist()
    }
    prep = db.get_preparation()
    return {
        "schema": "ttd_assistant_safe_sync_v1",
        "settings": settings,
        "ranked_dates": db.get_ranked_dates(),
        "preparation": {
            "pilgrim_count": int(prep.get("pilgrim_count", 2)),
            "preferred_date_start": str(prep.get("preferred_date_start", "")),
            "preferred_date_end": str(prep.get("preferred_date_end", "")),
            "backup_date": str(prep.get("backup_date", "")),
            "time_slot": str(prep.get("time_slot", "")),
            "accommodation_pref": str(prep.get("accommodation_pref", "")),
            "travel_mode": str(prep.get("travel_mode", "")),
            "origin_city": str(prep.get("origin_city", "")),
            "accessibility_note": str(prep.get("accessibility_note", "")),
            "notes": str(prep.get("notes", "")),
        },
        "checklist": checklist_map,
    }


def import_safe_config_dict(db: Database, payload: dict[str, Any]) -> tuple[bool, str]:
    """Import ONLY allowlisted non-sensitive settings from a synced JSON file.

    Rejects or ignores any sensitive fields (IDs, Aadhaar, passwords, OTPs, payments).
    """
    if not isinstance(payload, dict):
        return False, "Invalid config file format (expected a JSON object)."

    settings_in = payload.get("settings")
    if isinstance(settings_in, dict):
        filtered: dict[str, str] = {}
        for key, value in settings_in.items():
            if key not in SAFE_SYNC_SETTING_KEYS:
                continue
            val_s = str(value).strip()
            ok, msg = validate_no_sensitive_data(val_s)
            if not ok:
                return False, f"Blocked sensitive text in setting '{key}': {msg}"
            if key == "booking_status" and val_s not in BOOKING_STATUS_OPTIONS:
                continue
            filtered[key] = val_s

        # Never allow release_verified="1" if release_date is empty
        rel_date = filtered.get("release_date", db.get_setting("release_date", ""))
        if not rel_date:
            filtered["release_verified"] = "0"
        if filtered:
            db.set_settings(filtered)

    ranked_in = payload.get("ranked_dates")
    if isinstance(ranked_in, list):
        ok, msg = db.save_ranked_dates(ranked_in)
        if not ok:
            return False, msg

    prep_in = payload.get("preparation")
    if isinstance(prep_in, dict):
        ok, msg = db.save_preparation(prep_in)
        if not ok:
            return False, msg

    chk_in = payload.get("checklist")
    if isinstance(chk_in, dict):
        valid_ids = {str(i["item_id"]) for i in db.get_checklist()}
        for item_id, completed in chk_in.items():
            if str(item_id) in valid_ids:
                db.set_checklist_completed(str(item_id), bool(completed))

    return True, "Synced non-sensitive schedule, dates, checklist, and reminder settings cleanly."
