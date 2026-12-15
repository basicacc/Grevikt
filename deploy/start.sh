#!/bin/bash
set -e

# Kill any stale manual instances that might be occupying port 8000 or 4445
for pid in $(ss -tlnp 2>/dev/null | grep -E ':8000|:4445' | grep -oP 'pid=\K[0-9]+'); do
    unit=$(systemctl status "$pid" 2>/dev/null | grep -c grevikt || true)
    if [ "$unit" -eq 0 ]; then
        echo "[*] Killing stale process $pid holding C2 port..."
        kill "$pid" 2>/dev/null || true
    fi
done
sleep 1

echo "[*] Starting Grevikt..."
sudo systemctl start grevikt

sleep 2
echo ""
sudo systemctl status grevikt --no-pager -l | head -6
echo ""
echo "[+] Done."
