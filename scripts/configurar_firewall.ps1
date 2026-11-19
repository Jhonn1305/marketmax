# configurar_firewall.ps1 - abre los puertos de MarketMax en la red local
# Necesita administrador. Se usa así:
#   powershell -ExecutionPolicy Bypass -File scripts\configurar_firewall.ps1

$ErrorActionPreference = "Stop"

$admin = ([Security.Principal.WindowsPrincipal] `
    [Security.Principal.WindowsIdentity]::GetCurrent()
).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $admin) {
    Write-Host "Pidiendo permisos de administrador..."
    Start-Process powershell -Verb RunAs -ArgumentList @(
        "-NoProfile", "-ExecutionPolicy", "Bypass",
        "-File", "`"$PSCommandPath`""
    )
    exit 0
}

Write-Host "MarketMax - reglas de firewall"
Write-Host ""

# Solo red local. Desde internet sigue cerrado: se usa el tunel.
$reglas = @(
    @{ Nombre = "MarketMax Servidor 3000"; Puerto = 3000 },
    @{ Nombre = "MarketMax Guardian 8765"; Puerto = 8765 }
)

foreach ($r in $reglas) {
    Get-NetFirewallRule -DisplayName $r.Nombre -ErrorAction SilentlyContinue |
        Remove-NetFirewallRule -ErrorAction SilentlyContinue

    New-NetFirewallRule `
        -DisplayName $r.Nombre `
        -Direction Inbound `
        -Protocol TCP `
        -LocalPort $r.Puerto `
        -Action Allow `
        -Profile Private, Domain `
        -Description "MarketMax - acceso desde la red local" | Out-Null

    Write-Host "[OK] Puerto $($r.Puerto) abierto (solo red privada)"
}

Write-Host ""
Write-Host "Listo. Desde internet no se abre nada: usa el tunel."
