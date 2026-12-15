---
tags: [grevikt, backend]
---

# Utilities

---

## audit.py — Audit Log

Append-only log of all operator and implant actions.

```python
async def log_action(user_id, action, detail: dict, campaign_id=None, session_id=None, ip=None)
```

Every significant action is logged: session commands, logins, build creation, admin actions, session watch/shadow.

DB table: `audit_log` (see [[database]])

---

## audit_retention.py — Log Retention

Purges old audit log entries based on retention policy.

```python
async def enforce_retention(days: int = 90)
# DELETE FROM audit_log WHERE created_at < cutoff
```

---

## geolookup.py — IP Geolocation

GeoIP lookup using a local MaxMind database or API fallback.

```python
async def geolookup(ip: str) -> dict | None
# Returns {country, city, lat, lng} or None
```

Used by:
- Login tracking in `user_logins`
- Session connect events
- `notify_new_country_session()`

---

## media.py — Media Processing

Handles thumbnail generation and media type detection for exfil files.

```python
def get_content_type(filename: str) -> str
def make_thumbnail(src_path: Path, dst_path: Path, size=(256, 256))
```

---

## metrics_collector.py — Server Metrics

Collects runtime metrics for the admin dashboard.

```python
def increment_req_count()          # called by middleware on every request
def get_metrics() -> dict          # {req_count, session_count, uptime_s, ...}
```

---

## backup_scheduler.py + backup_remote.py — Backup

Scheduled automatic backups of the database and exfil directory.

```python
# backup_scheduler.py
async def start_backup_scheduler()
# Runs periodic backup_remote.backup_now()

# backup_remote.py
async def backup_now()
# 1. SQLite backup to .bak file
# 2. Optional: upload to S3/R2 or remote SSH
```

Backup config stored in `server_config`.

---

## db_backup.py — SQLite Backup Helper

```python
async def backup_db(dest_path: Path)
# Uses sqlite3 backup API (online backup — no lock)
```

---

## scheduler.py — Cron Scheduler

Runs scheduled commands for sessions (from `scheduled_commands` table).

```python
async def scheduler_loop()
# SELECT commands WHERE next_run <= now AND enabled = 1
# Send each command to its session
# Update next_run = calculate_next(cron_expr)
```

---

## threshold_evaluator.py — Alert Thresholds

Evaluates `alert_thresholds` DB rules against live metrics.

```python
async def evaluate_thresholds()
# For each threshold: compare metric value against threshold
# If triggered: fire configured webhook or notification
```

Metrics checked: `cpu_pct`, `mem_pct`, `session_count`, `exfil_rate`, etc.

---

## gate_monitor.py — Gate Health

Periodically checks gate relay connectivity.

```python
async def monitor_gates()
# For each gate in DB: HTTP health check or TCP connect
# Update gates.last_seen
# Mark offline if no response within timeout
```

---

## log_capture.py — Log Forwarding

Redirects Python `logging` output for display in the admin UI.

```python
def install()
# Attaches a handler that buffers recent log lines
# Accessible via admin log endpoint
```

---

## exfil_archiver.py — ZIP Archive Export

Creates downloadable ZIP archives from session exfil data.

```python
async def create_archive(session_ids: list, user_id: str) -> Path
# Walk exfil/{session_id}/ directories
# Package into ZIP: {session_id}/{category}/{filename}
# Store presigned URL in exfil_archives table
```

Archives are streamed to the operator via `/api/exfil/archive/dl/{token}`.
