@echo off
rem Let's Sing PC para Windows: Lichii con los parches de letssing-port (micrófonos automáticos, celulares por
rem Wi-Fi, red encendida) y el mod (saltar intro y final, canción aleatoria, CantaMic, salas, idioma).
setlocal
cd /d "%~dp0"
rem Version nueva: se busca al abrir; si se acepta, se cambian los archivos (nunca "user") y se abre ya la nueva.
rem Todo en una linea: este mismo archivo puede cambiar mientras tanto.
if not "%~1"=="nuevo" if exist actualizar.ps1 (powershell -NoProfile -ExecutionPolicy Bypass -File actualizar.ps1 & if errorlevel 10 (start "" "%~f0" nuevo & exit))
rem Microfonos: cada micro USB o celular (receptor LSMIC) al conectarlo; sin ninguno, el integrado.
set EDEN_MICS=auto
rem Let's Sing solo crea sus micrófonos cuando cambia la lista. Con el mod se listan desde el principio, porque él avisa al juego;
rem sin el (quitado, o desactivado en Lichii) se anuncian 30 s después de la primera consulta.
set EDEN_AUDIN_PLUG_DELAY=0
if not exist "user\load\0100EE4020D18000\letssing_mod\exefs\subsdk9" set EDEN_AUDIN_PLUG_DELAY=30
findstr /c:"=letssing_mod" "user\config\qt-config.ini" >nul 2>nul && set EDEN_AUDIN_PLUG_DELAY=30
rem La app CantaMic muestra esta consola como "PC"
if not exist "user\sdmc\letssing\duo.ini" (
  mkdir "user\sdmc\letssing" 2>nul
  > "user\sdmc\letssing\duo.ini" (echo platform=pc& echo name=%USERNAME%)
)
if not exist "user\keys\prod.keys" (
  echo Falta tu archivo prod.keys. Abre Lichii, menu Herramientas ^> Instalar claves, o copia tu prod.keys en:
  echo   %~dp0user\keys\
  echo Lee LEEME.txt.
)
start "" "%~dp0lichii.exe"
