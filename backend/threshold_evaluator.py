"""
Alert threshold evaluator — runs after each metrics sample is collected.

For each enabled threshold: checks if the metric has been above/below
the target value for the required duration. Fires a webhook on state
change (ok → firing, firing → ok). Minimum 5-minute cooldown between
successive firings of the same threshold.
"""

import asyncio
import logging
import time

log = logging.getLogger("grevikt.thresholds")

_COOLDOWN_S = 300  # min seconds between re-fires of the same threshold

# Runtime state keyed by threshold id
# { id: { "state": "ok"|"firing", "firing_since": float|None, "last_fired": float } }
_runtime: dict = {}


def _get_rt(tid: str) -> dict:
    if tid not in _runtime:
        _runtime[tid] = {"state": "ok", "firing_since": None, "last_fired": 0.0}
    return _runtime[tid]


def get_runtime_states() -> dict:
    return dict(_runtime)


def clear_runtime(tid: str) -> None:
    _runtime.pop(tid, None)


async def evaluate(samples: list[dict]) -> None:
    """Called with the current in-memory samples deque (as a list snapshot)."""
    if not samples:
        return

    try:
        from . import database as db
        thresholds = await db.get_alert_thresholds()
    except Exception:
        return

    now = time.time()

    for t in thresholds:
        if not t.get("enabled"):
            continue
        tid = t["id"]
        metric = t["metric"]
        op = t["operator"]
        target = float(t["value"])
        duration_s = int(t.get("duration_s") or 0)
        rt = _get_rt(tid)

        # Collect relevant samples (last duration_s seconds, minimum 1 sample)
        cutoff = now - max(duration_s, 1)
        relevant = [s for s in samples if s.get("ts", 0) >= cutoff and metric in s]
        if not relevant:
            continue

        def _check(s: dict) -> bool:
            v = s.get(metric)
            if v is None:
                return False
            try:
                v = float(v)
            except (TypeError, ValueError):
                return False
            return v > target if op == "gt" else v < target

        all_firing = all(_check(s) for s in relevant)
        current_val = relevant[-1].get(metric)

        if all_firing:
            if rt["state"] == "ok":
                rt["state"] = "firing"
                rt["firing_since"] = now
                if now - rt["last_fired"] >= _COOLDOWN_S:
                    rt["last_fired"] = now
                    asyncio.ensure_future(_fire(t, current_val, firing=True))
        else:
            if rt["state"] == "firing":
                rt["state"] = "ok"
                rt["firing_since"] = None
                asyncio.ensure_future(_fire(t, current_val, firing=False))


async def _fire(threshold: dict, current_val, firing: bool) -> None:
    try:
        from . import webhooks as wh
        label = threshold.get("label", threshold["metric"])
        metric = threshold["metric"]
        op = threshold["operator"]
        target = threshold["value"]
        op_sym = ">" if op == "gt" else "<"

        if firing:
            title = f"⚠ Threshold FIRING — {label}"
            desc = (
                f"**{label}** has exceeded its alert threshold.\n"
                f"Condition: `{metric} {op_sym} {target}`\n"
                f"Current value: `{current_val}`"
            )
            color = 0xFF4444
        else:
            title = f"✅ Threshold CLEARED — {label}"
            desc = (
                f"**{label}** is back within normal range.\n"
                f"Condition: `{metric} {op_sym} {target}`\n"
                f"Current value: `{current_val}`"
            )
            color = 0x22C55E

        webhook_id = threshold.get("webhook_id")
        await wh.notify(
            "threshold_fire" if firing else "threshold_clear",
            title, desc, color=color,
            webhook_id=webhook_id,
        )
    except Exception as e:
        log.warning("threshold fire failed for %s: %s", threshold.get("id"), e)
