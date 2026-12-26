# Registers the upload watch (scripts/upload_watch.py) as a Windows task, twice a day.
#
#   powershell -ExecutionPolicy Bypass -File scripts\upload_watch.ps1             # preview
#   powershell -ExecutionPolicy Bypass -File scripts\upload_watch.ps1 -Register   # create/update
#   powershell -ExecutionPolicy Bypass -File scripts\upload_watch.ps1 -Remove     # delete
#
# Light job (a few YouTube read calls, no model). pythonw runs it without a window and hands the
# exit code to Task Scheduler. Runs on battery too and catches up after the PC was off: a watch
# that is skipped is a missed stop. Log: logs\upload_watch\upload_watch.log.
param(
    [switch]$Register,
    [switch]$Remove,
    [string]$Repo = (Split-Path $PSScriptRoot -Parent),
    [string[]]$At = @("10:15", "22:15")
)
$ErrorActionPreference = "Stop"
$name = "AI-PULSE Upload watch"
if ($Remove) {
    if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $name -Confirm:$false
        Write-Output "removed  : $name"
    }
    return
}
$python = & py -3 -c "import sys; print(sys.executable)"
if (-not $python) { throw "py launcher not found" }
$pythonw = Join-Path (Split-Path $python -Parent) "pythonw.exe"
if (-not (Test-Path $pythonw)) { throw "pythonw.exe not found next to $python" }
$script = Join-Path $Repo "scripts\upload_watch.py"
$cmd = "-X utf8 `"$script`" --log logs\upload_watch\upload_watch.log"
Write-Output "Task     : $name  (daily at $($At -join ' and '), local time)"
Write-Output "Command  : $pythonw $cmd"
if ($Register) {
    $action = New-ScheduledTaskAction -Execute $pythonw -Argument $cmd -WorkingDirectory $Repo
    $triggers = $At | ForEach-Object { New-ScheduledTaskTrigger -Daily -At $_ }
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable:$true -Priority 7 `
        -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
        -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew
    $principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive
    Register-ScheduledTask -TaskName $name -Action $action -Trigger $triggers -Settings $settings `
        -Principal $principal -Force | Out-Null
    Write-Output "REGISTERED."
} else {
    Write-Output "Preview only - add -Register to create the task."
}
