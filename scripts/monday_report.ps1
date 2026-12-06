# A1-1206b: registers the weekly Monday report (scripts/monday_report.py) as a Windows task.
# Plan docs/strategy/MONETIZATION-1206.md section 8: "Every Monday ... a scheduled report".
#
#   powershell -ExecutionPolicy Bypass -File scripts\monday_report.ps1             # preview
#   powershell -ExecutionPolicy Bypass -File scripts\monday_report.ps1 -Register   # create/update
#   powershell -ExecutionPolicy Bypass -File scripts\monday_report.ps1 -Remove     # delete
#
# Light job (reads two JSONL files, < 1 s), but it still runs BelowNormal: this PC carries the
# 12-h live encoder. Task priority 7 = below normal; the process class is set too, so the
# python child inherits it. No login: `git fetch` of the public repo needs no credentials.
# The task runs the script from -Repo; re-register from the main checkout after the merge.
param(
    [switch]$Register,
    [switch]$Remove,
    [string]$Repo = (Split-Path $PSScriptRoot -Parent),
    [string]$At = "09:00",
    [string]$Out = ""
)
$ErrorActionPreference = "Stop"
$name = "AI-PULSE Monday report"
if ($Remove) {
    if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $name -Confirm:$false
        Write-Output "removed  : $name"
    }
    return
}
$py = (Get-Command py -ErrorAction SilentlyContinue).Source
if (-not $py) { throw "py launcher not found" }
if (-not $Out) { $Out = Join-Path $Repo "output\reports" }
$logDir = Join-Path $Repo "logs"
$cmd = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command `"" +
       "(Get-Process -Id `$PID).PriorityClass = 'BelowNormal'; " +
       "Set-Location '$Repo'; New-Item -ItemType Directory -Force '$logDir' | Out-Null; " +
       "`$env:PYTHONIOENCODING='utf-8'; " +
       "& '$py' -3 -u scripts\monday_report.py --out '$Out' *>> (Join-Path '$logDir' 'monday_report.log')`""
Write-Output "Task     : $name  (Mondays at $At, local time)"
Write-Output "Command  : powershell.exe $cmd"
if ($Register) {
    $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $cmd -WorkingDirectory $Repo
    $trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At $At
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable:$true -Priority 7 `
        -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew
    $principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive
    Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings `
        -Principal $principal -Force | Out-Null
    Write-Output "REGISTERED."
} else {
    Write-Output "Preview only - add -Register to create the task."
}
