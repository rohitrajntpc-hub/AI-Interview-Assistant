param(
    [Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Label
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\env-dev.ps1"
$root = Split-Path -Parent $PSScriptRoot
$stash = Join-Path $root ("work\rebuild-" + $Label + "-" + [Guid]::NewGuid().ToString('N'))
$targets = [ordered]@{ '.venv' = 'backend\.venv'; 'node_modules' = 'frontend\node_modules'; 'dist' = 'frontend\dist' }
New-Item -ItemType Directory -Force $stash | Out-Null
foreach ($name in $targets.Keys) {
    $expected = Join-Path $root $targets[$name]
    if (-not (Test-Path -LiteralPath $expected)) { continue }
    $path = (Resolve-Path -LiteralPath $expected).Path
    if ($path -ne $expected -or (Get-Item -LiteralPath $path -Force).Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) {
        throw "Unexpected rebuild target: $path"
    }
    Move-Item -LiteralPath $path -Destination (Join-Path $stash $name)
}
Write-Host "Previous generated directories are recoverable on D: at $stash"
& "$PSScriptRoot\setup-dev.ps1" -InstallBrowsers
$verifiedStash = (Resolve-Path -LiteralPath $stash).Path
$expectedParent = Join-Path $root 'work'
if ((Split-Path -Parent $verifiedStash) -eq $expectedParent -and $verifiedStash -eq $stash) {
    Remove-Item -LiteralPath $verifiedStash -Recurse -Force
}
Write-Host 'Clean rebuild completed on D:.'
