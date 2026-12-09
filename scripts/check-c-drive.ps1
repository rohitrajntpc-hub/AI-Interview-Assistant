param(
    [Parameter(Mandatory)][datetimeoffset]$Since,
    [string]$ProfilePath = $env:USERPROFILE
)
$ErrorActionPreference = 'Stop'
$sinceUtc = $Since.UtcDateTime
$dirs = @(
    'AppData\Local\npm-cache',
    'AppData\Roaming\npm-cache',
    'AppData\Roaming\npm',
    'AppData\Local\pip\Cache',
    'AppData\Local\ms-playwright',
    'AppData\Local\pypoetry\Cache',
    '.cache\pip',
    '.cache\huggingface',
    '.cache\ms-playwright'
) | ForEach-Object { Join-Path $ProfilePath $_ }
$dirs += @(
    (Join-Path $env:LOCALAPPDATA 'npm-cache'),
    (Join-Path $env:LOCALAPPDATA 'pip\Cache'),
    (Join-Path $env:LOCALAPPDATA 'ms-playwright'),
    (Join-Path $env:LOCALAPPDATA 'pypoetry\Cache')
)
foreach ($path in ($dirs | Sort-Object -Unique)) {
    if (-not (Test-Path -LiteralPath $path)) {
        [pscustomobject]@{ Check = 'Cache absent'; Path = $path; Utc = $null }
        continue
    }
    $created = @(Get-ChildItem -LiteralPath $path -Recurse -Force -File -ErrorAction SilentlyContinue |
        Where-Object { $_.CreationTimeUtc -ge $sinceUtc -or $_.LastWriteTimeUtc -ge $sinceUtc })
    if ($created.Count -eq 0) { [pscustomobject]@{ Check = 'No recent cache files'; Path = $path; Utc = $null } }
    foreach ($item in $created) {
        [pscustomobject]@{ Check = 'Recent cache file'; Path = $item.FullName; Utc = $item.LastWriteTimeUtc }
    }
}
$tempPaths = @((Join-Path $ProfilePath 'AppData\Local\Temp'), (Join-Path $env:LOCALAPPDATA 'Temp'))
foreach ($path in ($tempPaths | Sort-Object -Unique)) {
    if (-not (Test-Path -LiteralPath $path)) { continue }
    $matches = @(Get-ChildItem -LiteralPath $path -Force -ErrorAction SilentlyContinue |
        Where-Object { $_.CreationTimeUtc -ge $sinceUtc -and $_.Name -match '^(pip|npm|playwright|interview|pw-chromium)[-_.]' })
    if ($matches.Count -eq 0) { [pscustomobject]@{ Check = 'No recent project temp entries'; Path = $path; Utc = $null } }
    foreach ($item in $matches) {
        [pscustomobject]@{ Check = 'Recent tool temp entry'; Path = $item.FullName; Utc = $item.CreationTimeUtc }
    }
}
foreach ($name in @('.npmrc', '.gitconfig')) {
    $path = Join-Path $ProfilePath $name
    if (Test-Path -LiteralPath $path) {
        $item = Get-Item -LiteralPath $path -Force
        $label = if ($item.LastWriteTimeUtc -ge $sinceUtc) { 'Recently changed user config' } else { 'Pre-existing user config' }
        [pscustomobject]@{ Check = $label; Path = $path; Utc = $item.LastWriteTimeUtc }
    }
}
