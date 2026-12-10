#!/bin/bash
# Lichii (Let's Sing PC) para Windows dentro de MSYS2 UCRT64: dependencias, compilación y paquete portátil.
# Reanudable: si se corta, volver a lanzar go.bat sigue donde quedó.
set -euo pipefail
# carpeta del kit: la pasa go.bat en LB_KIT (ruta de Windows) o se da como argumento (ruta de MSYS2)
S=${1:-$(cygpath -u "${LB_KIT:?falta LB_KIT: abre go.bat}")}
export PATH=/ucrt64/bin:$PATH
say() { echo "[$(date +%T)] $*"; }
BASE="git make autoconf libtool automake-wrapper jq patch zstd unzip zip"
MINGW="qt6-base qt6-charts qt6-tools qt6-translations qt6-svg cmake ninja toolchain clang python-pip openssl vulkan-memory-allocator vulkan-devel glslang boost fmt lz4 nlohmann-json zlib zstd enet opus libusb sdl3 ffmpeg"
pk="$BASE"; for p in $MINGW; do pk="$pk mingw-w64-ucrt-x86_64-$p"; done
say "paquetes"
pacman -S --needed --noconfirm $pk
mkdir -p /c/lb && cd /c/lb
if [ ! -d src/lichii ]; then say "fuente"; mkdir -p src; zstd -dc "$S/src.tar.zst" | tar -xf - -C src || true; fi   # los enlaces simbólicos de pruebas de zstd no se crean en Windows: no hacen falta
cd src/lichii
# arreglos enviados después de extraer la fuente (carpeta fix/ del kit, misma estructura que lichii/)
if [ -d "$S/fix" ]; then cp -r "$S/fix/." ./; say "arreglos aplicados"; fi
if [ ! -f build/build.ninja ]; then
  say "configurar"
  cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DLICHII_TESTS=OFF -DLICHII_CMD=ON \
    -DLICHII_ROOM=OFF -DLICHII_ROOM_STANDALONE=OFF -DENABLE_QT_TRANSLATION=ON -DENABLE_UPDATE_CHECKER=OFF \
    -DUSE_DISCORD_PRESENCE=OFF -DENABLE_WERROR=OFF -DENABLE_WEB_SERVICE=OFF -DLICHII_TZDB_PATH=/c/lb/src/nx_tzdb/tz
fi
say "compilar"
ninja -C build -j${JOBS:-3} lichii lichii-cmd
say "paquete"
P=/c/lb/pkg/LetsSing-PC
rm -rf /c/lb/pkg && mkdir -p $P
cp build/bin/lichii.exe $P/
for f in build/bin/lichii-cmd.exe build/bin/eden-cli.exe; do [ -f "$f" ] && cp "$f" $P/; done
strip $P/*.exe
cp build/bin/nx2_switches.txt $P/ 2>/dev/null || true
cd $P
windeployqt6 --release --no-compiler-runtime --no-opengl-sw lichii.exe
deps() {
  objdump -p "$1" | awk '/DLL Name:/ {print $3}' | while read -r dll; do
    [ -z "$dll" ] && continue
    p=$(command -v "$dll" 2>/dev/null || true); [ -z "$p" ] && continue
    case "$p" in *[Ss]ystem32*|*SysWOW64*|*[Ww]indows*) continue ;; esac
    if [ ! -f "$dll" ]; then cp "$p" "$dll"; deps "$p"; fi
  done
}
for f in *.exe *.dll; do deps "$f"; done
for f in platforms/*.dll styles/*.dll imageformats/*.dll tls/*.dll; do [ -f "$f" ] && deps "$f"; done
cp -r "$S/payload/." "$P/"
cd /c/lb/pkg && rm -f LetsSing-PC-Windows.zip && zip -qr LetsSing-PC-Windows.zip LetsSing-PC
mkdir -p "$S/out" && cp LetsSing-PC-Windows.zip "$S/out/"
say "LISTO $(du -h LetsSing-PC-Windows.zip | cut -f1)"
