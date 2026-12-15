import time
from datetime import datetime, timedelta


def next_cron_time(cron_expr: str, from_ts: int = None) -> int | None:
    parts = cron_expr.strip().split()
    if len(parts) != 5:
        return None

    try:
        minute_spec, hour_spec, dom_spec, month_spec, dow_spec = parts
        now = datetime.fromtimestamp(from_ts or int(time.time()))
        candidate = now.replace(second=0, microsecond=0) + timedelta(minutes=1)

        for _ in range(1440 * 366):
            if (_match_field(minute_spec, candidate.minute, 0, 59)
                    and _match_field(hour_spec, candidate.hour, 0, 23)
                    and _match_field(dom_spec, candidate.day, 1, 31)
                    and _match_field(month_spec, candidate.month, 1, 12)
                    and _match_field(dow_spec, candidate.weekday(), 0, 6)):
                return int(candidate.timestamp())
            candidate += timedelta(minutes=1)
    except Exception:
        return None
    return None


def _match_field(spec: str, value: int, min_val: int, max_val: int) -> bool:
    if spec == "*":
        return True
    for part in spec.split(","):
        if "/" in part:
            base, step_s = part.split("/", 1)
            step = int(step_s)
            if base == "*":
                if value % step == 0:
                    return True
            else:
                start = int(base)
                if value >= start and (value - start) % step == 0:
                    return True
        elif "-" in part:
            lo, hi = part.split("-", 1)
            if int(lo) <= value <= int(hi):
                return True
        else:
            if int(part) == value:
                return True
    return False
