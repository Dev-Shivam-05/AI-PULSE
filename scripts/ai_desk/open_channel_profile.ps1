# Opens (or re-opens) the dedicated Chrome profile of one clone channel, so the owner can log in
# to that channel's own Gmail ONCE. Afterwards Claude drives the same profile over CDP for the
# channel setup (YouTube channel, branding upload, Cloud project, API keys) - the owner never
# sends a password anywhere. Spec: docs/spec/v3-CL.3-engaging-visuals.md, docs/CLONES-OWNER-TODO.md.
#
#   powershell -ExecutionPolicy Bypass -File scripts\ai_desk\open_channel_profile.ps1 -Channel cl-space
#
# Each profile is a separate folder, so the 3 Gmails never mix with each other, with the owner's
# own Chrome, or with the ChatGPT debate window. Close the window when done: while it is open,
# any local program can drive the logged-in browser through its debugging port.
param(
    [Parameter(Mandatory = $true)][ValidateSet("cl-space", "cl-history", "cl-world")][string]$Channel,
    [string]$Url = "https://accounts.google.com/"
)
$ports = @{ "cl-space" = 9251; "cl-history" = 9252; "cl-world" = 9253 }
$port = $ports[$Channel]
$profile = Join-Path $env:USERPROFILE ".claude-os\channel-profiles\$Channel"
New-Item -ItemType Directory -Force $profile | Out-Null
$chrome = @("$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
            "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
            "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $chrome) { throw "Chrome not found" }
try {
    $v = Invoke-RestMethod "http://127.0.0.1:$port/json/version" -TimeoutSec 2
    Write-Output "Already open: $Channel on port $port ($($v.Browser))"
} catch {
    Start-Process $chrome -ArgumentList "--remote-debugging-port=$port", "--user-data-dir=$profile",
        "--no-first-run", "--no-default-browser-check", $Url
    Write-Output "Opened $Channel profile on port $port. Log in to the $Channel Gmail in that window."
}
