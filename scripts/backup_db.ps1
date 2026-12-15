param(
    [string]$DatabaseName = "pharmatrace"
)

$ErrorActionPreference = "Stop"
if ($DatabaseName -notmatch '^[A-Za-z][A-Za-z0-9_]{0,62}$') {
    throw "DatabaseName must start with a letter and contain only letters, digits, or underscores."
}

$projectRoot = Split-Path -Parent $PSScriptRoot
$dockerExe = (Get-Command docker -ErrorAction SilentlyContinue).Source
if (-not $dockerExe) {
    $dockerExe = Join-Path $env:LOCALAPPDATA "Programs\DockerDesktop\resources\bin\docker.exe"
}
if (-not (Test-Path -LiteralPath $dockerExe)) {
    throw "Docker CLI not found. Install Docker Desktop or add docker.exe to PATH."
}

$dockerDir = Split-Path -Parent $dockerExe
$env:PATH = "$dockerDir;$env:PATH"
$backupDir = Join-Path $projectRoot "backups"
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$containerDump = "/tmp/$DatabaseName-$stamp.dump"
$backupPath = Join-Path $backupDir "$DatabaseName-$stamp.dump"
$dbContainer = (& $dockerExe compose -f (Join-Path $projectRoot "docker-compose.yml") ps -q db).Trim()
if (-not $dbContainer) {
    throw "PostgreSQL is not running. Start the stack with docker compose up -d first."
}

Push-Location $projectRoot
try {
    & $dockerExe compose exec -T db sh -c "pg_dump -U `"`$POSTGRES_USER`" -d '$DatabaseName' -Fc -f '$containerDump'"
    if ($LASTEXITCODE -ne 0) {
        throw "pg_dump failed with exit code $LASTEXITCODE."
    }
    & $dockerExe cp "${dbContainer}:$containerDump" $backupPath
    if ($LASTEXITCODE -ne 0) {
        throw "Could not copy the database dump from the PostgreSQL container."
    }
    Write-Output "PharmaTrace backup created: $backupPath"
}
finally {
    & $dockerExe compose exec -T db sh -c "rm -f '$containerDump'" 2>$null | Out-Null
    Pop-Location
}
