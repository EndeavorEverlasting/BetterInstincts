# BetterInstincts emergency stop fallback; no Python, game or mod dependency.
# This writes only the same durable marker consumed by scripts.activity_control.
param([ValidateSet("OPERATOR_REQUEST", "SPAWN_STORM", "AUTOMATION_FAILURE", "PROCESS_INVENTORY_UNTRUSTWORTHY")][string]$Reason = "OPERATOR_REQUEST")
$ErrorActionPreference = "Stop"
$directory = Join-Path $PSScriptRoot "dist\game-host"
$marker = Join-Path $directory "activity-stop.v1.json"
try {
    if (-not [System.IO.Directory]::Exists($directory)) {
        [void][System.IO.Directory]::CreateDirectory($directory)
    }
    $dirInfo = Get-Item -LiteralPath $directory -Force
    if (($dirInfo.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw "STOP_DIRECTORY_UNTRUSTWORTHY"
    }
    if ([System.IO.File]::Exists($marker)) {
        Write-Output "BETTERINSTINCTS_ALREADY_STOP_REQUESTED"
        exit 0
    }
    if (Test-Path -LiteralPath $marker) {
        throw "STOP_MARKER_UNTRUSTWORTHY"
    }
    $record = [ordered]@{
        schema = "betterinstincts.activity-stop/v1"
        reason = $Reason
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
    Write-Output "BETTERINSTINCTS_AUTOMATION_STOP_REQUESTED"
    exit 0
} catch [System.IO.IOException] {
    if ([System.IO.File]::Exists($marker)) {
        Write-Output "BETTERINSTINCTS_ALREADY_STOP_REQUESTED"
        exit 0
    }
    Write-Error "STOP_MARKER_WRITE_FAILED"
    exit 2
} catch {
    Write-Error $_
    exit 2
}
