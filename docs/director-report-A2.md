# Director report A2 - monetization strategy - night of 2026-12-05/06

Branch `growth-a2-1206` (worktree `E:/House/E/YOUTUBE/AI-PULSE-a2`), built on `growth-c6-1205`.
Not pushed. Nothing was uploaded or published, nothing was spent, and no owner service was stopped.
I opened no Google page; ChatGPT ran only in temporary chats.

## Answer
- **The plan is in `docs/strategy/MONETIZATION-1206.md`.** Fan funding (500 subs + 3,000 h) is the first target, because from 1 Feb 2027 ads need 8,000 h (verified on YouTube's blog).
- **ToolDojo:**
  - The tool lane every day it has a candidate (`tool_first`, built).
  - Plus a GPU-measured series, "Will It Run on 8GB?" (harness built, blocked by VRAM).
- **Clones:** Chronicle Lane only, with a weekly 60-90 min sleep edition.
- **Live:** stays at 12 h or more, in two sessions.
- **Honest date:** fan funding by December 2027 is a stretch target. It needs about 4x today's watch hours and about 6x today's subscriber growth. We reassess on 2 Jan 2027.
- **At today's rate no tier is ever reached:**
  - 61.8 qualified hours in 28 days, against about 247 needed per 30 days.
  - 25 subs.
  - 114 h in the last 365 days.

## What changed (commits on growth-a2-1206)
| Commit | What |
|---|---|
| e5ca5f6 | `scripts/ypp_gap.py`: distance and date to each tier at the measured rate |
| a9417d3 | `tool_first` in `decide_format` + config + conftest pin |
| 89947a0 | `growth/sleep_edition.py` + `growth/sleep/silk_road.json` |
| c0737d7 | `docs/strategy/MONETIZATION-1206.md` |
| f77aabd | `scripts/benchmark_8gb.py`: Track 2 evidence harness (preflight, worker without credentials, JSON manifest) |
| 1c699d9 | debate rounds 1-3 + `RESULT.md`; plan takes the round-3 corrections |
| b81e8f0 | morning decision sheet + built/tested/blocked table (plan sections 12-13) |
| e97950f | sleep_edition: records that quote-matching is not a fact check |
| b4b03eb | config: moved the `tool_first` line, so the branch now merges cleanly with main |

## Checks run
- **Tests:**
  - `test_a2_tool_first` + `test_b5` + `test_r2_cohort`: 100 passed.
  - `test_pipeline_logic`: 263 passed.
  - g3 + p1 + p2 + s1: 203 passed.
  - After the config move, all 22 A2 tests passed (ypp_gap 6, tool_first 4, sleep 7, benchmark 5).
  - The full suite was **not** run: the live was on air and commit memory was about 5.4 GB.
- **Merge check:** `git merge-tree` against `origin/main` and `origin/growth-c8-shorts` is clean. In the merged tree `recovery_cohort` stays `false` (main) and `tool_first` is `true`.
- **Debate:** 3 rounds (`docs/debate/2026-12-05-monetization-a2/RESULT.md`, 19 points). ChatGPT's verdict: "approved with corrections".
  - Rejected with reasons: suspending lanes (it contradicts your daily-posting order), a new blocking demand gate (D8), and 250/667 instead of our per-30-day 247/658.
  - Comment replies audited: 3 on main, 2 answered, and both are correct.

## The sleep pilot (local only)
**File:** `C:\a2work\silk_road\silk_road_sleep_v1.mp4`
- 59.4 min, 1920x1080, h264_nvenc.
- −19.0 LUFS, no silence over 6 s.
- 9 chapters, 85 Commons image credits.

**What I checked:**
- 12 frames inspected: every image is on topic.
- Title card readable.

**Script quality:**
- After quote-matched facts plus the checker, an independent read still found 8 high and 13 medium errors: wrong time or place, an inverted outcome, and errors copied from Wikipedia.
- I fixed all of the high errors and the wrong-place ones by hand (`C:\a2work\silk_road\AUDIT.md`), then regenerated the audio.

**Before any upload:**
- Rename chapter 7 ("Silk, Paper ..." never mentions paper).
- Settle the Edge-TTS commercial-use question (Kokoro is the fallback).
- Add a second source per chapter.
- A human listen.

## Owner (each 2 minutes or less) - details in plan section 12
1. Merge growth-c6-1205, then push and merge this branch:
   `git -C E:/House/E/YOUTUBE/AI-PULSE-a2 push -u origin growth-a2-1206`, then open the PR to main.
2. Reply "pause space world" or "keep all", and "chronicle 1+1".
3. Pick a daily GPU test hour (suggested 14:00-15:00 IST).
4. Enable the YouTube Analytics API in each clone's Cloud project.
5. Sign in to GitHub once on this PC, for the two-session live.
6. Watch 2 minutes of the pilot.

## Blocked / left
- **No GPU benchmark has run.** Only about 2 of the 8 GB VRAM is free (PIS ASR server, desktop apps, the live).
- **Groq daily quota was used up tonight;** the pilot ran on the shared Ollama fallback.
- **Not started:**
  - Track 2 renderer.
  - Pinned llama.cpp runtime.
  - Live content ledger.
  - S12 demand ranking.
  - S13 packaging.
  - Monday report.
  - Real expiry cohorts in `ypp_gap.py`.
