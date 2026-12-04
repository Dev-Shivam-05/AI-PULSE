# v3-CL.5: one command for cl-world (World Mechanisms) once the owner has made its Gmail.
# (docs/CLONES-WORLD-RUNBOOK.md). It opens the channel's own Chrome profile on port 9253, then
# runs channels/_setup/clone_setup.py step by step and stops at the first step that fails or that
# needs the owner. Safe to re-run with -From <step>.
#
#   powershell -ExecutionPolicy Bypass -File scripts\world_setup.ps1                      # open Chrome only
#   powershell -ExecutionPolicy Bypass -File scripts\world_setup.ps1 -Email <gmail>       # all steps
#   powershell -ExecutionPolicy Bypass -File scripts\world_setup.ps1 -Email <gmail> -From cloud -Ucid UC...
param(
    [string]$Email = "",
    [string]$Ucid = "",
    [ValidateSet("channel", "description", "branding", "cloud", "consent", "token")]
    [string]$From = "channel"
)
$ErrorActionPreference = "Stop"
$repo = Split-Path $PSScriptRoot -Parent
$port = 9253
$profileDir = Join-Path $env:USERPROFILE ".claude-os\channel-profiles\cl-world"

try {
    Invoke-RestMethod "http://127.0.0.1:$port/json/version" -TimeoutSec 2 | Out-Null
    Write-Output "cl-world Chrome already open on port $port."
} catch {
    $chrome = @("$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
                "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
                "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe") |
        Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $chrome) { throw "Chrome not found" }
    New-Item -ItemType Directory -Force $profileDir | Out-Null
    Start-Process $chrome -ArgumentList "--remote-debugging-port=$port", "--user-data-dir=$profileDir",
        "--no-first-run", "--no-default-browser-check", "https://accounts.google.com/"
    Write-Output "Opened the cl-world Chrome window (port $port)."
}
if (-not $Email) {
    Write-Output "OWNER: log in to the cl-world Gmail in that window (stay signed in), then run again with -Email <that address>."
    exit 0
}

Set-Location $repo
$env:PYTHONIOENCODING = "utf-8"
$steps = "channel", "description", "branding", "cloud", "consent", "token"
$start = [array]::IndexOf($steps, $From)
foreach ($step in $steps[$start..($steps.Count - 1)]) {
    if (($step -eq "description" -or $step -eq "branding") -and -not $Ucid) {
        throw "No channel id yet. Read it in Studio, then: -From $step -Ucid UC..."
    }
    Write-Output "=== $step"
    $extra = @()
    if ($Ucid) { $extra = @("--ucid", $Ucid) }
    $out = & py -3 channels\_setup\clone_setup.py --channel cl-world --port $port --email $Email @extra $step
    $code = $LASTEXITCODE
    $out | Write-Output
    if ($code -ne 0) { throw "step '$step' stopped (exit $code). Fix what it says, then re-run with -From $step" }
    if ($step -eq "channel" -and -not $Ucid) {
        $m = [regex]::Match(($out -join "`n"), "UC[\w-]{22}")
        if ($m.Success) { $Ucid = $m.Value; Write-Output "channel id: $Ucid" }
    }
}
Write-Output ""
Write-Output "Setup steps done. Left (see docs\CLONES-WORLD-RUNBOOK.md): legal links + Publish app, OpenRouter key, phone verification, then:"
Write-Output "  py -3 scripts\clone_run.py cl-world --check"
Write-Output "  py -3 scripts\clone_run.py cl-world --shorts 1"
