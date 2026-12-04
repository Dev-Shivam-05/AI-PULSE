# v3-CL.5: Windows scheduled tasks that render and upload the clone channels' videos on this PC
# (spec docs/spec/v3-CL.5-clone-schedule-live.md). One task per channel, Mon/Tue/Thu/Sat (debate
# 2026-12-04 row 9), staggered, after the nightly AI desk (01:30, max 4 h). The runner itself
# refuses to render two at once and waits when RAM is short.
#
# Uploads are always private; with "upload_privacy": "schedule" the release gate then schedules
# what passed (docs/spec/v3-CL.6-release-gate.md).
#
#   powershell -ExecutionPolicy Bypass -File scripts\clone_schedule.ps1              # preview
#   powershell -ExecutionPolicy Bypass -File scripts\clone_schedule.ps1 -Register    # create
#   powershell -ExecutionPolicy Bypass -File scripts\clone_schedule.ps1 -Remove      # delete
#
# -Live works on the live slots instead (v3-CL.6): each task runs `clone_live.py <id> --auto`,
# which stops with "owner step" until the channel is phone-verified, then does one 5-minute
# unlisted test, then public sessions. One clone stream at a time.
param(
    [switch]$Live,
    [switch]$Register,
    [switch]$Remove,
    [string]$Repo = (Split-Path $PSScriptRoot -Parent),
    [string[]]$Channels = @("cl-space", "cl-history", "cl-world")
)
$ErrorActionPreference = "Stop"
# IST on this PC. Each channel's public slot is later the same day (14:00 / 15:00 / 16:00 UTC).
$times = @{ "cl-space" = "06:00"; "cl-history" = "07:30"; "cl-world" = "09:00" }
$days = "Monday", "Tuesday", "Thursday", "Saturday"
$liveTimes = @{ "cl-space" = "06:30"; "cl-history" = "18:30"; "cl-world" = "18:30" }
$liveDays = @{
    "cl-space" = "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"
    "cl-history" = "Monday", "Wednesday", "Friday", "Sunday"
    "cl-world" = "Tuesday", "Thursday", "Saturday"
}
$py = (Get-Command py -ErrorAction SilentlyContinue).Source
if (-not $py) { throw "py launcher not found" }

foreach ($c in $Channels) {
    $name = if ($Live) { "AI-PULSE Clone live $c" } else { "AI-PULSE Clone $c" }
    if ($Remove) {
        if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
            Unregister-ScheduledTask -TaskName $name -Confirm:$false
            Write-Output "removed  : $name"
        }
        continue
    }
    $logDir = Join-Path $Repo "logs\$c"
    $run = if ($Live) { "scripts\clone_live.py $c --auto --hours 11.5" } else { "scripts\clone_run.py $c" }
    $prefix = if ($Live) { "live_" } else { "run_" }
    $at = if ($Live) { $liveTimes[$c] } else { $times[$c] }
    $on = if ($Live) { $liveDays[$c] } else { $days }
    $limit = if ($Live) { New-TimeSpan -Hours 12 } else { New-TimeSpan -Hours 5 }
    $cmd = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command `"" +
           "Set-Location '$Repo'; New-Item -ItemType Directory -Force '$logDir' | Out-Null; " +
           "`$env:PYTHONIOENCODING='utf-8'; " +
           "& '$py' -3 -u $run *>> (Join-Path '$logDir' ('$prefix' + (Get-Date -Format yyyyMMdd) + '.log'))`""
    Write-Output "Task     : $name  ($($on -join ', ') at $at IST)"
    Write-Output "Command  : powershell.exe $cmd"
    if ($Register) {
        $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $cmd -WorkingDirectory $Repo
        $trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $on -At $at
        $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries:$false -DontStopIfGoingOnBatteries:$false `
            -StartWhenAvailable:$true -ExecutionTimeLimit $limit -MultipleInstances IgnoreNew
        $principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive
        Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings `
            -Principal $principal -Force | Out-Null
        Write-Output "REGISTERED."
    }
}
if (-not $Register -and -not $Remove) { Write-Output "Preview only - add -Register to create the tasks." }
