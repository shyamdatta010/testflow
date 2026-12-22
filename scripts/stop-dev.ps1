# Stops TestFlow Docker services (close dev PowerShell windows with Ctrl+C for local processes)
param(
    [switch]$RemoveContainers
)

$Root = Split-Path -Parent $PSScriptRoot

if (Get-Command docker -ErrorAction SilentlyContinue) {
    Push-Location $Root
    if ($RemoveContainers) {
        Write-Host "Stopping and removing TestFlow Docker containers (volumes preserved)..." -ForegroundColor Cyan
        docker compose --profile full down
    } else {
        Write-Host "Stopping TestFlow Docker containers..." -ForegroundColor Cyan
        docker compose --profile full stop
    }
    Pop-Location
} else {
    Write-Host "Docker not found; press Ctrl+C in the backend and frontend PowerShell windows to stop them." -ForegroundColor Yellow
}

