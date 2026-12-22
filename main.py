"""Entry point for the TTD ₹300 Special Entry Darshan Booking Assistant."""

from __future__ import annotations

import sys

from app.ui.main_window import TTDAssistantApp


def main() -> int:
    app = TTDAssistantApp()
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
