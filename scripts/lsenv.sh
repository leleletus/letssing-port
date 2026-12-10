# Configuración común de los scripts (se carga, no se ejecuta):   . "$(dirname "$0")/lsenv.sh"
# Exporta LS_ROOT y todas las rutas (config.env o valores por defecto, ver config.env.example).
# Las direcciones de red se piden con ls_need, que las descubre en la red de casa si no están en config.env:
#   ls_need LS_SWITCH_IP LS_ANDROID_SERIAL
LS_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
__ls_env=$(python3 -I "$LS_ROOT/scripts/lsconf.py" shell) || exit 1
eval "$__ls_env"; unset __ls_env
mkdir -p "$LS_TMP"
ls_need() {
  local out
  out=$(python3 -I "$LS_ROOT/scripts/lsconf.py" shell "$@") || exit 1
  eval "$out"
}
