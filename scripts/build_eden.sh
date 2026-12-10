#!/bin/bash
# Compila eden-cli (sin Qt) en third_party/eden/build. Reanudable: volver a ejecutarlo continúa.
set -e
cd "$(dirname "$0")/../third_party/eden"
[ -f build/build.ninja ] || cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DENABLE_QT=OFF -DYUZU_CMD=ON -DYUZU_TESTS=OFF -DENABLE_WEB_SERVICE=OFF -DENABLE_UPDATE_CHECKER=OFF \
  -DBUILD_TESTING=OFF -DYUZU_TZDB_PATH="$(cd ../nx_tzdb/tz && pwd)"
/usr/bin/ninja -C build -j4 eden-cli
echo "EDEN_BUILD_OK"
