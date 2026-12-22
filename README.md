# TTD ₹300 Special Entry Darshan Booking Assistant

A clean, privacy-first preparation assistant focused strictly on **March 2027 ₹300 Special Entry Darshan (SED)** bookings on the official Tirumala Tirupati Devasthanams (TTD) portal.

Includes both a **Windows 11 desktop application** (`CustomTkinter` + `SQLite` + `Plyer`) and a responsive **single-file web companion** ([index.html](index.html), deployable via GitHub Pages).

> **Important:** This app is a **preparation, checklist, and reminder assistant only**. It does **not** automate booking submissions, sequential copy-paste queues, scraping, or bypass CAPTCHAs, OTPs, virtual queues, or rate limits. All login, identity verification, submission, and payment happen manually on **https://ttdevasthanams.ap.gov.in/**.

---

## Features

- **IST Countdown Dashboard** — Live countdown (`Asia/Kolkata` + current IST reference clock), schedule editing, persistence, and clear **Schedule Not Set / Unverified Reference / User-Verified Official Date** states.
- **Dashboard Prioritization** — Hero countdown + official portal link, **Booking Readiness** progress bar, **Ranked March 2027 Preferred Dates (`#1–#4`)**, and interactive **Booking Status Timeline**.
- **Manual Booking Status Timeline** — Clickable 5-step tracker (`Prepare → Waiting → Portal Open → In Queue → Booked`, plus `Slot Unavailable / Retrying`) with timestamped manual update history.
- **Unified Pilgrim Sheet (Session RAM Only)** — Clean single interface for **Name, Age, and Gender** across `Group 1–3` tabs, with manual per-field copy buttons and **`✓ Validate Details`** (no photo-ID fields, no automated queue, never persisted).
- **Enhanced Readiness Checklist** — Filter tabs with live counts (`All`, `Required`, `Remaining`, and per-category `done/total`), clear green `DONE ✓` styling, `Mark All Ready`, and `Reset`.
- **Desktop Reminder & Calendar Integration** — Windows toast alerts (Plyer), audible chime, quiet hours (IST), **Next Scheduled Reminder** preview, **`.ics` Calendar Export** (Windows/Outlook/Google Calendar alerts even when app/browser is closed), and **non-sensitive JSON config sync** between `index.html` and `main.py`.
- **Responsive Light & Dark Themes** — Mobile-friendly layouts (`960px`, `820px`, `520px` breakpoints) with consistent `color-scheme` support across date/time inputs and cards.
- **Honest Availability Status** — Clearly states that TTD provides no authorized public API for automated availability polling.

---

## Security & Privacy Rules

- **Never collects or stores** Aadhaar numbers, passport numbers, passwords, OTPs, or payment details.
- **Strict input guards** block accidental entry of Aadhaar-like numbers, payment card sequences, passwords, PINs, CVVs, or OTPs in all saved fields and Pilgrim Name inputs.
- **Zero TTD portal interaction / automation** — only opens allowlisted official HTTPS links (`https://ttdevasthanams.ap.gov.in/` and `https://www.tirumala.org/`).
- **Focused scope** — exclusively for March 2027 ₹300 Special Entry Darshan (no unrelated Seva, Homam, or Gotram tools).
- **Unverified schedule disclaimer** — The default reference date (`2026-12-24 10:00 IST`) is clearly marked **Unverified Reference** until you confirm it officially on `ttdevasthanams.ap.gov.in`.

---

## Project Structure

```text
TTD BOT/
├── main.py                      # Windows desktop app entry point
├── Run TTD Assistant.bat        # Double-click launcher for Windows 11
├── index.html                   # Responsive GitHub Pages web companion (PC & mobile)
├── requirements.txt             # Python dependencies
├── README.md                    # Setup, usage, and compliance guide
├── assets/
│   └── app_icon.ico             # Window & notification icon
├── data/                        # Created at runtime (non-sensitive SQLite DB)
│   └── ttd_assistant.db
├── app/
│   ├── config.py                # Constants, official URLs, timeline steps, sync allowlist
│   ├── database.py              # SQLite manager, status history, sensitive-data blocker
│   ├── notifications.py         # Plyer Windows toast notifications & optional chime
│   ├── scheduler.py             # IST countdown, quiet hours & next-reminder preview
│   ├── services.py              # Allowlisted launcher, .ics export, safe JSON sync, row checks
│   └── ui/
│       ├── theme.py             # Consistent Light/Dark maroon-and-gold palette
│       ├── main_window.py       # Sidebar shell, mini countdown bar, timers
│       ├── dashboard_view.py    # Countdown, portal CTA, readiness, preferred dates & timeline
│       ├── fast_sheet_view.py   # Unified Pilgrim Sheet (Name/Age/Gender, RAM only)
│       ├── preparation_view.py  # Group size, travel preferences & ranked #1–#4 dates
│       ├── checklist_view.py    # Filterable readiness checklist with completion counts
│       ├── reminders_view.py    # Schedule editor, notifications, .ics & JSON sync, log
│       └── about_view.py        # Privacy guarantees, SQLite summary & official links
└── tests/
    └── test_core.py             # Automated unit test suite
```

---

## Running Locally (Windows 11)

- **Quick launch:** Double-click `Run TTD Assistant.bat`
- **From terminal:**
  ```powershell
  .\.venv\Scripts\python.exe main.py
  ```
- **Run unit tests:**
  ```powershell
  .\.venv\Scripts\python.exe -m unittest discover -s tests -v
  ```
- **Sync Web ↔ Desktop:** In **Reminders & Sync**, click **Export Config (.json)** on the website and **Import Web Config (.json)** in the Python desktop app (strictly non-sensitive settings only). Or click **Export Calendar (.ics)** to add OS-level calendar alerts on any device.
