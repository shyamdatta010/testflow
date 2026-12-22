# Starts TestFlow production-like Docker Compose stack locally (Windows 11)
param(
    [switch]$WithDemoTarget,
    [switch]$SeedDemo
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$ProdEnv = Join-Path $Root ".env.production"

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Error "Docker Desktop is not installed or not on PATH. Use .\scripts\start-demo.ps1 for zero-Docker local demo."
    exit 1
}

if (-not (Test-Path $ProdEnv)) {
    Write-Error "Missing .env.production. Copy .env.production.example to .env.production and set strong secrets first."
    exit 1
}

Push-Location $Root
try {
    $Profiles = @("--profile", "full")
    if ($WithDemoTarget) { $Profiles += @("--profile", "demo") }

    Write-Host "Building and starting TestFlow local production stack..." -ForegroundColor Cyan
    & docker compose --env-file $ProdEnv -f docker-compose.yml -f docker-compose.prod.yml @Profiles up -d --build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    if ($SeedDemo) {
        Write-Host "Seeding [DEMO] showcase data inside backend container..." -ForegroundColor Cyan
        & docker exec testflow-backend python scripts/seed_demo.py
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }

    Write-Host "TestFlow running locally at http://localhost:5173 (API proxied at /api/v1)" -ForegroundColor Green
    Write-Host "Check status: docker compose -f docker-compose.yml -f docker-compose.prod.yml ps" -ForegroundColor Green
} finally {
    Pop-Location
}

