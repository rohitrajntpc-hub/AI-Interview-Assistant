param(
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Label = 'latest', [switch]$SelfTest,
    [datetimeoffset]$Since = [datetimeoffset]::Now
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\env-dev.ps1"
$env:PYTHONIOENCODING = 'utf-8'
$root = Split-Path -Parent $PSScriptRoot
$logs = Join-Path $root ("data\logs\" + $(if ($SelfTest) { "selftest" } else { "audit" }) + "\" + $Label)
New-Item -ItemType Directory -Force $logs | Out-Null
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'
$results = [ordered]@{}

function Invoke-Audit {
    param([string]$Name, [string]$Program, [string[]]$Arguments)
    Write-Host "Running $Name"
    $savedPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $Program @Arguments 2>&1 | Out-File -LiteralPath (Join-Path $logs "$Name.txt") -Encoding utf8
        $results[$Name] = $LASTEXITCODE
    } finally { $ErrorActionPreference = $savedPreference }
    Write-Host "$Name exit $($results[$Name])"
}

Push-Location (Join-Path $root 'backend')
try {
    $env:INTERVIEW_TEST_POSTGRES = '1'
    Invoke-Audit 'pytest' $python @('-m','pytest','-q','--cov=app.services','--cov-report=term-missing','--cov-fail-under=90')
    if ($SelfTest) {
        Invoke-Audit 'http-smoke' $python @('-m','checks.http_smoke',(Join-Path $logs 'http-server.txt'))
    }
    Invoke-Audit 'ruff' $python @('-m','ruff','check','.')
    Invoke-Audit 'mypy' $python @('-m','mypy','--cache-dir','D:\dev-cache\mypy','--explicit-package-bases','--check-untyped-defs','--ignore-missing-imports','app')
    Invoke-Audit 'alembic' $python @('-m','alembic','check')
    Invoke-Audit 'pip-audit' $python @('-m','pip_audit','--local','--progress-spinner','off','--cache-dir','D:\dev-cache\pip-audit')
} finally { Pop-Location }

Push-Location (Join-Path $root 'frontend')
try {
    Invoke-Audit 'tsc' 'npx.cmd' @('--no-install','tsc','--noEmit')
    Invoke-Audit 'eslint' 'npx.cmd' @('--no-install','eslint','.')
    Invoke-Audit 'vitest' 'npm.cmd' @('test')
    Invoke-Audit 'build' 'npm.cmd' @('run','build')
    Invoke-Audit 'playwright' 'npm.cmd' @('run','e2e')
    if ($SelfTest -and (Test-Path -LiteralPath 'test-results')) {
        Copy-Item -LiteralPath 'test-results' -Destination (Join-Path $logs 'browser-artifacts') -Recurse -Force
    }
    Invoke-Audit 'npm-audit' 'npm.cmd' @('audit')
} finally { Pop-Location }

if ($SelfTest) {
    & "$PSScriptRoot\check-c-drive.ps1" -Since $Since |
        Format-List | Out-File -LiteralPath (Join-Path $logs 'c-drive.txt') -Encoding utf8
}
$results | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $logs 'results.json') -Encoding utf8
if (@($results.Values | Where-Object { $_ -ne 0 }).Count) { exit 1 }
