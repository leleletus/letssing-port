#!/bin/bash
# APK de prueba de peanuts-native con Let's Sing 2026 (id dev.nxnative.android.lstest; no toca otras apps)
set -e
. "$(dirname "$0")/lsenv.sh"
cd "$(dirname "$0")/../third_party/${LS_PEANUTS_DIR:-peanuts-native}/android/app"
export JAVA_HOME=${JAVA_HOME:-/usr/lib/jvm/java-21-openjdk} ANDROID_HOME=${ANDROID_HOME:-$HOME/Android/Sdk}
export PATH="$LS_ROOT/.venv-peanuts/bin:$JAVA_HOME/bin:$PATH"
# Con LS_APP_UPDATE_REPO (quien publica las versiones), la app lleva el número de RELEASE y busca versiones nuevas; sin él, no busca:
# Android solo acepta una versión nueva firmada con la misma clave.
VER=()
if [ -n "${LS_APP_UPDATE_REPO:-}" ]; then
  V=$(tr -d '[:space:]' < "$LS_ROOT/RELEASE"); IFS=. read -r A B C <<< "$V"
  VER=(-PnxVersion="$V" -PnxVersionCode=$((A * 10000 + B * 100 + C)))
fi
./gradlew --no-daemon "${VER[@]}" apk -PnxApp=peanuts -PnxAppId=lstest -PnxLabel="LetsSing test" -PnxGames=0100EE4020D18000 -PnxPackEngine=fake
ls -la out/
echo APK_OK
