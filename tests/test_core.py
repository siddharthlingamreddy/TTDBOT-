"""Unit tests for core TTD Assistant logic (database, privacy guards, countdown, URLs)."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from app.config import OFFICIAL_INFO_URL, OFFICIAL_PORTAL_URL
from app.database import Database, validate_no_sensitive_data
from app.notifications import NotificationManager
from app.scheduler import (
    IST,
    ReminderEvaluator,
    compute_countdown,
    is_in_quiet_hours,
    parse_release_datetime,
    validate_date_str,
    validate_time_str,
)
from app.services import (
    build_copy_queue,
    get_authorized_availability_status,
    is_allowed_official_url,
    open_official_portal,
    validate_id_proof,
    validate_pilgrim_rows,
    verhoeff_check,
)


class TestPrivacyGuards(unittest.TestCase):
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

    def test_blocks_password_and_otp(self) -> None:
        ok1, _ = validate_no_sensitive_data("password: mySecretValue")
        ok2, _ = validate_no_sensitive_data("OTP=452190")
        self.assertFalse(ok1)
        self.assertFalse(ok2)


class TestDatabase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test.db"
        self.db = Database(self.db_path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_seed_defaults(self) -> None:
        self.assertEqual(self.db.get_setting("release_verified"), "0")
        comp_all, total_all, comp_req, total_req = self.db.get_checklist_progress()
        self.assertEqual(comp_all, 0)
        self.assertGreater(total_all, 5)
        self.assertEqual(comp_req, 0)
        self.assertGreater(total_req, 3)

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

    def test_rejects_sensitive_preparation_notes(self) -> None:
        ok, _ = self.db.save_preparation(
            {"pilgrim_count": 2, "notes": "aadhaar: 2345 6789 0123"}
        )
        self.assertFalse(ok)

    def test_rejects_invalid_pilgrim_count(self) -> None:
        ok, _ = self.db.save_preparation({"pilgrim_count": 10})
        self.assertFalse(ok)

    def test_checklist_toggle_and_reset(self) -> None:
        items = self.db.get_checklist()
        first_id = items[0]["item_id"]
        self.db.set_checklist_completed(first_id, True)
        self.assertEqual(self.db.get_checklist_progress()[0], 1)
        self.db.reset_checklist()
        self.assertEqual(self.db.get_checklist_progress()[0], 0)

    def test_ranked_dates_save_and_validate(self) -> None:
        defaults = self.db.get_ranked_dates()
        self.assertEqual(len(defaults), 4)

        ok_bad, _ = self.db.save_ranked_dates([{"date": "05-03-2027", "slot": "Any"}])
        self.assertFalse(ok_bad)

        ok_good, _ = self.db.save_ranked_dates(
            [
                {"date": "2027-03-08", "slot": "Morning (09:00 – 12:00)"},
                {"date": "2027-03-09", "slot": "Any Available Slot"},
            ]
        )
        self.assertTrue(ok_good)
        saved = self.db.get_ranked_dates()
        self.assertEqual(saved[0]["date"], "2027-03-08")
        self.assertEqual(saved[1]["date"], "2027-03-09")
        self.assertEqual(len(saved), 4)

    def test_sound_setting_default(self) -> None:
        self.assertTrue(self.db.get_bool("sound_alerts_enabled", False))


class TestScheduler(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Database(Path(self._tmp.name) / "sched.db")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_date_time_validators(self) -> None:
        self.assertTrue(validate_date_str("2026-12-24"))
        self.assertFalse(validate_date_str("24-12-2026"))
        self.assertTrue(validate_time_str("10:00"))
        self.assertFalse(validate_time_str("25:99"))

    def test_countdown_states(self) -> None:
        target = parse_release_datetime("2026-12-24", "10:00")
        assert target is not None

        self.assertEqual(compute_countdown(None).state, "unset")

        upcoming = compute_countdown(target, datetime(2026, 12, 22, 22, 0, tzinfo=IST))
        self.assertEqual(upcoming.state, "upcoming")
        self.assertEqual(upcoming.days, 1)
        self.assertEqual(upcoming.hours, 12)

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

    def test_reminder_evaluator_deduplicates(self) -> None:
        self.db.set_settings(
            {
                "release_date": "2026-12-24",
                "release_time": "10:00",
                "notifications_enabled": "1",
                "quiet_hours_enabled": "0",
            }
        )
        evaluator = ReminderEvaluator(self.db)
        now = datetime(2026, 12, 24, 9, 50, tzinfo=IST)  # 10 mins left -> 15m offset most urgent
        due = evaluator.collect_due_reminders(now)
        self.assertEqual(len(due), 1)
        self.assertEqual(due[0].offset_key, "15m")

        self.db.mark_reminder_fired(due[0].target_key, due[0].offset_key)
        self.assertEqual(evaluator.collect_due_reminders(now), [])


class TestServicesAndNotifications(unittest.TestCase):
    def test_url_allowlist(self) -> None:
        self.assertTrue(is_allowed_official_url(OFFICIAL_PORTAL_URL))
        self.assertTrue(is_allowed_official_url(OFFICIAL_INFO_URL))
        self.assertFalse(is_allowed_official_url("http://ttdevasthanams.ap.gov.in/"))
        self.assertFalse(is_allowed_official_url("https://fake-ttd-booking.example.com/"))

        ok, _ = open_official_portal("https://evil.example.com/")
        self.assertFalse(ok)

    def test_availability_limitation_honesty(self) -> None:
        status = get_authorized_availability_status()
        self.assertFalse(status.live_check_supported)
        self.assertEqual(status.official_url, OFFICIAL_PORTAL_URL)

    def test_build_copy_queue_filters_sensitive_and_empty(self) -> None:
        rows = [
            {"name": "Rama Rao", "age": "35", "gender": "Male", "id_num": "234567890123"},
            {"name": "1234 5678 9012", "age": "28", "gender": "Female", "id_num": ""},
            {"name": "Sita Devi", "age": "999", "gender": "Female", "id_num": "987654321098"},
            {"name": "", "age": "", "gender": "Male", "id_num": ""},
        ]
        # Default omits IDs
        self.assertEqual(
            build_copy_queue(rows),
            [
                ("P1 Name", "Rama Rao"),
                ("P1 Age", "35"),
                ("P2 Age", "28"),
                ("P3 Name", "Sita Devi"),
            ],
        )
        # Opt-in volatile RAM queue includes IDs in order without persisting them
        self.assertEqual(
            build_copy_queue(rows, include_ids=True),
            [
                ("P1 Name", "Rama Rao"),
                ("P1 Age", "35"),
                ("P1 ID", "234567890123"),
                ("P2 Age", "28"),
                ("P3 Name", "Sita Devi"),
                ("P3 ID", "987654321098"),
            ],
        )

    def test_verhoeff_and_id_proof_validation(self) -> None:
        # Known valid Verhoeff number (synthetic test number, not a real person's Aadhaar)
        self.assertTrue(verhoeff_check("234123412346"))
        self.assertFalse(verhoeff_check("234123412345"))

        ok_a, msg_a = validate_id_proof("Aadhaar", "2341 2341 2346")
        self.assertTrue(ok_a)
        self.assertIn("Valid", msg_a)
        ok_bad, _ = validate_id_proof("Aadhaar", "2341 2341 2345")
        self.assertFalse(ok_bad)
        ok_zero, _ = validate_id_proof("Aadhaar", "012345678901")
        self.assertFalse(ok_zero)

        self.assertTrue(validate_id_proof("Passport", "A1234567")[0])
        self.assertTrue(validate_id_proof("Voter ID", "ABC1234567")[0])
        self.assertFalse(validate_id_proof("Voter ID", "1234567")[0])

    def test_validate_pilgrim_rows_catches_duplicates_and_minor_warning(self) -> None:
        errors, warnings = validate_pilgrim_rows(
            [
                {"name": "Rama Rao", "age": "17", "id_type": "Aadhaar", "id_num": "234123412346"},
                {"name": "Sita Devi", "age": "22", "id_type": "Aadhaar", "id_num": "234123412346"},
            ]
        )
        self.assertTrue(any("Duplicate" in e for e in errors))
        self.assertTrue(any("under 18" in w for w in warnings))

    def test_notification_fallback_logs(self) -> None:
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
