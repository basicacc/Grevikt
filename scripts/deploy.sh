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

echo "[*] Building frontend..."
cd "$ROOT/frontend"
npm install --silent
npm run build

echo "[*] Restarting..."
"$SCRIPTS/restart.sh" "$@"
