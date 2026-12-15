#!/usr/bin/env bash
# Build RandomX library for Windows x64 and Linux x64 using mingw-w64 + gcc.
# Outputs go to backend/resources/ for automatic embedding in miner builds.
#
# Requirements:
#   apt install cmake git mingw-w64 gcc g++
#
# Usage: bash tools/build_randomx.sh

set -e
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
RESOURCES="$REPO_ROOT/backend/resources"
WORK_DIR="/tmp/randomx_build_$$"

mkdir -p "$RESOURCES"
mkdir -p "$WORK_DIR"
cd "$WORK_DIR"

echo "[*] Cloning RandomX..."
git clone --depth 1 https://github.com/tevador/RandomX.git

# ── Windows x64 DLL ──────────────────────────────────────────────────────────
echo "[*] Building randomx_win_x64.dll (mingw cross-compile)..."
mkdir -p build_win64 && cd build_win64
cmake ../RandomX \
  -DCMAKE_SYSTEM_NAME=Windows \
  -DCMAKE_C_COMPILER=x86_64-w64-mingw32-gcc \
  -DCMAKE_CXX_COMPILER=x86_64-w64-mingw32-g++ \
  -DCMAKE_RC_COMPILER=x86_64-w64-mingw32-windres \
  -DBUILD_SHARED_LIBS=ON \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_SHARED_LINKER_FLAGS="-static-libgcc -static-libstdc++ -s"
make -j"$(nproc)"
cp librandomx.dll "$RESOURCES/randomx_win_x64.dll"
echo "[+] Saved randomx_win_x64.dll ($(du -h "$RESOURCES/randomx_win_x64.dll" | cut -f1))"
# Copy libwinpthread-1.dll — needed because mingw uses POSIX thread model
PT=$(find /usr/x86_64-w64-mingw32/bin /usr/local -name "libwinpthread-1.dll" 2>/dev/null | head -1)
if [ -n "$PT" ]; then
    cp "$PT" "$RESOURCES/pthread_win_x64.dll"
    echo "[+] Saved pthread_win_x64.dll ($(du -h "$RESOURCES/pthread_win_x64.dll" | cut -f1))"
fi
cd ..

# ── Linux x64 .so ─────────────────────────────────────────────────────────────
echo "[*] Building randomx_lin_x64.so (native Linux)..."
mkdir -p build_lin64 && cd build_lin64
cmake ../RandomX \
  -DBUILD_SHARED_LIBS=ON \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_FLAGS="-fPIC" \
  -DCMAKE_CXX_FLAGS="-fPIC" \
  -DCMAKE_SHARED_LINKER_FLAGS="-Wl,--strip-all"
make -j"$(nproc)"
cp "$(ls librandomx.so* | head -1)" "$RESOURCES/randomx_lin_x64.so"
echo "[+] Saved randomx_lin_x64.so ($(du -h "$RESOURCES/randomx_lin_x64.so" | cut -f1))"
cd ..

cd /
rm -rf "$WORK_DIR"
echo ""
echo "[+] Done. Files in backend/resources/:"
ls -lh "$RESOURCES/"
echo ""
echo "Rebuild any miner implant — randomx will be embedded automatically."
