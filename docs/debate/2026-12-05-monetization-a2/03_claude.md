ROUND 3 - final check of the written plan

I turned rounds 1-2 into the plan below (docs/strategy/MONETIZATION-1206.md). Facts you did not have in round 2:
(1) Only about 2 of the 8 GB VRAM is free on this PC tonight: the owner's own speech-recognition server, desktop apps and the live share the GPU. I will not stop the owner's services, so no benchmark ran tonight; the plan asks the owner for a daily 1-hour test window.
(2) On 2026-11-30 the owner ordered "back to daily posting" (commit df7f591 turned the 3-a-week cohort off). So instead of suspending lanes I built tool_first: every day with a tool candidate is a tool day; news/evergreen/roundup/debate only run on a day with no tool candidate. Daily cadence kept.
(3) Tonight's render is the Chronicle Lane sleep pilot. The first writer draft read like an encyclopedia; an LLM checker then removed 80-90% of some chapters (it flagged scene framing). I replaced it with: extract 30 facts per chapter, each with a quote that must string-match the Wikipedia article (28-29 of 30 pass), the writer may use only those facts plus non-factual journey framing, a checker against the short fact list, and code drops any number not in the facts.
(4) The owner set all three clones public on 2026-12-05, so pausing space/world is written as an owner decision, not done.

Please answer by number: (a) anything in the plan that is wrong, unsafe or contradicts rounds 1-2; (b) anything missing that the owner will need in the morning; (c) is the sleep-edition accuracy design sound, and what would you add before the first upload; (d) is "December 2027 stretch target" the right way to state the date to the owner. Keep it short. End with the list of points still open.

THE PLAN:

# Monetization plan - AI Pulse channels - written 2026-12-05/06 night (chat A2)

Owner's order: "So much time has passed and the channel is still not monetized. Make the complete
strategy ... It has to happen, any way. We have a GPU - use it ... we need the best output."

Inputs: measured data (section 1), 11 + 4 candidate strategies (section 3), two ChatGPT review
rounds (`docs/debate/2026-12-05-monetization-a2/`), the existing plans (`docs/STRATEGY.md`,
`CLONES-MONETIZATION-PLAN.md` on `v3-clones-clean`, `docs/growth/DIAGNOSIS-2026-12-05.md`).

## 0. The answer in eight lines

1. **No channel can be monetized before 1 Feb 2027**, and at today's rate none ever will: ToolDojo
   makes ~66 qualified watch hours a month; fan funding needs ~250 a month for a year, ads ~667.
2. **First target: fan funding (500 subs + 3,000 h).** From 1 Feb 2027 ads need 8,000 h (verified on
   YouTube's blog), so ads are the second target.
3. **One lane has demand: tool tutorials found by YouTube search** (median 88 views vs 4-8 for
   news/evergreen/roundup; one gpu-unlock video = 58% of all long-form watch time).
4. **ToolDojo becomes "AI tools tested on real, affordable hardware".** CI keeps posting daily but
   every day with a tool candidate is a tool day (`tool_first`, built tonight); this PC adds a
   GPU-measured series, "Will It Run on 8GB?".
5. **Clones: focus on Chronicle Lane only**, with a weekly 60-90 min calm "history for sleep"
   edition: the only format where a small audience can produce hundreds of hours. Space and World
   pause new renders (owner's word needed: you set all three public on 5 Dec).
6. **Live stays >= 12 h a day (your rule)** in two archived sessions, and its content moves from a
   board to recorded real tests as that library grows.
7. **Honest date: fan funding is a stretch target for December 2027**, only if ToolDojo reaches
   ~60 qualified h and ~10 subs a week by end of January 2027. Week 4 (2 Jan 2027) says if we are on pace.
8. No fake engagement, no new blocking gates, nothing published beyond the existing schedules tonight.

## 1. Where each channel stands (measured 5 Dec 2026)

### The rules (read on YouTube's own pages on 5 Dec)

| Tier | Subscribers | Plus (either) | Source |
|---|---|---|---|
| Fan funding (memberships, Super Thanks, Shopping) | 500 | 3 public uploads in 90 days AND 3,000 watch hours / 365 days, or 3M Shorts views / 90 days | support.google.com/youtube/answer/13429240 |
| Ads, today | 1,000 | 4,000 watch hours / 365 days, or 10M Shorts views / 90 days | support.google.com/youtube/answer/72851 |
| Ads, new applicants from 1 Feb 2027 | 1,000 | **8,000** watch hours / 365 days, or **20M** Shorts views / 90 days | YouTube blog, 10 Aug 2026 ("YPP updates 2027") |

- The 8,000-hour note in the clones plan is **correct**. Fan-funding thresholds "remain unchanged".
- YouTube does not say whether a fan-funding member keeps the old 4,000-h rule when it later
  reaches 1,000 subs, or whether an application sent before 1 Feb keeps it. Neither matters for
  the next 12 months: no channel can reach 4,000 h in 58 days honestly.
- Counted hours: public long-form videos and live streams kept as a public VOD. Not counted:
  Shorts-feed hours, private/unlisted/deleted videos, streams with no VOD, streams of 12 h+ that
  YouTube does not archive.

### ToolDojo (@tooldojo)

| | Now | Fan funding | Ads (from 1 Feb 2027) |
|---|---|---|---|
| Subscribers | 25 | 500 (gap 475) | 1,000 (gap 975) |
| Watch hours / 365 d | 114 | 3,000 (gap 2,886) | 8,000 (gap 7,886) |
| Shorts views / 90 d | 2.7K | 3M (1,100x) | 20M |
| Rate, last 28 days | 66 qualified h, +7-9 subs a month | needs ~247 h a month for 12 months, ~40 subs a month | needs ~658 h a month |
| Date at today's rate | | **never** (the 365-day window holds ~800 h at 66 h a month) | **never** |

`py -3 scripts/ypp_gap.py --git origin/main` reproduces this table (built tonight, 6 tests).

What the 175 published videos say (lifetime, Analytics collector 5 Dec):

| Lane | Videos | Mean views | Median views | Watch minutes per video |
|---|---|---|---|---|
| **tool** (teach one tool) | 12 | **626** | **88** | **227** |
| Shorts | 94 | 110 | 46 | 7 (does not count) |
| news | 33 | 28 | 8 | 9 |
| evergreen essay | 31 | 8 | 6 | 5 |
| roundup | 5 | 5 | 4 | 0 |

- One tool video, "gpu-unlock for GeForce RTX" (29 Oct), holds **58% of all long-form watch
  minutes**; 93% of its views come from **YouTube search** ("gpu unlock" 536 searches in 28 days,
  "gpu unlock github" 147, "how to install gpu unlock" 56, "nv uefi unlocker" 35...). Without it the
  tool lane averages 111 views.
- Viewers watch **~0.36 minutes per view** of a 4-6 minute tool video. That, not the view count,
  is why the hours never come.
- The live gives **41% of the qualified minutes** from 1.4% of the views: 118 live views in 28 days
  watched 12.8 minutes each on average. Few people find it, but those who do stay.
- Views are falling: 3,393 a week mid-November, ~1,550 a week since. Subscribers per 1,000 views:
  0.84. Returning viewers: 0.8%.

### Clone channels (Data API with their own tokens, 5 Dec 21:55 IST; created 4 Dec)

| Channel | Subs | Public now | Scheduled | Views | Rate |
|---|---|---|---|---|---|
| Chronicle Lane (history) | 1 | 1 long (8:56) | 3 Shorts | 0 | none yet (1 day old) |
| Starward Explained (space) | 1 | 1 long (8:08) + 1 Short | 2 Shorts | 3 | none yet |
| World Mechanisms | 0 | 1 long (7:44) | 2 Shorts | 0 | none yet |

- Their Analytics API answers 403 (not enabled in their Cloud projects): first real rate = Data
  API counts on day 14.
- 13 of their videos are held private by the release gate, 5 of them on Chronicle Lane for false or
  unsupported claims. **Accuracy is the binding constraint for the clones, not volume.**
- The modelled base case on file (605-712 days to ads) assumes 2-3x ToolDojo's average views. If
  they perform like ToolDojo, none qualifies within 3 years.

## 2. Why it has not happened (diagnosis in one table)

| Cause | Evidence | Fix in this plan |
|---|---|---|
| Most uploads answer nobody's search | news/evergreen/roundup medians 8/6/4 views | `tool_first`: tool lane every day it has a candidate |
| Viewers leave in ~20 s | 0.36 min per view on 4-6 min tool videos | result in the first 10 s, real measurements, 5-8 min pilots |
| Nothing is genuinely ours to show | README scrolls, stock clips | GPU-measured tests on this PC (evidence manifests) |
| No reason to come back or subscribe | 0.8% returning, 0.84 subs / 1,000 views | named series + "next test" promise + replies |
| Effort spread over 4 channels and a live from one PC | 3 clones at 0 views, 13 held videos | one clone, one format; live content from the test library |

## 3. Strategies considered (expected at month 3; review-adjusted)

Hours = videos x views x minutes per view; (A) = assumption. Full table and reasoning:
`docs/debate/2026-12-05-monetization-a2/strategies.md`.

| # | Strategy | Qualified h / month | Subs / month | Cost | Verdict |
|---|---|---|---|---|---|
| S1 | Search-led, GPU-tested tutorials (ToolDojo) | 20-50 conservative, 50-120 improved (ChatGPT's scenarios) | 2-6 / 6-18 | Rs 0; ~10 PC-h a week | **Primary** |
| S2 | Own the breakout search cluster (gpu-unlock, debloat macos) | 100-150 while it lasts (A) | ~10 | Rs 0 | Yes, distinct follow-ups only, labelled "From the docs" |
| S3 | 45-90 min courses from tested segments | 30-200 accumulating (A) | 3-8 | 3-5 GPU-h each | After 6 validated tutorials |
| S4 | Live GPU test bench | 36-108 (A) vs 25 now | 1-3 | GPU 12 h a day | Merged into the 12-h live (section 4C) |
| S5 | One clone (history) with weekly sleep editions | 20-360 (A) | 2-25 | ~8 PC-h a week | **Yes, Chronicle Lane only** |
| S6 | Shorts volume for 3M / 10M views | 0 (Shorts hours do not count) | 5-15 | high | No; Shorts = funnel |
| S7 | Hindi ToolDojo | 10-100 (A) | 5-30 (A) | new channel | Deferred until the English format works |
| S8 | OpenMAIC board lessons | 5-20 | 1-3 | Rs 0 | Only where a search need is shown |
| S9 | Honest external traffic (tool authors, communities) | +20-30% on S1 (A) | +2-5 | owner 2 min a post | Manual, genuinely useful posts only |
| S10 | GPU quality multiplier (real captures, measured numbers) | multiplier, not a lane | | Rs 0 | Inside S1 |
| S11 | Return engine (series, end screens, replies) | +5-15% (A) | +20% (A) | Rs 0 | Raised priority |
| S12 | Search-demand feedback (our own search terms every Monday) | +25-50% search views (A) | | Rs 0 | Yes (next build) |
| S13 | Packaging engine (CTR per video, 2 titles / 2 thumbs) | +10-30% on improved videos (A) | | Rs 0 | Yes (next build) |
| S14 | Own one audience: three series | returning 0.8% -> 2-3% (A) | 2-4 / 1,000 views (A) | Rs 0 | Yes |
| S15 | Originality / evidence ledger per video | protects YPP review | | Rs 0 | Mandatory |

## 4. The chosen plan

### 4A. ToolDojo: "AI tools tested on real, affordable hardware"

**Track 1 - daily CI video (automatic, built tonight, needs the merge):**
- `tool_first: true` (factverse/ai_pipeline.py `decide_format`): every day with a tool candidate is
  a tool day, Sunday and Wednesday included. News / evergreen / roundup / debate run only on a day
  with no tool candidate. Your daily cadence (decision of 30 Nov) is kept; no new gate can block a day.
- Repo tutorials keep the label "From the docs - not tested by ToolDojo".

**Track 2 - "Will It Run on 8GB?" (made on this PC, from week 1):**

| Rule | Value |
|---|---|
| What is tested | MODEL FILES (GGUF, CTranslate2) through an allowlist of trusted runtimes: official llama.cpp CUDA release (version pinned + SHA-256), faster-whisper (already works here), Kokoro ONNX. Never a random GitHub repo, never `trust_remote_code`, never pickle weights, never model-written shell commands. |
| Measured | load time, prompt and generation tokens/s (1 warm-up + 3 runs: median, min, max), first-token latency, peak VRAM, peak RAM and commit, full/partial/CPU offload, 5 fixed practical tasks with a written scoring rule |
| Evidence | `state/benchmarks/<model>/<run>.json`; every on-screen number is read from it; a missing value shows "Not measured" |
| Length | 5-8 minutes; question at 0:00, real output + GPU numbers by 0:12, hardware/config by 0:20 |
| Titles | `Can <Model> Run on 8GB VRAM? RTX 3070 Ti Test` / `<Model> on RTX 3070 Ti 8GB - Speed & VRAM Test` / `<A> vs <B> on 8GB VRAM - Real Benchmarks` / `<Model> on 8GB VRAM - Where It Runs Out of Memory`; "Tested" only with a manifest |
| Thumbnail | 1280x720, 2-4 words, the measured number from the manifest, readable at 160x90 |
| First three | (1) Qwen3.5 4B on RTX 3070 Ti 8GB - Speed & VRAM Test, (2) Can Qwen3.5 9B Run on 8GB VRAM? Real GPU Test, (3) Best Local LLM for 8GB VRAM? Qwen 4B vs 9B Tested. Then: whisper large-v3 on RTX 3070 (the faster-whisper README benchmarks this exact GPU - we reproduce and explain), deepseek r1 7b, gemma 4 e4b. Each search phrase is checked against our own search terms and HF downloads first. |
| Upload | like C8's Shorts: the MP4 goes on an upload branch, CI uploads it private + publishAt with the existing secret (this PC has no ToolDojo token, by your rule) |
| Shorts | one per tutorial, cut from it (A1 owns narration speed) |

**Blocker found tonight:** only ~2 of the 8 GB VRAM is free on this PC (your PIS speech
server, desktop apps and the live share it), and free commit is ~6 GB while the live runs. A test
under those conditions would measure the wrong thing and could crash the live. Tests need a
**daily 1-hour window** in which the PIS ASR server is paused and the live is between sessions
(owner task 5). Until then Track 2 cannot start; Track 1 runs anyway.

### 4B. Chronicle Lane (history): one clone, one strong format

| Rule | Value |
|---|---|
| Weekly | 1 explainer (existing pipeline, 12-20 min target) + 1 "history for sleep" edition, 60-90 min |
| Sleep edition | original script per chapter (one Wikipedia article each), 105-125 words a minute, chapters every 7-12 min, no music (generated soft brown noise), no sudden sounds, no hooks, no "keep it playing for watch hours" |
| Accuracy | `growth/sleep_edition.py`: facts are extracted with a **verbatim quote that must string-match the article** (no LLM can vouch for itself), the writer uses only those facts, a checker drops any sentence the facts do not support, and any number not in the facts is dropped by code |
| Visuals | Wikimedia Commons stills with free licences, slow pans, credits in the description |
| Not allowed | stitching existing explainers into a "sleep" video; 3-hour editions before 60-90 min retention is proven |
| Space + World | pause NEW renders (tasks below); keep channels, keep everything already scheduled; reconsider at week 8 |

Pilot built tonight: "The Silk Road for Sleep" (see `docs/director-report-A2.md` for its path,
length and QA). It is a local file, not uploaded.

### 4C. Live: >= 12 hours a day, but worth watching

- Your rule stays: at least 12 h of public live every day.
- Two sessions of ~6 h 15 min instead of one 11.45 h block: 06:00-12:15 and 17:30-23:45 IST
  (US evening + India evening), each archived, leaving a daytime window for renders and tests.
  Needs broadcasts on demand (the keeper fires ~4 times a day): blocked until this PC can dispatch
  the keeper (GitHub sign-in, see C6 report).
- Content per hour, as the test library grows: target 24 min recorded tests (labelled
  `RECORDED TEST - <date> - RTX 3070 Ti 8GB`), 18 min comparisons, 12 min board, 6 min recaps.
  No identical recorded segment twice in a session or across the two daily sessions
  (broadcast-content ledger). Until there is enough library, the board stays and this is a known gap.
- Title: `AI Tools on 8GB VRAM - Live Radar & Recorded GPU Tests`; permanent footer:
  `Automated live broadcast - Recorded benchmarks - Current Radar data`; CTA "Subscribe to see
  which AI models actually work on 8GB GPUs", 6 s after a result, at most every 8 min.
- Measure: qualified hours per broadcast hour, subs per 100 broadcast hours, unique editorial
  minutes per hour. If two revisions bring no gain, that result goes to you: the 12-h rule is your
  decision, not proof that 12 h is the best use of the PC.

### 4D. Shorts

One Short per tutorial, cut from it, only as a funnel. Stop if subscriber conversion stays below
1 per 1,000 Shorts views at week 8.

## 5. Weekly targets (read every Monday)

The three numbers: **qualified hours this week** (long + live VOD), **net new subscribers this
week**, **median first-7-day watch hours per new video, by format**.

| ToolDojo | Now | Week 2 (21 Dec) | Week 4 (2 Jan) | Week 8 (30 Jan) |
|---|---|---|---|---|
| Qualified hours / week | 15.4 | 20 | 35 | 60 |
| Net subscribers / week | 1.75 | 3 | 5 | 10 |
| Median 7-day views per new tutorial | ~88 lifetime | 50 | 100 | 150 |
| Tutorial average view duration | ~22 s | 90 s | 120 s | 180 s |
| Subs per 1,000 views | 0.84 | 1.5 | 2.5 | 4 |
| Returning viewers (28 d) | 0.8% | watch | 1.5% | 3% |

| Chronicle Lane | Week 2 | Week 4 | Week 8 |
|---|---|---|---|
| Sleep editions published | 1 | 3 | 7 |
| Median sleep-edition views (7 d) / avg view | measure | revise if < 30 views or < 5 min | scale if >= 150 views and >= 15 min |

**2027 readiness score** (decides "on pace or not" at week 4): for each future day, 100 x
min(subs / 500, hours in last 365 d / 3,000) at the current 14-day rate; take the best value before
31 Dec 2027. Below 100% at week 4 = we tell you plainly the channel is not on pace for 2027 and the
content is revised again (not more volume). Example: 35 h and 5 subs a week at week 4 = ~60%.

## 6. Kill and scale rules

| Strategy | Week 2 | Week 4 | Week 8 |
|---|---|---|---|
| Tested tutorials | capture quality + first retention | revise if median views < 50 or AVD < 90 s | scale (more GPU hours) if median 150 views and AVD 180 s |
| Search-cluster follow-ups | 1-2 distinct follow-ups | compare their search traffic | keep only if they add qualified hours |
| `tool_first` daily lane | delivery: 7 videos, 0 blocked days | median 7-day views per lane | revert to the mix if tool days do worse than the old median |
| Chronicle sleep | 1 published, analytics enabled | revise if < 30 views / < 5 min AVD | scale at 150 views / 15 min |
| Live | content ledger working | qualified h per broadcast hour vs baseline | report to owner if no gain after 2 revisions |
| Shorts | 1 per tutorial | subscriber conversion | reduce if < 1 / 1,000 |
| Space, World | paused | paused | reconsider only with spare PC hours and a proven format |

Overrides everything: a policy notice, a copyright claim, a security incident, or a fact error in a
published video stops that format until it is understood.

## 7. PC and GPU budget (one RTX 3070 Ti, ~6 GB free commit while live)

| Work | Hours / week | When |
|---|---|---|
| Real tests + recordings | 10 | the daily 1-h test window (owner task 5) |
| ToolDojo pilot renders | 6 | between live sessions |
| Chronicle Lane (explainer + sleep) | 8 | existing 07:30 task days + one sleep render |
| Live | 84+ (CPU encoder) | 06:00-12:15, 17:30-23:45 |
| Reserve | 8 | |

One heavy job at a time (lock), BelowNormal priority, NVENC, start only with >= 3 GB free RAM and
>= 4 GB free commit; stop a job if commit falls below 2 GB for 60 s.

## 8. What runs automatically after the merge

- Daily CI: ToolDojo video with `tool_first` (no owner step after the merge).
- Chronicle Lane: existing Mon/Tue/Thu/Sat 07:30 task + release gate (no change).
- Live: existing standing task "ToolDojo Live daily".
- Every Monday: `py -3 scripts/ypp_gap.py --git origin/main` + `python scripts/kpi_views.py`
  (a chat runs them; a scheduled report is the next build).
- Not yet automatic (next builds, in order): benchmark harness + Track 2 renderer, sleep-edition
  weekly task, search-demand feedback (S12), packaging engine (S13), live content ledger, readiness
  score in `ypp_gap.py`.

## 9. What you must do (each <= 2 minutes)

| # | Task | Why |
|---|---|---|
| 1 | Push and merge: `git -C E:/House/E/YOUTUBE/AI-PULSE-a2 push -u origin growth-a2-1206`, then open the PR growth-a2-1206 -> main. Merge growth-c6-1205 first (this branch is built on it). | `tool_first` acts only from main |
| 2 | Watch the first 2 minutes and one middle minute of `C:\a2work\silk_road\silk_road_sleep_v1.mp4`; reply "upload sleep" or what to change | first sleep edition goes up private, then the release gate schedules it |
| 3 | Reply "pause space world" (a chat then runs `Disable-ScheduledTask -TaskName "AI-PULSE Clone cl-space"` and the same for `cl-world`) or "keep all" | you set all three public on 5 Dec; this plan says one clone |
| 4 | In Google Cloud console of each clone's project: enable "YouTube Analytics API" | the clones' numbers stay blind until then (403) |
| 5 | Pick a daily 1-hour slot in which the PIS speech (indic-asr) server may be paused for a GPU test | "Will It Run on 8GB?" needs the whole 8 GB |
| 6 | Sign in to GitHub once on this PC (Git Credential Manager) | lets the live create its own broadcasts, so the two-session live can start |

## 10. Policy guardrails (unchanged, restated)

- No bought views, no sub-for-sub, no self-watching, no "watch-hour" services, no fake live claims.
- Every video has an evidence record: script and sources, tool/model version and hardware for
  tests, asset licences, voice/music licences, synthetic-content decision.
- AI voice is disclosed in the description; realistic synthetic scenes get YouTube's disclosure.
- Only truth, rights and a usable render may block publishing; style rules warn (lesson of the
  11-04 review).

## 11. Open points

- O13: whether a fan-funding member keeps the old ads rule (only YouTube can answer).
- Edge-TTS (Chronicle Lane's voice) commercial-use terms: unverified; Kokoro (Apache-2.0) is the
  fallback if needed. Music manifest for the live: not audited.
- Comment-reply automation (`comment_replies: true`): texts not audited tonight.
- The live's recorded-test library does not exist yet; 12 h a day cannot be filled with original
  tests for weeks. Stated as a known conflict, not solved by padding.
- `ypp_gap.py` spreads the expiry of old hours evenly; replace with real daily cohorts when the
  collector keeps 365 days.
