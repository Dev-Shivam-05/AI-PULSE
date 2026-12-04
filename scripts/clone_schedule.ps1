# v3-CL.5: Windows scheduled tasks that render and upload the clone channels' videos on this PC
# (spec docs/spec/v3-CL.5-clone-schedule-live.md). One task per channel, Mon/Tue/Thu/Sat (debate
# 2026-12-04 row 9), staggered, after the nightly AI desk (01:30, max 4 h). The runner itself
# refuses to render two at once and waits when RAM is short.
#
# Uploads are PRIVATE until channels/<id>.json says "upload_privacy": "schedule".
#
#   powershell -ExecutionPolicy Bypass -File scripts\clone_schedule.ps1              # preview
#   powershell -ExecutionPolicy Bypass -File scripts\clone_schedule.ps1 -Register    # create
#   powershell -ExecutionPolicy Bypass -File scripts\clone_schedule.ps1 -Remove      # delete
param(
    [switch]$Register,
    [switch]$Remove,
    [string]$Repo = (Split-Path $PSScriptRoot -Parent),
    [string[]]$Channels = @("cl-space", "cl-history", "cl-world")
)
$ErrorActionPreference = "Stop"
# IST on this PC. Each channel's public slot is later the same day (14:00 / 15:00 / 16:00 UTC).
$times = @{ "cl-space" = "06:00"; "cl-history" = "07:30"; "cl-world" = "09:00" }
$days = "Monday", "Tuesday", "Thursday", "Saturday"
$py = (Get-Command py -ErrorAction SilentlyContinue).Source
if (-not $py) { throw "py launcher not found" }

foreach ($c in $Channels) {
    $name = "AI-PULSE Clone $c"
    if ($Remove) {
        if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
            Unregister-ScheduledTask -TaskName $name -Confirm:$false
            Write-Output "removed  : $name"
        }
        continue
    }
    $logDir = Join-Path $Repo "logs\$c"
    $cmd = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command `"" +
           "Set-Location '$Repo'; New-Item -ItemType Directory -Force '$logDir' | Out-Null; " +
           "`$env:PYTHONIOENCODING='utf-8'; " +
           "& '$py' -3 -u scripts\clone_run.py $c *>> (Join-Path '$logDir' ('run_' + (Get-Date -Format yyyyMMdd) + '.log'))`""
    Write-Output "Task     : $name  ($($days -join ', ') at $($times[$c]) IST)"
    Write-Output "Command  : powershell.exe $cmd"
    if ($Register) {
        $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $cmd -WorkingDirectory $Repo
        $trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $days -At $times[$c]
        $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries:$false -DontStopIfGoingOnBatteries:$false `
            -StartWhenAvailable:$true -ExecutionTimeLimit (New-TimeSpan -Hours 5) -MultipleInstances IgnoreNew
        $principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive
        Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings `
            -Principal $principal -Force | Out-Null
        Write-Output "REGISTERED."
    }
}
if (-not $Register -and -not $Remove) { Write-Output "Preview only - add -Register to create the tasks." }
