# BetterInstincts no-Python emergency OFF. No game, mod or OS process termination.
# Publish the same v1 marker to Windows user scope first, then the checkout.
param([ValidateSet("OPERATOR_REQUEST", "SPAWN_STORM", "AUTOMATION_FAILURE", "PROCESS_INVENTORY_UNTRUSTWORTHY")][string]$Reason = "OPERATOR_REQUEST")
$ErrorActionPreference = "Stop"

function Set-StopMarker([string]$marker, [string]$reason) {
    $directory = Split-Path -Parent $marker
    [void][System.IO.Directory]::CreateDirectory($directory)
    $directoryInfo = Get-Item -LiteralPath $directory -Force
    $parentInfo = Get-Item -LiteralPath (Split-Path -Parent $directory) -Force
    if (($directoryInfo.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0 -or
        ($parentInfo.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw "STOP_DIRECTORY_UNTRUSTWORTHY"
    }
    if (Test-Path -LiteralPath $marker) {
        $info = Get-Item -LiteralPath $marker -Force
        if (($info.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0 -or
            -not ($info -is [System.IO.FileInfo]) -or $info.Length -gt 2048) {
            throw "STOP_MARKER_UNTRUSTWORTHY"
        }
        $existing = Get-Content -LiteralPath $marker -Raw | ConvertFrom-Json
        if ($existing.schema -ne "betterinstincts.activity-stop/v1" -or
            $existing.reason -notin @("OPERATOR_REQUEST","SPAWN_STORM","AUTOMATION_FAILURE","PROCESS_INVENTORY_UNTRUSTWORTHY")) {
            throw "STOP_MARKER_UNTRUSTWORTHY"
        }
        return
    }
    $record = [ordered]@{
        schema = "betterinstincts.activity-stop/v1"
        reason = $reason
        created_at_unix = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
        requested_scope = "ALL_COOPERATING_AUTOMATION"
    }
    $json = (ConvertTo-Json -InputObject $record -Compress -Depth 3) + "`n"
    $bytes = [System.Text.UTF8Encoding]::new($false).GetBytes($json)
    $file = [System.IO.File]::Open($marker, [System.IO.FileMode]::CreateNew,
        [System.IO.FileAccess]::Write, [System.IO.FileShare]::None)
    try {
        $file.Write($bytes, 0, $bytes.Length)
        $file.Flush($true)
    } finally { $file.Dispose() }
}

try {
    if ([string]::IsNullOrWhiteSpace($env:LOCALAPPDATA)) {
        throw "USER_SCOPED_STOP_ROOT_UNAVAILABLE"
    }
    $shared = Join-Path $env:LOCALAPPDATA "BetterInstincts\control\activity-stop.v1.json"
    $local = Join-Path $PSScriptRoot "dist\game-host\activity-stop.v1.json"
    Set-StopMarker $shared $Reason
    Set-StopMarker $local $Reason
    Write-Output "BETTERINSTINCTS_AUTOMATION_STOP_REQUESTED_GLOBAL_AND_LOCAL"
    exit 0
} catch {
    Write-Error ("STOP_NOT_PERSISTED_OR_UNVERIFIED: " + $_.Exception.Message)
    exit 2
}
