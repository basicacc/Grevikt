#!/usr/bin/env bash
set -euo pipefail

SCRIPTS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

"$SCRIPTS/stop.sh" || true
sleep 1
"$SCRIPTS/start.sh" "$@"
