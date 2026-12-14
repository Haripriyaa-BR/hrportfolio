# Applies database migrations manually (they also run automatically on `docker compose up`).
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
docker compose run --rm migrate
