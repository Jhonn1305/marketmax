# configurar_guardian.ps1 - instala el guardián que despierta la PC
# Se usa así:  powershell -ExecutionPolicy Bypass -File scripts\configurar_guardian.ps1

$ErrorActionPreference = "Stop"

$APP    = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$script = Join-Path $APP "scripts\encender.py"
$nombre = "MarketMax - Guardian"
$python = "D:\Python\python.exe"

Write-Host "Tarea:   $nombre"
Write-Host "Script:  $script"
Write-Host "Python:  $python"
Write-Host ""

if (-not (Test-Path $script)) { Write-Host "[ERROR] No existe $script"; exit 1 }
if (-not (Test-Path $python)) {
    $python = (Get-Command python -ErrorAction SilentlyContinue).Source
    if (-not $python) { Write-Host "[ERROR] No encuentro Python"; exit 1 }
    Write-Host "[AVISO] Uso Python de: $python"
}

Unregister-ScheduledTask -TaskName $nombre -Confirm:$false -ErrorAction SilentlyContinue

# Sin --para-siempre: un solo proceso. El supervisor se saco porque abria una
# ventana de consola y, si moria, dejaba al guardian huerfano y sin vigilancia.
$accion = New-ScheduledTaskAction -Execute $python -Argument "`"$script`"" -WorkingDirectory $APP

# Arranca al iniciar sesion. (Un disparador "al arrancar Windows" necesita
# permisos de administrador; con inicio de sesion alcanza: la PC siempre
# arranca en la sesion de Juan.)
$disparador = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$disparador.Delay = "PT15S"

# WakeToRun + StartWhenAvailable: si la PC se despierta sola (por red o por la
# tarea de las 08:00), el guardian tiene que estar. Sin esto, un inicio de
# sesion perdido dejaba la PC sin guardian hasta que Juan cerrara sesion.
$ajustes = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Days 0) `
    -MultipleInstances IgnoreNew `
    -StartWhenAvailable

$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" `
    -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $nombre `
    -Action $accion -Trigger $disparador -Settings $ajustes -Principal $principal `
    -Description "Escucha peticiones de encendido en el puerto 8765" -Force | Out-Null

Write-Host "[OK] Guardián instalado."

# Arrancarlo ya mismo sin esperar un reinicio
Start-ScheduledTask -TaskName $nombre
Start-Sleep -Seconds 3

$puerto = netstat -ano | Select-String ":8765 .*LISTENING"
if ($puerto) {
    Write-Host "[OK] Escuchando en el puerto 8765."
} else {
    Write-Host "[AVISO] No se detecta el puerto 8765 todavía. Revisar en unos segundos."
}
