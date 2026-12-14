# Runs every automated check: config validation, unit/security tests, then tests against the live stack.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

Write-Host "1/4 docker compose config" -ForegroundColor Cyan
docker compose config -q
if ($LASTEXITCODE -ne 0) { throw "Compose file is invalid (did you run scripts\setup.ps1?)" }

Write-Host "2/4 backend unit + security tests (inside Docker)" -ForegroundColor Cyan
docker compose --profile test run --rm --build backend-tests
if ($LASTEXITCODE -ne 0) { throw "Backend tests failed." }

Write-Host "3/4 integration tests against the running stack" -ForegroundColor Cyan
docker compose up --build -d
docker compose restart redis | Out-Null   # reset rate-limit counters so the test starts clean
Start-Sleep -Seconds 5
docker compose --profile test run --rm --build integration
$integration = $LASTEXITCODE

Write-Host "4/4 published ports (only the edge proxy should appear)" -ForegroundColor Cyan
docker compose ps --format "table {{.Service}}\t{{.Status}}\t{{.Ports}}"

if ($integration -ne 0) { throw "Integration tests failed." }
Write-Host "All checks passed." -ForegroundColor Green
