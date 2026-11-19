# configurar_tarea.ps1 - crea y configura la tarea diaria de MarketMax
# Se usa así:  powershell -ExecutionPolicy Bypass -File scripts\configurar_tarea.ps1

$ErrorActionPreference = "Stop"

$APP    = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$script = Join-Path $APP "actualizar.bat"
$nombre = "MarketMax - Actualizar"

Write-Host "Tarea:      $nombre"
Write-Host "Script:     $script"
Write-Host "Horario:    todos los dias 08:00"
Write-Host ""

if (-not (Test-Path $script)) {
    Write-Host "[ERROR] No existe $script"
    exit 1
}

# 1. Borrar la tarea anterior si existe
Unregister-ScheduledTask -TaskName $nombre -Confirm:$false -ErrorAction SilentlyContinue

# 2. Accion: ejecutar el .bat
$accion = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$script`"" -WorkingDirectory $APP

# 3. Disparador: todos los dias a las 08:00
$disparador = New-ScheduledTaskTrigger -Daily -At "08:00"

# 4. Configuracion: despertar la PC, no cortar por bateria, correr si se salteo
$ajustes = New-ScheduledTaskSettingsSet `
    -WakeToRun `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 3) `
    -MultipleInstances IgnoreNew

# 5. Principal: usuario actual, nivel normal (no hace falta admin)
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive

Register-ScheduledTask -TaskName $nombre `
    -Action $accion -Trigger $disparador -Settings $ajustes -Principal $principal `
    -Description "Actualiza precios de MarketMax y los respalda en GitHub" -Force | Out-Null

Write-Host "[OK] Tarea creada."
Write-Host ""

$t = Get-ScheduledTask -TaskName $nombre
$i = Get-ScheduledTaskInfo -TaskName $nombre
Write-Host "Despertar PC:      $($t.Settings.WakeToRun)"
Write-Host "Corre con bateria: $(-not $t.Settings.DisallowStartIfOnBatteries)"
Write-Host "Si se salteo:      $($t.Settings.StartWhenAvailable)"
Write-Host "Proxima ejecucion: $($i.NextRunTime)"
