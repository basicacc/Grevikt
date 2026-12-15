#!/usr/bin/env bash
# Grevikt asset helper.
#
# The LLVM toolchains and staged payloads are too big for git. They live on
# disk and are ignored. Use this script to move them between machines.
#
#   ./scripts/assets.sh pack     # create dist/assets.tar.gz
#   ./scripts/assets.sh unpack   # restore from dist/assets.tar.gz
#   ./scripts/assets.sh check    # show what is present
set -euo pipefail
cd "$(dirname "$0")/.."

ASSETS=(toolchains)
ARCHIVE=dist/assets.tar.gz

cmd="${1:-check}"

case "$cmd" in
  pack)
    present=()
    for a in "${ASSETS[@]}"; do [ -e "$a" ] && present+=("$a"); done
    [ ${#present[@]} -gt 0 ] || { echo "nothing to pack"; exit 1; }
    mkdir -p dist
    tar czf "$ARCHIVE" "${present[@]}"
    echo "wrote $ARCHIVE ($(du -h "$ARCHIVE" | cut -f1))"
    ;;
  unpack)
    [ -f "$ARCHIVE" ] || { echo "missing $ARCHIVE — copy it here first"; exit 1; }
    tar xzf "$ARCHIVE"
    echo "restored from $ARCHIVE"
    ;;
  check)
    for a in "${ASSETS[@]}"; do
      if [ -e "$a" ]; then
        printf "  present  %-28s %s\n" "$a" "$(du -sh "$a" | cut -f1)"
      else
        printf "  MISSING  %-28s run './scripts/assets.sh unpack'\n" "$a"
      fi
    done
    ;;
  *)
    echo "usage: $0 {pack|unpack|check}"; exit 2
    ;;
esac
