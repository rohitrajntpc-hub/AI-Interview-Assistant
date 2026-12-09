param([Parameter(Mandatory)][ValidateSet('backend','frontend')][string]$Service)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\env-dev.ps1"
$root = Split-Path -Parent $PSScriptRoot
Push-Location (Join-Path $root $Service)
try {
    if ($Service -eq 'backend') {
        & .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
    } else {
        npm.cmd run dev
    }
    if ($LASTEXITCODE -ne 0) { throw "$Service exited with code $LASTEXITCODE." }
} finally { Pop-Location }
