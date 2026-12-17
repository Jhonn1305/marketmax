$ErrorActionPreference = "Stop"
if ((Get-Date).Minute -ge 55) {
    Write-Host "[ERROR] Volver a configurar antes del minuto 55: preserve las horas actuales de ejecución."
    exit 1
}
$app = Split-Path -Parent $PSScriptRoot
$script = Join-Path $app "monitor\Ejecutar seguimiento.ps1"
$nombre = "MarketMax - Monitor"
$accion = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`"" `
    -WorkingDirectory $app
$inicio = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$inicio.Delay = "PT2M"
$hora = New-ScheduledTaskTrigger -Once -At (Get-Date).Date.AddMinutes(1) `
    -RepetitionInterval (New-TimeSpan -Hours 1)
$ajustes = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 15)
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $nombre -Action $accion -Trigger @($inicio, $hora) `
    -Settings $ajustes -Principal $principal -Description "Revisa intervalos del monitor y reconstruye el visor local." -Force | Out-Null
Get-ScheduledTask -TaskName $nombre | Select-Object TaskName,State
