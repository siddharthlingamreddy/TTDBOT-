"""Application constants, official references, and default configuration for TTDBOT 2.0."""

from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
ASSETS_DIR = BASE_DIR / "assets"
DB_PATH = DATA_DIR / "ttd_assistant.db"
APP_ICON_PATH = ASSETS_DIR / "app_icon.ico"

APP_NAME = "TTDBOT 2.0"
APP_FULL_NAME = "TTD ₹300 Special Entry Darshan Companion"
APP_SUBTITLE = "March 2027 • Special Entry Darshan"
TARGET_MONTH = "March 2027"
TARGET_MONTH_START = "2027-03-01"
TARGET_MONTH_END = "2027-03-31"
BOOKING_CATEGORY = "₹300 Special Entry Darshan (SED)"
IST_TIMEZONE_NAME = "Asia/Kolkata"

# Official permitted URLs only
OFFICIAL_PORTAL_URL = "https://ttdevasthanams.ap.gov.in/"
OFFICIAL_INFO_URL = "https://www.tirumala.org/"
ALLOWED_HOSTS = frozenset({"ttdevasthanams.ap.gov.in", "www.tirumala.org"})

# NEVER hardcode an unverified release date as fact.
DEFAULT_RELEASE_DATE = ""
DEFAULT_RELEASE_TIME = "10:00"
DEFAULT_RELEASE_VERIFIED = False
DEFAULT_RELEASE_SOURCE_NOTE = (
    "Release schedule not yet verified. Check official notices at "
    "ttdevasthanams.ap.gov.in or tirumala.org, then enter the confirmed IST date & time."
)

# 8-stage manual booking progress tracker (never auto-marked successful)
BOOKING_TIMELINE_STEPS: list[tuple[str, str]] = [
    ("Preparation pending", "Prep Pending"),
    ("Preparation completed", "Prep Done"),
    ("Official portal opened", "Portal Open"),
    ("Availability checked manually", "Checked"),
    ("Booking information entered", "Info Entered"),
    ("Human verification completed", "Verified"),
    ("Payment completed", "Paid"),
    ("Booking confirmation received", "Confirmed"),
]

BOOKING_STATUS_OPTIONS: list[str] = [step[0] for step in BOOKING_TIMELINE_STEPS]

TIME_SLOT_OPTIONS = [
    "Any Available Slot",
    "Early Morning (05:00 – 09:00)",
    "Morning (09:00 – 12:00)",
    "Afternoon (12:00 – 16:00)",
    "Evening (16:00 – 21:00)",
]

ACCOMMODATION_OPTIONS = [
    "Not Needed",
    "Tirumala Cottage / Room",
    "Tirupati Room (Srinivasam / Madhavam)",
    "Private Stay / Undecided",
]

TRAVEL_MODE_OPTIONS = [
    "Train",
    "Flight",
    "Bus",
    "Own / Rented Vehicle",
    "Undecided",
]

GENDER_OPTIONS = ["Male", "Female", "Transgender"]
ID_PROOF_TYPE_LABELS = ["Aadhaar", "Passport", "Voter ID", "Driving Licence", "Other Photo ID"]

# Configurable notification offsets matching Phase 9
REMINDER_OFFSETS = [
    ("24h", "24 hours before release", 24 * 60),
    ("1h", "1 hour before release", 60),
    ("30m", "30 minutes before release", 30),
    ("15m", "15 minutes before release", 15),
    ("5m", "5 minutes before release", 5),
    ("0m", "Scheduled release time", 0),
]

DEFAULT_SETTINGS: dict[str, str] = {
    "release_date": DEFAULT_RELEASE_DATE,
    "release_time": DEFAULT_RELEASE_TIME,
    "release_verified": "0",
    "release_source_note": DEFAULT_RELEASE_SOURCE_NOTE,
    "booking_status": BOOKING_STATUS_OPTIONS[0],
    "confirmation_ref": "",
    "status_history_json": "[]",
    "notifications_enabled": "1",
    "in_app_alerts_enabled": "1",
    "sound_alerts_enabled": "1",
    "notify_release_24h": "1",
    "notify_release_1h": "1",
    "notify_release_30m": "1",
    "notify_release_15m": "1",
    "notify_release_5m": "1",
    "notify_release_0m": "1",
    "notify_status_updates": "1",
    "quiet_hours_enabled": "0",
    "quiet_hours_start": "23:00",
    "quiet_hours_end": "06:30",
    "appearance_mode": "Dark",
    "always_on_top": "0",
    "minimize_to_tray": "0",
    "launch_on_startup": "0",
    "date_priorities_json": "[]",
    "pilgrims_json": "[]",
    "fired_reminders_key": "",
    "fired_reminders_json": "[]",
}

DEFAULT_DATE_PRIORITIES: list[dict[str, object]] = [
    {
        "id": "dp_1",
        "date": "2027-03-05",
        "slot": "Early Morning (05:00 – 09:00)",
        "kind": "Preferred",
        "acceptable": True,
        "note": "Primary choice",
    },
    {
        "id": "dp_2",
        "date": "2027-03-06",
        "slot": "Morning (09:00 – 12:00)",
        "kind": "Backup",
        "acceptable": True,
        "note": "Weekend backup",
    },
]

# Strict allowlist of non-sensitive setting keys permitted in JSON sync/export.
SAFE_SYNC_SETTING_KEYS = frozenset(
    {
        "release_date",
        "release_time",
        "release_verified",
        "release_source_note",
        "booking_status",
        "confirmation_ref",
        "notifications_enabled",
        "in_app_alerts_enabled",
        "sound_alerts_enabled",
        "notify_release_24h",
        "notify_release_1h",
        "notify_release_30m",
        "notify_release_15m",
        "notify_release_5m",
        "notify_release_0m",
        "notify_status_updates",
        "quiet_hours_enabled",
        "quiet_hours_start",
        "quiet_hours_end",
        "appearance_mode",
    }
)

# Non-sensitive preparation checklist
DEFAULT_CHECKLIST_ITEMS: list[dict[str, object]] = [
    {
        "item_id": "chk_official_account",
        "category": "Account & Access",
        "title": "Official TTD portal account active",
        "description": "Confirm you can sign in to ttdevasthanams.ap.gov.in with your registered mobile number.",
        "required": 1,
        "sort_order": 1,
    },
    {
        "item_id": "chk_otp_phone",
        "category": "Account & Access",
        "title": "Registered mobile phone ready for OTP",
        "description": "Keep your phone charged with good signal to receive the official OTP yourself.",
        "required": 1,
        "sort_order": 2,
    },
    {
        "item_id": "chk_browser_updated",
        "category": "Account & Access",
        "title": "Updated browser & stable internet",
        "description": "Use a current browser on a reliable connection; avoid public Wi-Fi and VPNs.",
        "required": 1,
        "sort_order": 3,
    },
    {
        "item_id": "chk_release_verified",
        "category": "Schedule & Dates",
        "title": "Verify official March 2027 release date & time",
        "description": "Confirm the exact release announcement on ttdevasthanams.ap.gov.in or tirumala.org.",
        "required": 1,
        "sort_order": 4,
    },
    {
        "item_id": "chk_backup_dates",
        "category": "Schedule & Dates",
        "title": "Rank preferred & backup March 2027 dates",
        "description": "Set at least 2–3 acceptable backup dates in Date Priority in case #1 fills quickly.",
        "required": 1,
        "sort_order": 5,
    },
    {
        "item_id": "chk_pilgrim_names_ages",
        "category": "Pilgrim Readiness",
        "title": "Full names, ages & genders match offline photo IDs",
        "description": "Verify spelling and exact ages offline for every selected pilgrim.",
        "required": 1,
        "sort_order": 6,
    },
    {
        "item_id": "chk_photo_ids",
        "category": "Pilgrim Readiness",
        "title": "Original photo IDs ready offline (do not enter here)",
        "description": "Keep valid government photo ID proofs in hand for manual entry on the TTD site only.",
        "required": 1,
        "sort_order": 7,
    },
    {
        "item_id": "chk_pilgrim_count",
        "category": "Pilgrim Readiness",
        "title": "Group size within current TTD per-booking limit",
        "description": "Verify current maximum pilgrims per ₹300 Special Entry Darshan transaction officially.",
        "required": 1,
        "sort_order": 8,
    },
    {
        "item_id": "chk_payment_ready",
        "category": "Payment & Completion",
        "title": "Official payment method ready (manual only)",
        "description": "Keep UPI / NetBanking / Card ready for direct entry on TTD's official payment gateway.",
        "required": 1,
        "sort_order": 9,
    },
    {
        "item_id": "chk_payment_limits",
        "category": "Payment & Completion",
        "title": "Check online transaction limit & SMS alerts",
        "description": "Ensure your limit covers ₹300 × pilgrims (plus any optional extras).",
        "required": 0,
        "sort_order": 10,
    },
    {
        "item_id": "chk_accom_plan",
        "category": "Travel & Stay",
        "title": "Plan Tirumala / Tirupati accommodation separately",
        "description": "Check official TTD accommodation quota notices or arrange private stay.",
        "required": 0,
        "sort_order": 11,
    },
    {
        "item_id": "chk_dress_code",
        "category": "Travel & Stay",
        "title": "Review TTD traditional dress code & reporting rules",
        "description": "Carry the exact original photo ID used during booking when travelling.",
        "required": 0,
        "sort_order": 12,
    },
]

AVAILABILITY_LIMITATION_TEXT = (
    "Live ticket availability cannot be checked automatically. TTD does not publish "
    "an authorized public API for automated availability polling, and TTDBOT never "
    "scrapes private endpoints or bypasses queues, OTPs, CAPTCHAs, or rate limits. "
    "Use 'Open Official TTD Portal' to check March 2027 slots directly."
)

PRIVACY_NOTICE = (
    "TTDBOT 2.0 stores ONLY non-sensitive local preferences "
    "(schedule settings, notification flags, date priorities, checklist status, non-sensitive pilgrim names/ages/group labels, and manual booking progress). "
    "It NEVER collects or stores Aadhaar numbers, passport numbers, passwords, OTPs, or payment details."
)
