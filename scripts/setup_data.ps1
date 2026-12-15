$ErrorActionPreference = "Stop"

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
    python -c "import sys; sys.stdout.buffer.write(open('scripts/setup_data.py', 'rb').read())" |
        & $dockerExe compose exec -T odoo sh -c 'odoo shell --db_host="$HOST" --db_port="$PORT" --db_user="$USER" --db_password="$PASSWORD" --addons-path=/usr/lib/python3/dist-packages/odoo/addons,/mnt/extra-addons --database=pharmatrace --no-http --log-level=warn'
    if ($LASTEXITCODE -ne 0) {
        throw "PharmaTrace demo setup failed with exit code $LASTEXITCODE."
    }
}
finally {
    Pop-Location
}
