param(
    [Parameter(Mandatory = $true)]
    [string]$BackupPath,
    [string]$TargetDatabase
)

$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$dockerExe = (Get-Command docker -ErrorAction SilentlyContinue).Source
if (-not $dockerExe) {
    $dockerExe = Join-Path $env:LOCALAPPDATA "Programs\DockerDesktop\resources\bin\docker.exe"
}
if (-not (Test-Path -LiteralPath $dockerExe)) {
    throw "Docker CLI not found. Install Docker Desktop or add docker.exe to PATH."
}
if (-not (Test-Path -LiteralPath $BackupPath -PathType Leaf)) {
    throw "Backup file not found: $BackupPath"
}

if (-not $TargetDatabase) {
    $TargetDatabase = "pharmatrace_restore_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
}
if ($TargetDatabase -notmatch '^[A-Za-z][A-Za-z0-9_]{0,62}$') {
    throw "Target database name must start with a letter and contain only letters, digits, or underscores."
}

$dockerDir = Split-Path -Parent $dockerExe
$env:PATH = "$dockerDir;$env:PATH"
$resolvedBackup = (Resolve-Path -LiteralPath $BackupPath).Path
$containerDump = "/tmp/pharmatrace-restore-$([guid]::NewGuid().ToString('N')).dump"
$dbContainer = (& $dockerExe compose -f (Join-Path $projectRoot "docker-compose.yml") ps -q db).Trim()
if (-not $dbContainer) {
    throw "PostgreSQL is not running. Start the stack with docker compose up -d first."
}

Push-Location $projectRoot
try {
    & $dockerExe cp $resolvedBackup "${dbContainer}:$containerDump"
    if ($LASTEXITCODE -ne 0) {
        throw "Could not copy the backup into the PostgreSQL container."
    }

    & $dockerExe compose exec -T -e "TARGET_DATABASE=$TargetDatabase" db sh -c 'createdb -U "$POSTGRES_USER" "$TARGET_DATABASE"'
    if ($LASTEXITCODE -ne 0) {
        throw "Could not create the restore database. It may already exist; choose a new TargetDatabase name."
    }

    & $dockerExe compose exec -T -e "TARGET_DATABASE=$TargetDatabase" -e "DUMP_PATH=$containerDump" db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$TARGET_DATABASE" "$DUMP_PATH"'
    if ($LASTEXITCODE -ne 0) {
        throw "pg_restore failed. The new database was left in place for inspection and was not deleted."
    }

    Write-Output "Backup restored to separate database '$TargetDatabase'. The original pharmatrace database was not replaced."
    Write-Output "Open http://localhost:8069/web/login?db=$TargetDatabase to inspect it."
}
finally {
    & $dockerExe compose exec -T db sh -c "rm -f '$containerDump'" 2>$null | Out-Null
    Pop-Location
}
