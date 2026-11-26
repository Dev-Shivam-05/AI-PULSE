# HANDOFF — ToolDojo — Radar Live 12 h days (branch `v3-live-12h`) — 2026-11-26

The previous handoff on this branch (v3-R.2 to R.4, 2026-11-12) is in git history:
`git show 198e9fb:docs/HANDOFF.md`. Its owner items (A2 retitle text, D7 reserve) still stand.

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
