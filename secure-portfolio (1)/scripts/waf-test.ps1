# Sends harmless, well-known test payloads to YOUR OWN local site and shows how the WAF reacted.
param([int]$Port = 80)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
$base = "http://localhost:$Port"
Write-Host "Normal request:" -ForegroundColor Cyan
curl.exe -s -o NUL -w "  GET /            -> HTTP %{http_code}`n" "$base/"
Write-Host "XSS test payload (expect 200 in DetectionOnly, 403 in On):" -ForegroundColor Cyan
curl.exe -s -o NUL -w "  GET /?q=<script> -> HTTP %{http_code}`n" "$base/?q=%3Cscript%3Ealert(1)%3C/script%3E"
Write-Host "SQL injection test payload:" -ForegroundColor Cyan
curl.exe -s -o NUL -w "  GET /?id=' OR 1  -> HTTP %{http_code}`n" "$base/?id=1%27%20OR%20%271%27%3D%271"
Start-Sleep -Seconds 1
Write-Host "`nWAF log lines from the last minute:" -ForegroundColor Cyan
docker compose logs waf --since 1m 2>&1 | Select-String -Pattern "ModSecurity|Access denied|941|942" | Select-Object -First 12
Write-Host "`nIf nothing matched, check: docker compose logs waf --tail 50  (see waf\README.md)"
