# actualizar_oculto.ps1 - corre la actualizacion sin mostrar ninguna ventana.
#
# Windows no deja ocultar la consola de un .bat lanzado por el Programador de
# tareas en la sesion del usuario: -WindowStyle Hidden no alcanza, porque
# cmd.exe es una aplicacion de consola y el sistema le crea la ventana igual.
#
# La unica forma confiable es arrancarlo con la ventana oculta desde un proceso
# que ya NO es de consola. Este script lo hace con ProcessStartInfo.WindowStyle
# -WindowStyle Hidden + CreateNoWindow, y espera a que termine para que el
# Programador vea la duracion real.
#
# Uso:  powershell -NoProfile -WindowStyle Hidden -File scripts\actualizar_oculto.ps1

$ErrorActionPreference = "Continue"

$APP = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$bat = Join-Path $APP "actualizar.bat"

if (-not (Test-Path $bat)) {
    $log = Join-Path $APP "logs\actualizacion.log"
    "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] [ERROR] No encuentro $bat" |
        Out-File -FilePath $log -Append -Encoding UTF8
    exit 1
}

$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = "$env:ComSpec"
$psi.Arguments = "/c `"$bat`""
$psi.WorkingDirectory = $APP
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
$psi.WindowStyle = [System.Diagnostics.ProcessWindowStyle]::Hidden

try {
    $p = [System.Diagnostics.Process]::Start($psi)
    $p.WaitForExit()
    exit $p.ExitCode
} catch {
    $log = Join-Path $APP "logs\actualizacion.log"
    "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] [ERROR] No pude lanzar actualizar.bat: $_" |
        Out-File -FilePath $log -Append -Encoding UTF8
    exit 1
}
