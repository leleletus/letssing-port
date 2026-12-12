#!/bin/bash
# Empaqueta Let's Sing 2026 para peanuts-native (Android): traduce los shaders y deja <id>-work/android-pack junto al .nup
set -e
. "$(dirname "$0")/lsenv.sh"
W="$LS_PEANUTS_WORK"
cd "$(dirname "$0")/../third_party/${LS_PEANUTS_DIR:-peanuts-native}"
export PATH="$LS_ROOT/.venv-peanuts/bin:$PATH" PEANUTS_DOTNET_SDK=${PEANUTS_DOTNET_SDK:-$(command -v dotnet)}
python scripts/pack_android.py "$W/Let's Sing 2026 [0100EE4020D18000][v131072].nup" --shader-pkg "$W/split/pkg"
echo PACK_OK
