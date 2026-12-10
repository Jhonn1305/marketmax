# Lee el token de GitHub que ya tiene guardado el Git Credential Manager, que es
# el mismo que usa `git push`. Sirve para pegarlo en cron-job.org (utils/CRONJOB.md).
#
# OJO: el token es una contrasena. Este script lo imprime en pantalla; no se
# guarda en ningun archivo y no hay que pegarle capturas al repo.

$entrada = "protocol=https`nhost=github.com`n"
$salida = $entrada | & git credential fill 2>&1

$token = $null
$usuario = $null
foreach ($linea in $salida) {
    if ($linea -match '^password=(.+)$') { $token = $Matches[1] }
    if ($linea -match '^username=(.+)$') { $usuario = $Matches[1] }
}

if (-not $token) {
    Write-Host "No hay credencial guardada para github.com." -ForegroundColor Red
    Write-Host "Hacé un 'git push' primero, o creá un token en:"
    Write-Host "  https://github.com/settings/tokens"
    exit 1
}

Write-Host ""
Write-Host "Usuario: $usuario"
Write-Host "Token:   $token"
Write-Host "Largo:   $($token.Length) caracteres"
Write-Host ""
Write-Host "Para cron-job.org (utils/CRONJOB.md), el header va asi:"
Write-Host "  Authorization: Bearer $token"
Write-Host ""
Write-Host "Comproba que sirva antes de pegarlo:" -ForegroundColor Yellow
Write-Host "  (el siguiente comando tiene que responder 204)"
Write-Host ""
Write-Host 'curl.exe -s -o NUL -w "%{http_code}\n" -X POST `'
Write-Host '  -H "Accept: application/vnd.github+json" `'
Write-Host "  -H `"Authorization: Bearer `$token`" ``"
Write-Host '  -H "Content-Type: application/json" `'
Write-Host '  -H "X-GitHub-Api-Version: 2022-11-28" `'
Write-Host '  -d "{\"ref\":\"master\"}" `'
Write-Host '  https://api.github.com/repos/Jhonn1305/marketmax/actions/workflows/447551753/dispatches'
Write-Host ""
Write-Host "Si responde 403, al token le falta el permiso 'workflow'." -ForegroundColor Yellow
