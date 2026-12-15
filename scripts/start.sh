#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PIDFILE="$ROOT/.grevikt.pid"
LOGFILE="$ROOT/.grevikt.log"
VENV="$ROOT/venv"

# Args (override defaults)
# Port 8000, no SSL — Cloudflare tunnel handles HTTPS termination
PORT="${GREVIKT_PORT:-8000}"
HOST="${GREVIKT_HOST:-0.0.0.0}"
EXTRA_ARGS=("--no-ssl" "$@")

if [[ -f "$PIDFILE" ]]; then
    PID=$(cat "$PIDFILE")
    if kill -0 "$PID" 2>/dev/null; then
        echo "[!] Grevikt is already running (PID $PID)"
        echo "    Use: scripts/stop.sh to stop it first"
        exit 1
    else
        rm -f "$PIDFILE"
    fi
fi

if [[ ! -d "$VENV" ]]; then
    echo "[!] Virtualenv not found at $VENV"
    echo "    Run: python3 -m venv venv && venv/bin/pip install -r requirements.txt"
    exit 1
fi

# Build frontend if dist is missing
if [[ ! -d "$ROOT/frontend_dist" ]]; then
    echo "[*] frontend_dist missing — building frontend..."
    cd "$ROOT/frontend" && npm run build
fi

echo "[*] Starting Grevikt on port $PORT..."
cd "$ROOT"

# start.py does not read .env itself (only systemd's EnvironmentFile does), so
# without this the server comes up with no env secrets or paths.
# Export every KEY=VALUE, honouring systemd's KEY_FILE convention by skipping
# comments and blank lines.
if [[ -f "$ROOT/.env" ]]; then
    set -a
    # shellcheck disable=SC1090
    . "$ROOT/.env"
    set +a
else
    echo "[!] No .env found at $ROOT/.env — starting without secrets"
fi

nohup "$VENV/bin/python3" start.py \
    --host "$HOST" \
    --port "$PORT" \
    "${EXTRA_ARGS[@]}" \
    > "$LOGFILE" 2>&1 &

PID=$!
echo "$PID" > "$PIDFILE"
echo "[+] Grevikt started (PID $PID)"
echo "[+] Log: $LOGFILE"
echo "[+] Local : http://localhost:$PORT"
if [[ -n "${SERVER_DOMAIN:-}" ]]; then echo "[+] Public: https://${SERVER_DOMAIN}"; fi
echo ""
echo "    Use: scripts/logs.sh   to follow logs"
echo "    Use: scripts/stop.sh   to stop"
echo "    Use: scripts/status.sh to check status"
