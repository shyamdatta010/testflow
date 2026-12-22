# Checks Windows 11 development prerequisites for TestFlow
Write-Host "=== TestFlow Environment Check (Windows 11) ===" -ForegroundColor Cyan

$tools = @("git", "node", "npm", "python", "uv", "psql", "pg_isready", "docker")
foreach ($tool in $tools) {
    $cmd = Get-Command $tool -ErrorAction SilentlyContinue
    if ($cmd) {
        $ver = switch ($tool) {
            "git"        { & git --version }
            "node"       { & node -v }
            "npm"        { & npm -v }
            "python"     { & python --version }
            "uv"         { & uv --version }
            "psql"       { & psql --version }
            "pg_isready" { & pg_isready --version }
            "docker"     { & docker --version }
        }
        Write-Host "[OK]      $tool -> $ver" -ForegroundColor Green
    } else {
        Write-Host "[MISSING] $tool" -ForegroundColor Yellow
    }
}

