#!/bin/bash
# Arma $LS_OUT_DIR/LetsSing_v<VERSION>_produccion con lo último de cada plataforma, todo con el mismo mod:
#   Switch (mod normal), Switch 2 / kaiHEN y Atmosphère sin main.npdm (ganchos fijos), PC Linux (AppImage, se vuelve a
#   empaquetar), PC Windows (zip de la VM con el mod actualizado), Android (APK de peanuts + perfiles), CantaMic, servidor.
# El LEEME.md y la GUIA_RAPIDA.md se conservan / copian. Antes: mods/skip_intro/build.sh y build.sh --static.
set -e
. "$(dirname "$0")/lsenv.sh"
V=v$(cat "$LS_ROOT/VERSION")
R=$LS_OUT_DIR/LetsSing_${V}_produccion; M=$LS_MOD_DIR; P=$LS_ROOT
T=$LS_TMP/armar; rm -rf "$T"; mkdir -p "$T"
mkdir -p "$R"/{1_Switch,2_Switch2_kaiHEN,3_PC_Linux,4_PC_Windows,5_Android,6_CantaMic_celular,7_Servidor_salas}
rm -f "$R"/1_Switch/*.zip "$R"/2_Switch2_kaiHEN/*.zip
(cd "$M"/dist && zip -qr "$R"/1_Switch/LetsSing2026_mod_${V}_Switch.zip atmosphere)
mkdir -p "$T"/kaihen/kaihen/contents/0100EE4020D18000/exefs "$T"/kaihen/kaihen/exefs_patches/letssing_mod
cp "$M"/dist-static/atmosphere/contents/0100EE4020D18000/exefs/subsdk9 "$T"/kaihen/kaihen/contents/0100EE4020D18000/exefs/
cp "$M"/dist-static/atmosphere/exefs_patches/letssing_mod/*.ips "$T"/kaihen/kaihen/exefs_patches/letssing_mod/
(cd "$T"/kaihen && zip -qr "$R"/2_Switch2_kaiHEN/LetsSing2026_mod_${V}_Switch2_kaiHEN.zip kaihen)
(cd "$M"/dist-static && zip -qr "$R"/2_Switch2_kaiHEN/LetsSing2026_mod_${V}_ganchos_fijos_Atmosphere.zip atmosphere)
# PC Linux: el AppImage toma el mod de dist/ al empaquetar (la compilación de Lichii ya está hecha)
JOBS=2 bash "$P"/appimage/build.sh > "$P"/appimage_build.log 2>&1
cp "$P"/appimage/out/LetsSing-PC-x86_64.AppImage "$R"/3_PC_Linux/
# PC Windows: el zip de la VM con el mod de hoy
mkdir -p "$T"/win/LetsSing-PC/user/load/0100EE4020D18000/letssing_mod/exefs
cp "$M"/dist/atmosphere/contents/0100EE4020D18000/exefs/{subsdk9,main.npdm} "$P"/mods_pc/max_mics/exefs/*.ips "$T"/win/LetsSing-PC/user/load/0100EE4020D18000/letssing_mod/exefs/
cp "$LS_WIN_ZIP" "$T"/win/
(cd "$T"/win && zip -q -u LetsSing-PC-Windows.zip LetsSing-PC/user/load/0100EE4020D18000/letssing_mod/exefs/*)
cp "$T"/win/LetsSing-PC-Windows.zip "$R"/4_PC_Windows/
cp "$P"/third_party/peanuts-native/android/app/out/nxnative-android-peanuts.apk "$R"/5_Android/LetsSing-Android-peanuts.apk
cp "$P"/profiles/android-env/env-*.txt "$R"/5_Android/
mkdir -p "$R"/5_Android/sdmc/letssing && printf "platform=android\n" > "$R"/5_Android/sdmc/letssing/duo.ini   # va en Android/data/<paquete>/files/sdmc/letssing/
cp "$P"/mic/android/out/CantaMic.apk "$R"/6_CantaMic_celular/CantaMic-$(sed -n "s/.*versionName=\"\([^\"]*\)\".*/\1/p" "$P"/mic/android/AndroidManifest.xml).apk
cp "$P"/room/lsroom_server.py "$P"/room/deploy/lsroom.service "$P"/room/deploy/deploy.sh "$R"/7_Servidor_salas/
cp "$P"/docs/GUIA_RAPIDA.md "$R"/
(cd "$R" && find . -type f ! -name SHA256SUMS.txt -printf '%P\n' | sort | xargs -d '\n' sha256sum > SHA256SUMS.txt)
du -sh "$R"/*
