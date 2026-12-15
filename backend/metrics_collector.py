import os
import time
import threading
from collections import deque

try:
    import psutil as _psutil
    _HAS_PSUTIL = True
except ImportError:
    _HAS_PSUTIL = False

try:
    from .database import DB_PATH as _DB_PATH
    from .state import live_ws_clients as _ws_clients
    _HAS_EXTRAS = True
except Exception:
    _HAS_EXTRAS = False

_SAMPLE_LIMIT = 172800  # 24h at 0.5s interval (86400 / 0.5)

_samples: deque = deque(maxlen=_SAMPLE_LIMIT)
_lock = threading.Lock()
_prev_disk = None
_prev_net = None
_prev_ts: float = 0.0

_req_count: int = 0
_req_lock = threading.Lock()


def increment_req_count() -> None:
    global _req_count
    with _req_lock:
        _req_count += 1


def _collect() -> None:
    global _prev_disk, _prev_net, _prev_ts
    if not _HAS_PSUTIL:
        return

    now = time.time()
    cpu = _psutil.cpu_percent(interval=None)

    try:
        disk = _psutil.disk_io_counters()
    except Exception:
        disk = None
    try:
        net = _psutil.net_io_counters()
    except Exception:
        net = None

    disk_r = disk_w = net_s = net_r = 0.0
    dt = now - _prev_ts if _prev_ts else 0.0
    if dt > 0:
        if disk is not None and _prev_disk is not None:
            raw_r = disk.read_bytes - _prev_disk.read_bytes
            raw_w = disk.write_bytes - _prev_disk.write_bytes
            disk_r = max(0.0, raw_r / dt)
            disk_w = max(0.0, raw_w / dt)
        if net is not None and _prev_net is not None:
            raw_s = net.bytes_sent - _prev_net.bytes_sent
            raw_r = net.bytes_recv - _prev_net.bytes_recv
            net_s = max(0.0, raw_s / dt)
            net_r = max(0.0, raw_r / dt)

    if disk is not None:
        _prev_disk = disk
    if net is not None:
        _prev_net = net
    _prev_ts = now

    try:
        mem = _psutil.virtual_memory()
        mem_pct  = round(mem.percent, 1)
        mem_used = mem.used
    except Exception:
        mem_pct  = 0.0
        mem_used = 0

    global _req_count
    with _req_lock:
        req_delta = _req_count
        _req_count = 0
    req_rate = round(req_delta / dt, 2) if dt > 0 else 0.0

    db_size_mb = 0.0
    ws_conn = 0
    if _HAS_EXTRAS:
        try:
            db_size_mb = round(os.path.getsize(_DB_PATH) / 1e6, 3)
        except Exception:
            pass
        try:
            ws_conn = len(_ws_clients)
        except Exception:
            pass

    if dt > 0:
        sample = {
            "ts":        now,
            "cpu":       round(cpu, 1),
            "mem_pct":   mem_pct,
            "mem_used":  mem_used,
            "disk_r":    round(disk_r),
            "disk_w":    round(disk_w),
            "net_s":     round(net_s),
            "net_r":     round(net_r),
            "db_size_mb": db_size_mb,
            "ws_conn":   ws_conn,
            "req_rate":  req_rate,
        }
        with _lock:
            _samples.append(sample)


def clear_history() -> int:
    with _lock:
        count = len(_samples)
        _samples.clear()
    return count


def get_history(seconds: int = 3600, since: float = None) -> list:
    cutoff = time.time() - seconds
    with _lock:
        samples = [s for s in _samples if s["ts"] >= cutoff]
    if since is not None:
        samples = [s for s in samples if s["ts"] > since]
    return samples


async def run_collector(interval: 0.5) -> None:
    import asyncio
    from . import threshold_evaluator as _te
    if _HAS_PSUTIL:
        # Prime the cpu_percent measurement so first real sample is meaningful
        _psutil.cpu_percent(interval=None)
    await asyncio.sleep(2)
    _eval_tick = 0
    while True:
        try:
            await asyncio.to_thread(_collect)
        except Exception:
            pass
        # Evaluate thresholds every 10s (not every 0.5s tick) to reduce DB pressure
        _eval_tick += 1
        if _eval_tick >= 20:
            _eval_tick = 0
            with _lock:
                snap = list(_samples)
            asyncio.ensure_future(_te.evaluate(snap))
        await asyncio.sleep(interval)
