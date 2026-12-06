# Director report A1-1206b - executing the monetization plan - 6 Dec 2026

Branch `growth-a1-1206b` (worktree `E:/House/E/YOUTUBE/AI-PULSE-a1b`) = `growth-a2-1206` + this
work + today's `origin/main`, merged. Not pushed. Nothing uploaded, published, bought or signed
up for. No owner service was stopped; the ToolDojo live was never touched.
Owner steps: **`docs/OWNER-STEPS-A1-1206b.md`** (10 steps, each 2 minutes or less).

## Answer
- **Fan funding is ready except the part that needs your login.** YouTube's own fan funding
  (memberships, Super Thanks) needs 500 subs + 3,000 h, so today it can only be a tip page outside
  YouTube. The code adds the support line to every new ToolDojo description and pinned comment
  the moment a Ko-fi link is in `config.json`, and does nothing until then.
- **Approved schedule changes are live on this PC:** Space and World paused, Chronicle Lane
  1 explainer a week (Mondays 07:30).
- **`tool_first` is merged with today's main on this branch:** 1,029 tests pass. It acts only
  after you merge the PR.
- **The Monday report runs by itself** every Monday at 09:00 IST and was dry-run through Task
  Scheduler today.
- **S12 and S13 are built.**

## Executing now (no owner step needed)

| Item | Where | Money impact (honest) |
|---|---|---|
| Space + World new renders paused | tasks `AI-PULSE Clone cl-space` / `cl-world` disabled 10:47 IST; already-scheduled videos untouched | Rs 0 direct; 11 fewer render runs a week in total with the Chronicle change (was 12: 3 channels x 4 days, now 1), PC time for ToolDojo, the only lane with demand |
| Chronicle Lane 1 explainer a week | `AI-PULSE Clone cl-history` now Mondays 07:30 (was Mon/Tue/Thu/Sat) | Rs 0 now; quality over volume (5 of its videos are held for false claims) |
| Monday report | task `AI-PULSE Monday report`, Mondays 09:00 IST, priority 7; output `E:\House\E\YOUTUBE\reports\monday\monday-<date>.md/.html` | Rs 0 direct; it is the week-4 "on pace or not" decision |
| Ex-ante fan-funding code | `factverse/support.py` | 0 until step 1-4 of the owner file |

## Waiting for the owner

| Step (owner file) | Why it is yours | Expected money impact |
|---|---|---|
| 1-4 Ko-fi page + payout + paste text + send link | account creation and payout need your identity | **Small**: assumption, not data - 1 tip per ~5,000 views at Rs ~250 gives ~Rs 75-150 a month at today's ~1,550 views a week. It starts the habit; real fan funding (YouTube) is 475 subs away |
| 5 channel header link | Studio login | part of the above |
| 6 end screen on `4MTEDi4MdnQ` (58% of all long-form watch time) | end screens are Studio-only | **Highest of the list**: subscribers are the binding gap (25/500). If it adds even 1 sub per 1,000 views on its 622 views a week, that is +2-3 subs a month (+30% on today's 8.9 a month) - assumption |
| 7 pinned comment there | Studio login | small, with step 4 |
| 8 live-chat message | needs you in the live chat | small |
| 9 push + PR `growth-a1-1206b -> main` | nothing reaches main without you | `tool_first`: plan estimate 20-50 qualified h a month after 3 months (plan s3, S1) |
| 10 re-register the Monday report from main | after the merge | - |

## What changed (commits)

| Commit | What |
|---|---|
| 7b4b1a2 | `factverse/support.py` (support line, https only, idempotent, never cuts the description, never raises; added before the upload, so nothing new can raise in the double-publish window), `factverse/demand.py` (S12 rank + S13 packaging list), `scripts/monday_report.py` + `.ps1`, config `support_url` "" / `support_text` "" / `demand_rank` true, conftest pin, 17 tests |
| 5722739 | merge of `origin/main` (so the PR is tested as main will look) |
| 03ed2e5 | `docs/OWNER-STEPS-A1-1206b.md`, plan section 14 |

## Checks run
- **Tests on the merged tree:** all 33 test files, run file by file at BelowNormal priority with a
  watchdog, because the live plus another session's whisper job left only 3.7-5.7 GB of free
  commit memory.
  - Result: **1,029 passed, 0 failed.**
  - Two whole-suite attempts were stopped by my own guard at 2.5 GB free commit. Nothing failed
    in them.
- **Monday report:** a real run on `origin/main` data, plus one run through Task Scheduler
  (rc 0, git fetch worked without login). Today's numbers:

  | Measure | Value |
  |---|---|
  | Qualified hours a week | 15.7 (target 20 at week 2) |
  | Subs gained in 7 days | 2 (target 3) |
  | Median 7-day views per new tool video | 44 (target 50) |
  | 2027 readiness score | **36%** |
- **S12 measured on real candidates:** of the 38 feed candidates in `state/shadow_queue.jsonl`,
  **0 would have moved.**
  - The first rule (one shared word) matched 3 of them, all wrong. For example, it tied a
    bare-metal "UEFI" LLM to the "nv uefi unlocker" searches.
  - The rule now needs every distinctive word of a search phrase. Both false matches are pinned
    in tests.
  - Real value: it fires when a feed brings another tool from the gpu-unlock search cluster
    (917 search views/28 d).
- **S13:** no Analytics snapshot carries Reporting API reach rows (0 of 274). CTR is therefore
  "not available", and the list ranks by search views.
  - Only finding: the Linux follow-up `HqDUpWRuh0A` lacks its top phrase "nvidia linux".
  - That is 2 views, so it is not worth an owner step yet.
- **Merge check:** `git merge-tree` against a3, c8-shorts and shorts-pace-098 is clean.
  - `feat/maic-explainers` (conftest) and `v3-live-keeper-dispatch` (live_broadcast) conflict
    with **main itself**, not with this work.

## GPU hour (14:00-15:00 IST) - gate failed, benchmark refused itself, no model loaded

| Check | Required | Measured |
|---|---|---|
| Free VRAM (nvidia-smi) | 5.5 GB for whisper large-v3 float16 | **2.4 GB** (5.6 of 8 GB in use: PIS speech server on 8791 = PID 4204, desktop apps, the live) |
| Free commit | >= 5 GB | 18.9 GB - passed |
| One job, BelowNormal | yes | yes (the only heavy job started; priority set BelowNormal) |

- **Preflight at 13:39** (`benchmark_8gb.py preflight --need-vram-gb 5.5`): `go: false`, same
  reason.
- **The run itself** started at 14:00:03 (whisper large-v3 float16 on `ch00.wav`, Silk Road
  chapter 0 with its script as the WER reference). It refused before loading or downloading
  anything and ended at 14:00:07.
  - Evidence: `state/benchmarks/whisper-large-v3-float16/20261206-140003.json`, status `REFUSED`.
  - Guards on the run: hard stop at 14:55, stop below 3 GB commit, model cache on E:.
- **Nothing was stopped:** not the live encoder, not the PIS speech server.
- **Measured numbers: none.** Not one speed or VRAM number exists yet, so no "Will It Run on 8GB?"
  video can be made.
- **What unblocks it:** one hour in which the PIS speech server is paused, which is your call
  under the PC rule. Or a smaller test (e.g. whisper small) that fits in 2.4 GB. That one would
  not answer the series question, so I did not run it as a substitute.

## Not done / decisions I made
- **On-screen live CTA and video narration CTAs are unchanged:**
  - The live's subscribe line is the reviewed wording.
  - A spoken money ask below 500 subs costs viewers.
  - Subscribers, not tips, are the gap.
- **Supporter page on GitHub Pages was not built:** the Ko-fi page is the supporter page. A second
  page would only add a link hop.
- **Clone descriptions:** the clone code lives on `v3-clones*` branches. After this merges, a clone
  gets the line by setting `"support_url"` in its `channels/<id>.json`.
- **The sleep edition is not scheduled:** "upload sleep" stays pending.
- **Restore the clone tasks with:** `Enable-ScheduledTask -TaskName "AI-PULSE Clone cl-space"`
  (and `cl-world`). The old XML is in `E:\House\E\YOUTUBE\a1b-task-backup`.
- **The Director message opened with a cut-off Hindi note** about query analysis and transcripts
  turned into tasks not showing up. It reads like a PIS-app request, not A1. It was not acted on
  here.
