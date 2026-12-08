@echo off
"C:\Program Files (x86)\cloudflared\cloudflared.exe" tunnel --url http://127.0.0.1:3000 --no-autoupdate --metrics 127.0.0.1:20241 --logfile "D:\Escritorio\MARKETMAX\logs\cloudflared.log"
