# A7: replace the Great Wall long V4c7GA1M224 (red-brick replica stills) with the corrected render.
#
# Run AFTER 13:30 IST (Chronicle Lane's upload limit resets) and BEFORE Wed 16 Dec 20:00 IST
# (14:30 UTC: the uploader refuses a slot less than 30 minutes away; the old video publishes at 15:00 UTC).
#
#   Dry run (no upload, no change; read-only API calls only):
#     powershell -ExecutionPolicy Bypass -File E:\House\E\YOUTUBE\AI-PULSE-a3\growth\a7_greatwall_replace.ps1 -DryRun
#   Real run:
#     powershell -ExecutionPolicy Bypass -File E:\House\E\YOUTUBE\AI-PULSE-a3\growth\a7_greatwall_replace.ps1
#
# Order (each step only runs if the one before it succeeded):
#   (a) upload E:\a3work\great_wall_built\great_wall_built.mp4 PRIVATE, publishAt 2026-12-16T15:00:00Z, read back
#   (b) videos.update V4c7GA1M224: private, publishAt removed, read back
#   (c) release rows in AI-PULSE-clones\state\cl-history\release.jsonl: "scheduled" for the new id,
#       "kept_private" (superseded) for V4c7GA1M224   [(a)-(c) are growth/explainer_upload.py --supersedes]
#   (d) point the Great Wall Short at the new long, then upload it (Thu 17 Dec 04:30 UTC)
# Safe to rerun: nothing is uploaded twice; a rerun finishes whichever step is missing.
# If a step prints uploadLimitExceeded: stop, do NOT retry today; run the same line tomorrow.
param([switch]$DryRun)

$env:PYTHONIOENCODING = 'utf-8'
$A3 = 'E:\House\E\YOUTUBE\AI-PULSE-a3'
$Clones = 'E:\House\E\YOUTUBE\AI-PULSE-clones'
$Work = 'E:\a3work\great_wall_built'
$Old = 'V4c7GA1M224'
$Plan = 'E:\a3work\a4_shorts\upload_plan.json'

$nowUtc = (Get-Date).ToUniversalTime()
if ($nowUtc -gt [datetime]'2026-12-16T14:30:00') {
    Write-Host "Too late: the 16 Dec 15:00 UTC slot is under 30 minutes away. Ask for a new date." -ForegroundColor Red
    exit 2
}
if ($nowUtc -lt [datetime]'2026-12-06T08:00:00' -and -not $DryRun) {
    Write-Host "Note: before 13:30 IST on 6 Dec Chronicle Lane may still answer uploadLimitExceeded." -ForegroundColor Yellow
}
$rec = Join-Path $Work 'upload.json'
if (Test-Path $rec) {
    $r = Get-Content $rec -Raw | ConvertFrom-Json
    if ($r.video_id -eq $Old) {
        Write-Host "upload.json still holds $Old - it should have been archived by A7. Stopping." -ForegroundColor Red
        exit 2
    }
}

Write-Host "== (a)-(c) corrected long, then unschedule $Old" -ForegroundColor Cyan
$upArgs = @("$A3\growth\explainer_upload.py", '--clones', $Clones, '--channel', 'cl-history',
            '--work', $Work, '--date', '2026-12-16', '--supersedes', $Old)
if ($DryRun) { $upArgs += '--check-only' }
& py -3 @upArgs
if ($LASTEXITCODE -ne 0) {
    Write-Host "Long step stopped (exit $LASTEXITCODE). Nothing after it was run. Read the line above." -ForegroundColor Red
    exit $LASTEXITCODE
}

Write-Host "== (d) Great Wall Short -> new long" -ForegroundColor Cyan
if ($DryRun) {
    & py -3 "$A3\growth\a7_relink_short.py" $Plan 'great_wall_built' $rec --dry-run
    Write-Host "DRY RUN: would run c8_upload_short.py for great_wall_built (Thu 17 Dec 04:30 UTC)." -ForegroundColor Green
    exit 0
}
& py -3 "$A3\growth\a7_relink_short.py" $Plan 'great_wall_built' $rec
if ($LASTEXITCODE -ne 0) {
    Write-Host "Relink refused (exit $LASTEXITCODE) - Short not uploaded." -ForegroundColor Red
    exit $LASTEXITCODE
}
Push-Location $Clones
try {
    & py -3 temp/c8_upload_short.py E:/a3work/a4_shorts/upload_plan.json great_wall_built
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
if ($code -ne 0) {
    Write-Host "Short upload stopped (exit $code). The long is done; rerun this script later for the Short." -ForegroundColor Yellow
    exit $code
}
Write-Host "All done: corrected long scheduled, $Old unscheduled, Short scheduled." -ForegroundColor Green
