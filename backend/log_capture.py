import logging
import traceback
import time
from collections import deque
from threading import Lock

_MAX = 500
_records: deque = deque(maxlen=_MAX)
_lock = Lock()


class _MemHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        try:
            tb = None
            if record.exc_info and record.exc_info[0] is not None:
                tb = "".join(traceback.format_exception(*record.exc_info)).strip()
            entry = {
                "ts":    record.created,
                "level": record.levelname,
                "name":  record.name,
                "msg":   record.getMessage(),
                "tb":    tb,
            }
            with _lock:
                _records.append(entry)
        except Exception:
            pass


_handler = _MemHandler()
_handler.setLevel(logging.WARNING)


def install() -> None:
    root = logging.getLogger()
    if _handler not in root.handlers:
        root.addHandler(_handler)
    # also capture uvicorn error logger
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(name)
        if _handler not in lg.handlers:
            lg.addHandler(_handler)


def get_logs(limit: int = 100, level: str = "warning") -> list:
    level_no = getattr(logging, level.upper(), logging.WARNING)
    with _lock:
        rows = [r for r in _records if getattr(logging, r["level"], 0) >= level_no]
    rows.sort(key=lambda r: r["ts"], reverse=True)
    return rows[:limit]


def clear_logs() -> int:
    with _lock:
        n = len(_records)
        _records.clear()
    return n
