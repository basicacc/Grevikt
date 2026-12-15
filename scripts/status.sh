#!/usr/bin/env bash

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PIDFILE="$ROOT/.grevikt.pid"
LOGFILE="$ROOT/.grevikt.log"
PORT="${GREVIKT_PORT:-8000}"

echo "=== Grevikt Status ==="

if [[ -f "$PIDFILE" ]]; then
    PID=$(cat "$PIDFILE")
    if kill -0 "$PID" 2>/dev/null; then
        echo "  Status : RUNNING (PID $PID)"
        echo "  Local  : http://localhost:$PORT"
    if [[ -n "${SERVER_DOMAIN:-}" ]]; then echo "  Public : https://${SERVER_DOMAIN}"; fi
        echo "  Log    : $LOGFILE"
    else
        echo "  Status : STOPPED (stale PID $PID)"
    fi
else
    # Check if something is running anyway
    PID=$(pgrep -f "start.py" 2>/dev/null | head -1 || true)
    if [[ -n "$PID" ]]; then
        echo "  Status : RUNNING (PID $PID, not started via scripts/)"
    else
        echo "  Status : STOPPED"
    fi
fi

echo ""
echo "  Scripts:"
echo "    scripts/start.sh   — start in background"
echo "    scripts/stop.sh    — stop"
echo "    scripts/restart.sh — restart"
echo "    scripts/update.sh  — git pull + restart"
echo "    scripts/deploy.sh  — git pull + frontend build + restart"
echo "    scripts/logs.sh    — follow logs"
echo ""
echo "  Credentials:"
echo "    Initial owner account is created on first start."
echo "    Set GREVIKT_ADMIN_USERNAME / GREVIKT_ADMIN_PASSWORD before first run."
