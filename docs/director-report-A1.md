# Director report A1 - Shorts pace, OpenMAIC, merges, live - 2026-12-05, 22:10 IST

## Do these first (in this order)
1. **Before 15:00 IST on 6 Dec:** push the ToolDojo swap (command 1 in section 3).
2. **Before 08:45 IST on 6 Dec (optional):** swap the one remaining Starward Short (section 1).
3. Merge, then fix the live (sections 3 and 4).

## 1. Shorts are now 2% slower

**New Shorts**
- One setting: `shorts_pace: 0.98`. Long videos and the live are unchanged.
- **Clone channels:** active now (`AI-PULSE-clones` is on branch `feat/shorts-pace-098-clones`).
  Next render: Mon 7 Dec.
- **ToolDojo daily Shorts:** active only after you merge `feat/shorts-pace-098` into main.
- Voice made for the Short: edge `+5%` -> `+3%`, `+0%` -> `-2%`, Kokoro speed 0.98.
- Cut from a long: picture, sound and burned captions are stretched together.

**Already-rendered Shorts**

| Short | Publishes (IST) | State |
|---|---|---|
| Starward "nebula density" | 5 Dec 23:45 | **Swapped.** New `aC_UEvEmmj0` has the slot; old `ldmdPi4CgZE` is private, unscheduled |
| 7 ToolDojo (`td_*`) | 6 Dec 16:00 to 9 Dec 16:00 | **Ready, needs your push** |
| Starward "interstellar gas" `W0YME-QbzeY` | 6 Dec 09:30 | Old speed unless you run the command below. Upload refused today (daily limit) |
| Chronicle `HjE5NKIfx4I`, `kIVeQGXKGw0` | 5 Dec 22:30, 6 Dec 00:45 | **Publish at old speed** (upload limit hit at 13:16 today; not retried) |
| World `IU-Dy4c6R-k` | 5 Dec 23:30 | **Publishes at old speed** (same reason) |
| Chronicle `v0jgfR_oPik`, World `7a0ig_ROrUA` | 6 Dec 07:00 | **Publish at old speed** (same limit; slot is before you wake) |
| world1, world2, history3 (never uploaded) | no slot yet | Slower files ready; `temp/c8_shorts/plan.json` points to them. They need new slots |

Optional Starward command (PowerShell, before 08:45 IST; safe to rerun, it keeps the old one
scheduled if YouTube refuses):
```
cd E:\House\E\YOUTUBE\AI-PULSE-clones
py -3 scripts\pace_swap_clone.py cl-space W0YME-QbzeY E:\House\E\YOUTUBE\AI-PULSE\temp\pace098\clone_c8\space2.mp4
```

**Proof (ffprobe, seconds; video ratio is 1.0204 on all 17, no frame lost)**

| File | Before | After |
|---|---|---|
| td_gpu2 / td_mac1 / td_gpu1 | 27.133 / 36.900 / 27.900 | 27.686 / 37.618 / 28.401 |
| td_fable1 / td_mac2 | 45.400 / 41.400 | 46.292 / 42.176 |
| td_openbot1 / td_zcode1 | 34.900 / 21.100 | 35.612 / 21.530 |
| space1 / space2 | 36.200 / 19.900 | 36.938 / 20.305 |
| history1 / history3 | 28.233 / 38.500 | 28.809 / 39.285 |
| world1 / world2 | 27.800 / 40.900 | 28.367 / 41.734 |
| Chronicle crop / board | 35.000 / 45.648 | 35.714 / 46.564 |
| World crop / board | 35.000 / 33.133 | 35.714 / 33.809 |

- **Sample to watch:** `E:\House\E\YOUTUBE\AI-PULSE\temp\pace098\tooldojo\td_fable1.mp4`
  (original: `E:\House\E\YOUTUBE\AI-PULSE-c8shorts\promo\c8\td_fable1.mp4`).
- **Sync:** word times in the new file are within a median 12 ms of original / 0.98 (td_fable1,
  td_mac1). Same frame and caption at the matching moment. Loudness unchanged (-14.8 LUFS).
- The uploaded `aC_UEvEmmj0` came from my first render: one frame is briefly held every 1.7 s and
  timing is within 17 ms. All other files are the corrected, even-timed render.

## 2. Did the channels use OpenMAIC?

**No channel uses the OpenMAIC app** (`E:\House\D\Temp\Open-Maic\OpenMAIC`). Nothing in the
project calls its folder or server. What exists is our own "OpenMAIC-style" board
(`factverse/explainer.py` + `assets/explainer/explainer.html`).

| Channel | OpenMAIC app | Our OpenMAIC-style board | Proof |
|---|---|---|---|
| ToolDojo (the main "AI Pulse" channel) | No | **No** | `origin/main` has no `factverse/explainer.py` and no `explainers` key |
| cl-world (World Mechanisms) | No | **Yes** | `channels/cl-world.json` `"explainers": true`; board Short `7a0ig_ROrUA` in `state/cl-world/release.jsonl` |
| cl-history (Chronicle Lane) | No | **Yes** | `channels/cl-history.json`; board Short `v0jgfR_oPik` in `state/cl-history/release.jsonl` |
| cl-space (Starward) | No | **Switched on, no board seen yet** | `channels/cl-space.json`; no board row in its release log |
| Radar Live | No | No | |
| cl-money | not a channel | | empty output folders, no channel file |

- Long videos on the clones: the board was switched on 5 Dec 11:43 IST
  (`factverse/ai_pipeline.py:613`, `:2822` in the clones tree), after that day's renders. **No
  published long video has it yet.**
- `feat/maic-explainers` is a separate, unmerged branch. No daily run uses it.

## 3. Branches: what to push and merge

I cannot push (the guard blocks it). Run these in PowerShell, in order.

**1. ToolDojo Shorts swap - before 15:00 IST, 6 Dec.** No PR. Never merge this branch.
```
git -C E:/House/E/YOUTUBE/AI-PULSE push -u origin shorts-pace-replace
```
- It runs "ToolDojo - swap scheduled Shorts" on GitHub (Actions tab). For each Short it uploads
  the new file with the same title, translations and time, then takes the old one off the
  schedule. Nothing is deleted. A Short within 45 min of publishing is left alone.
- Check afterwards:
```
git -C E:/House/E/YOUTUBE/AI-PULSE fetch origin shorts-pace-replace
git -C E:/House/E/YOUTUBE/AI-PULSE show origin/shorts-pace-replace:promo/pace/result.json
```
- Every row should say `swapped`. `BOTH_SCHEDULED_CHECK_STUDIO` means unschedule one copy by hand.
- The 7 Shorts get new video ids.

**2. growth-c6-1205** (already pushed). Open, create PR, merge:
https://github.com/Dev-Shivam-05/AI-PULSE/compare/main...growth-c6-1205?expand=1

**3. Shorts pace** - push, then PR and merge after number 2:
```
git -C E:/House/E/YOUTUBE/AI-PULSE push -u origin feat/shorts-pace-098
```
https://github.com/Dev-Shivam-05/AI-PULSE/compare/main...feat/shorts-pace-098?expand=1

**4. Live: broadcast stays up after a network drop** (your 30 Nov decision, never pushed):
```
git -C E:/House/E/YOUTUBE/AI-PULSE push -u origin v3-live-autostop-off
```
https://github.com/Dev-Shivam-05/AI-PULSE/compare/main...v3-live-autostop-off?expand=1

**5. Clone Shorts pace** (already running on this PC; this is the backup copy). Base is
`v3-clones-clean`, not main:
```
git -C E:/House/E/YOUTUBE/AI-PULSE-clones push -u origin feat/shorts-pace-098-clones
```
https://github.com/Dev-Shivam-05/AI-PULSE/compare/v3-clones-clean...feat/shorts-pace-098-clones?expand=1

Numbers 2, 3 and 4 merge cleanly in that order (checked with `git merge-tree`; the combined
result was not test-run).

**Wait on these**

| Branch | Why |
|---|---|
| `growth-a2-1206` (local) | The other chat's, still in progress. Use its report. It will conflict in `config.json`: keep `"recovery_cohort": false` and add `"tool_first": true` |
| `feat/maic-explainers` (pushed) | Waits for your look at the two samples. Will conflict in `tests/conftest.py`: keep both blocks. [PR link](https://github.com/Dev-Shivam-05/AI-PULSE/compare/main...feat/maic-explainers?expand=1) |

**Do not push or merge**

| Branch | Why |
|---|---|
| `v3-clones` (local, 13 unpushed) | **Do not push.** Old copy that still holds the private prompt and ChatGPT screenshots |
| `growth-c8-shorts`, `shorts-pace-replace` | Upload triggers carrying video files |
| `v3-clones-clean`, `origin/v3-clones` | Clone code; not for main |
| `origin/v3-live-keeper-dispatch` | Conflicts with C6; its live code already runs from the main folder |
| `origin/v3-fix-publish-day-guard` | Already in main |
| `promo-live-1201`, `promo-venues-20261201` | Old promo helpers |

Do not switch branches or discard changes in `E:\House\E\YOUTUBE\AI-PULSE`: the live runs from
uncommitted files there.

## 4. Live broadcast

**State at about 22:00 IST**
- **ToolDojo is streaming from the PC but is NOT public.** `@tooldojo/live` shows the channel
  page.
- It was public today 04:35-10:54 and 18:33-20:27 IST.
- **Why it dropped:** the network failed at 20:28, the broadcast ended, and the PC could not ask
  GitHub for a new one (`logs/radar_live.log`: "no GitHub credential in git").
- The "keeper" workflow (`live_broadcast.yml`) last ran 18:12 IST, successfully. It is set to every
  15 minutes but GitHub runs it only a few times a day.
- **Starward live:** today's 06:30 run stopped - live streaming is not enabled (phone not verified).
- **World Mechanisms live:** today's 18:30 run stopped - it needs 3 h of public videos and has 0.
- **Chronicle Lane live:** has not run yet (next 6 Dec 18:30).
- **Narration** is still the fixed template. At 13:00 there was no Groq key on this PC; I did not
  re-read `.env` (that command was denied).

**ToolDojo - to get it live every day** (each under 2 minutes)
1. Merge PR number 4 (and number 2 for the new title).
2. Sign in to GitHub once on this PC, so the live can start its own broadcast. This stores a
   GitHub token on the PC:
```
git credential-manager github login
```
3. Restart only the stream session (the runner starts a new one in about 30 s):
```
Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object CommandLine -match 'run_long\.py' | ForEach-Object { taskkill /PID $_.ProcessId /T /F }
```
4. After 3 minutes open https://www.youtube.com/@tooldojo/live. You should see the live video.
   - If not: [live_broadcast.yml](https://github.com/Dev-Shivam-05/AI-PULSE/actions/workflows/live_broadcast.yml)
     -> Run workflow, then repeat step 3.
5. Daily: nothing. The task "ToolDojo Live daily" runs 05:56 and at logon. Glance at the `/live`
   page each morning.
- One catch with auto-stop off: YouTube may not save the replay of a broadcast longer than 12 h.

**Groq key for live narration**
1. https://console.groq.com -> API Keys -> Create.
2. Add this line to `E:\House\E\YOUTUBE\AI-PULSE\.env`: `GROQ_API_KEYS=<your key>`
3. Run the step 3 restart command.
- Groq counts limits per organisation, not per key. A second key from the account Chronicle
  Lane writes with shares its daily budget.

**Clone channels - phone verification**
1. Open each channel's own Chrome, sign in if asked, and verify:
```
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --user-data-dir="$env:USERPROFILE\.claude-os\yt-profiles\cl-space" https://www.youtube.com/verify
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --user-data-dir="$env:USERPROFILE\.claude-os\yt-profiles\cl-history" https://www.youtube.com/verify
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --user-data-dir="$env:USERPROFILE\.claude-os\channel-profiles\cl-world" https://www.youtube.com/verify
```
- **One phone number covers at most 2 channels per year**
  ([YouTube help](https://support.google.com/youtube/answer/171664)). Three clones need 2 numbers.
- First-time live activation can take up to 24 h.

| Channel | Phone / activation | What else it needs | Live slot (IST) |
|---|---|---|---|
| ToolDojo | working (it has been live) | steps 1-4 above | all day |
| Starward | **not done** | nothing: the task does a 5-min unlisted test, then goes public | 06:30 daily |
| Chronicle Lane | not confirmed; verify | 3 h of public videos (replay live) | 18:30 Sun, Mon, Wed, Fri |
| World Mechanisms | not confirmed; verify | 3 h of public videos (0 today; about 5 weeks at 4 videos a week) | 18:30 Tue, Thu, Sat |

A clone live beside ToolDojo shares this PC's upload speed and memory. Check both pages the first day.

## 5. What changed and what was checked

**Commits** (account on this device only, nothing pushed)
- `feat/shorts-pace-098`: `factverse/pace.py`, `shorts.py`, `native_short.py`, `config.json`,
  `scripts/pace_shorts.py`, `scripts/pace_replace_ci.py`, `pace_replace.yml`, tests, spec
  `docs/spec/ai-pulse-v3-shorts-pace.md`.
- `feat/shorts-pace-098-clones`: the same pace code, `clone_short.py`, `scripts/pace_swap_clone.py`.
- `shorts-pace-replace`: the 7 slower files and the swap plan.
- Not in git: `temp/c8_shorts/make_short.py` now cuts at 0.98 on the GPU (backup `.bak-pace`).

**Checks**
- Main branch tree: 419 tests passed (6 files). Clone tree: 465 passed, then 81 after the last fix.
  The full suite was not run (the live is streaming on this PC).
- Real runs: the caption pass (caption moved from 1.000 s to 1.0204 s) and edge-tts at old and new
  rate (ratio 1.020).
- Starward swap read back from YouTube: new scheduled 23:45, old unscheduled.
- **Not tested on real YouTube:** the ToolDojo CI swap (fake-API tests only).
- Encodes used the GPU. The speech-to-text sync check ran on CPU (`cublas64_12.dll` is missing).
