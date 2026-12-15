#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPTS="$(dirname "${BASH_SOURCE[0]}")"
VENV="$ROOT/venv"

echo "[*] Pulling latest changes..."
cd "$ROOT"
git pull

echo "[*] Updating Python dependencies..."
"$VENV/bin/pip" install -r requirements.txt -q

echo "[*] Restarting..."
"$SCRIPTS/restart.sh" "$@"
