# TTDBOT — Copy-First TTD ₹300 Booking Assistant

A fast, minimal, privacy-first companion built strictly for **copying pilgrim details and tracking date/slot preferences** while manually booking ₹300 Special Entry Darshan tickets on **https://ttdevasthanams.ap.gov.in/**.

**Workflow:** `ADD PILGRIMS → COPY DETAILS → SELECT DATE/SLOT → BOOK ON OFFICIAL TTD`

- **Live Web App (GitHub Pages):** https://siddharthlingamreddy.github.io/TTDBOT-/
- **Windows Desktop Companion:** `Run TTD Assistant.bat` (or `.\.venv\Scripts\python.exe main.py`)

---

## Core Sections

1. **Pilgrim Copy Centre**
   - Add unlimited pilgrims, edit, delete (with explicit confirmation), search by name, organize into family groups, and select/deselect individuals or groups.
   - Instant **`← Previous` / `Next →`** navigation (`Alt+←` / `Alt+→` keyboard shortcuts on web).
   - Individual copy buttons: **Copy Name**, **Copy Age**, **Copy Gender**, **Copy ID Type**.
   - **Optional ID Number (Encrypted Local ID Vault on Web):** Masked by default with `Show`/`Hide` toggle and its own **separate explicit `Copy ID Number` button**. On the web app, set a local passphrase in the **ID Vault** bar to encrypt ID numbers with **AES-GCM-256 (PBKDF2-SHA256, 100,000 iterations)** in `localStorage` (`ttdbot_id_vault_v1`) so they survive browser refreshes — never stored in plain text and never included in **`COPY ALL`**. On the desktop app, ID numbers remain in session RAM while the window is open.
   - Prominent **`COPY ALL (Name, Age, Gender, ID Type)`** button copying non-sensitive fields in a predictable labeled format.
2. **Date & Slot Manager**
   - Configure **1st, 2nd, and 3rd preferred dates**, **Preferred Time Slot**, and **Backup Time Slot**.
   - Switch active preferred date instantly and copy any date or slot in one click.
   - Never claims live availability or reserves tickets — choose the actual available slot on `ttdevasthanams.ap.gov.in`.
3. **Booking Mode**
   - Compact side-by-side layout (~460px wide) designed to sit next to the official TTD booking portal on a Windows laptop (plus a **Pin** on-top switch in the desktop app).
   - Shows only the selected family group, current pilgrim, individual copy buttons, `COPY ALL`, separate `Copy ID Number`, `Previous`/`Next`, preferred dates/slots, and **`Open Official TTD ↗`**.

---

## Clipboard & TTD Compliance

- Uses the standard browser Clipboard API (`navigator.clipboard.writeText`) with a safe `document.execCommand("copy")` fallback when unavailable.
- Never reports success when copying fails — if the browser blocks clipboard access, an explicit **manual copy box** opens so you can press `Ctrl+C`.
- Never bypasses TTD paste restrictions, autofill blocks, CAPTCHAs, OTPs, virtual queues, or rate limits, and never injects scripts into or automates the TTD portal.

---

## Privacy & Data Storage

- **Non-sensitive details** (`Name`, `Age`, `Gender`, `Family Group`, `ID Type`, preferred dates, slots, and theme) are stored **locally in plain text** (not encrypted) in browser `localStorage` (`ttdbot_copy_v1`) on the web app, or SQLite (`data/ttd_assistant.db`) on the desktop app.
- **No external servers, no analytics, no public database.**
- **Sensitive ID numbers** are kept **strictly in session RAM only** — never persisted to disk, never included in `COPY ALL`, and cleared automatically on page refresh, tab close, or app exit.
- Includes explicit delete confirmation and a **`Clear All Personal Data`** button.

---

## Local Development (Windows 11)

```powershell
# Launch desktop companion
.\.venv\Scripts\Activate.ps1
python main.py

# Run unit tests
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
