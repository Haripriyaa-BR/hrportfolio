# Restores a backup made by backup.ps1.  This REPLACES current data.
# Example: .\scripts\restore.ps1 -Db backups\db-20260101-120000.dump -Uploads backups\uploads-20260101-120000.tgz
param(
    [Parameter(Mandatory = $true)][string]$Db,
    [string]$Uploads
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path $Db)) { throw "Database backup not found: $Db" }
$answer = Read-Host "This will overwrite the current database (and uploads if given). Type YES to continue"
if ($answer -ne "YES") { Write-Host "Cancelled."; exit 1 }

docker compose stop backend web
docker compose cp $Db db:/tmp/restore.dump
docker compose exec -T db sh -c "pg_restore -U portfolio -d portfolio --clean --if-exists --no-owner /tmp/restore.dump; rm -f /tmp/restore.dump"
if ($LASTEXITCODE -ne 0) { Write-Host "pg_restore reported problems (see above)." -ForegroundColor Yellow }

if ($Uploads) {
    if (-not (Test-Path $Uploads)) { throw "Uploads backup not found: $Uploads" }
    $name = Split-Path $Uploads -Leaf
    docker run --rm -v portfolio_uploads:/data -v "${PWD}/backups:/backup:ro" alpine:3.20 sh -c "rm -rf /data/* /data/.[!.]* 2>/dev/null; tar xzf /backup/$name -C /data && chown -R 10001:10001 /data"
}
docker compose up -d
Write-Host "Restore finished. Open http://localhost and verify your data." -ForegroundColor Green
