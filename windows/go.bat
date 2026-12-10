@echo off
rem Compila Let's Sing PC para Windows (Lichii con los parches de letssing-port) con MSYS2.
rem Uso: copia la carpeta del kit (la arma scripts/kit_windows.sh) a un Windows 10/11 de 64 bits, o compártela con
rem una máquina virtual, y abre este go.bat. Todo se instala en C:\msys64 y C:\lb; el registro (go.log) y el resultado
rem (out\LetsSing-PC-Windows.zip) quedan en esta misma carpeta. Si se corta, volver a abrirlo sigue donde quedó.
setlocal
set "KIT=%~dp0"
set "LOG=%KIT%go.log"
echo inicio %date% %time% > "%LOG%"
if not exist C:\msys64\usr\bin\bash.exe (
  echo descargando MSYS2 >> "%LOG%"
  curl -L --retry 3 -o "%TEMP%\msys2-base.sfx.exe" https://github.com/msys2/msys2-installer/releases/download/nightly-x86_64/msys2-base-x86_64-latest.sfx.exe >> "%LOG%" 2>&1
  "%TEMP%\msys2-base.sfx.exe" -y -oC:\ >> "%LOG%" 2>&1
)
copy /y "%KIT%build.sh" C:\msys64\tmp\lb_build.sh >> "%LOG%"
set MSYSTEM=UCRT64
set CHERE_INVOKING=1
echo actualizando MSYS2 >> "%LOG%"
C:\msys64\usr\bin\bash.exe -lc "pacman -Syuu --noconfirm" >> "%LOG%" 2>&1
C:\msys64\usr\bin\bash.exe -lc "pacman -Syuu --noconfirm" >> "%LOG%" 2>&1
echo compilando >> "%LOG%"
set "LB_KIT=%KIT:~0,-1%"
C:\msys64\usr\bin\bash.exe -lc "/tmp/lb_build.sh" >> "%LOG%" 2>&1
echo fin %ERRORLEVEL% %date% %time% >> "%LOG%"
