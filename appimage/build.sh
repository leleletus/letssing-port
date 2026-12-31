#!/bin/bash
# AppImage de Let's Sing PC: Lichii (interfaz gráfica y eden-cli) con los parches de patches/lichii/, compilado en podman (Ubuntu 24.04)
# y empaquetado con linuxdeploy. Reanudable: la carpeta de compilación (appimage/work/build) se conserva entre ejecuciones.
#   appimage/build.sh            -> appimage/out/LetsSing-PC-x86_64.AppImage
# Lanzar con poca memoria: la compilación usa JOBS hilos (6 por defecto, unos 9 GB).
set -euo pipefail
A=$(cd "$(dirname "$0")" && pwd); P=$(dirname "$A")
SRC=$P/third_party/lichii; TZ=$P/third_party/nx_tzdb/tz; W=$A/work; OUT=$A/out
. "$P/scripts/lsenv.sh"
MOD=$LS_MOD_DIR/dist/atmosphere/contents/0100EE4020D18000/exefs
[ -f "$MOD/subsdk9" ] || { echo "falta el mod compilado en $MOD (mods/skip_intro/build.sh)"; exit 1; }
mkdir -p "$W/build" "$W/tools" "$W/appdir" "$OUT"

podman image exists lsport-appimage || podman build -t lsport-appimage -f "$A/Containerfile" "$A"

for t in linuxdeploy linuxdeploy-plugin-qt; do
  f="$W/tools/$t-x86_64.AppImage"
  [ -s "$f" ] || curl -fsSL -o "$f" "https://github.com/linuxdeploy/$t/releases/download/continuous/$t-x86_64.AppImage"
  chmod +x "$f"
done

# The mod (subsdk9 + main.npdm) and the IPS that raises the game's microphone limit go into the AppImage; AppRun installs them on first start
rm -rf "$W/mod" && mkdir -p "$W/mod/letssing_mod/exefs"
cp "$MOD/subsdk9" "$MOD/main.npdm" "$W/mod/letssing_mod/exefs/"
cp "$P/mods_pc/max_mics/exefs/"*.ips "$W/mod/letssing_mod/exefs/"

# Actualización: con LS_APP_UPDATE_REPO (quien publica las versiones), el AppImage sabe su versión y dónde buscar la siguiente
cp "$A/actualizar.sh" "$W/mod/"; rm -f "$W/mod/update.txt"
[ -z "${LS_APP_UPDATE_REPO:-}" ] || printf 'repo=%s\nversion=%s\n' "$LS_APP_UPDATE_REPO" "$(tr -d '[:space:]' < "$P/RELEASE")" > "$W/mod/update.txt"

podman run --rm --memory=10g --memory-swap=12g \
  -v "$SRC":/src:Z -v "$TZ":/tz:ro,Z -v "$W":/w:Z -v "$A":/a:ro,Z -v "$OUT":/out:Z \
  -e JOBS="${JOBS:-6}" lsport-appimage bash -c '
set -euo pipefail
export QT_ROOT_DIR=/opt/qt/6.8.3/gcc_64
[ -f /w/build/build.ninja ] || cmake -S /src -B /w/build -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_TESTING=OFF -DLICHII_TESTS=OFF -DLICHII_CMD=ON -DLICHII_ROOM=OFF -DLICHII_ROOM_STANDALONE=OFF \
  -DLICHII_USE_BUNDLED_QT=OFF -DENABLE_QT_TRANSLATION=ON -DCMAKE_PREFIX_PATH=$QT_ROOT_DIR \
  -DVulkanHeaders_FORCE_BUNDLED=ON -DVulkanUtilityLibraries_FORCE_BUNDLED=ON \
  -DENABLE_UPDATE_CHECKER=OFF -DUSE_DISCORD_PRESENCE=OFF -DENABLE_WERROR=OFF -DENABLE_WEB_SERVICE=OFF \
  -DLICHII_TZDB_PATH=/tz
ninja -C /w/build -j$JOBS lichii eden-cli
strip /w/build/bin/lichii /w/build/bin/eden-cli
rm -rf /w/appdir && mkdir -p /w/appdir/usr/bin /w/appdir/usr/share/letssing
cp /w/build/bin/nx2_switches.txt /w/appdir/usr/bin/ 2>/dev/null || true
cp -r /w/mod/. /w/appdir/usr/share/letssing/
sed -e "s/^Name=.*/Name=Let'"'"'s Sing PC/" -e "s/^Comment=.*/Comment=Lichii con micrófonos automáticos para Let'"'"'s Sing/" \
  /src/dist/io.github.zortos293.lichii.desktop > /w/io.github.zortos293.lichii.desktop
cp /src/dist/lichii.png /w/io.github.zortos293.lichii.png
cd /w
export APPIMAGE_EXTRACT_AND_RUN=1 QMAKE=$QT_ROOT_DIR/bin/qmake EXTRA_QT_MODULES=waylandcompositor \
  EXTRA_PLATFORM_PLUGINS="libqwayland-egl.so;libqwayland-generic.so" LDAI_OUTPUT=/out/LetsSing-PC-x86_64.AppImage \
  OUTPUT=/out/LetsSing-PC-x86_64.AppImage ARCH=x86_64 LD_LIBRARY_PATH=$QT_ROOT_DIR/lib
/w/tools/linuxdeploy-x86_64.AppImage --appdir /w/appdir \
  --executable /w/build/bin/lichii --executable /w/build/bin/eden-cli \
  --exclude-library "libvulkan.so*" \
  --desktop-file /w/io.github.zortos293.lichii.desktop --icon-file /w/io.github.zortos293.lichii.png \
  --custom-apprun /a/AppRun --plugin qt --output appimage
ls -la /out
'
