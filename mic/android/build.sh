#!/bin/bash
# Compila la app CantaMic sin Gradle (aapt2 + javac + d8 + apksigner del SDK de Android) -> out/CantaMic.apk
# La firma es una clave de depuración local (debug.keystore, se crea la primera vez; no se sube a git).
set -euo pipefail
cd "$(dirname "$0")"
SDK=${ANDROID_HOME:-$HOME/Android/Sdk}
BT=$SDK/build-tools/36.0.0
JAR=$SDK/platforms/android-36/android.jar
JDK=${JAVA_HOME:-/usr/lib/jvm/java-21-openjdk}
rm -rf out && mkdir -p out/classes out/dex out/res out/gen/dev/letssing/mic
# Servidor de salas de fábrica: LS_APP_SERVER de config.env (vacío = cada usuario lo escribe en Ajustes)
E=../../scripts/lsenv.sh; [ -f "$E" ] && . "$E"
APP_SERVER=${LS_APP_SERVER:-}
# Repositorio de GitHub (dueño/nombre) donde la app busca versiones nuevas: LS_APP_UPDATE_REPO; vacío = no busca. Android solo acepta la
# versión nueva si lleva la misma firma, así que solo sirve en la app de quien publica ese repositorio.
UPDATE_REPO=${LS_APP_UPDATE_REPO:-}
[[ "$UPDATE_REPO" =~ ^([A-Za-z0-9._-]+/[A-Za-z0-9._-]+)?$ ]] || { echo "LS_APP_UPDATE_REPO no válido: $UPDATE_REPO"; exit 1; }
[[ "$APP_SERVER" =~ ^[A-Za-z0-9.:-]*$ ]] || { echo "LS_APP_SERVER no válido: $APP_SERVER"; exit 1; }
cat > out/gen/dev/letssing/mic/BuildInfo.java <<JAVA
package dev.letssing.mic;

/** Generado por build.sh: no editar. */
final class BuildInfo {
    static final String DEFAULT_SERVER = "$APP_SERVER";
    static final String UPDATE_REPO = "$UPDATE_REPO";
    private BuildInfo() {}
}
JAVA
echo "servidor de fábrica: ${APP_SERVER:-(ninguno, se escribe en Ajustes)}"
"$BT/aapt2" compile --dir res -o out/res/res.zip
"$BT/aapt2" link -o out/base.apk --manifest AndroidManifest.xml -I "$JAR" --min-sdk-version 26 --target-sdk-version 35 \
  out/res/res.zip
"$JDK/bin/javac" --release 17 -Xlint:-options -cp "$JAR" -d out/classes $(find src out/gen -name '*.java')
"$BT/d8" --release --min-api 26 --lib "$JAR" --output out/dex $(find out/classes -name '*.class')
(cd out/dex && zip -q -u ../base.apk classes.dex)
"$BT/zipalign" -f 4 out/base.apk out/aligned.apk
[ -f debug.keystore ] || "$JDK/bin/keytool" -genkeypair -keystore debug.keystore -storepass android -keypass android \
  -alias lsmic -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=CantaMic" >/dev/null 2>&1
"$BT/apksigner" sign --ks debug.keystore --ks-pass pass:android --ks-key-alias lsmic --out out/CantaMic.apk out/aligned.apk
"$BT/apksigner" verify out/CantaMic.apk && ls -l out/CantaMic.apk
