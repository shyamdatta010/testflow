# Alembic database migration helper for TestFlow (Windows 11 PowerShell)
param(
    [ValidateSet("upgrade", "current", "history", "downgrade")]
    [string]$Action = "upgrade",
    [string]$Target = "head",
    [switch]$UseSqliteDemo,
    [switch]$ConfirmDowngrade
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Push-Location (Join-Path $Root "backend")

try {
    if ($UseSqliteDemo) {
        New-Item -ItemType Directory -Force -Path "storage" | Out-Null
        $env:DATABASE_URL = "sqlite+aiosqlite:///./storage/testflow_demo.db"
        Write-Host "Target DB: SQLite demo (backend/storage/testflow_demo.db)" -ForegroundColor Cyan
    }

    switch ($Action) {
        "upgrade" {
            Write-Host "Applying Alembic migrations -> $Target" -ForegroundColor Cyan
            & uv run alembic upgrade $Target
        }
        "current" {
            & uv run alembic current
        }
        "history" {
            & uv run alembic history --verbose
        }
        "downgrade" {
            if (-not $ConfirmDowngrade) {
                Write-Error "Downgrade is destructive. Re-run with -ConfirmDowngrade to proceed."
                exit 1
            }
            $DownTarget = if ($Target -eq "head") { "-1" } else { $Target }
            Write-Host "Rolling back migration -> $DownTarget" -ForegroundColor Yellow
            & uv run alembic downgrade $DownTarget
        }
    }
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
}

