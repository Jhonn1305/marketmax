# asegurar_guardian.ps1 - levanta el guardián solo si NO está escuchando.
# Lo llama la tarea "MarketMax - Asegurar guardian" cada 10 minutos.
#
# Por qué existe: Windows mata los procesos sin ventana al suspender la PC
# (0xC000013A). El guardián moría y nadie podía pedir el túnel hasta el
# próximo inicio de sesión. Con --para-siempre el supervisor lo revive, pero
# si el supervisor también muere no había quien lo levantara.

$ErrorActionPreference = "SilentlyContinue"

$APP    = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$script = Join-Path $APP "scripts\encender.py"
$log    = Join-Path $APP "logs\asegurar_guardian.log"
$python = "D:\Python\python.exe"
if (-not (Test-Path $python)) {
    $python = (Get-Command python -ErrorAction SilentlyContinue).Source
}

function Escribir($msg) {
    $linea = "[{0:yyyy-MM-dd HH:mm:ss}] {1}" -f (Get-Date), $msg
    Add-Content -Path $log -Value $linea -Encoding UTF8
}

function GuardianEscucha {
    # netstat y no Get-NetTCPConnection: este ultimo devuelve $null cuando no
    # hay nada y rompe el .Count en algunas versiones de PowerShell.
    return (netstat -ano | Select-String ":8765\s.*LISTENING") -ne $null
}

# ¿Ya está escuchando? Entonces no hacemos nada.
if (GuardianEscucha) { exit 0 }

if (-not (Test-Path $script)) { Escribir "[ERROR] no existe $script"; exit 1 }
if (-not $python)            { Escribir "[ERROR] no encuentro python"; exit 1 }

# Matar restos que no estén escuchando (procesos zombis de encender.py).
Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.CommandLine -match 'encender\.py' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

Start-Process -FilePath $python -ArgumentList "`"$script`"","--para-siempre" `
    -WindowStyle Hidden -WorkingDirectory $APP -ErrorAction SilentlyContinue

# Python tarda en arrancar (imports + abrir el puerto). Con 3s daba falso
# negativo: el guardian quedaba arriba pero el log decia que habia fallado.
$ok = $false
for ($i = 0; $i -lt 8; $i++) {
    Start-Sleep -Seconds 2
    if (GuardianEscucha) { $ok = $true; break }
}
if ($ok) { Escribir "[OK] guardian levantado por la tarea de refuerzo" }
else     { Escribir "[AVISO] no pude levantar el guardian" }
