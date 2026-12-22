"""SQLite persistence layer strictly for non-sensitive local configuration."""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from app.config import (
    DB_PATH,
    DEFAULT_CHECKLIST_ITEMS,
    DEFAULT_RANKED_DATES,
    DEFAULT_SETTINGS,
    TARGET_MONTH_START,
)

# Defensive patterns to discourage accidental entry of sensitive data in free-text fields.
_AADHAAR_OR_LONG_ID_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
_CARD_LIKE_RE = re.compile(r"\b(?:\d[\s-]?){13,19}\b")
_SECRET_ASSIGN_RE = re.compile(
    r"\b(?:password|passwd|pwd|otp|cvv|cvc|pin|aadhaar|aadhar|card\s*no)\s*[:=]\s*\S+",
    re.IGNORECASE,
)


def validate_no_sensitive_data(text: str) -> tuple[bool, str]:
    """Reject text that appears to contain Aadhaar, card numbers, OTPs, or passwords."""
    if not text:
        return True, ""
    if _SECRET_ASSIGN_RE.search(text):
        return (
            False,
            "Blocked for your privacy: notes appear to include a password, OTP, PIN, CVV, Aadhaar, or card value. Never store sensitive details here.",
        )
    if _CARD_LIKE_RE.search(text):
        return (
            False,
            "Blocked for your privacy: detected a 13–19 digit number that looks like a payment card number.",
        )
    if _AADHAAR_OR_LONG_ID_RE.search(text):
        return (
            False,
            "Blocked for your privacy: detected a 12-digit number that looks like an Aadhaar ID. Never store Aadhaar numbers here.",
        )
    return True, ""


def _utc_now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class Database:
    """Manages non-sensitive SQLite storage for the TTD assistant."""

    def __init__(self, db_path: Path | str = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        """Create tables and seed default non-sensitive records if missing."""
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS preparation (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    pilgrim_count INTEGER NOT NULL DEFAULT 2,
                    preferred_date_start TEXT NOT NULL DEFAULT '2027-03-05',
                    preferred_date_end TEXT NOT NULL DEFAULT '2027-03-10',
                    backup_date TEXT NOT NULL DEFAULT '2027-03-15',
                    time_slot TEXT NOT NULL DEFAULT 'Early Morning (05:00 – 09:00)',
                    accommodation_pref TEXT NOT NULL DEFAULT 'Tirumala Cottage / Room',
                    travel_mode TEXT NOT NULL DEFAULT 'Train',
                    origin_city TEXT NOT NULL DEFAULT '',
                    accessibility_note TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS checklist_items (
                    item_id TEXT PRIMARY KEY,
                    category TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    required INTEGER NOT NULL DEFAULT 1,
                    completed INTEGER NOT NULL DEFAULT 0,
                    sort_order INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS notification_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )

            for key, value in DEFAULT_SETTINGS.items():
                conn.execute(
                    """
                    INSERT OR IGNORE INTO settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    """,
                    (key, value, now),
                )

            conn.execute(
                """
                INSERT OR IGNORE INTO preparation (
                    id, pilgrim_count, preferred_date_start, preferred_date_end,
                    backup_date, time_slot, accommodation_pref, travel_mode,
                    origin_city, accessibility_note, notes, updated_at
                ) VALUES (1, 2, ?, '2027-03-10', '2027-03-15',
                          'Early Morning (05:00 – 09:00)', 'Tirumala Cottage / Room',
                          'Train', '', '', '', ?)
                """,
                ("2027-03-05", now),
            )
            # Keep schema valid even if default changes
            _ = TARGET_MONTH_START

            for item in DEFAULT_CHECKLIST_ITEMS:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO checklist_items (
                        item_id, category, title, description,
                        required, completed, sort_order, updated_at
                    ) VALUES (?, ?, ?, ?, ?, 0, ?, ?)
                    """,
                    (
                        str(item["item_id"]),
                        str(item["category"]),
                        str(item["title"]),
                        str(item["description"]),
                        int(item["required"]),
                        int(item["sort_order"]),
                        now,
                    ),
                )

    # --- Settings ---

    def get_setting(self, key: str, default: str = "") -> str:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM settings WHERE key = ?",
                (key,),
            ).fetchone()
        if row is None:
            return DEFAULT_SETTINGS.get(key, default)
        return str(row["value"])

    def get_bool(self, key: str, default: bool = False) -> bool:
        val = self.get_setting(key, "1" if default else "0")
        return val.strip().lower() in {"1", "true", "yes", "on"}

    def get_all_settings(self) -> dict[str, str]:
        result = dict(DEFAULT_SETTINGS)
        with self._connect() as conn:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
        for row in rows:
            result[str(row["key"])] = str(row["value"])
        return result

    def set_setting(self, key: str, value: str) -> None:
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                (key, str(value), now),
            )

    def set_settings(self, values: dict[str, str]) -> None:
        now = _utc_now_iso()
        with self._connect() as conn:
            for key, value in values.items():
                conn.execute(
                    """
                    INSERT INTO settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET
                        value = excluded.value,
                        updated_at = excluded.updated_at
                    """,
                    (key, str(value), now),
                )

    def get_fired_reminders(self, target_key: str) -> set[str]:
        stored_key = self.get_setting("fired_reminders_key", "")
        if stored_key != target_key:
            return set()
        raw = self.get_setting("fired_reminders_json", "[]")
        try:
            items = json.loads(raw)
            if isinstance(items, list):
                return {str(x) for x in items}
        except json.JSONDecodeError:
            pass
        return set()

    def mark_reminder_fired(self, target_key: str, offset_key: str) -> None:
        fired = self.get_fired_reminders(target_key)
        fired.add(offset_key)
        self.set_settings(
            {
                "fired_reminders_key": target_key,
                "fired_reminders_json": json.dumps(sorted(fired)),
            }
        )

    # --- Preparation ---

    def get_preparation(self) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM preparation WHERE id = 1").fetchone()
        if row is None:
            return {
                "pilgrim_count": 2,
                "preferred_date_start": "2027-03-05",
                "preferred_date_end": "2027-03-10",
                "backup_date": "2027-03-15",
                "time_slot": "Early Morning (05:00 – 09:00)",
                "accommodation_pref": "Tirumala Cottage / Room",
                "travel_mode": "Train",
                "origin_city": "",
                "accessibility_note": "",
                "notes": "",
                "updated_at": "",
            }
        return dict(row)

    def save_preparation(self, data: dict[str, Any]) -> tuple[bool, str]:
        for field in ("origin_city", "accessibility_note", "notes"):
            ok, msg = validate_no_sensitive_data(str(data.get(field, "")))
            if not ok:
                return False, msg

        try:
            pilgrim_count = int(data.get("pilgrim_count", 1))
        except (TypeError, ValueError):
            return False, "Pilgrim count must be a valid whole number."
        if not 1 <= pilgrim_count <= 6:
            return False, "Pilgrim count must be between 1 and 6 (verify current TTD booking limits officially)."

        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE preparation SET
                    pilgrim_count = ?,
                    preferred_date_start = ?,
                    preferred_date_end = ?,
                    backup_date = ?,
                    time_slot = ?,
                    accommodation_pref = ?,
                    travel_mode = ?,
                    origin_city = ?,
                    accessibility_note = ?,
                    notes = ?,
                    updated_at = ?
                WHERE id = 1
                """,
                (
                    pilgrim_count,
                    str(data.get("preferred_date_start", "")).strip(),
                    str(data.get("preferred_date_end", "")).strip(),
                    str(data.get("backup_date", "")).strip(),
                    str(data.get("time_slot", "")).strip(),
                    str(data.get("accommodation_pref", "")).strip(),
                    str(data.get("travel_mode", "")).strip(),
                    str(data.get("origin_city", "")).strip(),
                    str(data.get("accessibility_note", "")).strip(),
                    str(data.get("notes", "")).strip(),
                    now,
                ),
            )
        return True, "Preparation preferences saved locally (non-sensitive data only)."

    # --- Checklist ---

    def get_checklist(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM checklist_items ORDER BY sort_order ASC, item_id ASC"
            ).fetchall()
        return [dict(r) for r in rows]

    def set_checklist_completed(self, item_id: str, completed: bool) -> None:
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "UPDATE checklist_items SET completed = ?, updated_at = ? WHERE item_id = ?",
                (1 if completed else 0, now, item_id),
            )

    def reset_checklist(self) -> None:
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "UPDATE checklist_items SET completed = 0, updated_at = ?",
                (now,),
            )

    def mark_all_checklist(self, completed: bool) -> None:
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "UPDATE checklist_items SET completed = ?, updated_at = ?",
                (1 if completed else 0, now),
            )

    def get_status_history(self, limit: int = 10) -> list[dict[str, str]]:
        """Return recent manual booking status transitions (newest first)."""
        raw = self.get_setting("status_history_json", "[]")
        try:
            items = json.loads(raw)
            if isinstance(items, list):
                cleaned = [
                    {
                        "status": str(item.get("status", "")),
                        "timestamp": str(item.get("timestamp", "")),
                    }
                    for item in items
                    if isinstance(item, dict) and item.get("status")
                ]
                return cleaned[:limit]
        except json.JSONDecodeError:
            pass
        return []

    def record_status_update(self, new_status: str, timestamp_str: str | None = None) -> None:
        """Persist booking_status and append a manual history entry (newest first)."""
        ts = timestamp_str or datetime.now().astimezone().strftime("%d %b %Y, %I:%M %p IST")
        history = self.get_status_history(limit=25)
        history.insert(0, {"status": new_status, "timestamp": ts})
        self.set_settings(
            {
                "booking_status": new_status,
                "status_history_json": json.dumps(history[:25]),
            }
        )

    def get_checklist_progress(self) -> tuple[int, int, int, int]:
        """Return (completed_all, total_all, completed_required, total_required)."""
        items = self.get_checklist()
        total_all = len(items)
        completed_all = sum(1 for i in items if i["completed"])
        req = [i for i in items if i["required"]]
        total_req = len(req)
        completed_req = sum(1 for i in req if i["completed"])
        return completed_all, total_all, completed_req, total_req

    # --- Notification Log ---

    def add_notification_log(
        self, title: str, message: str, channel: str, status: str
    ) -> None:
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO notification_log (title, message, channel, status, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (title, message, channel, status, now),
            )
            # Keep the most recent 100 log entries
            conn.execute(
                """
                DELETE FROM notification_log
                WHERE id NOT IN (
                    SELECT id FROM notification_log ORDER BY id DESC LIMIT 100
                )
                """
            )

    def get_notification_logs(self, limit: int = 30) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM notification_log ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def clear_notification_logs(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM notification_log")

    # --- Ranked March 2027 Fallback Dates (Non-sensitive) ---

    def get_ranked_dates(self) -> list[dict[str, str]]:
        """Return 4 ranked fallback date/slot preferences."""
        raw = self.get_setting("ranked_dates_json", "")
        if raw:
            try:
                data = json.loads(raw)
                if isinstance(data, list) and data:
                    result: list[dict[str, str]] = []
                    for idx in range(4):
                        if idx < len(data) and isinstance(data[idx], dict):
                            result.append(
                                {
                                    "date": str(data[idx].get("date", "")).strip(),
                                    "slot": str(data[idx].get("slot", "Any Available Slot")).strip()
                                    or "Any Available Slot",
                                }
                            )
                        else:
                            result.append(dict(DEFAULT_RANKED_DATES[idx]))
                    return result
            except json.JSONDecodeError:
                pass
        return [dict(item) for item in DEFAULT_RANKED_DATES]

    def save_ranked_dates(self, entries: list[dict[str, str]]) -> tuple[bool, str]:
        """Validate and persist up to 4 ranked fallback date/slot preferences."""
        cleaned: list[dict[str, str]] = []
        for idx, entry in enumerate(entries[:4]):
            date_s = str(entry.get("date", "")).strip()
            slot_s = str(entry.get("slot", "Any Available Slot")).strip() or "Any Available Slot"
            if date_s:
                try:
                    datetime.strptime(date_s, "%Y-%m-%d")
                except ValueError:
                    return False, f"Priority #{idx + 1} date must use YYYY-MM-DD format."
            cleaned.append({"date": date_s, "slot": slot_s})
        while len(cleaned) < 4:
            cleaned.append({"date": "", "slot": "Any Available Slot"})
        self.set_setting("ranked_dates_json", json.dumps(cleaned))
        return True, "Ranked March 2027 fallback dates saved locally."
