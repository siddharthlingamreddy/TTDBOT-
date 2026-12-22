"""Official portal launcher, non-sensitive sync/ICS helpers, and pilgrim checks (TTDBOT 2.0)."""

from __future__ import annotations

import webbrowser
from dataclasses import dataclass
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
from app.scheduler import validate_date_str, validate_time_str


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
        return False, f"Please open {url} manually in your browser."
    except Exception as exc:
        return False, f"Unable to open browser ({type(exc).__name__}: {exc}). Visit {url} manually."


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


def get_pilgrim_missing_fields(pilgrim: dict[str, Any]) -> list[str]:
    """Return human-readable missing booking-readiness fields for one pilgrim (no ID numbers)."""
    missing: list[str] = []
    name = str(pilgrim.get("name", "")).strip()
    age_s = str(pilgrim.get("age", "")).strip()
    if not name:
        missing.append("Name")
    if not age_s:
        missing.append("Age")
    elif not age_s.isdigit() or not 1 <= int(age_s) <= 120:
        missing.append("Valid Age")
    if not bool(pilgrim.get("id_ready_offline", False)):
        missing.append("Offline ID check")
    return missing


def validate_pilgrim_list(pilgrims: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    """Audit selected non-sensitive pilgrims (Name, Age, Gender, offline ID checkbox only)."""
    errors: list[str] = []
    warnings: list[str] = []

    selected = [p for p in pilgrims if p.get("selected", True)]
    if not selected:
        warnings.append("No pilgrims are currently selected for this booking.")
        return errors, warnings

    if len(selected) > 6:
        warnings.append(
            f"{len(selected)} pilgrims selected — verify current TTD per-booking limit (typically 6)."
        )

    for idx, p in enumerate(selected, start=1):
        name = str(p.get("name", "")).strip()
        age_s = str(p.get("age", "")).strip()
        if not name:
            errors.append(f"Pilgrim #{idx}: Missing full name.")
        else:
            ok, msg = validate_no_sensitive_data(name)
            if not ok:
                errors.append(f"Pilgrim #{idx}: {msg}")
            elif any(ch.isdigit() for ch in name):
                warnings.append(f"Pilgrim #{idx}: Name contains digits — verify offline photo ID spelling.")

        if not age_s:
            errors.append(f"Pilgrim #{idx}: Missing age.")
        elif not age_s.isdigit() or not 1 <= int(age_s) <= 120:
            errors.append(f"Pilgrim #{idx}: Age must be a whole number (1–120).")
        elif int(age_s) < 18:
            warnings.append(
                f"Pilgrim #{idx} (age {age_s}): Under 18 — verify adult account-holder rules on TTD portal."
            )

        if not bool(p.get("id_ready_offline", False)):
            warnings.append(f"Pilgrim #{idx}: Mark offline photo ID ready ({p.get('id_type_label', 'Photo ID')}).")

    return errors, warnings


def build_printable_prep_sheet(db: Database) -> str:
    """Build a clean, non-sensitive printable plain-text preparation sheet."""
    prep = db.get_preparation()
    pilgrims = [p for p in db.get_pilgrims() if p.get("selected", True)]
    dates = [d for d in db.get_date_priorities() if d.get("acceptable", True)]
    rel_date = db.get_setting("release_date", "")
    rel_time = db.get_setting("release_time", "10:00")
    verified = bool(rel_date) and db.get_bool("release_verified", False)
    status = db.get_setting("booking_status", BOOKING_STATUS_OPTIONS[0])
    conf_ref = db.get_setting("confirmation_ref", "")

    lines = [
        "TTDBOT 2.0 — March 2027 ₹300 Special Entry Darshan Preparation Sheet",
        "=" * 68,
        f"Official Portal : {OFFICIAL_PORTAL_URL}",
        f"Release Schedule: {f'{rel_date} {rel_time} IST' if rel_date else 'Not Set'} ({'Verified' if verified else 'Unverified'})",
        f"Booking Status  : {status}",
    ]
    if conf_ref:
        lines.append(f"Confirmation Ref: {conf_ref}")

    lines.extend(["", "ORDERED ACCEPTABLE DATES", "-" * 24])
    if dates:
        for i, d in enumerate(dates, start=1):
            note = f" — {d['note']}" if d.get("note") else ""
            lines.append(f"  {i}. {d['date']} | {d['slot']} [{d['kind']}]{note}")
    else:
        lines.append("  No acceptable dates configured yet.")

    lines.extend(["", f"SELECTED PILGRIMS ({len(pilgrims)}) — Non-sensitive only (keep IDs offline)", "-" * 60])
    if pilgrims:
        for i, p in enumerate(pilgrims, start=1):
            id_state = "ID ready offline" if p.get("id_ready_offline") else "ID NOT confirmed"
            lines.append(
                f"  {i}. {p.get('name') or '(Unnamed)'} | Age: {p.get('age') or '?'} | "
                f"{p.get('gender')} | Group: {p.get('group')} | {p.get('id_type_label')} ({id_state})"
            )
    else:
        lines.append("  No pilgrims selected yet.")

    lines.extend(
        [
            "",
            "TRIP PREFERENCES",
            "-" * 16,
            f"  Est. Base Fee  : ₹{len(pilgrims or [1] * int(prep.get('pilgrim_count', 2))) * 300:,}",
            f"  Travel Mode    : {prep.get('travel_mode', 'Undecided')}",
            f"  Accommodation  : {prep.get('accommodation_pref', 'Not Needed')}",
            f"  Origin City    : {prep.get('origin_city') or 'Not set'}",
            f"  Notes          : {prep.get('notes') or 'None'}",
            "",
            "REMINDER: Never share Aadhaar, passport numbers, OTPs, passwords, or payment info.",
            "Complete login, OTP, CAPTCHA, ID entry, submission, and payment on ttdevasthanams.ap.gov.in only.",
        ]
    )
    return "\n".join(lines)


def generate_ics_calendar(
    target_dt: datetime,
    *,
    alarm_minutes: list[int] | None = None,
    verified: bool = False,
) -> str:
    """Generate a standard RFC 5545 .ics calendar file for quota release reminders."""
    offsets = sorted({int(m) for m in (alarm_minutes or [1440, 60, 30, 15, 5, 0]) if m >= 0}, reverse=True)
    start_utc = target_dt.astimezone(timezone.utc)
    end_utc = start_utc + timedelta(minutes=30)
    stamp = datetime.now(tz=timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dt_start = start_utc.strftime("%Y%m%dT%H%M%SZ")
    dt_end = end_utc.strftime("%Y%m%dT%H%M%SZ")
    ver_label = "User-Verified Official Schedule" if verified else "Unverified Reference — Confirm Officially"

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//TTDBOT 2.0//March 2027//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:ttd-sed-march-2027-{dt_start}@ttdbot2",
        f"DTSTAMP:{stamp}",
        f"DTSTART:{dt_start}",
        f"DTEND:{dt_end}",
        f"SUMMARY:TTD {BOOKING_CATEGORY} — {TARGET_MONTH} Quota Release",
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
    """Export strictly non-sensitive settings, date priorities, pilgrims, and checklist."""
    settings = {key: db.get_setting(key, "") for key in sorted(SAFE_SYNC_SETTING_KEYS)}
    checklist_map = {str(item["item_id"]): bool(item["completed"]) for item in db.get_checklist()}
    prep = db.get_preparation()
    return {
        "schema": "ttdbot_2_safe_sync_v1",
        "settings": settings,
        "date_priorities": db.get_date_priorities(),
        "pilgrims": db.get_pilgrims(),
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
    """Import ONLY allowlisted non-sensitive settings from JSON."""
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
                return False, f"Blocked sensitive value in setting '{key}': {msg}"
            if key == "booking_status" and val_s not in BOOKING_STATUS_OPTIONS:
                continue
            if key == "release_date" and val_s and not validate_date_str(val_s):
                return False, "Invalid release_date in config JSON (expected YYYY-MM-DD)."
            if key == "release_time" and val_s and not validate_time_str(val_s):
                return False, "Invalid release_time in config JSON (expected HH:MM)."
            if key == "release_time" and val_s:
                val_s = val_s[:5]
            if key in {"quiet_hours_start", "quiet_hours_end"} and val_s and not validate_time_str(val_s):
                return False, f"Invalid {key} in config JSON (expected HH:MM)."
            filtered[key] = val_s

        rel_date = filtered.get("release_date", db.get_setting("release_date", ""))
        if not rel_date:
            filtered["release_verified"] = "0"
        if filtered:
            db.set_settings(filtered)

    dp_in = payload.get("date_priorities")
    if isinstance(dp_in, list):
        ok, msg = db.save_date_priorities(dp_in)
        if not ok:
            return False, msg

    pilgrims_in = payload.get("pilgrims")
    if isinstance(pilgrims_in, list):
        ok, msg = db.save_pilgrims(pilgrims_in)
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

    return True, "Imported non-sensitive TTDBOT 2.0 configuration cleanly."
