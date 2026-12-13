# BetterInstincts Windows operator-invoked lot-file intake.
# No installation into EA folders, no background process, no credential handling.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Source,
    [ValidateSet('inspect','stage')][string]$Action = 'inspect',
    [string]$Profile = 'default',
    [switch]$Apply,
    [string]$PythonLauncher = 'py'
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Source)) {
    throw 'Input file or directory does not exist.'
}
if ($Action -eq 'inspect' -and $Apply) {
    throw 'Apply is only supported with -Action stage.'
}
$repoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$fullSource = (Resolve-Path -LiteralPath $Source).ProviderPath
$argsList = @('-3','-m','scripts.lot_content',$Action,'--source',$fullSource)
if ($Action -eq 'stage') {
    $argsList += @('--profile',$Profile)
    if ($Apply) { $argsList += '--apply' }
}
Push-Location $repoRoot
try {
    & $PythonLauncher @argsList
    if ($LASTEXITCODE -ne 0) { throw "Lot intake returned a nonzero exit status ($LASTEXITCODE)." }
} finally {
    Pop-Location
}
