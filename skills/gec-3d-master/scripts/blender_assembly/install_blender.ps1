# Установка Blender LTS на Windows: скачать MSI, проверить подпись, поставить тихо.
param([string]$Version = "4.5.14", [string]$Series = "Blender4.5")
$ErrorActionPreference = "Stop"
$dir = Join-Path $env:TEMP "blender_dl"; New-Item -ItemType Directory -Force $dir | Out-Null
$msi = Join-Path $dir "blender-$Version-windows-x64.msi"
$url = "https://download.blender.org/release/$Series/blender-$Version-windows-x64.msi"
& curl.exe -L -C - --retry 8 --retry-delay 3 -o $msi $url          # докачка при обрыве
$sig = Get-AuthenticodeSignature $msi
if ($sig.Status -ne "Valid" -or $sig.SignerCertificate.Subject -notmatch "Blender Foundation") { throw "Подпись установщика не подтверждена" }
$p = Start-Process msiexec.exe -ArgumentList "/i `"$msi`" /qn /norestart ALLUSERS=1" -Wait -PassThru
if ($p.ExitCode -ne 0) { throw "msiexec: $($p.ExitCode)" }
Get-ChildItem "C:\Program Files\Blender Foundation\*\blender.exe"
