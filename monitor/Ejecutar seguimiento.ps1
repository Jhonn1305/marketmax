param([switch]$TerminarTemporal)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$raiz = Split-Path -Parent $PSScriptRoot
$log = Join-Path $PSScriptRoot ("seguimiento-{0:yyyy-MM-dd}.log" -f (Get-Date))
if ($TerminarTemporal) {
    $temporal = Get-CimInstance Win32_Process -Filter "ProcessId = 10116"
    if ($temporal -and $temporal.CommandLine -eq '"D:\Python\python.exe" -X utf8 monitor.py --duracion=2h') {
        Stop-Process -Id 10116
    }
}
& "D:\Python\python.exe" -X utf8 (Join-Path $PSScriptRoot "monitor.py") --una-pasada 2>&1 |
    Out-File -Encoding utf8 -FilePath $log -Append
$fallo = $LASTEXITCODE
& "D:\Python\python.exe" -X utf8 (Join-Path $PSScriptRoot "ver.py") --html 2>&1 |
    Out-File -Encoding utf8 -FilePath $log -Append
if ($fallo -ne 0) { exit $fallo }
exit $LASTEXITCODE
