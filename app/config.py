"""Application constants, official references, and default configuration."""

from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
ASSETS_DIR = BASE_DIR / "assets"
DB_PATH = DATA_DIR / "ttd_assistant.db"
APP_ICON_PATH = ASSETS_DIR / "app_icon.ico"

APP_NAME = "TTD ₹300 Darshan Assistant"
APP_SUBTITLE = "March 2027 • Special Entry Darshan Planner"
TARGET_MONTH = "March 2027"
TARGET_MONTH_START = "2027-03-01"
TARGET_MONTH_END = "2027-03-31"
BOOKING_CATEGORY = "₹300 Special Entry Darshan (SED)"
IST_TIMEZONE_NAME = "Asia/Kolkata"

# Official permitted URLs only
OFFICIAL_PORTAL_URL = "https://ttdevasthanams.ap.gov.in/"
OFFICIAL_INFO_URL = "https://www.tirumala.org/"
ALLOWED_HOSTS = frozenset({"ttdevasthanams.ap.gov.in", "www.tirumala.org"})

# Reference release date found on public trackers (NOT verified via an official TTD API).
# Users are prompted to verify and update this directly against ttdevasthanams.ap.gov.in.
DEFAULT_RELEASE_DATE = "2026-12-24"
DEFAULT_RELEASE_TIME = "10:00"
DEFAULT_RELEASE_VERIFIED = False
DEFAULT_RELEASE_SOURCE_NOTE = (
    "Unverified reference schedule — confirm the official release notice on "
    "ttdevasthanams.ap.gov.in before booking."
)

BOOKING_STATUS_OPTIONS = [
    "Preparing Details",
    "Waiting for Quota Release",
    "Portal Opened (Manual Check)",
    "In Official Queue",
    "Booked (Confirmed Manually)",
    "Slot Unavailable / Retrying",
]

BOOKING_TIMELINE_STEPS = [
    ("Preparing Details", "Prepare"),
    ("Waiting for Quota Release", "Waiting"),
    ("Portal Opened (Manual Check)", "Portal Open"),
    ("In Official Queue", "In Queue"),
    ("Booked (Confirmed Manually)", "Booked"),
]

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

REMINDER_OFFSETS = [
    ("24h", "24 hours before release", 24 * 60),
    ("6h", "6 hours before release", 6 * 60),
    ("1h", "1 hour before release", 60),
    ("15m", "15 minutes before release", 15),
    ("5m", "5 minutes before release", 5),
    ("0m", "At release time", 0),
]

DEFAULT_SETTINGS: dict[str, str] = {
    "release_date": DEFAULT_RELEASE_DATE,
    "release_time": DEFAULT_RELEASE_TIME,
    "release_verified": "0",
    "release_source_note": DEFAULT_RELEASE_SOURCE_NOTE,
    "booking_status": "Preparing Details",
    "status_history_json": "[]",
    "notifications_enabled": "1",
    "in_app_alerts_enabled": "1",
    "sound_alerts_enabled": "1",
    "notify_release_24h": "1",
    "notify_release_6h": "1",
    "notify_release_1h": "1",
    "notify_release_15m": "1",
    "notify_release_5m": "1",
    "notify_release_0m": "1",
    "notify_status_updates": "1",
    "quiet_hours_enabled": "0",
    "quiet_hours_start": "23:00",
    "quiet_hours_end": "06:30",
    "appearance_mode": "Light",
    "always_on_top": "0",
    "ranked_dates_json": "",
    "fired_reminders_key": "",
    "fired_reminders_json": "[]",
}

DEFAULT_RANKED_DATES: list[dict[str, str]] = [
    {"date": "2027-03-05", "slot": "Early Morning (05:00 – 09:00)"},
    {"date": "2027-03-06", "slot": "Morning (09:00 – 12:00)"},
    {"date": "2027-03-12", "slot": "Any Available Slot"},
    {"date": "2027-03-15", "slot": "Any Available Slot"},
]

GENDER_OPTIONS = ["Male", "Female", "Transgender"]
GROUP_TEMPLATE_NAMES = ["Group 1", "Group 2", "Group 3"]

# Strict allowlist of non-sensitive setting keys permitted in JSON sync/export.
SAFE_SYNC_SETTING_KEYS = frozenset(
    {
        "release_date",
        "release_time",
        "release_verified",
        "release_source_note",
        "booking_status",
        "notifications_enabled",
        "in_app_alerts_enabled",
        "sound_alerts_enabled",
        "notify_release_24h",
        "notify_release_6h",
        "notify_release_1h",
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

# Non-sensitive preparation checklist: reminds users what to keep ready offline,
# without ever asking them to type credentials, OTPs, Aadhaar, or payment numbers here.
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
        "description": "Keep your phone charged with good signal to receive the official OTP yourself (never store OTPs here).",
        "required": 1,
        "sort_order": 2,
    },
    {
        "item_id": "chk_browser_updated",
        "category": "Account & Access",
        "title": "Updated browser & stable internet",
        "description": "Use a current browser (Chrome/Edge/Firefox) with reliable internet; avoid public Wi-Fi.",
        "required": 1,
        "sort_order": 3,
    },
    {
        "item_id": "chk_release_verified",
        "category": "Schedule & Dates",
        "title": "Verify official March 2027 release date & time",
        "description": "Cross-check the exact release announcement on ttdevasthanams.ap.gov.in or tirumala.org.",
        "required": 1,
        "sort_order": 4,
    },
    {
        "item_id": "chk_backup_dates",
        "category": "Schedule & Dates",
        "title": "Select primary & backup March 2027 dates",
        "description": "Have 2–3 alternate dates and time slots ready in case your first choice fills quickly.",
        "required": 1,
        "sort_order": 5,
    },
    {
        "item_id": "chk_pilgrim_names_ages",
        "category": "Pilgrim Details (Keep Offline)",
        "title": "Full names, ages & genders matching photo IDs",
        "description": "Verify spelling of every pilgrim's name and exact age offline before the quota opens.",
        "required": 1,
        "sort_order": 6,
    },
    {
        "item_id": "chk_photo_ids",
        "category": "Pilgrim Details (Keep Offline)",
        "title": "Original government photo IDs handy offline",
        "description": "Keep valid photo ID proofs (e.g., Aadhaar/Passport/Voter ID) in hand for manual entry on the TTD site only.",
        "required": 1,
        "sort_order": 7,
    },
    {
        "item_id": "chk_pilgrim_count",
        "category": "Pilgrim Details (Keep Offline)",
        "title": "Confirm pilgrim count within TTD per-booking limit",
        "description": "Ensure the group size respects current TTD ₹300 Special Entry Darshan limits (check official rules).",
        "required": 1,
        "sort_order": 8,
    },
    {
        "item_id": "chk_payment_ready",
        "category": "Payment & Completion",
        "title": "Official payment method ready (manual only)",
        "description": "Keep your UPI / NetBanking / Card ready for direct entry on TTD's official payment gateway only.",
        "required": 1,
        "sort_order": 9,
    },
    {
        "item_id": "chk_payment_limits",
        "category": "Payment & Completion",
        "title": "Confirm bank transaction limit & SMS alerts",
        "description": "Ensure online payment limit covers ₹300 × pilgrims (plus any optional laddus/accommodation).",
        "required": 0,
        "sort_order": 10,
    },
    {
        "item_id": "chk_accom_plan",
        "category": "Travel & Stay",
        "title": "Plan Tirumala / Tirupati accommodation",
        "description": "Decide if you will watch for the separate TTD accommodation quota release or arrange private stay.",
        "required": 0,
        "sort_order": 11,
    },
    {
        "item_id": "chk_dress_code",
        "category": "Travel & Stay",
        "title": "Review TTD traditional dress code & reporting rules",
        "description": "Plan traditional attire and carry the original ID proof used during booking when travelling.",
        "required": 0,
        "sort_order": 12,
    },
]

AVAILABILITY_LIMITATION_TEXT = (
    "Live ticket availability cannot be checked automatically. TTD does not publish "
    "an authorized public API for automated seat polling, and this assistant strictly "
    "does not scrape private endpoints or bypass queues, OTPs, CAPTCHAs, or rate limits. "
    "Use 'Open Official TTD Portal' to check March 2027 slots directly."
)

PRIVACY_NOTICE = (
    "This app stores ONLY non-sensitive local preferences in SQLite "
    "(countdown target, reminder settings, pilgrim count, travel preferences, checklist status). "
    "It NEVER stores passwords, OTPs, Aadhaar numbers, photo IDs, or payment details."
)
