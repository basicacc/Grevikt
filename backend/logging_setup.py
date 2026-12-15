"""Logging with a request id and rotation.

Every request gets an id. The id goes into the response header `X-Request-Id`,
into each log line written while that request runs, and into the traceback if
the request blows up, so one grep finds the whole story.

Logs go to `logs/grevikt.log`, rotated at 10 MB, five files kept. The console
still gets a copy, so a terminal run looks the same as before.
"""

from __future__ import annotations

import contextvars
import logging
import re
import logging.handlers
from pathlib import Path

REQUEST_ID = contextvars.ContextVar("request_id", default="-")

FORMAT = "%(asctime)s %(levelname)-7s [%(request_id)s] %(name)s: %(message)s"
DATE_FORMAT = "%Y-%m-%dT%H:%M:%S"


class RequestIdFilter(logging.Filter):
    """Put the current request id on every record, and hide secrets."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = REQUEST_ID.get()
        try:
            message = record.getMessage()
        except Exception:
            return True
        cleaned = redact(message)
        if cleaned != message:
            record.msg = cleaned
            record.args = None
        return True


# A Telegram bot token travels inside the URL, and so do API keys of other
# services. Nothing that looks like one may reach the log file.
_SECRET_PATTERNS = [
    # Bearer has to run before the key=value rule, or that rule eats the word
    # "Bearer" as the value and leaves the real token behind.
    (re.compile(r"(?i)bearer\s+[A-Za-z0-9._-]{10,}"), "Bearer <redacted>"),
    (re.compile(r"bot\d+:[A-Za-z0-9_-]{20,}"), "bot<redacted>"),
    (re.compile(r"(?i)(authorization|token|api[_-]?key|password|secret)([=\"':\s]+)"
                r"(?!Bearer)([^\s\"'&,]+)"),
     r"\1\2<redacted>"),
]


def redact(text: str) -> str:
    for pattern, repl in _SECRET_PATTERNS:
        text = pattern.sub(repl, text)
    return text


_configured = False


def setup_logging(log_dir: Path | str = "logs", level: int = logging.INFO) -> Path:
    """Install the file and console handlers once. Returns the log file path."""
    global _configured
    log_path = Path(log_dir) / "grevikt.log"
    if _configured:
        return log_path

    log_path.parent.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter(FORMAT, DATE_FORMAT)
    rid_filter = RequestIdFilter()

    file_handler = logging.handlers.RotatingFileHandler(
        log_path, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.addFilter(rid_filter)

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    console.addFilter(rid_filter)

    root = logging.getLogger()
    root.setLevel(level)
    # Drop handlers that a previous import may have installed, so a reload does
    # not write every line twice.
    for old in list(root.handlers):
        root.removeHandler(old)
    root.addHandler(file_handler)
    root.addHandler(console)

    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(name)
        lg.handlers = []
        lg.propagate = True

    # Third-party HTTP clients log full URLs, and a URL can carry a bot token.
    # Keep them quiet; a real failure still shows up as a warning or error.
    for name in ("httpx", "httpcore", "urllib3"):
        logging.getLogger(name).setLevel(logging.WARNING)

    _configured = True
    return log_path


def new_request_id() -> str:
    import secrets
    return secrets.token_hex(6)


def set_request_id(rid: str) -> contextvars.Token:
    return REQUEST_ID.set(rid)


def reset_request_id(token: contextvars.Token) -> None:
    REQUEST_ID.reset(token)
