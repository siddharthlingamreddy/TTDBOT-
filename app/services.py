"""Official portal launcher and authorized availability status reporting."""

from __future__ import annotations

import webbrowser
from dataclasses import dataclass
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
