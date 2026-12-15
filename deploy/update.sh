#!/bin/bash
set -e

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SERVICE=grevikt
VENV="$ROOT/venv"

# ── venv setup ──────────────────────────────────────────────────────────────
if [ ! -f "$VENV/bin/python" ]; then
    echo "[*] Creating Python virtual environment..."
    python3 -m venv "$VENV"
fi

echo "[*] Installing Python dependencies..."
"$VENV/bin/pip" install -r "$ROOT/requirements.txt" -q

# ── frontend ─────────────────────────────────────────────────────────────────
echo "[*] Rebuilding frontend..."
cd "$ROOT/frontend"
npm run build

# ── systemd ──────────────────────────────────────────────────────────────────
echo "[*] Installing service file..."
sudo cp "$ROOT/deploy/grevikt.service" /etc/systemd/system/grevikt.service
sudo systemctl daemon-reload

echo "[*] Restarting Grevikt..."
sudo systemctl restart "$SERVICE"

sleep 2
sudo systemctl status "$SERVICE" --no-pager -l | head -8
echo ""
echo "[+] Update done."
