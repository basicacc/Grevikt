#!/bin/bash

echo "[*] Stopping Grevikt..."
sudo systemctl stop grevikt

# Kill any stale manual instances
for pid in $(ss -tlnp 2>/dev/null | grep -E ':8000|:4445' | grep -oP 'pid=\K[0-9]+'); do
    echo "[*] Killing stale process $pid..."
    kill "$pid" 2>/dev/null || true
done

echo "[+] Stopped."
