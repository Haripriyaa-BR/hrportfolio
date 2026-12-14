# Creates .env with strong random secrets (only if .env does not exist yet).
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

function New-Secret([int]$Bytes) {
    $b = New-Object byte[] $Bytes
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
    ($b | ForEach-Object { $_.ToString("x2") }) -join ""
}

if (Test-Path ".env") {
    Write-Host ".env already exists. Leaving it unchanged." -ForegroundColor Yellow
} else {
    $t = Get-Content ".env.example" -Raw
    $t = $t -replace "(?m)^POSTGRES_PASSWORD=.*$", ("POSTGRES_PASSWORD=" + (New-Secret 24))
    $t = $t -replace "(?m)^REDIS_PASSWORD=.*$",    ("REDIS_PASSWORD=" + (New-Secret 24))
    $t = $t -replace "(?m)^SECRET_KEY=.*$",        ("SECRET_KEY=" + (New-Secret 48))
    [System.IO.File]::WriteAllText((Join-Path (Get-Location) ".env"), $t, (New-Object System.Text.UTF8Encoding $false))
    Write-Host "Created .env with new random secrets. Never share or commit this file." -ForegroundColor Green
}

docker version --format "Docker engine {{.Server.Version}}" 2>$null
if ($LASTEXITCODE -ne 0) { Write-Host "Docker Desktop is not running. Start it, then continue." -ForegroundColor Red }
Write-Host "Next: docker compose up --build -d"
