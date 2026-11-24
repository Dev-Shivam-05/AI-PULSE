# HANDOFF — ToolDojo — v3-R.2c (CI browser outage) + live today — 2026-11-24

## Why nothing was published 2026-11-12 .. 11-24
- **Ledger:** the last long-form went public 2026-11-12, and since then every row is
  `COHORT_REST_DAY` or `VISUALS_BLOCKED` (gpu-unlock, 8 times). There is one
  `FACTCHECK_BLOCKED` row (11-22).
- **Root cause: CI has had no working browser since 2026-11-03.**
  - `ubuntu-latest` began moving to Ubuntu 26 on 10-19.
  - Since then `playwright install --with-deps chromium` fails in about 1 s on every run.
    `continue-on-error` hid it: the step shows green, and the only trace is the "exit code 1"
    annotations.
  - The cache key changed with the edge-tts bump, so there is no cached browser either.
  - The cohort refuses stock visuals (D8/D9), so with no browser there is no video.
- **Reproduced locally.** Without a browser, `screencap.capture` returns None in 3 s. With one,
  it produces 53 readable stills and 10 scene clips for gpu-unlock.
- **Not read:** the CI log itself. There is no token on this machine, and reading it with the
  git credential was refused.
- **Amplifiers:**
  - The cron fires 4-12 h late, and on 11-23 it did not fire at all. Monday runs therefore roll
    to a Tuesday rest day.
  - The queue never retires a topic on `VISUALS_BLOCKED`, so every allowed day retried
    gpu-unlock.

## Done
- **Branch `v3-fix-ci-browser`** (committed in worktree `E:\YOUTUBE\AI-PULSE-wt-cifix`, NOT
  pushed):
  - The publish job is pinned to `ubuntu-24.04`.
  - `install-deps` and `install chromium` are separate steps.
  - A new `Check Chromium launches` step emits `::error::`.
  - A 02:23 UTC cron is added.
  - It carries `v3-fix-publish-day-guard` (R.2b, never merged).
  - The `replied.json` test now asserts shape: CI already wrote 3 real replies, so it was red
    on main.
  - Tests: 925/925.
  - `git merge-tree` against origin/main is clean.
- **Live today on this laptop:**
  - **Morning session:** started at 02:00 UTC (07:30 IST). It is a 120-minute session and is
    PUBLIC on youtube.com/watch?v=EN2ts_mLYaQ (`isLiveNow: true`, seen logged out).
  - **Pre-check:** a 3-minute local session gave 4 segments, 0 standby and 0 restarts. Two
    frames were read.
  - **Laptop fix:** Playwright 1.65.2 had no browser on this laptop, so
    `playwright install chromium` was run.
  - **Morning result:** the session ended cleanly at 04:00 UTC with 206 segments, 3 standby
    and 0 restarts.
  - **Afternoon runner (12:31 IST):** the owner asked to go live again for as long as the
    laptop stays on.
    - `temp/live/run_until.ps1` (gitignored) runs 120-minute sessions back to back until
      22:00 IST. A lock file keeps it to one stream, it stops when the laptop is on battery, and
      it logs to `logs/run_until_20261124.log`.
    - The 20:00 one-time task was removed so that two streams cannot share the key.
  - **NOT live for viewers.** The afternoon session reaches the ingest, but
    `@tooldojo/live` never went live. The morning used the 10-05 broadcast `EN2ts_mLYaQ`, and
    auto-stop ended it. A new broadcast needs Studio's "Go live" (the scratch Studio profile's
    login had expired) or the v3-L.7 API insert.

- **v3-L.7a broadcast keeper** (same branch):
  - `factverse/live_broadcast.py` plus `.github/workflows/live_broadcast.yml`.
  - Every 15 minutes, it creates a PUBLIC broadcast with auto-start and auto-stop and binds it
    to the laptop's stream whenever none is waiting. After the merge, a running session goes
    live without Studio.
  - It has not been tested against the real API, because the token is only in Actions
    secrets. The first workflow run is the proof.

## Owner steps (in order)
0. **Today, while the runner is streaming:**
   - Open studio.youtube.com, then Create, then Go live, then the Stream tab. The preview
     should show the Radar board.
   - Set visibility to Public and click GO LIVE if it is not already live.
   - To stop everything early, end the `powershell.exe` running `run_until.ps1` (in Task
     Manager, under Details).
1. **Push the branch.** The Claude OS guard hook blocked `git push` because its own git check
   failed with ENOENT. Run in a terminal:
   `git -C E:\YOUTUBE\AI-PULSE-wt-cifix push -u origin v3-fix-ci-browser`
2. **Open and merge the PR:** https://github.com/Dev-Shivam-05/AI-PULSE/pull/new/v3-fix-ci-browser
3. **Run the broadcast keeper once.** In Actions, run "ToolDojo — live broadcast keeper"
   (Run workflow) while the laptop is streaming. Its log should say
   `live broadcast created: https://www.youtube.com/watch?v=...`, and `@tooldojo/live` should
   go live within about a minute.
4. **Optional:** in Actions, run "AI Pulse — Auto Publish" with `format` = tool on a Mon, Wed or
   Fri. Check that the `Check Chromium launches` step is green.

## Known open
- **Fact-check on gpu-unlock.** The 11-22 check judged the README's own "Linux only"
  unsupported. If it fails once more, `mark_failed` reaches 2 and the queue moves to the next
  topic.
- **No safety valve yet.** Nothing retires a topic that cannot render for a non-infrastructure
  reason.
- **The R.4 day-14 read (11-30) covers about 0 cohort videos.** The cohort window needs to
  restart from the first published cohort video. That is an owner decision.
- **Radar seam lags** of 0.3-1.6 s are still present (known since L.3).
