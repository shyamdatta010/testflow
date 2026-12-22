# Starts TestFlow local development services (Windows 11 PowerShell)
param(
    [switch]$WithDockerDb
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

if ($WithDockerDb) {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        Write-Error "Docker is not installed or not on PATH."
        exit 1
    }
    Write-Host "Starting PostgreSQL via Docker Compose..." -ForegroundColor Cyan
    Push-Location $Root
    docker compose up -d db
    Pop-Location
}

Write-Host "Launching FastAPI backend on http://localhost:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root\backend'; uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"

Write-Host "Launching Vite frontend on http://localhost:5173 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root\frontend'; npm run dev"

Write-Host "TestFlow services started in separate PowerShell windows." -ForegroundColor Green
Write-Host "Frontend: http://localhost:5173 | Backend Docs: http://localhost:8000/docs" -ForegroundColor Green

