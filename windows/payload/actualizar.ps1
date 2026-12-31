# Actualizacion de Let's Sing PC para Windows. LetsSing.bat lo llama antes de abrir el juego.
# Pregunta a GitHub por la última versión; si es mayor que la de update.txt la ofrece, baja el zip, comprueba su SHA-256 y copia los
# archivos encima. Dentro de "user" solo cambia el mod: partidas, claves y ajustes no se tocan. Sale con 10 si actualizó; con otra cosa
# (sin internet, "No", un fallo) se abre la versión que hay. Con la variable LETSSING_UPDATE=0 no busca.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$dir = $PSScriptRoot
$zipName = 'LetsSing-PC-Windows.zip'
$title = "Let's Sing PC"
$auto = [bool]$env:LETSSING_UPDATE_YES
$conf = Join-Path $dir 'update.txt'
$later = Join-Path $dir 'update-later.txt'
if ($env:LETSSING_UPDATE -eq '0' -or -not (Test-Path $conf)) { exit 0 }

function Tell($text) {
  Write-Host $text
  if (-not $auto) { [void][System.Windows.Forms.MessageBox]::Show($text, $title) }
}

try {
  $c = @{}
  foreach ($l in Get-Content $conf) { $k, $v = $l.Trim() -split '=', 2; if ($v) { $c[$k] = $v } }
  if (-not $c.repo -or -not $c.version) { exit 0 }
  $api = if ($env:LETSSING_UPDATE_API) { $env:LETSSING_UPDATE_API } else { 'https://api.github.com' }
  [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
  $r = Invoke-RestMethod -UseBasicParsing -TimeoutSec 6 -Uri "$api/repos/$($c.repo)/releases/latest"
  $new = $r.tag_name -replace '^v', ''
  if ($new -notmatch '^\d+\.\d+\.\d+$' -or [version]$new -le [version]$c.version) { exit 0 }
  $a = $r.assets | Where-Object { $_.name -eq $zipName } | Select-Object -First 1
  if (-not $a -or $a.digest -notmatch '^sha256:([0-9a-f]{64})$') { exit 0 }
  $sha = $Matches[1]
} catch { exit 0 }   # sin internet o GitHub no responde: se abre el juego como siempre

# "No": no se vuelve a preguntar por esa versión hasta el día siguiente
$today = "$new $(Get-Date -Format yyyy-MM-dd)"
if ((Test-Path $later) -and (Get-Content $later -TotalCount 1) -eq $today) { exit 0 }

$tmp = Join-Path $dir '_nueva'
try {
  if (-not $auto) {
    Add-Type -AssemblyName System.Windows.Forms
    $q = "Hay una versión nueva: $new (tienes la $($c.version)). ¿Actualizar ahora?`n`nTus partidas, claves y ajustes se conservan."
    if ([System.Windows.Forms.MessageBox]::Show($q, $title, 'YesNo', 'Question') -ne 'Yes') { Set-Content $later $today; exit 0 }
  }
  $exe = Join-Path $dir 'lichii.exe'
  if (Get-Process lichii -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $exe }) {
    Tell 'El juego ya está abierto. Ciérralo y abre LetsSing.bat otra vez para actualizar.'; exit 1
  }
  if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
  [void](New-Item -ItemType Directory $tmp)
  $zip = Join-Path $tmp $zipName
  Write-Host "Bajando la versión $new ($([math]::Round($a.size / 1MB)) MB)..."
  if (Get-Command curl.exe -ErrorAction SilentlyContinue) { curl.exe -fL -# --connect-timeout 10 -o $zip $a.browser_download_url }
  else { Invoke-WebRequest -UseBasicParsing -Uri $a.browser_download_url -OutFile $zip }
  if (-not (Test-Path $zip) -or (Get-FileHash $zip -Algorithm SHA256).Hash -ne $sha) {
    Tell 'La descarga no llegó completa. Se abre la versión que ya tienes; se volverá a ofrecer la próxima vez.'; exit 1
  }
  Write-Host 'Instalando...'
  Expand-Archive $zip (Join-Path $tmp 'x')
  $src = Join-Path (Join-Path $tmp 'x') 'LetsSing-PC'
  if (-not (Test-Path (Join-Path $src 'lichii.exe'))) { throw 'el zip no trae lichii.exe' }
  # update.txt al final: si algo corta la copia, la próxima vez se ofrece otra vez
  $done = Join-Path $src 'update.txt'
  $keep = Join-Path $tmp 'update.txt'
  if (Test-Path $done) { Move-Item $done $keep }
  Get-ChildItem $src -Force | Copy-Item -Destination $dir -Recurse -Force
  if (Test-Path $keep) { Copy-Item $keep $conf -Force } else { Set-Content $conf "repo=$($c.repo)", "version=$new" }
  if (Test-Path $later) { Remove-Item $later }
  exit 10
} catch {
  Tell "No se pudo actualizar: $($_.Exception.Message)`nVuelve a abrir LetsSing.bat para intentarlo otra vez."
  exit 1
} finally {
  if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue }
}
