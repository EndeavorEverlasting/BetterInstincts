# Read-only BetterInstincts Windows native event-feed evidence probe (#400/#371).
# Requires exact operator-approved process/mod/receipt identifiers; never attaches,
# installs, clicks, starts/stops Sims, modifies saves or claims certification.
[CmdletBinding()]
param(
  [Parameter(Mandatory)][ValidateRange(1,2147483647)][int]$GamePid,
  [Parameter(Mandatory)][ValidateNotNullOrEmpty()][string]$GameBuild,
  [Parameter(Mandatory)][ValidateNotNullOrEmpty()][string]$InstalledModPath,
  [Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$ExpectedModSHA256,
  [Parameter(Mandatory)][ValidateNotNullOrEmpty()][string]$NativeEventReceiptPath
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
function Emit-Observation([string]$Status, [string]$Reason, [int]$Count) {
  [ordered]@{
    schema = 'betterinstincts.bib-windows-native-observation/v1'
    status = $Status
    reason = $Reason
    event_count_claim = $Count
    callback_registered = 'UNKNOWN'
    native_feed_independently_verified = $false
    learned_state_independently_verified = $false
    game_effect_authorized = $false
    proof_ceiling = 'LOCAL_READ_ONLY_SOURCE_AND_RECEIPT_SHAPE_NOT_LIVE_CERTIFICATION'
  } | ConvertTo-Json -Compress -Depth 5
}
if ($env:OS -ne 'Windows_NT') {
  Emit-Observation 'HOLD' 'WINDOWS_HOST_REQUIRED' 0
  exit 2
}
try {
  $proc = Get-Process -Id $GamePid -ErrorAction Stop
  if ($proc.ProcessName -notin @('TS4_x64', 'TS4_x64_fpb')) {
    Emit-Observation 'HOLD' 'WRONG_GAME_PROCESS' 0
    exit 2
  }
} catch {
  Emit-Observation 'HOLD' 'GAME_PROCESS_NOT_OBSERVED' 0
  exit 2
}
try {
  $mod = Get-Item -LiteralPath $InstalledModPath -ErrorAction Stop
  if ($mod.PSIsContainer -or (($mod.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)) {
    Emit-Observation 'HOLD' 'UNSAFE_MOD_PATH' 0
    exit 2
  }
  $actual = (Get-FileHash -LiteralPath $mod.FullName -Algorithm SHA256 -ErrorAction Stop).Hash
  if ($actual -ne $ExpectedModSHA256) {
    Emit-Observation 'HOLD' 'INSTALLED_MOD_SHA_MISMATCH' 0
    exit 2
  }
} catch {
  Emit-Observation 'HOLD' 'MOD_NOT_VERIFIABLE' 0
  exit 2
}
try {
  $receipt = Get-Item -LiteralPath $NativeEventReceiptPath -ErrorAction Stop
  if ($receipt.PSIsContainer -or $receipt.Length -gt 32768 -or $receipt.Length -lt 10 -or
      (($receipt.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)) {
    Emit-Observation 'HOLD' 'UNSAFE_RECEIPT' 0
    exit 2
  }
  $event = Get-Content -LiteralPath $receipt.FullName -Raw -ErrorAction Stop |
           ConvertFrom-Json -AsHashtable -Depth 8 -ErrorAction Stop
  $required = @('schema','game_pid','game_build','installed_mod_sha256','event_count','observed_utc','source')
  foreach ($key in $required) {
    if (-not $event.ContainsKey($key)) {
      Emit-Observation 'HOLD' 'INCOMPLETE_NATIVE_EVENT_RECEIPT' 0
      exit 2
    }
  }
  $evtCount = $event['event_count']
  if ($event['schema'] -ne 'betterinstincts.bib-native-event/v1' -or
      $event['game_pid'] -ne $GamePid -or $event['game_build'] -ne $GameBuild -or
      $event['installed_mod_sha256'] -ne $ExpectedModSHA256 -or
      $event['source'] -ne 'EA_NATIVE_CALLBACK' -or $evtCount -isnot [int] -or $evtCount -lt 1) {
    Emit-Observation 'HOLD' 'UNMATCHED_OR_EMPTY_EVENT_RECEIPT' 0
    exit 2
  }
  $timestamp = [datetime]::Parse($event['observed_utc'],[Globalization.CultureInfo]::InvariantCulture,[Globalization.DateTimeStyles]::AdjustToUniversal)
  $age = ([datetime]::UtcNow - $timestamp.ToUniversalTime()).TotalSeconds
  if ($age -lt 0 -or $age -gt 60) {
    Emit-Observation 'HOLD' 'STALE_OR_FUTURE_EVENT_RECEIPT' 0
    exit 2
  }
  Emit-Observation 'RECEIPT_PRESENT_REQUIRES_INDEPENDENT_GAME_READBACK' 'CALLER_OWNED_EVENT_CLAIM_ONLY' $evtCount
  exit 0
} catch {
  Emit-Observation 'HOLD' 'NATIVE_EVENT_RECEIPT_NOT_VERIFIABLE' 0
  exit 2
}
