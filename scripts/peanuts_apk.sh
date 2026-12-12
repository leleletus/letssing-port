#!/bin/bash
# APK de prueba de peanuts-native con Let's Sing 2026 (id dev.nxnative.android.lstest; no toca otras apps)
set -e
. "$(dirname "$0")/lsenv.sh"
cd "$(dirname "$0")/../third_party/${LS_PEANUTS_DIR:-peanuts-native}/android/app"
export JAVA_HOME=${JAVA_HOME:-/usr/lib/jvm/java-21-openjdk} ANDROID_HOME=${ANDROID_HOME:-$HOME/Android/Sdk}
export PATH="$LS_ROOT/.venv-peanuts/bin:$JAVA_HOME/bin:$PATH"
./gradlew --no-daemon apk -PnxApp=peanuts -PnxAppId=lstest -PnxLabel="LetsSing test" -PnxGames=0100EE4020D18000 -PnxPackEngine=fake
ls -la out/
echo APK_OK
