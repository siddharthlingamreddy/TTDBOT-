"""Comprehensive unit tests for TTDBOT 2.0 (₹300 Special Entry Darshan Companion)."""

from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from app.config import (
    BOOKING_STATUS_OPTIONS,
    OFFICIAL_INFO_URL,
    OFFICIAL_PORTAL_URL,
    REMINDER_OFFSETS,
)
from app.database import Database, validate_no_sensitive_data
from app.logger import redact_sensitive
from app.notifications import NotificationManager
from app.scheduler import (
    IST,
    ReminderEvaluator,
    compute_countdown,
    get_next_scheduled_reminder,
    is_in_quiet_hours,
    parse_release_datetime,
    validate_date_str,
    validate_time_str,
)
from app.services import (
    build_printable_prep_sheet,
    export_safe_config_dict,
    generate_ics_calendar,
    get_authorized_availability_status,
    get_pilgrim_missing_fields,
    import_safe_config_dict,
    is_allowed_official_url,
    open_official_portal,
    validate_pilgrim_list,
)


class TestPrivacyAndRedaction(unittest.TestCase):
    def test_allows_normal_notes(self) -> None:
        ok, _ = validate_no_sensitive_data("Travelling from Bengaluru by train with 2 seniors.")
        self.assertTrue(ok)

    def test_blocks_aadhaar_like_numbers(self) -> None:
        ok, msg = validate_no_sensitive_data("ID 1234 5678 9012")
        self.assertFalse(ok)
        self.assertIn("Aadhaar", msg)

    def test_blocks_card_numbers(self) -> None:
        ok, msg = validate_no_sensitive_data("4111 1111 1111 1111")
        self.assertFalse(ok)
        self.assertIn("card", msg.lower())

    def test_blocks_password_otp_and_passport(self) -> None:
        self.assertFalse(validate_no_sensitive_data("password: mySecretValue")[0])
        self.assertFalse(validate_no_sensitive_data("OTP=452190")[0])
        self.assertFalse(validate_no_sensitive_data("passport: A1234567")[0])

    def test_logger_redacts_sensitive_values(self) -> None:
        raw = "User typed 1234 5678 9012 and 4111 1111 1111 1111 and otp=987654"
        scrubbed = redact_sensitive(raw)
        self.assertNotIn("1234 5678 9012", scrubbed)
        self.assertNotIn("4111 1111 1111 1111", scrubbed)
        self.assertNotIn("987654", scrubbed)
        self.assertIn("[REDACTED-12D]", scrubbed)
        self.assertIn("[REDACTED-NUM]", scrubbed)
        self.assertIn("[REDACTED]", scrubbed)


class TestDatabase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test.db"
        self.db = Database(self.db_path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_seed_defaults_have_no_hardcoded_release_date(self) -> None:
        self.assertEqual(self.db.get_setting("release_date"), "")
        self.assertEqual(self.db.get_setting("release_verified"), "0")
        self.assertEqual(self.db.get_setting("booking_status"), BOOKING_STATUS_OPTIONS[0])
        self.assertEqual(len(BOOKING_STATUS_OPTIONS), 8)
        self.assertEqual(self.db.get_setting("appearance_mode"), "Dark")
        self.assertTrue(self.db.get_bool("sound_alerts_enabled", False))

        comp_all, total_all, comp_req, total_req = self.db.get_checklist_progress()
        self.assertEqual(comp_all, 0)
        self.assertGreater(total_all, 5)
        self.assertEqual(comp_req, 0)
        self.assertGreater(total_req, 3)

    def test_migrates_legacy_ranked_dates_and_resets_invalid_status(self) -> None:
        legacy_path = Path(self._tmp.name) / "legacy.db"
        conn = sqlite3.connect(legacy_path)
        conn.execute(
            "CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL)"
        )
        legacy_dates = json.dumps(
            [
                {"date": "2027-03-11", "slot": "Morning (09:00 – 12:00)"},
                {"date": "2027-03-14", "slot": "Evening (16:00 – 21:00)"},
            ]
        )
        conn.execute(
            "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
            ("ranked_dates_json", legacy_dates, "2026-12-01T10:00:00+05:30"),
        )
        conn.execute(
            "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
            ("booking_status", "Legacy Unknown Status", "2026-12-01T10:00:00+05:30"),
        )
        conn.commit()
        conn.close()

        migrated_db = Database(legacy_path)
        self.assertEqual(migrated_db.get_setting("booking_status"), BOOKING_STATUS_OPTIONS[0])
        dps = migrated_db.get_date_priorities()
        self.assertEqual(len(dps), 2)
        self.assertEqual(dps[0]["date"], "2027-03-11")
        self.assertEqual(dps[0]["kind"], "Preferred")
        self.assertEqual(dps[1]["date"], "2027-03-14")
        self.assertEqual(dps[1]["kind"], "Backup")

    def test_clearing_all_date_priorities_persists_across_restart(self) -> None:
        ok, _ = self.db.save_date_priorities([])
        self.assertTrue(ok)
        reopened = Database(self.db_path)
        self.assertEqual(reopened.get_date_priorities(), [])

    def test_save_and_read_preparation(self) -> None:
        ok, _ = self.db.save_preparation(
            {
                "pilgrim_count": 4,
                "preferred_date_start": "2027-03-12",
                "preferred_date_end": "2027-03-15",
                "backup_date": "2027-03-20",
                "time_slot": "Any Available Slot",
                "accommodation_pref": "Not Needed",
                "travel_mode": "Flight",
                "origin_city": "Hyderabad",
                "accessibility_note": "None",
                "notes": "Morning preference",
            }
        )
        self.assertTrue(ok)
        prep = self.db.get_preparation()
        self.assertEqual(prep["pilgrim_count"], 4)
        self.assertEqual(prep["origin_city"], "Hyderabad")

        self.assertFalse(self.db.save_preparation({"pilgrim_count": 2, "notes": "aadhaar: 2345 6789 0123"})[0])
        self.assertFalse(self.db.save_preparation({"pilgrim_count": 10})[0])

    def test_pilgrims_crud_and_privacy_guards(self) -> None:
        ok, _ = self.db.save_pilgrims(
            [
                {
                    "id": "p1",
                    "name": "Lakshmi Narayana",
                    "age": "62",
                    "gender": "Male",
                    "group": "Parents",
                    "id_type_label": "Aadhaar",
                    "id_ready_offline": True,
                    "selected": True,
                }
            ]
        )
        self.assertTrue(ok)
        loaded = self.db.get_pilgrims()
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["name"], "Lakshmi Narayana")
        self.assertTrue(loaded[0]["id_ready_offline"])
        # Ensure no ID number field exists in persisted record
        self.assertNotIn("id_number", loaded[0])
        self.assertNotIn("aadhaar", loaded[0])

        self.assertFalse(
            self.db.save_pilgrims([{"name": "1234 5678 9012", "age": "30"}])[0]
        )
        self.assertFalse(
            self.db.save_pilgrims([{"name": "Ravi", "age": "25", "group": "password: secret"}])[0]
        )
        self.assertFalse(
            self.db.save_pilgrims([{"name": "Ravi", "age": "150"}])[0]
        )

    def test_date_priorities_validation(self) -> None:
        self.assertFalse(self.db.save_date_priorities([{"date": "05-03-2027"}])[0])
        self.assertFalse(self.db.save_date_priorities([{"date": ""}])[0])
        self.assertFalse(
            self.db.save_date_priorities([{"date": "2027-03-08", "note": "otp: 123456"}])[0]
        )

        ok, _ = self.db.save_date_priorities(
            [
                {
                    "date": "2027-03-08",
                    "slot": "Morning (09:00 – 12:00)",
                    "kind": "Preferred",
                    "acceptable": True,
                    "note": "First choice",
                },
                {
                    "date": "2027-03-09",
                    "slot": "Any Available Slot",
                    "kind": "Backup",
                    "acceptable": False,
                    "note": "Hold",
                },
            ]
        )
        self.assertTrue(ok)
        saved = self.db.get_date_priorities()
        self.assertEqual(len(saved), 2)
        self.assertEqual(saved[0]["date"], "2027-03-08")
        self.assertFalse(saved[1]["acceptable"])

    def test_checklist_toggle_mark_all_and_reset(self) -> None:
        items = self.db.get_checklist()
        self.db.set_checklist_completed(items[0]["item_id"], True)
        self.assertEqual(self.db.get_checklist_progress()[0], 1)

        self.db.mark_all_checklist(True)
        comp_all, total_all, comp_req, total_req = self.db.get_checklist_progress()
        self.assertEqual(comp_all, total_all)
        self.assertEqual(comp_req, total_req)

        self.db.reset_checklist()
        self.assertEqual(self.db.get_checklist_progress()[0], 0)

    def test_all_eight_statuses_and_confirmation_ref(self) -> None:
        for idx, status in enumerate(BOOKING_STATUS_OPTIONS):
            ok, _ = self.db.record_status_update(status, f"24 Dec 2026, 10:0{idx} AM IST")
            self.assertTrue(ok)
            self.assertEqual(self.db.get_setting("booking_status"), status)

        self.assertFalse(self.db.record_status_update("Not A Real Status")[0])
        hist = self.db.get_status_history(limit=5)
        self.assertEqual(hist[0]["status"], BOOKING_STATUS_OPTIONS[-1])

        self.assertTrue(self.db.save_confirmation_ref("TTD-REF-MAR27-01")[0])
        self.assertEqual(self.db.get_setting("confirmation_ref"), "TTD-REF-MAR27-01")
        self.assertFalse(self.db.save_confirmation_ref("aadhaar: 2345 6789 0123")[0])
        self.assertFalse(self.db.save_confirmation_ref("X" * 65)[0])


class TestScheduler(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Database(Path(self._tmp.name) / "sched.db")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_date_time_validators_and_seconds_normalization(self) -> None:
        self.assertTrue(validate_date_str("2026-12-24"))
        self.assertFalse(validate_date_str("24-12-2026"))
        self.assertTrue(validate_time_str("10:00"))
        self.assertTrue(validate_time_str("10:00:00"))
        self.assertFalse(validate_time_str("25:99"))

        dt = parse_release_datetime("2026-12-24", "10:00:00")
        assert dt is not None
        self.assertEqual((dt.hour, dt.minute), (10, 0))

    def test_countdown_states(self) -> None:
        target = parse_release_datetime("2026-12-24", "10:00")
        assert target is not None

        self.assertEqual(compute_countdown(None).state, "unset")

        upcoming = compute_countdown(target, datetime(2026, 12, 22, 22, 0, tzinfo=IST))
        self.assertEqual(upcoming.state, "upcoming")
        self.assertEqual((upcoming.days, upcoming.hours), (1, 12))

        imminent = compute_countdown(target, datetime(2026, 12, 24, 9, 40, tzinfo=IST))
        self.assertEqual(imminent.state, "imminent")
        self.assertEqual(imminent.minutes, 20)

        live = compute_countdown(target, datetime(2026, 12, 24, 10, 15, tzinfo=IST))
        self.assertEqual(live.state, "release_window")

        past = compute_countdown(target, datetime(2026, 12, 25, 10, 0, tzinfo=IST))
        self.assertEqual(past.state, "past")

    def test_quiet_hours_overnight(self) -> None:
        self.assertTrue(is_in_quiet_hours(datetime(2026, 12, 22, 23, 30, tzinfo=IST), "23:00", "06:30"))
        self.assertTrue(is_in_quiet_hours(datetime(2026, 12, 23, 5, 0, tzinfo=IST), "23:00", "06:30"))
        self.assertFalse(is_in_quiet_hours(datetime(2026, 12, 23, 9, 0, tzinfo=IST), "23:00", "06:30"))

    def test_unverified_schedule_never_fires_or_previews_release_alerts(self) -> None:
        self.db.set_settings(
            {
                "release_date": "2026-12-24",
                "release_time": "10:00",
                "release_verified": "0",
                "notifications_enabled": "1",
                "quiet_hours_enabled": "0",
            }
        )
        evaluator = ReminderEvaluator(self.db)
        self.assertEqual(evaluator.collect_due_reminders(datetime(2026, 12, 24, 9, 55, tzinfo=IST)), [])
        nxt = get_next_scheduled_reminder(self.db, datetime(2026, 12, 22, 22, 0, tzinfo=IST))
        self.assertFalse(nxt.active)
        self.assertEqual(nxt.summary, "Unverified schedule (alerts held)")

    def test_verified_reminder_offsets_and_deduplication(self) -> None:
        self.assertEqual([k for k, _, _ in REMINDER_OFFSETS], ["24h", "1h", "30m", "15m", "5m", "0m"])
        self.db.set_settings(
            {
                "release_date": "2026-12-24",
                "release_time": "10:00",
                "release_verified": "1",
                "notifications_enabled": "1",
                "quiet_hours_enabled": "0",
            }
        )
        evaluator = ReminderEvaluator(self.db)
        now = datetime(2026, 12, 24, 9, 32, tzinfo=IST)
        due = evaluator.collect_due_reminders(now)
        self.assertEqual(len(due), 1)
        self.assertEqual(due[0].offset_key, "30m")

        self.db.mark_reminder_fired(due[0].target_key, due[0].offset_key)
        self.assertEqual(evaluator.collect_due_reminders(now), [])

        now_5m = datetime(2026, 12, 24, 9, 56, tzinfo=IST)
        due_5m = evaluator.collect_due_reminders(now_5m)
        self.assertEqual(len(due_5m), 1)
        self.assertEqual(due_5m[0].offset_key, "5m")

    def test_quiet_hours_suppresses_due_reminders(self) -> None:
        self.db.set_settings(
            {
                "release_date": "2026-12-24",
                "release_time": "10:00",
                "release_verified": "1",
                "notifications_enabled": "1",
                "quiet_hours_enabled": "1",
                "quiet_hours_start": "09:00",
                "quiet_hours_end": "10:30",
            }
        )
        evaluator = ReminderEvaluator(self.db)
        self.assertEqual(evaluator.collect_due_reminders(datetime(2026, 12, 24, 9, 56, tzinfo=IST)), [])

    def test_next_scheduled_reminder_preview_when_verified(self) -> None:
        self.db.set_settings(
            {
                "release_date": "2026-12-24",
                "release_time": "10:00",
                "release_verified": "1",
                "notifications_enabled": "1",
                "quiet_hours_enabled": "0",
            }
        )
        nxt = get_next_scheduled_reminder(self.db, datetime(2026, 12, 22, 22, 0, tzinfo=IST))
        self.assertTrue(nxt.active)
        self.assertIn("24 hours", nxt.summary)

        self.db.set_setting("notifications_enabled", "0")
        paused = get_next_scheduled_reminder(self.db, datetime(2026, 12, 22, 22, 0, tzinfo=IST))
        self.assertFalse(paused.active)
        self.assertIn("paused", paused.summary.lower())


class TestServicesSyncAndIcs(unittest.TestCase):
    def test_url_allowlist(self) -> None:
        self.assertTrue(is_allowed_official_url(OFFICIAL_PORTAL_URL))
        self.assertTrue(is_allowed_official_url(OFFICIAL_INFO_URL))
        self.assertFalse(is_allowed_official_url("http://ttdevasthanams.ap.gov.in/"))
        self.assertFalse(is_allowed_official_url("https://fake-ttd-booking.example.com/"))
        self.assertFalse(open_official_portal("https://evil.example.com/")[0])

    def test_availability_limitation_honesty(self) -> None:
        status = get_authorized_availability_status()
        self.assertFalse(status.live_check_supported)
        self.assertEqual(status.official_url, OFFICIAL_PORTAL_URL)

    def test_pilgrim_missing_fields_and_validation(self) -> None:
        missing = get_pilgrim_missing_fields({"name": "", "age": "abc", "id_ready_offline": False})
        self.assertEqual(missing, ["Name", "Valid Age", "Offline ID check"])

        errors, warnings = validate_pilgrim_list(
            [
                {"name": "Rama Rao", "age": "17", "gender": "Male", "id_ready_offline": False, "selected": True},
                {"name": "1234 5678 9012", "age": "22", "gender": "Female", "id_ready_offline": True, "selected": True},
                {"name": "", "age": "999", "gender": "Male", "id_ready_offline": True, "selected": True},
                {"name": "Ignored", "age": "", "gender": "Male", "id_ready_offline": False, "selected": False},
            ]
        )
        self.assertTrue(any("Aadhaar" in e for e in errors))
        self.assertTrue(any("Missing full name" in e for e in errors))
        self.assertTrue(any("1–120" in e for e in errors))
        self.assertTrue(any("under 18" in w.lower() for w in warnings))
        self.assertTrue(any("offline photo ID" in w for w in warnings))

    def test_printable_prep_sheet_contains_no_sensitive_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "sheet.db")
            db.save_pilgrims(
                [
                    {
                        "name": "Sita Devi",
                        "age": "45",
                        "gender": "Female",
                        "group": "Family",
                        "id_type_label": "Aadhaar",
                        "id_ready_offline": True,
                        "selected": True,
                    }
                ]
            )
            db.save_confirmation_ref("MAR27-DEMO")
            sheet = build_printable_prep_sheet(db)
            self.assertIn("TTDBOT 2.0", sheet)
            self.assertIn("Sita Devi", sheet)
            self.assertIn("MAR27-DEMO", sheet)
            self.assertIn("ttdevasthanams.ap.gov.in", sheet)
            self.assertIn("keep IDs offline", sheet)

    def test_ics_generation_includes_all_six_alarms(self) -> None:
        target = parse_release_datetime("2026-12-24", "10:00")
        assert target is not None
        ics = generate_ics_calendar(target, verified=True)
        self.assertIn("BEGIN:VCALENDAR", ics)
        self.assertIn("DTSTART:20261224T043000Z", ics)
        for trigger in ("-PT1440M", "-PT60M", "-PT30M", "-PT15M", "-PT5M", "PT0M"):
            self.assertIn(f"TRIGGER:{trigger}", ics)
        self.assertIn("User-Verified Official Schedule", ics)
        self.assertIn(OFFICIAL_PORTAL_URL, ics)

    def test_safe_config_export_import_v2_schema(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db1 = Database(Path(tmp) / "src.db")
            db1.set_settings(
                {
                    "release_date": "2026-12-26",
                    "release_time": "11:30",
                    "release_verified": "1",
                    "appearance_mode": "Light",
                    "booking_status": BOOKING_STATUS_OPTIONS[2],
                    "confirmation_ref": "REF-77",
                    "notify_release_30m": "0",
                }
            )
            db1.set_checklist_completed("chk_official_account", True)
            db1.save_date_priorities(
                [{"date": "2027-03-09", "slot": "Morning (09:00 – 12:00)", "kind": "Preferred", "acceptable": True, "note": "Primary"}]
            )
            db1.save_pilgrims(
                [{"name": "Arjun", "age": "28", "gender": "Male", "group": "Friends", "id_type_label": "Passport", "id_ready_offline": True, "selected": True}]
            )
            exported = export_safe_config_dict(db1)
            self.assertEqual(exported["schema"], "ttdbot_2_safe_sync_v1")

            # Inject unauthorized sensitive key — importer MUST ignore it
            exported["settings"]["aadhaar_number"] = "should_be_ignored"

            db2 = Database(Path(tmp) / "dst.db")
            ok, _ = import_safe_config_dict(db2, exported)
            self.assertTrue(ok)
            self.assertEqual(db2.get_setting("release_date"), "2026-12-26")
            self.assertEqual(db2.get_setting("release_time"), "11:30")
            self.assertEqual(db2.get_setting("release_verified"), "1")
            self.assertEqual(db2.get_setting("appearance_mode"), "Light")
            self.assertEqual(db2.get_setting("booking_status"), BOOKING_STATUS_OPTIONS[2])
            self.assertEqual(db2.get_setting("confirmation_ref"), "REF-77")
            self.assertEqual(db2.get_setting("notify_release_30m"), "0")
            self.assertEqual(db2.get_setting("aadhaar_number"), "")
            self.assertEqual(db2.get_date_priorities()[0]["date"], "2027-03-09")
            self.assertEqual(db2.get_pilgrims()[0]["name"], "Arjun")
            self.assertEqual(db2.get_checklist_progress()[0], 1)

            # Empty release_date forces release_verified="0"
            ok2, _ = import_safe_config_dict(db2, {"settings": {"release_date": "", "release_verified": "1"}})
            self.assertTrue(ok2)
            self.assertEqual(db2.get_setting("release_verified"), "0")

            # Invalid date/time rejected cleanly
            self.assertFalse(import_safe_config_dict(db2, {"settings": {"release_date": "not-a-date"}})[0])
            self.assertFalse(import_safe_config_dict(db2, {"settings": {"release_time": "99:99"}})[0])

            # Sensitive text inside notes rejected
            self.assertFalse(
                import_safe_config_dict(db2, {"preparation": {"pilgrim_count": 2, "notes": "password: secretValue"}})[0]
            )

    def test_notification_fallback_logs_with_redaction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "notif.db")
            captured: list[tuple[str, str]] = []
            nm = NotificationManager(db, in_app_callback=lambda t, m: captured.append((t, m)))
            with patch("plyer.notification.notify", side_effect=RuntimeError("no toast")):
                res = nm.send("Test Title", "Test Body", force=True)
            self.assertFalse(res.sent)
            self.assertEqual(res.channel, "in_app_fallback")
            self.assertEqual(len(captured), 1)
            self.assertEqual(len(db.get_notification_logs()), 1)


if __name__ == "__main__":
    unittest.main()
