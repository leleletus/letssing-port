#!/bin/bash
# Actualización del AppImage de Let's Sing PC. AppRun lo llama antes de abrir el juego.
#   actualizar.sh <update.txt> <AppImage en uso>
# Pregunta a GitHub por la última versión, y si es mayor que la de update.txt la ofrece, la baja al lado, comprueba su SHA-256 y
# la pone en lugar de la actual. Sale con 10 si la cambió; con cualquier otra cosa (sin internet, "Ahora no", un fallo) se sigue con
# la que hay. Con LETSSING_UPDATE=0 no busca. Las partidas, claves y ajustes están en ~/.local/share/lichii y no se tocan.
set -u
CONF=$1 APP=$2 ASSET=LetsSing-PC-x86_64.AppImage
[ "${LETSSING_UPDATE:-1}" != 0 ] && [ -f "$CONF" ] && [ -f "$APP" ] && command -v curl > /dev/null || exit 0
REPO=$(sed -n 's/^repo=//p' "$CONF"); HAVE=$(sed -n 's/^version=//p' "$CONF")
API=${LETSSING_UPDATE_API:-https://api.github.com}
[ -n "$REPO" ] && [ -n "$HAVE" ] || exit 0
SKIP="${XDG_CACHE_HOME:-$HOME/.cache}/letssing-update-later"

J=$(curl -fsSL --connect-timeout 3 --max-time 6 "$API/repos/$REPO/releases/latest" 2> /dev/null) || exit 0
NEW=$(sed -n 's/^ *"tag_name": *"v\{0,1\}\([0-9.]*\)".*/\1/p' <<< "$J" | head -1)
[[ $NEW =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 0
[ "$NEW" != "$HAVE" ] && [ "$(printf '%s\n%s\n' "$HAVE" "$NEW" | sort -V | tail -1)" = "$NEW" ] || exit 0
# datos de nuestro archivo dentro de la versión: cada archivo empieza con su "name" y termina con su "browser_download_url"
read -r SHA URL <<< "$(awk -v n="$ASSET" -F'"' '
  $2=="name" {on=($4==n)} on && $2=="digest" {sub(/^sha256:/,"",$4); d=$4} on && $2=="browser_download_url" {print d, $4; exit}' <<< "$J")"
[[ ${SHA:-} =~ ^[0-9a-f]{64}$ ]] && [ -n "${URL:-}" ] || exit 0

# "Ahora no": no se vuelve a preguntar por esa versión hasta el día siguiente
[ "$(cat "$SKIP" 2> /dev/null)" = "$NEW $(date +%F)" ] && exit 0
T="Let's Sing PC"
ask() {
  if [ -n "${LETSSING_UPDATE_YES:-}" ]; then return 0
  elif command -v kdialog > /dev/null; then kdialog --title "$T" --yes-label Actualizar --no-label "Ahora no" --yesno "$1"
  elif command -v zenity > /dev/null; then zenity --question --title "$T" --ok-label Actualizar --cancel-label "Ahora no" --text "$1"
  else echo "$1 Bájala de https://github.com/$REPO/releases/latest" >&2; return 2; fi
}
tell() {
  echo "$1" >&2
  if [ -n "${LETSSING_UPDATE_YES:-}" ]; then :
  elif command -v kdialog > /dev/null; then kdialog --title "$T" --msgbox "$1"
  elif command -v zenity > /dev/null; then zenity --info --title "$T" --text "$1"; fi
}
ask "Hay una versión nueva: $NEW (tienes la $HAVE). ¿Actualizar ahora? Tus partidas y ajustes se conservan."
case $? in 0) ;; 1) mkdir -p "${SKIP%/*}"; echo "$NEW $(date +%F)" > "$SKIP"; exit 0 ;; *) exit 0 ;; esac

PART="$APP.new"
[ -w "$(dirname "$APP")" ] || { tell "No se puede escribir en $(dirname "$APP"). Mueve el AppImage a una carpeta tuya para que se actualice solo."; exit 1; }
trap 'rm -f "$PART"' EXIT
if [ -z "${LETSSING_UPDATE_YES:-}" ] && command -v zenity > /dev/null; then
  curl -fL --connect-timeout 10 --speed-limit 1000 --speed-time 30 -# -o "$PART" "$URL" 2>&1 \
    | stdbuf -oL tr '\r' '\n' | stdbuf -oL sed -n 's/.* \([0-9]\{1,3\}\)[.,][0-9]%.*/\1/p' \
    | zenity --progress --title "$T" --text "Bajando la versión $NEW…" --auto-close --no-cancel 2> /dev/null
else
  command -v notify-send > /dev/null && [ -z "${LETSSING_UPDATE_YES:-}" ] && notify-send "$T" "Bajando la versión $NEW… El juego se abre al terminar."
  curl -fsSL --connect-timeout 10 --speed-limit 1000 --speed-time 30 -o "$PART" "$URL"
fi
if [ "$(sha256sum "$PART" 2> /dev/null | cut -d' ' -f1)" != "$SHA" ]; then
  tell "La descarga no llegó completa. Se abre la versión que ya tienes; se volverá a ofrecer la próxima vez."; exit 1
fi
chmod --reference="$APP" "$PART" && chmod +x "$PART" && mv -f "$PART" "$APP" || exit 1
exit 10
