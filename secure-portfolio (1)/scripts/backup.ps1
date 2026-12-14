# Backs up PostgreSQL (custom-format dump) and the uploads volume into .\backups
# Docker volumes are NOT backups: copy the files in .\backups to another drive regularly.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force "backups" | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"

docker compose exec -T db sh -c "pg_dump -U portfolio -d portfolio -Fc -f /tmp/backup.dump"
if ($LASTEXITCODE -ne 0) { throw "pg_dump failed. Is the stack running? (docker compose up -d)" }
docker compose cp db:/tmp/backup.dump "backups/db-$stamp.dump"
if ($LASTEXITCODE -ne 0) { throw "Copying the dump out of the container failed." }
docker compose exec -T db rm -f /tmp/backup.dump

docker run --rm -v portfolio_uploads:/data:ro -v "${PWD}/backups:/backup" alpine:3.20 tar czf "/backup/uploads-$stamp.tgz" -C /data .
if ($LASTEXITCODE -ne 0) { throw "Uploads backup failed." }

Write-Host "Backup written:" -ForegroundColor Green
Get-ChildItem backups | Where-Object { $_.Name -like "*$stamp*" } | Format-Table Name, Length
