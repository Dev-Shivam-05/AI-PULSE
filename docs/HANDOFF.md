# HANDOFF — ToolDojo — Radar Live 12 h days (branch `v3-live-12h`) — 2026-11-26

The previous handoff on this branch (v3-R.2 to R.4, 2026-11-12) is in git history:
`git show 198e9fb:docs/HANDOFF.md`. Its owner items (A2 retitle text, D7 reserve) still stand.

Branch `feat/maic-explainers` (v3-MAIC.1, 2026-12-04) keeps its handoff in [`docs/handoff/MAIC.md`](handoff/MAIC.md).

## Done
- **Status check, 2026-11-26 21:27 IST.** The owner asked for Radar Live until 02:00 IST on
  2026-11-27 and an earlier session said it would run. What was actually true:
  - The stream was **off from 19:08 to 21:32 IST** (2 h 24 min).
  - 19:08 IST: the laptop went on battery, the session ended, and the runner correctly refused
    to start a new one on battery.
  - 21:12 IST: mains power came back and `resume_on_power.ps1` restarted the runner. The first
    session failed before it connected (`Page.screenshot: Unable to capture screenshot` on the
    standby render), and the runner's short-session rule then waited 15 minutes.
  - 21:29 IST: the retry worked. The encoder connected at 21:31:46 IST and the channel was
    public at 21:32 IST (broadcast `3zbpWrHdJnc`, read from the public `/live` page twice).
- **Today's public live time** per `logs/live_metrics_20261126.log`: about 323 min (5.4 h)
  between 09:57 and 19:08 IST, over 8 broadcasts. With the 21:32 to 01:55 IST session the day
  ends at about 9.8 h if nothing else fails. **The 12 h goal is not reached today.**
- **A dead headless page no longer ends the session** (commit `5e4e30d`). `Producer._render`
  catches the raise, closes the page, and the next segment launches a new one. The failed
  segment counts toward `MAX_FAILURES` (spec v3l2 row 21a) and standby covers the gap. The
  standby render at session start gets the same `MAX_FAILURES` tries.
- **A standing keep-alive** (`temp/live/keepalive_1126.ps1`, PID 8252 at 21:38 IST) restarts the
  runner and the GO LIVE watcher whenever mains power is on and either is not alive, until
  01:30 IST. It replaces the one-shot `resume_on_power.ps1`.
- **Verification:** `tests/test_radar.py` + `tests/test_l6_radar.py` 78/78 (5 new). The full
  suite was NOT run, to keep memory free for the live stream. Playwright's restart rule was
  checked on this laptop with the driver only: a second `start()` without `stop()` is refused,
  `start()` after `stop()` works.

## Files changed
- `scripts/radar_live.py` — `Producer._render` (relaunch on a render raise), `make_standby`
  retries, `Renderer.__init__` stops a half-started Playwright, `Renderer.close` tolerates a
  missing browser.
- `tests/test_radar.py` — 5 tests for the above (`_l2_dead_page`, `_L2DeadPage`).
- `temp/live/keepalive_1126.ps1` — runtime script, gitignored, dated for tonight only.
- Docs: this file, `docs/PHASES.md`, `docs/DECISIONS.md`, `CLAUDE.md`.

## Decisions made
- **A render raise is a failed segment, not a dead session.** Row 21a already says "5 spotlights
  in a row that fail (voice or render) end the session"; the code ended the session on the
  first raise. No new number was introduced.
- **The fix was committed while the stream was live.** The running session loaded the old code,
  so the fix applies from the next session start. That only happens if the current one dies.
- **No owner apps were closed** to free memory. That is the owner's call.

## Known broken / deliberately skipped
- **The machine is out of memory headroom**, and this is the most likely cause of the dead
  pages. Commit charge was 26.0 of 27.6 GB at 21:30 IST (page file fixed at 12 GB), and Git
  Bash failed a fork with "Resource temporarily unavailable". Four sessions ended on a page
  error today (about 11:16, 13:50, 16:15 and 21:13 IST). The fix above survives the crash; it does not
  remove the cause. Owner options: close ChatGPT desktop, Slack and spare Chrome windows
  during a live day, or raise the page file (admin, in System settings).
- **A power cut still stops the stream.** The runner never starts a session on battery, and
  the router may be down too. The keep-alive only shortens the restart.
- **The relaunch path has not run against a real crash.** It is covered by stub tests only.
- **`v3-live-12h` is not pushed.** The Claude OS guard hook blocked `git push`
  ("cannot read the current branch: spawnSync git ENOENT"). Every commit on it is local only.
- **The runner, watcher and keep-alive are dated scripts** (`*_1126`). Nothing starts a live
  day tomorrow by itself.
- **GO LIVE was never pressed by the watcher today** ("GO LIVE never became enabled", 21 of 21
  attempts). The broadcasts went public on their own, some after a long wait.
- **The full test suite was not run** on this commit (see Verification).

## Next session starts here
- Phase v3-L.8 (reliability): make the 12 h day survive a normal laptop day. Replace the dated
  scripts with one undated runner + keep-alive, and measure memory before a session starts.
- First command:
  `Get-Content E:\YOUTUBE\AI-PULSE\logs\run_until_20261126.log -Tail 20`
  then `Get-Content E:\YOUTUBE\AI-PULSE\logs\radar_sessions.jsonl -Tail 3`
- Watch out for: a test that reaches `make_standby` must patch `rl.LIVE_DIR`. It deletes
  `temp/live/standby`, and `temp/` in this worktree is a junction to the live stream's folder.

---

<!-- Merged from v3-fix-ci-browser: the CI browser handoff, still open until PR #64 lands. -->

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
