"""SQLite persistence layer strictly for non-sensitive local configuration."""

from __future__ import annotations

import json
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from app.config import (
    BOOKING_STATUS_OPTIONS,
    DB_PATH,
    DEFAULT_CHECKLIST_ITEMS,
    DEFAULT_DATE_PRIORITIES,
    DEFAULT_SETTINGS,
)

# Defensive patterns blocking accidental entry of sensitive data in ANY field.
_AADHAAR_OR_LONG_ID_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
_CARD_LIKE_RE = re.compile(r"\b(?:\d[\s-]?){13,19}\b")
_SECRET_ASSIGN_RE = re.compile(
    r"\b(?:password|passwd|pwd|otp|cvv|cvc|pin|aadhaar|aadhar|passport|card\s*no)\s*[:=]\s*\S+",
    re.IGNORECASE,
)


def validate_no_sensitive_data(text: str) -> tuple[bool, str]:
    """Reject text that appears to contain Aadhaar, passport, card numbers, OTPs, or passwords."""
    if not text:
        return True, ""
    if _SECRET_ASSIGN_RE.search(text):
        return (
            False,
            "Blocked for privacy: detected a password, OTP, PIN, CVV, Aadhaar, passport, or card value. Never enter sensitive data here.",
        )
    if _CARD_LIKE_RE.search(text):
        return (
            False,
            "Blocked for privacy: detected a 13–19 digit number resembling a payment card number.",
        )
    if _AADHAAR_OR_LONG_ID_RE.search(text):
        return (
            False,
            "Blocked for privacy: detected a 12-digit number resembling an Aadhaar ID. Never enter Aadhaar numbers here.",
        )
    return True, ""


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class Database:
    """Manages non-sensitive SQLite storage for TTDBOT 2.0."""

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
        now = _now_iso()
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
                    accommodation_pref TEXT NOT NULL DEFAULT 'Not Needed',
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

            # Track whether date_priorities_json existed prior to inserting defaults
            dp_existed = (
                conn.execute("SELECT 1 FROM settings WHERE key = 'date_priorities_json'").fetchone()
                is not None
            )

            for key, value in DEFAULT_SETTINGS.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                    (key, value, now),
                )

            conn.execute(
                """
                INSERT OR IGNORE INTO preparation (
                    id, pilgrim_count, preferred_date_start, preferred_date_end,
                    backup_date, time_slot, accommodation_pref, travel_mode,
                    origin_city, accessibility_note, notes, updated_at
                ) VALUES (1, 2, '2027-03-05', '2027-03-10', '2027-03-15',
                          'Early Morning (05:00 – 09:00)', 'Not Needed',
                          'Train', '', '', '', ?)
                """,
                (now,),
            )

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

            # Ensure stored booking status matches one of the 8 official steps
            cur_row = conn.execute("SELECT value FROM settings WHERE key = 'booking_status'").fetchone()
            if cur_row is None or str(cur_row["value"]) not in BOOKING_STATUS_OPTIONS:
                conn.execute(
                    "UPDATE settings SET value = ?, updated_at = ? WHERE key = 'booking_status'",
                    (BOOKING_STATUS_OPTIONS[0], now),
                )

            # Seed default date priorities only on first creation (so clearing all dates persists)
            if not dp_existed:
                legacy_row = conn.execute("SELECT value FROM settings WHERE key = 'ranked_dates_json'").fetchone()
                migrated: list[dict[str, object]] = []
                if legacy_row and str(legacy_row["value"]).strip():
                    try:
                        legacy = json.loads(str(legacy_row["value"]))
                        if isinstance(legacy, list):
                            for idx, entry in enumerate(legacy):
                                if isinstance(entry, dict) and str(entry.get("date", "")).strip():
                                    migrated.append(
                                        {
                                            "id": f"dp_m_{idx + 1}",
                                            "date": str(entry.get("date", "")).strip(),
                                            "slot": str(entry.get("slot", "Any Available Slot")).strip() or "Any Available Slot",
                                            "kind": "Preferred" if idx == 0 else "Backup",
                                            "acceptable": True,
                                            "note": "",
                                        }
                                    )
                    except json.JSONDecodeError:
                        pass
                seed = migrated or DEFAULT_DATE_PRIORITIES
                conn.execute(
                    "UPDATE settings SET value = ?, updated_at = ? WHERE key = 'date_priorities_json'",
                    (json.dumps(seed), now),
                )

    # --- Settings ---

    def get_setting(self, key: str, default: str = "") -> str:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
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
        now = _now_iso()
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
        now = _now_iso()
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
        try:
            items = json.loads(self.get_setting("fired_reminders_json", "[]"))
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
                "accommodation_pref": "Not Needed",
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
            return False, "Pilgrim count must be between 1 and 6."

        now = _now_iso()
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
        return True, "Preparation preferences saved locally."

    # --- Date Priority System (Non-sensitive) ---

    def get_date_priorities(self) -> list[dict[str, Any]]:
        try:
            raw = json.loads(self.get_setting("date_priorities_json", "[]"))
            if isinstance(raw, list):
                cleaned: list[dict[str, Any]] = []
                for item in raw:
                    if not isinstance(item, dict):
                        continue
                    cleaned.append(
                        {
                            "id": str(item.get("id") or f"dp_{uuid.uuid4().hex[:8]}"),
                            "date": str(item.get("date", "")).strip(),
                            "slot": str(item.get("slot", "Any Available Slot")).strip() or "Any Available Slot",
                            "kind": "Preferred" if item.get("kind") == "Preferred" else "Backup",
                            "acceptable": bool(item.get("acceptable", True)),
                            "note": str(item.get("note", "")).strip(),
                        }
                    )
                return cleaned
        except json.JSONDecodeError:
            pass
        return []

    def save_date_priorities(self, entries: list[dict[str, Any]]) -> tuple[bool, str]:
        cleaned: list[dict[str, Any]] = []
        for idx, entry in enumerate(entries, start=1):
            date_s = str(entry.get("date", "")).strip()
            if not date_s:
                return False, f"Date priority #{idx} is missing a date."
            try:
                datetime.strptime(date_s, "%Y-%m-%d")
            except ValueError:
                return False, f"Date priority #{idx} must use YYYY-MM-DD format."
            note_s = str(entry.get("note", "")).strip()
            ok, msg = validate_no_sensitive_data(note_s)
            if not ok:
                return False, f"Date priority #{idx}: {msg}"
            cleaned.append(
                {
                    "id": str(entry.get("id") or f"dp_{uuid.uuid4().hex[:8]}"),
                    "date": date_s,
                    "slot": str(entry.get("slot", "Any Available Slot")).strip() or "Any Available Slot",
                    "kind": "Preferred" if entry.get("kind") == "Preferred" else "Backup",
                    "acceptable": bool(entry.get("acceptable", True)),
                    "note": note_s,
                }
            )
        self.set_setting("date_priorities_json", json.dumps(cleaned))
        return True, f"Saved {len(cleaned)} ranked date priority item(s)."

    # --- Non-Sensitive Pilgrim Manager (NO ID numbers!) ---

    def get_pilgrims(self) -> list[dict[str, Any]]:
        try:
            raw = json.loads(self.get_setting("pilgrims_json", "[]"))
            if isinstance(raw, list):
                cleaned: list[dict[str, Any]] = []
                for item in raw:
                    if not isinstance(item, dict):
                        continue
                    cleaned.append(
                        {
                            "id": str(item.get("id") or f"p_{uuid.uuid4().hex[:8]}"),
                            "name": str(item.get("name", "")).strip(),
                            "age": str(item.get("age", "")).strip(),
                            "gender": str(item.get("gender", "Male")).strip() or "Male",
                            "group": str(item.get("group", "Family")).strip() or "Family",
                            "id_type_label": str(item.get("id_type_label", "Aadhaar")).strip() or "Aadhaar",
                            "id_ready_offline": bool(item.get("id_ready_offline", False)),
                            "selected": bool(item.get("selected", True)),
                        }
                    )
                return cleaned
        except json.JSONDecodeError:
            pass
        return []

    def save_pilgrims(self, pilgrims: list[dict[str, Any]]) -> tuple[bool, str]:
        cleaned: list[dict[str, Any]] = []
        for idx, p in enumerate(pilgrims, start=1):
            name = str(p.get("name", "")).strip()
            age = str(p.get("age", "")).strip()
            group = str(p.get("group", "Family")).strip() or "Family"
            for label, val in (("name", name), ("group", group)):
                ok, msg = validate_no_sensitive_data(val)
                if not ok:
                    return False, f"Pilgrim #{idx} {label}: {msg}"
            if age and (not age.isdigit() or not 1 <= int(age) <= 120):
                return False, f"Pilgrim #{idx}: age must be a whole number (1–120)."
            cleaned.append(
                {
                    "id": str(p.get("id") or f"p_{uuid.uuid4().hex[:8]}"),
                    "name": name,
                    "age": age,
                    "gender": str(p.get("gender", "Male")).strip() or "Male",
                    "group": group,
                    "id_type_label": str(p.get("id_type_label", "Aadhaar")).strip() or "Aadhaar",
                    "id_ready_offline": bool(p.get("id_ready_offline", False)),
                    "selected": bool(p.get("selected", True)),
                }
            )
        self.set_setting("pilgrims_json", json.dumps(cleaned))
        return True, f"Saved {len(cleaned)} non-sensitive pilgrim profile(s) locally."

    # --- Checklist ---

    def get_checklist(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM checklist_items ORDER BY sort_order ASC, item_id ASC"
            ).fetchall()
        return [dict(r) for r in rows]

    def set_checklist_completed(self, item_id: str, completed: bool) -> None:
        now = _now_iso()
        with self._connect() as conn:
            conn.execute(
                "UPDATE checklist_items SET completed = ?, updated_at = ? WHERE item_id = ?",
                (1 if completed else 0, now, item_id),
            )

    def reset_checklist(self) -> None:
        now = _now_iso()
        with self._connect() as conn:
            conn.execute("UPDATE checklist_items SET completed = 0, updated_at = ?", (now,))

    def mark_all_checklist(self, completed: bool) -> None:
        now = _now_iso()
        with self._connect() as conn:
            conn.execute(
                "UPDATE checklist_items SET completed = ?, updated_at = ?",
                (1 if completed else 0, now),
            )

    def get_checklist_progress(self) -> tuple[int, int, int, int]:
        items = self.get_checklist()
        total_all = len(items)
        completed_all = sum(1 for i in items if i["completed"])
        req = [i for i in items if i["required"]]
        return completed_all, total_all, sum(1 for i in req if i["completed"]), len(req)

    # --- Booking Progress Timeline History ---

    def get_status_history(self, limit: int = 12) -> list[dict[str, str]]:
        try:
            items = json.loads(self.get_setting("status_history_json", "[]"))
            if isinstance(items, list):
                return [
                    {"status": str(i.get("status", "")), "timestamp": str(i.get("timestamp", ""))}
                    for i in items
                    if isinstance(i, dict) and i.get("status")
                ][:limit]
        except json.JSONDecodeError:
            pass
        return []

    def record_status_update(self, new_status: str, timestamp_str: str | None = None) -> tuple[bool, str]:
        if new_status not in BOOKING_STATUS_OPTIONS:
            return False, "Unknown booking status."
        ts = timestamp_str or datetime.now().astimezone().strftime("%d %b %Y, %I:%M %p IST")
        history = self.get_status_history(limit=25)
        history.insert(0, {"status": new_status, "timestamp": ts})
        self.set_settings(
            {
                "booking_status": new_status,
                "status_history_json": json.dumps(history[:25]),
            }
        )
        return True, f"Booking status updated to: {new_status}"

    def save_confirmation_ref(self, ref_text: str) -> tuple[bool, str]:
        cleaned = (ref_text or "").strip()
        ok, msg = validate_no_sensitive_data(cleaned)
        if not ok:
            return False, msg
        if len(cleaned) > 64:
            return False, "Confirmation reference must be 64 characters or fewer."
        self.set_setting("confirmation_ref", cleaned)
        return True, "Non-sensitive confirmation reference saved."

    # --- Notification Log ---

    def add_notification_log(self, title: str, message: str, channel: str, status: str) -> None:
        now = _now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO notification_log (title, message, channel, status, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (title, message, channel, status, now),
            )
            conn.execute(
                """
                DELETE FROM notification_log
                WHERE id NOT IN (SELECT id FROM notification_log ORDER BY id DESC LIMIT 100)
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
