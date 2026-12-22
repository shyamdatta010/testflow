# Restores TestFlow database + storage artifacts from a backup folder after checksum verification
param(
    [Parameter(Mandatory = $true)]
    [string]$BackupDir,
    [ValidateSet("sqlite-demo", "docker-postgres", "postgres")]
    [string]$Mode = "sqlite-demo",
    [string]$PgUser = "testflow",
    [string]$PgDatabase = "testflow_db",
    [switch]$Yes
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

if (-not (Test-Path $BackupDir)) {
    Write-Error "Backup directory not found: $BackupDir"
    exit 1
}

# Verify SHA-256 checksums if manifest exists
$Manifest = Join-Path $BackupDir "checksums.sha256"
if (Test-Path $Manifest) {
    Write-Host "Verifying SHA-256 checksums..." -ForegroundColor Cyan
    foreach ($Line in Get-Content $Manifest) {
        if (-not $Line.Trim()) { continue }
        $Parts = $Line -split "\s{2,}", 2
        $Expected = $Parts[0].Trim()
        $Rel = $Parts[1].Trim()
        $FilePath = Join-Path $BackupDir $Rel
        if (-not (Test-Path $FilePath)) {
            Write-Error "Missing file listed in manifest: $Rel"
            exit 1
        }
        $Actual = (Get-FileHash -Path $FilePath -Algorithm SHA256).Hash
        if ($Actual -ne $Expected) {
            Write-Error "Checksum mismatch for $Rel! Aborting restore."
            exit 1
        }
    }
    Write-Host "[OK] All backup checksums verified." -ForegroundColor Green
}

if (-not $Yes) {
    $Answer = Read-Host "This will overwrite the target '$Mode' database. Type RESTORE to continue"
    if ($Answer -ne "RESTORE") {
        Write-Host "Restore cancelled." -ForegroundColor Yellow
        exit 0
    }
}

switch ($Mode) {
    "sqlite-demo" {
        $Src = Join-Path $BackupDir "testflow_demo.db"
        if (-not (Test-Path $Src)) {
            Write-Error "testflow_demo.db not found in backup directory."
            exit 1
        }
        $DestDir = Join-Path $Root "backend\storage"
        New-Item -ItemType Directory -Force -Path $DestDir | Out-Null
        Copy-Item $Src (Join-Path $DestDir "testflow_demo.db") -Force
        Write-Host "[OK] Restored backend/storage/testflow_demo.db" -ForegroundColor Green
    }
    "docker-postgres" {
        $Dump = Join-Path $BackupDir "database.dump"
        if (-not (Test-Path $Dump)) {
            Write-Error "database.dump not found in backup directory."
            exit 1
        }
        & docker cp $Dump testflow-db:/tmp/restore.dump
        & docker exec testflow-db pg_restore -U $PgUser -d $PgDatabase --clean --if-exists /tmp/restore.dump
        $Rc = $LASTEXITCODE
        & docker exec testflow-db rm -f /tmp/restore.dump
        if ($Rc -ne 0) { exit $Rc }
        Write-Host "[OK] Restored PostgreSQL Docker database." -ForegroundColor Green
    }
    "postgres" {
        $Dump = Join-Path $BackupDir "database.dump"
        if (-not (Test-Path $Dump)) {
            Write-Error "database.dump not found in backup directory."
            exit 1
        }
        & pg_restore -U $PgUser -d $PgDatabase --clean --if-exists $Dump
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        Write-Host "[OK] Restored native PostgreSQL database." -ForegroundColor Green
    }
}

$ArtifactSrc = Join-Path $BackupDir "storage"
if (Test-Path $ArtifactSrc) {
    $ArtifactDest = Join-Path $Root "backend\storage"
    New-Item -ItemType Directory -Force -Path $ArtifactDest | Out-Null
    Copy-Item (Join-Path $ArtifactSrc "*") $ArtifactDest -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "[OK] Restored artifact storage files." -ForegroundColor Green
}

Write-Host "=== Restore complete ===" -ForegroundColor Green

