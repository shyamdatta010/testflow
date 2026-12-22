# Creates a timestamped backup of TestFlow database + storage artifacts with SHA-256 manifest
param(
    [ValidateSet("sqlite-demo", "docker-postgres", "postgres")]
    [string]$Mode = "sqlite-demo",
    [string]$OutputDir = "",
    [string]$PgUser = "testflow",
    [string]$PgDatabase = "testflow_db"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
if (-not $OutputDir) {
    $OutputDir = Join-Path $Root "backups\testflow_backup_$Stamp"
}

New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
Write-Host "=== TestFlow Backup ($Mode) -> $OutputDir ===" -ForegroundColor Cyan

switch ($Mode) {
    "sqlite-demo" {
        $DbPath = Join-Path $Root "backend\storage\testflow_demo.db"
        if (-not (Test-Path $DbPath)) {
            Write-Error "SQLite demo DB not found at $DbPath."
            exit 1
        }
        Copy-Item $DbPath (Join-Path $OutputDir "testflow_demo.db") -Force
        Write-Host "[OK] Backed up testflow_demo.db" -ForegroundColor Green
    }
    "docker-postgres" {
        if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
            Write-Error "Docker is not installed or not on PATH."
            exit 1
        }
        $DumpPath = Join-Path $OutputDir "database.dump"
        & docker exec testflow-db pg_dump -U $PgUser -d $PgDatabase -Fc -f /tmp/testflow.dump
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        & docker cp testflow-db:/tmp/testflow.dump $DumpPath
        & docker exec testflow-db rm -f /tmp/testflow.dump
        Write-Host "[OK] Backed up PostgreSQL container database -> database.dump" -ForegroundColor Green
    }
    "postgres" {
        if (-not (Get-Command pg_dump -ErrorAction SilentlyContinue)) {
            Write-Error "pg_dump is not installed or not on PATH."
            exit 1
        }
        $DumpPath = Join-Path $OutputDir "database.dump"
        & pg_dump -U $PgUser -d $PgDatabase -Fc -f $DumpPath
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        Write-Host "[OK] Backed up native PostgreSQL database -> database.dump" -ForegroundColor Green
    }
}

# Backup uploaded screenshots/artifacts (exclude demo sqlite copy inside storage)
$StorageSrc = Join-Path $Root "backend\storage"
if (Test-Path $StorageSrc) {
    $ArtifactDest = Join-Path $OutputDir "storage"
    New-Item -ItemType Directory -Force -Path $ArtifactDest | Out-Null
    Get-ChildItem -Path $StorageSrc -Exclude "*.db", "*.db-wal", "*.db-shm" | ForEach-Object {
        Copy-Item $_.FullName $ArtifactDest -Recurse -Force
    }
    Write-Host "[OK] Backed up backend/storage artifacts" -ForegroundColor Green
}

# Write SHA-256 checksum manifest
$Manifest = Join-Path $OutputDir "checksums.sha256"
Get-ChildItem -Path $OutputDir -Recurse -File | Where-Object { $_.Name -ne "checksums.sha256" } | ForEach-Object {
    $Hash = (Get-FileHash -Path $_.FullName -Algorithm SHA256).Hash
    $Rel = $_.FullName.Substring($OutputDir.Length).TrimStart("\", "/")
    "$Hash  $Rel"
} | Set-Content -Path $Manifest -Encoding UTF8

Write-Host "[OK] Wrote SHA-256 manifest: $Manifest" -ForegroundColor Green

