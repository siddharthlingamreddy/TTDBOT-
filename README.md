# TTD ₹300 Special Entry Darshan Booking Assistant

A modern Windows 11 desktop assistant built with Python and **CustomTkinter** to help devotees prepare for **March 2027 ₹300 Special Entry Darshan (SED)** bookings on the official Tirumala Tirupati Devasthanams (TTD) portal.

> **Important:** This app is a **preparation and reminder assistant only**. It does **not** automate bookings, scrape private endpoints, or bypass CAPTCHAs, OTPs, virtual queues, or rate limits. You complete login, verification, final submission, and payment directly on the official TTD website.

---

## Features

- **Guided `Copy Next ▸` Queue & `Mini Bar` Mode** — Tap **`Copy Next ▸`** (`Ctrl+Shift+C` on desktop, `Alt+N` on web) → `Ctrl+V` repeatedly to paste `P1 Name → P1 Age → P2 Name → P2 Age → …` in exact order. Collapse the Windows app to a sleek always-on-top **Mini Bar** beside your browser, or hit **`Start Booking Mode ↗`** on the Dashboard to jump straight in!
- **Fast Copy Sheet (Session RAM Only)** — Speeds up manual booking with:
  - **Multi-Group RAM Profiles (`Group 1`, `Group 2`, `Group 3`)** for instant group switching.
  - **ID Proof Type selector** (`Aadhaar`, `Passport`, `Voter ID`, `Other Photo ID`) + **live Verhoeff Aadhaar checksum & format validation** (catches typos before booking day!).
  - **Pre-flight `✓ Validate All` auditor** (catches missing fields, checksum typos, duplicate IDs, digits in names, and under-18 reminders).
  - **Masked Photo ID / Aadhaar slot** (`•••• •••• 0123`, Show/Hide toggle, optional inclusion in `Copy Next ▸` queue).
  - **Contact, Address & Gotram Quick-Copy strip** (`Email`, `Gotram`, `City`, `State`, `PIN Code`) for Sevas/Homams/contact forms.
  - **Strictly RAM only** — never saved to SQLite, `localStorage`, disk, or GitHub; wipes on close/refresh + 1-click **Clear Session**.
- **Ranked March 2027 Fallback Dates (`#1 Primary` – `#4 Backup`)** — Switch instantly if your first choice fills up.
- **Pin Window on Top (Windows 11)** — Keep the assistant docked cleanly beside your browser while booking manually.
- **Audible Release Chime** — Optional sound alert for reminders & test notifications (plus **Test Chime** button).
- **Modern Dashboard (Light & Dark themes)** inspired by Tirumala's maroon-and-gold palette.
- **Live IST Countdown** to the scheduled TTD quota release with clear **Verified / Unverified Reference** status badges.
- **March 2027 Target & ₹300 Special Entry Darshan** category pre-configured.
- **Desktop Notifications (Plyer)** for configurable release reminders (`24h`, `6h`, `1h`, `15m`, `5m`, `at release`), quiet hours (IST), manual status updates, test alerts, and a local delivery log.
- **Official Portal Launcher** using Python's standard `webbrowser` module, strictly allowlisted to `https://ttdevasthanams.ap.gov.in/` and `https://www.tirumala.org/`.
- **Booking Preparation Planner** for pilgrim count (`1–6` with estimated base fee `₹300 × N`), preferred March 2027 date range, backup date, preferred darshan time slot, accommodation, travel mode, and non-sensitive notes (with copy-to-clipboard summary).
- **Interactive Readiness Checklist** grouped by category with required/optional tags, filters, progress bar, and SQLite persistence.
- **Honest Availability Status**: clearly states when live ticket availability cannot be checked via an authorized public API rather than inventing availability or release dates.
- **Privacy Guard**: SQLite stores only non-sensitive configuration and preferences, and blocks accidental entry of Aadhaar-like numbers, payment card sequences, passwords, PINs, CVVs, or OTPs.

---

## Safety, Compliance & Privacy

- **Official URLs only:**
  - Booking portal: https://ttdevasthanams.ap.gov.in/
  - Official TTD info/notices: https://www.tirumala.org/
- **No unauthorized automation:** Never scrapes hidden endpoints or bypasses queues, OTPs, CAPTCHAs, or rate limits.
- **No sensitive storage:** Never stores passwords, OTPs, Aadhaar numbers, photo ID numbers, or payment details.
- **Release date disclaimer:** Because TTD does not publish an authorized public API feed for automated quota checks, the pre-loaded reference date (`2026-12-24 10:00 IST`) is clearly marked **Unverified Reference**. Please confirm the official announcement directly on `ttdevasthanams.ap.gov.in` or `tirumala.org`, and update or mark it verified in **Reminders & Schedule**.

---

## Project Structure

```text
TTD BOT/
├── main.py                      # Windows desktop app entry point
├── Run TTD Assistant.bat        # Double-click launcher for Windows 11
├── index.html                   # Ready-to-use GitHub Pages web companion (PC & mobile)
├── requirements.txt             # Python dependencies
├── README.md                    # Setup, usage, and compliance guide
├── assets/
│   └── app_icon.ico             # App window & notification icon
├── data/                        # Created automatically at runtime (SQLite DB)
│   └── ttd_assistant.db         # Non-sensitive local settings only
├── app/
│   ├── __init__.py
│   ├── config.py                # Constants, official URLs, default checklist & settings
│   ├── database.py              # SQLite manager + sensitive-data safeguard
│   ├── notifications.py         # Plyer Windows toast notifications + fallback log
│   ├── scheduler.py             # IST countdown engine, quiet hours & reminder evaluator
│   ├── services.py              # Allowlisted browser launcher & availability limitation notice
│   └── ui/
│       ├── __init__.py
│       ├── theme.py             # Light/dark maroon-and-gold palette & Segoe UI typography
│       ├── main_window.py       # Sidebar shell, navigation, banners, live timers
│       ├── dashboard_view.py    # Hero countdown, status tracker, readiness & portal CTA
│       ├── fast_sheet_view.py   # Session-only 1-click copy helper & ranked #1–#4 fallback dates
│       ├── preparation_view.py  # Pilgrim count & travel preferences form
│       ├── checklist_view.py    # Interactive categorized offline booking checklist
│       ├── reminders_view.py    # Release schedule editor, notification settings & logs
│       └── about_view.py        # Privacy guarantees, SQLite schema summary & official links
└── tests/
    └── test_core.py             # Unit tests for core logic and privacy guards
```

---

## Installation (Windows 11)

1. Open PowerShell in the project folder (`TTD BOT`).
2. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. Install dependencies:
   ```powershell
   python -m pip install -r requirements.txt
   ```

> **Note:** On Windows, Python's built-in `tkinter` module is included with the standard Python installer from python.org. `tzdata` is included in `requirements.txt` so `Asia/Kolkata` (IST) timezone handling works reliably on Windows.

---

## Running the Application

```powershell
.\.venv\Scripts\python.exe main.py
```

### Running Unit Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## Usage Guide

1. **Dashboard** — Monitor the live IST countdown, update your personal booking status tracker, check readiness %, and click **Open Official TTD Portal ↗** when ready.
2. **Reminders & Schedule** — Verify and update the official March 2027 release date/time (IST). Toggle desktop notification offsets, quiet hours, and click **Send Test Notification** to confirm Windows toast alerts work.
3. **Preparation** — Set pilgrim count (`1–6`), preferred March 2027 dates, backup date, preferred slot, accommodation, and travel mode. Click **Copy Prep Summary** for a clean non-sensitive sheet.
4. **Checklist** — Check off each required offline item (portal login access, OTP phone readiness, verified photo IDs in hand, payment method ready) before quota release time.
5. **Privacy & Official Links** — Review stored SQLite location, safety commitments, and launch official TTD websites.

---

## Troubleshooting

- **Windows notifications don't appear:** Make sure Windows *Focus Assist / Do Not Disturb* is off and notifications are enabled in *Windows Settings → System → Notifications*. Use **Send Test Notification** in the **Reminders & Schedule** tab; even if Windows suppresses toasts, the app displays an in-app banner and records the event in the log.
- **`ModuleNotFoundError: customtkinter`:** Ensure you are running with the virtual environment interpreter (`.venv\Scripts\python.exe main.py`) where dependencies were installed.
- **Database reset:** Delete `data\ttd_assistant.db` while the app is closed; it will be recreated cleanly with default non-sensitive settings on the next launch.
