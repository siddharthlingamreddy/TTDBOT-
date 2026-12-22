"""Official portal launcher and authorized availability status reporting."""

from __future__ import annotations

import webbrowser
from dataclasses import dataclass
import re
from urllib.parse import urlparse

from app.config import (
    ALLOWED_HOSTS,
    AVAILABILITY_LIMITATION_TEXT,
    OFFICIAL_INFO_URL,
    OFFICIAL_PORTAL_URL,
)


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


def build_copy_queue(
    pilgrims: list[dict[str, str]],
    *,
    include_ids: bool = False,
) -> list[tuple[str, str]]:
    """Build an ordered volatile session-only copy queue: [(label, value), ...].

    ID numbers are included only in RAM when include_ids=True and are never persisted.
    """
    from app.database import validate_no_sensitive_data

    queue: list[tuple[str, str]] = []
    for idx, p in enumerate(pilgrims, start=1):
        name = str(p.get("name", "")).strip()
        age = str(p.get("age", "")).strip()
        id_num = str(p.get("id_num", "")).strip()
        if name:
            ok, _ = validate_no_sensitive_data(name)
            if ok:
                queue.append((f"P{idx} Name", name))
        if age and age.isdigit() and 1 <= int(age) <= 120:
            queue.append((f"P{idx} Age", age))
        if include_ids and id_num:
            queue.append((f"P{idx} ID", id_num))
    return queue


# --- Verhoeff Checksum & Photo ID Format Validation (RAM-only, offline) ---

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
    """Return True if a numeric string satisfies the Verhoeff checksum (used by Aadhaar)."""
    if not digits.isdigit():
        return False
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[i % 8][int(ch)]]
    return c == 0


def validate_id_proof(id_type: str, raw_value: str) -> tuple[bool, str]:
    """Validate Photo ID format locally (never stores or transmits the value).

    Returns (is_valid, short_status_message).
    """
    cleaned = re.sub(r"[\s-]+", "", (raw_value or "").strip()).upper()
    if not cleaned:
        return True, "Empty"

    if id_type == "Aadhaar":
        if not cleaned.isdigit() or len(cleaned) != 12:
            return False, f"Need 12 digits ({len(cleaned)})"
        if cleaned[0] in {"0", "1"}:
            return False, "Aadhaar cannot start with 0/1"
        if not verhoeff_check(cleaned):
            return False, "Typo? Checksum invalid"
        return True, "Valid Aadhaar ✓"

    if id_type == "Passport":
        if not re.fullmatch(r"[A-Z][0-9]{7}", cleaned) and not re.fullmatch(r"[A-Z0-9]{6,9}", cleaned):
            return False, "Check Passport format"
        return True, "Format OK ✓"

    if id_type == "Voter ID":
        if not re.fullmatch(r"[A-Z]{3}[0-9]{7}", cleaned):
            return False, "Expect AAA0000000"
        return True, "Format OK ✓"

    if len(cleaned) < 4:
        return False, "Too short"
    return True, "Format OK ✓"


def validate_pilgrim_rows(rows: list[dict[str, str]]) -> tuple[list[str], list[str]]:
    """Pre-flight audit for Fast Copy Sheet rows.

    Returns (errors, warnings) without logging or exposing raw ID numbers.
    """
    errors: list[str] = []
    warnings: list[str] = []
    seen_ids: dict[str, int] = {}

    for idx, row in enumerate(rows, start=1):
        name = str(row.get("name", "")).strip()
        age_s = str(row.get("age", "")).strip()
        id_type = str(row.get("id_type", "Aadhaar")).strip() or "Aadhaar"
        id_raw = str(row.get("id_num", "")).strip()

        if not name:
            errors.append(f"P{idx}: Missing full name.")
        elif any(ch.isdigit() for ch in name):
            warnings.append(f"P{idx}: Name contains digits — confirm it matches photo ID.")

        if not age_s:
            errors.append(f"P{idx}: Missing age.")
        elif not age_s.isdigit() or not 1 <= int(age_s) <= 120:
            errors.append(f"P{idx}: Age must be a whole number (1–120).")
        elif int(age_s) < 18:
            warnings.append(
                f"P{idx}: Age {age_s} (under 18) — verify adult account-holder rules on TTD portal."
            )

        if id_raw:
            ok, msg = validate_id_proof(id_type, id_raw)
            if not ok:
                errors.append(f"P{idx} ({id_type}): {msg}.")
            norm = re.sub(r"[\s-]+", "", id_raw).upper()
            if norm in seen_ids:
                errors.append(f"P{seen_ids[norm]} & P{idx}: Duplicate Photo ID detected.")
            else:
                seen_ids[norm] = idx
        else:
            warnings.append(f"P{idx}: No Photo ID entered (type it directly on TTD portal).")

    return errors, warnings
