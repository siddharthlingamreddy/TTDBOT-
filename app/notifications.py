"""Windows desktop notification service powered by Plyer."""

from __future__ import annotations

from dataclasses import dataclass
import threading
from typing import Callable

from app.config import APP_ICON_PATH, APP_NAME
from app.database import Database
from app.logger import configure_logging, redact_sensitive

_log = configure_logging()


def play_chime_async() -> None:
    """Play a gentle Windows chime on a daemon thread without blocking the UI."""

    def _beep() -> None:
        try:
            import winsound

            for freq, dur in ((784, 140), (988, 140), (1175, 220)):
                winsound.Beep(freq, dur)
        except Exception:
            try:
                import winsound

                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            except Exception:
                pass

    threading.Thread(target=_beep, daemon=True).start()


@dataclass(frozen=True)
class NotificationResult:
    sent: bool
    channel: str
    detail: str


class NotificationManager:
    """Sends desktop toast notifications safely with SQLite audit logging."""

    def __init__(
        self,
        db: Database,
        in_app_callback: Callable[[str, str], None] | None = None,
    ) -> None:
        self.db = db
        self.in_app_callback = in_app_callback

    def send(
        self,
        title: str,
        message: str,
        *,
        force: bool = False,
        timeout: int = 10,
    ) -> NotificationResult:
        """Send a desktop notification (and optional in-app banner)."""
        if not force and not self.db.get_bool("notifications_enabled", True):
            self.db.add_notification_log(title, message, "skipped", "Disabled by user")
            return NotificationResult(
                sent=False,
                channel="skipped",
                detail="Desktop notifications are disabled in settings.",
            )

        if self.in_app_callback and self.db.get_bool("in_app_alerts_enabled", True):
            try:
                self.in_app_callback(title, message)
            except Exception:
                pass

        if self.db.get_bool("sound_alerts_enabled", True):
            play_chime_async()

        icon_path = str(APP_ICON_PATH) if APP_ICON_PATH.exists() else None

        try:
            from plyer import notification as plyer_notification

            kwargs: dict[str, object] = {
                "title": title[:64],
                "message": message[:250],
                "app_name": APP_NAME,
                "timeout": timeout,
            }
            if icon_path:
                kwargs["app_icon"] = icon_path

            plyer_notification.notify(**kwargs)
            self.db.add_notification_log(title, message, "windows_toast", "Sent")
            _log.info("Notification dispatched via windows_toast: %s", redact_sensitive(title))
            return NotificationResult(
                sent=True,
                channel="windows_toast",
                detail="Windows desktop notification dispatched.",
            )
        except Exception as exc:
            detail = f"Plyer toast unavailable ({type(exc).__name__}: {exc}). In-app log recorded."
            self.db.add_notification_log(title, message, "in_app_fallback", detail)
            _log.warning("Notification fallback: %s", redact_sensitive(detail))
            return NotificationResult(
                sent=False,
                channel="in_app_fallback",
                detail=detail,
            )
