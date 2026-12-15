#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PIDFILE="$ROOT/.grevikt.pid"

if [[ ! -f "$PIDFILE" ]]; then
    echo "[!] No PID file found — Grevikt may not be running via scripts/start.sh"
    # Try to find it anyway
    PID=$(pgrep -f "start.py" 2>/dev/null | head -1 || true)
    if [[ -n "$PID" ]]; then
        echo "[*] Found process $PID — stopping it"
        kill "$PID" && echo "[+] Stopped"
    else
        echo "[+] Nothing to stop"
    fi
    exit 0
fi

PID=$(cat "$PIDFILE")

if ! kill -0 "$PID" 2>/dev/null; then
    echo "[!] Process $PID is not running (stale PID file)"
    rm -f "$PIDFILE"
    exit 0
fi

echo "[*] Stopping Grevikt (PID $PID)..."
kill "$PID"

# Wait up to 10s for clean shutdown
for i in $(seq 1 10); do
    if ! kill -0 "$PID" 2>/dev/null; then
        break
    fi
    sleep 1
done

if kill -0 "$PID" 2>/dev/null; then
    echo "[!] Process did not stop cleanly — forcing"
    kill -9 "$PID" 2>/dev/null || true
fi

rm -f "$PIDFILE"
echo "[+] Grevikt stopped"
