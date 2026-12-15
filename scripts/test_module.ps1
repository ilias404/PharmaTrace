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
Push-Location $projectRoot
try {
    $shellCommand = 'odoo --db_host="$HOST" --db_port="$PORT" --db_user="$USER" --db_password="$PASSWORD" --addons-path=/usr/lib/python3/dist-packages/odoo/addons,/mnt/extra-addons --database=' + $DatabaseName + ' --update=pharmatrace --test-enable --test-tags=/pharmatrace --without-demo=true --http-port=8070 --gevent-port=8073 --stop-after-init --log-level=test'
    & $dockerExe compose exec -T odoo sh -c $shellCommand
    if ($LASTEXITCODE -ne 0) {
        throw "PharmaTrace module tests failed with exit code $LASTEXITCODE."
    }
}
finally {
    Pop-Location
}
