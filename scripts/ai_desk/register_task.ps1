# Nightly AI desk - Windows scheduled task (spec docs/spec/v3-CL.3-engaging-visuals.md section 8).
# Owner chose AUTO on 2026-12-04 (docs/CLONES-OWNER-TODO.md step 4) and the task is registered.
# Without -Register this only prints what it would create; -Register overwrites the existing task.
#
#   powershell -ExecutionPolicy Bypass -File scripts\ai_desk\register_task.ps1            # preview
#   powershell -ExecutionPolicy Bypass -File scripts\ai_desk\register_task.ps1 -Register  # create
#   Unregister-ScheduledTask -TaskName "AI-PULSE Nightly AI Desk" -Confirm:$false          # remove
param(
    [switch]$Register,
    [string]$Repo = "E:\House\E\YOUTUBE\AI-PULSE",
    [string]$At = "01:30",
    [string]$Channels = "cl-space,cl-history,cl-world"
)
$ErrorActionPreference = "Stop"
$name = "AI-PULSE Nightly AI Desk"
$py = (Get-Command py -ErrorAction SilentlyContinue).Source
if (-not $py) { throw "py launcher not found" }
$log = Join-Path $env:USERPROFILE "AI-PULSE-desk\nightly.log"
# The desk needs the ChatGPT window, so it runs in the owner's logged-in session (not session 0:
# the node rule in CLAUDE.md). It first makes sure the shared debate Chrome is up.
$cmd = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command `"" +
       "& '$env:USERPROFILE\.claude-os\debate\start-chatgpt-browser.ps1'; " +
       "Set-Location '$Repo'; `$env:PYTHONIOENCODING='utf-8'; " +
       "& '$py' -3 -u scripts\ai_desk\nightly.py --channels $Channels *>> '$log'`""
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $cmd -WorkingDirectory $Repo
$trigger = New-ScheduledTaskTrigger -Daily -At $At
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries:$false -DontStopIfGoingOnBatteries:$false `
    -StartWhenAvailable:$false -ExecutionTimeLimit (New-TimeSpan -Hours 4) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive

Write-Output "Task     : $name"
Write-Output "Runs     : daily $At, only on AC power, max 4 h, never two at once, only while logged in"
Write-Output "Command  : powershell.exe $cmd"
Write-Output "Log      : $log"
if ($Register) {
    Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings `
        -Principal $principal -Force | Out-Null
    Write-Output "REGISTERED."
} else {
    Write-Output "Preview only - add -Register to create it."
}
