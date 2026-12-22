"""Structured logging setup (text or JSON) with rotating file support & secret redaction."""

from __future__ import annotations

import json
import logging
import re
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

_SECRET_PATTERN = re.compile(
    r"(?i)(authorization|password|secret|api[_-]?key|token)\s*[:=]\s*\S+",
)


def _redact(text: str) -> str:
    return _SECRET_PATTERN.sub(r"\1=[REDACTED]", text)


class RedactingFilter(logging.Filter):
    """Redacts credential-like key/value pairs from formatted log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _redact(record.msg)
        if record.args:
            redacted = tuple(
                _redact(str(arg)) if isinstance(arg, str) else arg
                for arg in (record.args if isinstance(record.args, tuple) else (record.args,))
            )
            record.args = redacted
        return True


class JsonLogFormatter(logging.Formatter):
    """Compact single-line JSON formatter suitable for production log collectors."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": _redact(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = _redact(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(
    debug: bool = False,
    log_format: str = "text",
    log_file: str | None = None,
) -> None:
    """Configure root logging for dev (text) or production (JSON + optional rotation)."""
    level = logging.DEBUG if debug else logging.INFO
    formatter: logging.Formatter = (
        JsonLogFormatter()
        if log_format == "json"
        else logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
    )
    redactor = RedactingFilter()

    handlers: list[logging.Handler] = []
    stream_handler = logging.StreamHandler()
    stream_handler.addFilter(redactor)
    stream_handler.setFormatter(formatter)
    handlers.append(stream_handler)

    if log_file and log_file.strip():
        target = Path(log_file.strip())
        target.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            target,
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.addFilter(redactor)
        file_handler.setFormatter(formatter)
        handlers.append(file_handler)

    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(level)
    for handler in handlers:
        root.addHandler(handler)
