param(
    [string]$Python = '',
    [string]$PostgresBin = 'D:\PostgreSQL\18\bin',
    [switch]$InstallBrowsers,
    [switch]$ExternalPostgres
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\env-dev.ps1"
$root = Split-Path -Parent $PSScriptRoot
if (-not $root.StartsWith('D:\', [StringComparison]::OrdinalIgnoreCase)) { throw 'This checkout must be on D:.' }
function Invoke-Checked($Program, [string[]]$Parameters) {
    & $Program @Parameters
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE." }
}

Push-Location $root
try {
    Invoke-Checked npm.cmd @('config','set','cache','D:\dev-cache\npm')
    Invoke-Checked npm.cmd @('config','set','prefix','D:\dev-tools\npm-global')
    $data = Join-Path $root 'data'
    $logs = Join-Path $data 'logs'
    $pgData = Join-Path $data 'postgres'
    New-Item -ItemType Directory -Force "$data\uploads", "$data\reports", $logs | Out-Null
    if (-not (Test-Path .env)) {
        if ($ExternalPostgres) { throw 'Copy .env.example to .env and configure DATABASE_URL and JWT_SECRET first.' }
        $password = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(24)).ToLowerInvariant()
        $secret = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(48)).ToLowerInvariant()
        $settings = (Get-Content -Raw .env.example).Replace('replace-db-password', $password).Replace(
            'replace-with-a-private-random-secret', $secret
        ).Replace('D:/AI-Interview-Assistant/data', $data.Replace('\', '/'))
        [IO.File]::WriteAllText((Join-Path $root '.env'), $settings + "`nPOSTGRES_PASSWORD=$password`n")
    }

    if (-not $ExternalPostgres) {
        $pgctl = Join-Path $PostgresBin 'pg_ctl.exe'
        if (-not (Test-Path -LiteralPath $pgctl)) { throw 'Provide -PostgresBin or configure -ExternalPostgres.' }
        $password = ((Get-Content .env | Where-Object { $_ -match '^POSTGRES_PASSWORD=' } | Select-Object -First 1) -split '=', 2)[1]
        if (-not $password) { throw 'Set POSTGRES_PASSWORD in .env for local PostgreSQL.' }
        if (-not (Test-Path -LiteralPath "$pgData\PG_VERSION")) {
            $passwordFile = Join-Path $env:TEMP ("interview-pg-" + [Guid]::NewGuid() + '.txt')
            try {
                [IO.File]::WriteAllText($passwordFile, $password)
                Invoke-Checked "$PostgresBin\initdb.exe" @('-D',$pgData,'-U','postgres','-A','scram-sha-256',"--pwfile=$passwordFile",'--encoding=UTF8','--locale=C')
            } finally { Remove-Item -LiteralPath $passwordFile -ErrorAction SilentlyContinue }
        }
        & $pgctl status -D $pgData 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Invoke-Checked $pgctl @('start','-D',$pgData,'-l',"$logs\postgres.log",'-o','-p 55432 -h 127.0.0.1','-w')
        }
        $env:PGPASSWORD = $password
        try {
            $exists = & "$PostgresBin\psql.exe" -X -h 127.0.0.1 -p 55432 -U postgres -d postgres -tA -c "select 1 from pg_database where datname='interview'"
            if ($LASTEXITCODE -ne 0) { throw 'Cannot verify local PostgreSQL credentials.' }
            if ($exists -ne '1') { Invoke-Checked "$PostgresBin\createdb.exe" @('-h','127.0.0.1','-p','55432','-U','postgres','interview') }
        } finally { Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue }
    }

    $venv = Join-Path $root 'backend\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $venv)) {
        if (-not $Python) {
            $portable = 'D:\dev-tools\python311\tools\python.exe'
            $Python = if (Test-Path -LiteralPath $portable) { $portable } else { 'python' }
        }
        Invoke-Checked $Python @('-c','import sys; assert sys.version_info >= (3, 11), sys.version')
        Invoke-Checked $Python @('-m','venv','backend\.venv')
    }
    Invoke-Checked $venv @('-m','pip','install','--upgrade','pip>=26.2,<27','setuptools>=84.1,<85')
    Invoke-Checked $venv @('-m','pip','install','-r','backend\requirements.txt','-r','backend\requirements-dev.txt')
    Push-Location frontend
    try {
        $command = if (Test-Path package-lock.json) { 'ci' } else { 'install' }
        Invoke-Checked npm.cmd @($command)
        if ($InstallBrowsers) { Invoke-Checked npx.cmd @('playwright','install','chromium') }
    } finally { Pop-Location }
    Push-Location backend
    try { Invoke-Checked $venv @('-m','alembic','upgrade','head') } finally { Pop-Location }
} finally { Pop-Location }
