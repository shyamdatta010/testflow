# Guided Windows 11 local installer for TestFlow (zero paid cloud services required)
param(
    [switch]$SkipFrontendBuild,
    [switch]$InstallPlaywright,
    [switch]$SeedSqliteDemo
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "=== TestFlow Windows 11 Installer ===" -ForegroundColor Cyan

# 1. Verify required local tools
foreach ($tool in @("node", "npm", "python", "uv")) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        Write-Error "Required tool '$tool' is not installed or not on PATH. Install it and retry."
        exit 1
    }
}
Write-Host "[OK] node, npm, python, uv detected." -ForegroundColor Green

# 2. Ensure .env exists (generates a strong random SECRET_KEY without printing it)
$EnvFile = Join-Path $Root ".env"
if (-not (Test-Path $EnvFile)) {
    Copy-Item (Join-Path $Root ".env.example") $EnvFile
    $RandomKey = (& python -c "import secrets; print(secrets.token_urlsafe(48))").Trim()
    $Content = Get-Content $EnvFile -Raw
    $Content = $Content -replace "SECRET_KEY=replace-with-a-cryptographically-secure-random-string", "SECRET_KEY=$RandomKey"
    Set-Content -Path $EnvFile -Value $Content -Encoding UTF8 -NoNewline
    Write-Host "[OK] Created .env from .env.example with a newly generated SECRET_KEY." -ForegroundColor Green
} else {
    Write-Host "[OK] Existing .env preserved." -ForegroundColor Green
}

# 3. Install backend Python dependencies via uv
Write-Host "Installing backend dependencies (uv sync)..." -ForegroundColor Cyan
Push-Location (Join-Path $Root "backend")
& uv sync
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }

if ($InstallPlaywright) {
    Write-Host "Installing Playwright browsers..." -ForegroundColor Cyan
    & uv run playwright install chromium firefox webkit
    if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
}

if ($SeedSqliteDemo) {
    Write-Host "Preparing zero-Docker SQLite demo database (storage/testflow_demo.db)..." -ForegroundColor Cyan
    New-Item -ItemType Directory -Force -Path "storage" | Out-Null
    $env:DATABASE_URL = "sqlite+aiosqlite:///./storage/testflow_demo.db"
    & uv run alembic upgrade head
    if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
    & uv run python scripts/seed_demo.py
    if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
}
Pop-Location

# 4. Install frontend dependencies & build production bundle
Write-Host "Installing frontend dependencies..." -ForegroundColor Cyan
Push-Location (Join-Path $Root "frontend")
if (Test-Path "package-lock.json") {
    & npm ci
} else {
    & npm install
}
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }

if (-not $SkipFrontendBuild) {
    Write-Host "Building frontend production bundle (dist/)..." -ForegroundColor Cyan
    & npm run build
    if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
}
Pop-Location

Write-Host ""
Write-Host "=== TestFlow installation complete! ===" -ForegroundColor Green
Write-Host "Zero-Docker demo:  .\scripts\start-demo.ps1" -ForegroundColor Green
Write-Host "Dev servers:       .\scripts\start-dev.ps1" -ForegroundColor Green
Write-Host "Docker prod stack: .\scripts\start-prod-local.ps1" -ForegroundColor Green

