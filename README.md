# TTDBOT 2.0 — TTD ₹300 Special Entry Darshan Companion

A production-quality, privacy-first booking companion focused strictly on **March 2027 ₹300 Special Entry Darshan (SED)** on the official Tirumala Tirupati Devasthanams (TTD) portal.

Includes:
- **Responsive Web App** ([index.html](index.html)) — works on desktop & mobile, deployed via GitHub Pages (`https://siddharthlingamreddy.github.io/TTDBOT-/`).
- **Windows 11 Desktop Companion** ([main.py](main.py)) — built with `CustomTkinter`, `SQLite`, `Plyer`, and optional `pystray` system tray support.

> **Compliance Notice:** TTDBOT 2.0 is a **preparation, planning, and reminder companion only**. It never interacts with TTD's protected booking workflow, never scrapes private endpoints, never automates autofill/submissions/payments, and never bypasses CAPTCHAs, OTPs, virtual queues, or rate limits. All verification, submission, and payment happen manually on **https://ttdevasthanams.ap.gov.in/**.

---

## Key Features

1. **Smart Booking Command Center**
   - Live `Asia/Kolkata` (IST) countdown updating every second with clear **Not Set / Unverified / Officially Verified** states (no hardcoded unverified release dates).
   - Quick summary of target month (**March 2027**), booking category, selected pilgrim count, ordered preferred/backup dates, readiness progress, desktop notification status, and prominent **Open Official TTD Portal** button.
   - Honest availability notice explaining why live ticket availability cannot be checked automatically.
2. **Dedicated Booking Day Mode**
   - Distraction-free, high-contrast view designed for booking-day time pressure: oversized countdown, ordered acceptable dates, selected pilgrims summary, checklist & reminder status, portal launch button, and 8-step manual tracker.
3. **Smart Pilgrim Manager (Non-Sensitive Only)**
   - Add, edit, delete, multi-select, and filter pilgrims by family group (`Name`, `Age`, `Gender`, `Group`, photo ID *type label* + offline readiness checkbox).
   - Tracks missing booking info, validates selected rows, and generates a **printable preparation sheet** (`window.print()` on web; `.txt` export on desktop).
   - **Never collects or stores Aadhaar numbers, passport numbers, passwords, OTPs, or payment details.**
4. **Intelligent Date Priority System**
   - Add preferred & backup dates, reorder priority (`▲` / `▼`), toggle acceptable dates, attach non-sensitive notes, and manage trip preferences.
   - Never claims ticket availability for any date.
5. **8-Step Manual Booking Progress Tracker**
   - `Preparation pending` → `Preparation completed` → `Official portal opened` → `Availability checked manually` → `Booking information entered` → `Human verification completed` → `Payment completed` → `Booking confirmation received`.
   - Manual updates only with timestamped history and an optional non-sensitive confirmation reference field.
6. **Verified-Only Notification Engine & Calendar Export**
   - Configurable offsets: `24h`, `1h`, `30m`, `15m`, `5m`, and **scheduled release time (`0m`)**, with quiet hours (IST), deduplication across restarts, and optional audio chime.
   - **Safety rule:** Release reminders are **held** (never scheduled or fired) until you personally verify the official schedule and mark it verified.
   - Export **`.ics` calendar events** so OS/phone calendar alarms trigger even when the browser tab or app is closed.
7. **Windows Desktop Companion Extras**
   - Opt-in **Launch on Windows startup** toggle (HKCU `Run` registry key; off by default; zero admin rights required).
   - Optional **Minimize to Windows system tray** (`pystray`) so reminders continue while the window is closed.
   - Safe rotating local log file (`data/ttd_assistant.log`) with automatic regex redaction of sensitive patterns.
   - **Non-sensitive JSON sync** (`ttdbot_2_safe_sync_v1`) between the web app and desktop companion.
8. **Dark-First & Crisp Light Themes**
   - Polished dark obsidian + refined temple gold theme with a matching crisp light theme across desktop and mobile web.

---

## Security & Privacy Guarantees

- **Zero sensitive persistence:** Blocks Aadhaar-like 12-digit numbers, 13–19 digit card numbers, and `password:` / `otp=` / `pin:` / `cvv:` / `aadhaar:` / `passport:` entries in saved fields and redacts them in disk logs.
- **Official domain allowlist:** Only opens `https://ttdevasthanams.ap.gov.in/` and `https://www.tirumala.org/`.
- **No fabricated data:** Never hardcodes unverified release dates or invents ticket availability.
- **Static hosting transparency:** GitHub Pages cannot deliver OS notifications after the browser tab closes; use `.ics` export or the Windows desktop companion for background reminders.

---

## Project Structure

```text
TTD BOT/
├── main.py                      # Windows desktop companion entry point
├── Run TTD Assistant.bat        # Double-click launcher (Windows 11)
├── index.html                   # Single-file responsive web app (GitHub Pages)
├── .nojekyll                    # Disables Jekyll on GitHub Pages
├── requirements.txt             # Python dependencies
├── README.md                    # Setup, usage & compliance documentation
├── assets/
│   └── app_icon.ico             # Desktop & tray icon
├── data/                        # Created at runtime (gitignored, non-sensitive)
│   ├── ttd_assistant.db         # Local SQLite preferences DB
│   └── ttd_assistant.log        # Rotating redacted log file
├── app/
│   ├── config.py                # Constants, URL allowlist, 8-step timeline, sync allowlist
│   ├── database.py              # SQLite persistence, migration & sensitive-data guard
│   ├── logger.py                # Rotating file logger with sensitive-pattern redaction
│   ├── notifications.py         # Plyer Windows toast notifications & optional chime
│   ├── scheduler.py             # IST countdown, quiet hours & verified-only evaluator
│   ├── services.py              # Portal launcher, prep sheet, .ics export, safe JSON sync
│   ├── startup.py               # Opt-in Windows HKCU startup registry helper
│   └── ui/
│       ├── theme.py             # Dark-first & light color palette
│       ├── main_window.py       # App shell, navigation, timers & system tray
│       ├── dashboard_view.py    # Smart Booking Command Center
│       ├── booking_day_view.py  # Distraction-free Booking Day Mode
│       ├── fast_sheet_view.py   # PilgrimManagerView (non-sensitive only)
│       ├── preparation_view.py  # DatePriorityView & trip preferences
│       ├── checklist_view.py    # Filterable readiness checklist
│       ├── reminders_view.py    # Schedule, reminders, tray/startup, .ics & JSON sync
│       └── about_view.py        # Privacy guarantees & official links
└── tests/
    └── test_core.py             # Automated unit test suite
```

---

## Installation & Usage (Windows 11)

### 1. First-time setup (if creating a new environment)
```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

### 2. Launch the Desktop Companion
- Double-click **`Run TTD Assistant.bat`**, or run:
  ```powershell
  .\.venv\Scripts\python.exe main.py
  ```

### 3. Run Automated Tests
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

### 4. Sync Between Web App and Desktop Companion
1. In **Reminders & Sync** on the web app, click **Export Config (.json)**.
2. In **Reminders & Sync** on the Windows desktop app, click **Import Web Config (.json)**.
3. Only allowlisted non-sensitive settings, date priorities, pilgrim names/ages/groups, and checklist state are synced.

### 5. Manual Setup Notes
- **Release Schedule:** No release date is pre-verified. Check `https://ttdevasthanams.ap.gov.in/` or `https://www.tirumala.org/`, enter the confirmed IST date & time in **Reminders & Sync**, and tick **Verified** to activate release reminders.
- **Launch on Startup:** Off by default. Enable it manually in **Reminders & Sync** if desired.
- **System Tray:** Requires `pystray` and `Pillow` (included in `requirements.txt`). Toggle **Minimize to Windows system tray on close** in **Reminders & Sync**.
- **GitHub Pages:** Root `index.html` with `.nojekyll` deploys automatically from the `main` branch with zero build steps.

---

## Troubleshooting

- **Windows notifications don't appear:** Check Windows *Settings → System → Notifications* and ensure Focus Assist / Do Not Disturb isn't suppressing alerts. Use **Send Test Notification** in **Reminders & Sync** to verify.
- **App logs an error on launch:** Check `data/ttd_assistant.log` (automatically redacted).
- **Web app won't fire background alerts:** Browsers suspend timers in closed tabs. Export the **`.ics` calendar file** or run the Windows desktop companion.
