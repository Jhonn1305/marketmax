# configurar_sincronizar.ps1 - tarea que baja los datos del dia a la base de la PC
# Se usa asi:  powershell -ExecutionPolicy Bypass -File scripts\configurar_sincronizar.ps1
#
# POR QUE (seccion 77): la actualizacion diaria la hace GitHub Actions desde el
# 10/12; la base de la PC (db/marketmax.db) queda en la fecha de la ultima
# corrida local. Esta tarea corre al iniciar sesion y, si el Release del dia
# es mas nuevo, lo baja y actualiza la base (utils\sincronizar_local.py).
# NO toca usuarios/favoritos.

$ErrorActionPreference = "Stop"

$APP    = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$script = Join-Path $APP "utils\sincronizar_local.py"
$nombre = "MarketMax - Sincronizar"
$python = "D:\Python\python.exe"

Write-Host "Tarea:   $nombre"
Write-Host "Script:  $script"
Write-Host ""

if (-not (Test-Path $script)) { Write-Host "[ERROR] No existe $script"; exit 1 }
if (-not (Test-Path $python)) {
    $python = (Get-Command python -ErrorAction SilentlyContinue).Source
    if (-not $python) { Write-Host "[ERROR] No encuentro Python"; exit 1 }
    Write-Host "[AVISO] Uso Python de: $python"
}

Unregister-ScheduledTask -TaskName $nombre -Confirm:$false -ErrorAction SilentlyContinue

# Al iniciar sesion, 60 s despues (que la red ya este lista).
$accion = New-ScheduledTaskAction -Execute $python `
    -Argument "-X utf8 `"$script`"" -WorkingDirectory $APP

$disparador = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$disparador.Delay = "PT1M"

$ajustes = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 30) `
    -MultipleInstances IgnoreNew `
    -StartWhenAvailable

$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" `
    -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $nombre `
    -Action $accion -Trigger $disparador -Settings $ajustes -Principal $principal `
    -Description "Baja los datos del dia (Release) a la base local de la PC" -Force | Out-Null

Write-Host "[OK] Tarea '$nombre' instalada (al iniciar sesion)."
Write-Host "    Para correrla ahora:  Start-ScheduledTask -TaskName '$nombre'"
