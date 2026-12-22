"""Timezone-aware IST countdown calculation and scheduled reminder logic."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.config import IST_TIMEZONE_NAME, REMINDER_OFFSETS
from app.database import Database


def get_ist_tz() -> timezone | ZoneInfo:
    """Return Asia/Kolkata timezone with a fixed +05:30 fallback."""
    try:
        return ZoneInfo(IST_TIMEZONE_NAME)
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=5, minutes=30), name="IST")


IST = get_ist_tz()


def now_ist() -> datetime:
    """Return current timezone-aware IST datetime."""
    return datetime.now(tz=IST)


def parse_release_datetime(date_str: str, time_str: str) -> datetime | None:
    """Parse YYYY-MM-DD and HH:MM (or HH:MM:SS) strings as an IST-aware datetime."""
    d_str = (date_str or "").strip()
    t_str = (time_str or "").strip()
    if not d_str:
        return None
    if not t_str:
        t_str = "10:00"
    # Accept HH:MM:SS gracefully by normalizing to HH:MM
    if len(t_str) >= 5 and t_str[2] == ":":
        t_str = t_str[:5]
    try:
        dt = datetime.strptime(f"{d_str} {t_str}", "%Y-%m-%d %H:%M")
        return dt.replace(tzinfo=IST)
    except ValueError:
        return None


def validate_date_str(date_str: str) -> bool:
    """Validate YYYY-MM-DD date string."""
    s = (date_str or "").strip()
    if not s:
        return True
    try:
        datetime.strptime(s, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def validate_time_str(time_str: str) -> bool:
    """Validate HH:MM (or HH:MM:SS) 24-hour time string."""
    s = (time_str or "").strip()
    if not s:
        return False
    if len(s) == 8 and s[2] == ":" and s[5] == ":":
        s = s[:5]
    try:
        datetime.strptime(s, "%H:%M")
        return True
    except ValueError:
        return False


def is_in_quiet_hours(
    now_dt: datetime,
    start_str: str,
    end_str: str,
) -> bool:
    """Return True if now_dt (IST) falls within the configured quiet window."""
    try:
        start_t = datetime.strptime(start_str.strip(), "%H:%M").time()
        end_t = datetime.strptime(end_str.strip(), "%H:%M").time()
    except ValueError:
        return False
    current_t: time = now_dt.astimezone(IST).time()
    if start_t <= end_t:
        return start_t <= current_t < end_t
    # Overnight window (e.g., 23:00 to 06:30)
    return current_t >= start_t or current_t < end_t


@dataclass(frozen=True)
class CountdownSnapshot:
    state: str  # "unset" | "upcoming" | "imminent" | "release_window" | "past"
    days: int
    hours: int
    minutes: int
    seconds: int
    total_seconds: int
    target_display: str
    headline: str
    detail: str


def compute_countdown(
    target_dt: datetime | None,
    now_dt: datetime | None = None,
) -> CountdownSnapshot:
    """Compute a structured countdown snapshot relative to IST."""
    if target_dt is None:
        return CountdownSnapshot(
            state="unset",
            days=0,
            hours=0,
            minutes=0,
            seconds=0,
            total_seconds=0,
            target_display="Not set",
            headline="Release Date Not Set",
            detail="Set a verified date & time (IST) in Schedule & Reminders after confirming on ttdevasthanams.ap.gov.in.",
        )

    current = (now_dt or now_ist()).astimezone(IST)
    target = target_dt.astimezone(IST)
    delta = target - current
    total_sec = int(delta.total_seconds())
    target_display = target.strftime("%d %b %Y, %I:%M %p IST")

    if total_sec > 0:
        days, rem = divmod(total_sec, 86400)
        hours, rem = divmod(rem, 3600)
        minutes, seconds = divmod(rem, 60)
        if total_sec <= 3600:
            state = "imminent"
            headline = "Quota Release Soon"
            detail = "Open ttdevasthanams.ap.gov.in shortly and verify your login & OTP readiness."
        else:
            state = "upcoming"
            headline = "Countdown to Target Quota Release"
            detail = "Use this time to finish your checklist and verify the exact schedule officially."
        return CountdownSnapshot(
            state=state,
            days=days,
            hours=hours,
            minutes=minutes,
            seconds=seconds,
            total_seconds=total_sec,
            target_display=target_display,
            headline=headline,
            detail=detail,
        )

    elapsed = abs(total_sec)
    if elapsed <= 3600:
        return CountdownSnapshot(
            state="release_window",
            days=0,
            hours=0,
            minutes=0,
            seconds=0,
            total_seconds=total_sec,
            target_display=target_display,
            headline="Target Release Window Is Open",
            detail="Check the official TTD portal manually now. Complete OTP, queue, verification, and payment yourself.",
        )

    return CountdownSnapshot(
        state="past",
        days=0,
        hours=0,
        minutes=0,
        seconds=0,
        total_seconds=total_sec,
        target_display=target_display,
        headline="Scheduled Time Has Passed",
        detail="Check ttdevasthanams.ap.gov.in for current March 2027 status or update your target date.",
    )


@dataclass(frozen=True)
class DueReminder:
    offset_key: str
    title: str
    message: str
    target_key: str


class ReminderEvaluator:
    """Determines which scheduled reminders should trigger right now."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def collect_due_reminders(
        self,
        now_dt: datetime | None = None,
    ) -> list[DueReminder]:
        if not self.db.get_bool("notifications_enabled", True):
            return []

        current = (now_dt or now_ist()).astimezone(IST)
        if self.db.get_bool("quiet_hours_enabled", False):
            q_start = self.db.get_setting("quiet_hours_start", "23:00")
            q_end = self.db.get_setting("quiet_hours_end", "06:30")
            if is_in_quiet_hours(current, q_start, q_end):
                return []

        date_str = self.db.get_setting("release_date", "")
        time_str = self.db.get_setting("release_time", "")
        target = parse_release_datetime(date_str, time_str)
        if target is None:
            return []

        target_key = target.isoformat(timespec="minutes")
        remaining_sec = (target - current).total_seconds()
        # Only trigger reminders within a relevant window (don't fire stale alerts hours after release)
        if remaining_sec < -600:
            return []

        fired = self.db.get_fired_reminders(target_key)
        verified = self.db.get_bool("release_verified", False)
        status_note = "" if verified else " (Verify official schedule on TTD portal.)"
        due: list[DueReminder] = []

        # Fire only the single most urgent un-fired offset that we have crossed so restarting
        # close to release doesn't spam 4 notifications at once.
        crossed: list[tuple[str, str, int]] = []
        for key, label, mins_before in REMINDER_OFFSETS:
            if not self.db.get_bool(f"notify_release_{key}", True):
                continue
            if key in fired:
                continue
            threshold_sec = mins_before * 60
            if remaining_sec <= threshold_sec:
                crossed.append((key, label, mins_before))

        if not crossed:
            return []

        # Sort by smallest mins_before (most urgent first)
        crossed.sort(key=lambda item: item[2])
        urgent_key, urgent_label, urgent_mins = crossed[0]

        # Mark older less-urgent ones as fired so they never retroactively pop up later
        for key, _, _ in crossed[1:]:
            self.db.mark_reminder_fired(target_key, key)

        if urgent_mins == 0:
            title = "TTD Quota Release Time!"
            message = (
                f"Target time reached for March 2027 ₹300 Special Entry Darshan "
                f"({target.strftime('%d %b, %I:%M %p IST')}). Open ttdevasthanams.ap.gov.in manually.{status_note}"
            )
        else:
            title = f"TTD Reminder: {urgent_label}"
            message = (
                f"March 2027 ₹300 Darshan target release is at "
                f"{target.strftime('%d %b %Y, %I:%M %p IST')}. Check your checklist & login readiness.{status_note}"
            )

        due.append(
            DueReminder(
                offset_key=urgent_key,
                title=title,
                message=message,
                target_key=target_key,
            )
        )
        return due


@dataclass(frozen=True)
class NextReminderInfo:
    active: bool
    summary: str
    detail: str


def get_next_scheduled_reminder(
    db: Database,
    now_dt: datetime | None = None,
) -> NextReminderInfo:
    """Return a user-friendly preview of the next upcoming desktop reminder."""
    if not db.get_bool("notifications_enabled", True):
        return NextReminderInfo(
            active=False,
            summary="Reminders paused",
            detail="Enable Windows desktop notifications in Reminders & Schedule.",
        )

    target = parse_release_datetime(
        db.get_setting("release_date", ""),
        db.get_setting("release_time", ""),
    )
    if target is None:
        return NextReminderInfo(
            active=False,
            summary="No target date set",
            detail="Set a release date & time (IST) to schedule alerts.",
        )

    current = (now_dt or now_ist()).astimezone(IST)
    target_key = target.isoformat(timespec="minutes")
    fired = db.get_fired_reminders(target_key)

    candidates: list[tuple[datetime, str]] = []
    for key, label, mins_before in REMINDER_OFFSETS:
        if not db.get_bool(f"notify_release_{key}", True) or key in fired:
            continue
        fire_at = target - timedelta(minutes=mins_before)
        if fire_at > current:
            candidates.append((fire_at, label))

    if not candidates:
        return NextReminderInfo(
            active=False,
            summary="No upcoming alerts left",
            detail=f"Target: {target.strftime('%d %b %Y, %I:%M %p IST')}",
        )

    candidates.sort(key=lambda item: item[0])
    next_dt, next_label = candidates[0]
    quiet_note = ""
    if db.get_bool("quiet_hours_enabled", False):
        if is_in_quiet_hours(
            next_dt,
            db.get_setting("quiet_hours_start", "23:00"),
            db.get_setting("quiet_hours_end", "06:30"),
        ):
            quiet_note = " (suppressed by quiet hours)"

    return NextReminderInfo(
        active=True,
        summary=f"Next alert: {next_label}",
        detail=f"{next_dt.strftime('%d %b %Y, %I:%M %p IST')}{quiet_note}",
    )
