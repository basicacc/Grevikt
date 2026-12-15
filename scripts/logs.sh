#!/usr/bin/env bash

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOGFILE="$ROOT/.grevikt.log"

if [[ ! -f "$LOGFILE" ]]; then
    echo "[!] No log file found at $LOGFILE"
    echo "    Start Grevikt first: scripts/start.sh"
    exit 1
fi

echo "[*] Following $LOGFILE (Ctrl+C to stop)"
tail -f "$LOGFILE"
