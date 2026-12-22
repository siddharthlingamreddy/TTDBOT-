"""Rotating local application logger that strictly redacts sensitive patterns."""

from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.config import DATA_DIR

LOG_PATH = DATA_DIR / "ttd_assistant.log"

_REDACT_PATTERNS = [
    (
        re.compile(
            r"(\b(?:password|passwd|pwd|otp|cvv|cvc|pin|aadhaar|aadhar|passport)\s*[:=]\s*)\S+",
            re.IGNORECASE,
        ),
        r"\1[REDACTED]",
    ),
    (re.compile(r"\b(?:\d[\s-]?){13,19}\b"), "[REDACTED-NUM]"),
    (re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"), "[REDACTED-12D]"),
]


def redact_sensitive(text: str) -> str:
    """Scrub potential sensitive values before writing to disk logs."""
    out = str(text or "")
    for rx, repl in _REDACT_PATTERNS:
        out = rx.sub(repl, out)
    return out


class _RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        msg = super().format(record)
        return redact_sensitive(msg)


def configure_logging(log_path: Path | str = LOG_PATH) -> logging.Logger:
    """Configure a safe rotating file logger without duplicating handlers."""
    logger = logging.getLogger("ttdbot")
    logger.setLevel(logging.INFO)
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    target_resolved = str(path.resolve())
    for handler in logger.handlers:
        if isinstance(handler, RotatingFileHandler) and getattr(handler, "baseFilename", "") == target_resolved:
            return logger

    handler = RotatingFileHandler(
        path,
        maxBytes=512_000,
        backupCount=2,
        encoding="utf-8",
    )
    handler.setFormatter(
        _RedactingFormatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    )
    logger.addHandler(handler)
    return logger
