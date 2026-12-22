# Zero-Docker, zero-cost local demo launcher for TestFlow (Windows 11)
# Uses SQLite (backend/storage/testflow_demo.db) + controlled demo_target + built frontend/dist.
param(
    [switch]$SkipBuild
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"
$DemoDbUrl = "sqlite+aiosqlite:///./storage/testflow_demo.db"

Write-Host "=== TestFlow Zero-Docker Demo Setup ===" -ForegroundColor Cyan

# Ensure backend DB schema & [DEMO] records exist
Push-Location $Backend
New-Item -ItemType Directory -Force -Path "storage" | Out-Null
$env:DATABASE_URL = $DemoDbUrl
Write-Host "Running database migrations on testflow_demo.db..." -ForegroundColor Cyan
& uv run alembic upgrade head
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }

Write-Host "Seeding [DEMO] showcase data (idempotent)..." -ForegroundColor Cyan
& uv run python scripts/seed_demo.py
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
Pop-Location

# Ensure production frontend dist/ exists
if (-not $SkipBuild -or -not (Test-Path (Join-Path $Frontend "dist\index.html"))) {
    Write-Host "Building production frontend (npm run build)..." -ForegroundColor Cyan
    Push-Location $Frontend
    & npm run build
    if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
    Pop-Location
}

Write-Host "Launching demo_target on http://127.0.0.1:8001 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Backend'; uv run uvicorn demo_target.app:demo_app --host 127.0.0.1 --port 8001"

Write-Host "Launching TestFlow backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Backend'; `$env:DATABASE_URL='$DemoDbUrl'; `$env:APP_ENV='development'; `$env:APP_DEBUG='false'; `$env:ALLOW_LOCAL_TARGETS='true'; `$env:LOG_FORMAT='json'; `$env:LOG_FILE='./logs/testflow.log'; uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1"

Write-Host "Launching frontend production preview on http://localhost:5173 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Frontend'; npm run preview -- --port 5173 --strictPort"

Write-Host ""
Write-Host "TestFlow Demo Ready! Open http://localhost:5173" -ForegroundColor Green
Write-Host "Demo Accounts:" -ForegroundColor Green
Write-Host "  Admin:     demo.admin@testflow.local  / DemoAdmin!2026"
Write-Host "  Tester:    demo.tester@testflow.local / DemoTester!2026"
Write-Host "  Developer: demo.dev@testflow.local    / DemoDev!2026"
Write-Host "Stop servers by closing the 3 launched PowerShell windows (Ctrl+C)." -ForegroundColor Yellow

