# revertir_ip.ps1 - Vuelve a DHCP (borra la IP fija de MarketMax).
# Lo llama revertir_ip.bat, que ya se asegura de tener permisos de admin.

$ErrorActionPreference = "SilentlyContinue"
$adaptador = "Ethernet"

Write-Host "Quitando IP fija..." -ForegroundColor Cyan

Remove-NetIPAddress -InterfaceAlias $adaptador -AddressFamily IPv4 -Confirm:$false
Remove-NetRoute -InterfaceAlias $adaptador -AddressFamily IPv4 -Confirm:$false
Set-NetIPInterface -InterfaceAlias $adaptador -AddressFamily IPv4 -Dhcp Enabled

Write-Host "Pidiendo IP al router (DHCP)..." -ForegroundColor Cyan
Start-Sleep -Seconds 2

ipconfig /renew "$adaptador" | Out-Null
Start-Sleep -Seconds 4

$ip = (Get-NetIPAddress -InterfaceAlias $adaptador -AddressFamily IPv4 -ErrorAction SilentlyContinue).IPAddress
$origen = (Get-NetIPAddress -InterfaceAlias $adaptador -AddressFamily IPv4 -ErrorAction SilentlyContinue).PrefixOrigin

Write-Host ""
if ($ip) {
    Write-Host ("IP nueva: {0}   (origen: {1})" -f $ip, $origen) -ForegroundColor Green
} else {
    Write-Host "No pude obtener IP. Revisa el cable o reinicia el equipo." -ForegroundColor Red
}

# Comprobar que sigue habiendo internet
Write-Host ""
$red = Test-Connection -ComputerName "192.168.1.1" -Count 2 -Quiet
if ($red) { Write-Host "Router responde: SI" -ForegroundColor Green }
else      { Write-Host "Router responde: NO" -ForegroundColor Red }

Write-Host ""
