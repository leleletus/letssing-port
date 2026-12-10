#!/bin/bash
# Compila eden-cli de Lichii (fork de Eden, GPL-3) con el parche de micrófonos (patches/lichii/) en third_party/lichii/build.
# Reanudable: volver a ejecutarlo continúa. Lanzar con systemd-run y MemoryMax (ver docs/00_PLAN.md).
set -e
cd "$(dirname "$0")/../third_party/lichii"
[ -f build/build.ninja ] || cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
  -DENABLE_QT=OFF -DLICHII_CMD=ON -DLICHII_TESTS=OFF -DBUILD_TESTING=OFF -DENABLE_WEB_SERVICE=OFF \
  -DENABLE_UPDATE_CHECKER=OFF -DLICHII_ROOM=OFF -DLICHII_TZDB_PATH="$(cd ../nx_tzdb/tz && pwd)"
/usr/bin/ninja -C build -j${JOBS:-6} eden-cli
echo "LICHII_BUILD_OK"
