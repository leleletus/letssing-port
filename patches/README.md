# Parches sobre proyectos de terceros

El código de terceros (`third_party/`) no se versiona aquí: se descarga de su repositorio y se le aplican estos parches.

## peanuts-native (Android) — https://github.com/igawa6/peanuts-native
- `peanuts-native/estado-completo-eb40bc6.patch`: **foto completa (31 de diciembre de 2026)** de TODOS nuestros cambios
  sobre el commit `eb40bc6`: micrófonos virtuales y USB con driver propio (2 adaptadores SingStar = 4 jugadores), red real
  (`DM_NET=lan`), SD (`DM_SDMC`), foco antes de pausar, perfil de Let's Sing. Para rehacer la copia:

      git clone https://github.com/igawa6/peanuts-native third_party/peanuts-native
      cd third_party/peanuts-native && git checkout eb40bc6
      git apply --binary ../../patches/peanuts-native/estado-completo-eb40bc6.patch

- Los parches numerados explican cada cambio por separado:
  `0001-audin-virtual-microphones`, `0002-lan-real-network`, `0003-focus-antes-de-pausar` (el juego corre 0,3 s sin
  foco antes de congelarse al pasar a segundo plano: la sala puede pausarse).

## peanuts-native (Switch 2) — https://github.com/igawa6/peanuts-native
- `peanuts-switch2/estado-completo-v0.2.0-1.patch`: **foto completa** de nuestros cambios sobre la etiqueta `v0.2.0-1`: el port a
  Switch 2 como NRO (`switch2/`, `dm/host/plat/*_horizon.c`), micrófonos de la consola, red local, elección automática de la memoria
  según el juego que abre el menú homebrew, y el panel de rendimiento. Es el código fuente del `peanuts.nro` publicado
  (GPL-3.0 o posterior). Para compilarlo:

      scripts/preparar_dependencias.sh switch2
      cd third_party/peanuts-switch2-src && PYTHON=../../.venv-peanuts/bin/python sh switch2/build.sh

## Lichii (PC Linux y Windows) — https://github.com/zortos293/Lichii
- `lichii/estado-completo-adaeb69.patch`: **foto completa** de todos nuestros cambios sobre el commit `adaeb69`.
- `lichii/0000`–`0003` explican cada cambio por separado: arreglo de compilación, micrófonos del sistema (`EDEN_MICS`),
  contenido externo y TAS en la CLI, red (FIONREAD) y valores por defecto. Ver `scripts/build_lichii.sh`.

`scripts/preparar_dependencias.sh` descarga Lichii y peanuts-native en esos commits y les aplica las fotos completas
(se puede repetir: detecta si el parche ya está puesto).

## Eden
`eden/0001-audin-plug-delay`: retraso al anunciar micrófonos nuevos (`EDEN_AUDIN_PLUG_DELAY`).
