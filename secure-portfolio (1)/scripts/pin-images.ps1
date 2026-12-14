# Pulls every image the stack uses, proves they exist for your CPU, and prints digests you can pin.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
$waf = "owasp/modsecurity-crs:nginx"
if (Test-Path ".env") {
    $line = Select-String -Path ".env" -Pattern "^WAF_IMAGE=(.+)$" | Select-Object -First 1
    if ($line) { $waf = $line.Matches[0].Groups[1].Value }
}
$images = @($waf, "nginxinc/nginx-unprivileged:1.27-alpine", "postgres:16-alpine", "redis:7-alpine", "python:3.12-slim", "node:22-alpine", "alpine:3.20")
foreach ($i in $images) {
    Write-Host "Pulling $i" -ForegroundColor Cyan
    docker pull $i | Out-Null
    if ($LASTEXITCODE -ne 0) { Write-Host "  FAILED: tag does not exist or no access. Pick a tag that does." -ForegroundColor Red; continue }
    $arch = docker image inspect $i --format "{{.Os}}/{{.Architecture}}"
    $dig = docker image inspect $i --format "{{index .RepoDigests 0}}"
    Write-Host "  $arch  $dig"
}
Write-Host "`nTo pin the WAF, put the digest line in .env as WAF_IMAGE=<repo>@sha256:..." -ForegroundColor Yellow
