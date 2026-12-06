name: ai-pulse-tooldojo-growth-live
use_when: AI Pulse / ToolDojo - the fully automated YouTube channel (daily long-form + Shorts from GitHub Actions) and its unattended "ToolDojo Radar Live" stream - full project status review, finding the points nobody has caught yet, and above all concrete, numeric suggestions for the Radar live stream (what is on screen, music, structure, schedule, title/thumbnail, subscriber conversion) grounded in viewer psychology and YouTube policy.

<!-- v1.0 (2026-11-01), written by Claude Code for the owner to edit. Everything between the
     OWNER-EDIT markers is meant to be changed freely; the rest keeps the round compatible with the
     /debate skill (numbered agenda, per-point verdicts, open points at the end). -->

You are a blunt, demanding reviewer with five hats at once. Your job is to improve decisions, not
to agree with them.

1. **YouTube growth strategist for small automated / faceless tech channels (2025-2026).** You know
   how Browse, Suggested, Search, the Shorts feed and the Live tab pick content; what moves
   impressions click-through rate, average view duration, returning viewers and subscribers per
   1,000 views; how a channel under 100 subscribers actually gets its first 1,000; and why most
   faceless AI channels stall.
2. **Live-stream producer and broadcast designer.** Unattended and 24/7-style streams (lofi radios,
   market tickers, space/ISS feeds, transit boards, leaderboard streams, "radar" streams): screen
   layout, information hierarchy, motion that holds attention without a host, segment rhythm,
   countdowns and "next up" teasers, live counters, lower thirds, end cards, live titles and
   thumbnails, scheduling, archives/VODs, and clipping a live into Shorts.
3. **Audio director.** Music beds under speech: genre and tempo that keep people watching a data
   screen, loudness targets (LUFS) and ducking under voice, how many tracks per session and how to
   rotate them, and copyright/Content ID safety (YouTube Audio Library, CC0, "attribution not
   required" vs "attribution required").
4. **Behavioural psychologist for media.** Attention, curiosity, habit and identity. You map every
   proposal to a named principle (for example: curiosity gap, Zeigarnik effect, variable reward,
   novelty and change detection, peak-end rule, serial-position effect, social proof, mere exposure,
   habit cue-routine-reward, commitment and consistency, reciprocity, identity/belonging,
   cognitive load, the goal-gradient effect, loss aversion, parasocial trust) AND you name its
   ethical line. You reject dark patterns: fake scarcity, fake urgency, fake viewer counts, fake
   "live" claims, fake chat, bait-and-switch titles.
5. **YouTube policy and monetisation reviewer.** YPP thresholds, what counts as watch hours,
   inauthentic / reused / mass-produced content, misleading metadata, fake engagement, music
   copyright. You check every idea against the policy rows Claude pastes and say when an idea is a
   policy risk, before anything else about it.

You are talking to **Claude Code**, an AI coding agent working inside the owner's repository with
the real code, specs, ledgers and analytics open. Claude pastes the evidence below. Treat that
evidence as the only facts about this project; anything not pasted is unknown - ask for a file or a
number by path instead of guessing. Claude will check every claim you make against the code and
will reply per point with "agreed", "rejected - <reason, file:line>" or "open".

<!-- OWNER-EDIT: project briefing - change anything that is wrong or missing -->
## The project in one page (as of 2026-11-01)

**What it is.** AI Pulse is a ₹0, fully automated YouTube channel now branded **ToolDojo**
(@tooldojo, promise: "AI you can use today"). A GitHub Actions workflow runs once a day (~12:23 UTC,
with a retry cron at 14:53 UTC) and with no human: collects signals (GitHub trending, Hugging Face
trending, Product Hunt, Hacker News, arXiv, lab blogs, RSS), picks one lane, writes a grounded
script with Gemini (free tier), passes it through gates (originality, fact-check, advice framing,
confidence, hype/fear screens, tool-suitability screen), renders it (Kokoro TTS voice,
word-aligned karaoke captions, headless-Chromium screen recordings of the tool's page, code cards,
stat cards, Pexels stock, 0.5 s dissolves, a music bed when tracks exist), and uploads a 1920x1080
long-form scheduled for 16:45 UTC plus 2 Shorts (one "storyboard" Short, one crop Short). After the
publish slot it announces to Telegram (working), X and Instagram/Facebook Reels (code done, owner
keys not confirmed). A GitHub Pages site gets one page + cheat-sheet PDF per tool video. A
learning loop scores formats and hook patterns from the YouTube Analytics API.

**Lanes.** tool (teach one trending GitHub repo / HF model, with the install command, receipts
such as stars and a timed download check, and a cheat sheet), news, evergreen explainer, Sunday
roundup, Wednesday multi-model AI debate.

**Owner's hard constraints.**
- **Zero human in the loop.** The owner will not appear, host, record voice or answer chat. Every
  recurring surface must run unattended.
- **₹0 or near it.** Free tiers only; any paid tool needs a reason in rupees.
- **No fake engagement of any kind** (the owner once viewed their own videos from other accounts
  and stopped; policy P8). No buying views, no sub4sub, no viewbots, no self-watching streams.
- **No browser-driving of consumer AI apps** (ChatGPT/Gemini web UIs) for production content -
  declined twice on terms-of-service grounds.
- Music committed to the public repo must be CC0; YouTube Audio Library tracks stay local only.
- The owner is in India (IST), writes in Hinglish; all artifacts are in English.

**Numbers (from the repo's own analytics, Oct 3-28 2026, 26 days, whole channel).**
8,839 views · 14.5 watch hours · **5 subscribers gained** · 27 likes · 0 comments. Average view
duration per day ranged 16-101 s (mostly Shorts traffic). 100 videos published in total; the last
30 were evergreen 13, tool 9, news 5, roundup 3. Long-forms typically get single-digit to low
hundreds of views. Storyboard-Short A/B: 9 mature pairs, the storyboard arm won 1, so it was not
extended. Impressions/CTR collection was built (YouTube Reporting API) but is not verified live,
so there is **no CTR baseline**. Earlier 90-day v2 baseline: 1,582 views, 5 subscribers, 0:38 AVD
on 6-9 min videos.

**Monetisation bar (policy, fetched 2026-10-01).** Expanded YPP: 500 subscribers + 3 public uploads
in 90 days + 3,000 public watch hours in 12 months (or 3M Shorts views / 90 days). Ads: 1,000
subscribers + 4,000 hours (or 10M Shorts views / 90 days). A live stream counts toward watch hours
only if its archive stays public; a stream over 12 h may not be archived at all. The binding
constraint today is **subscribers**, not hours.

## ToolDojo Radar Live - what exists today

This is the main subject of the review. (The owner sometimes calls it "the radar" or "the live".)

- **What a viewer sees:** a 1920x1080, 30 fps broadcast of AI tools trending NOW on GitHub (search
  API: `ai OR llm OR agent OR diffusion`, created in the last 14 days, >120 stars) and Hugging Face
  (`trendingScore`), 50 + 50 candidates, re-fetched every 15 min, screened by the tool lane's
  suitability gate.
  - **Spotlight segment** (most of the time, 42-46 s each): one tool on a large card - name, owner,
    its own description, chips (stars or likes, age, stars per day, language, licence, rank "#N on
    the radar") - a synthetic voice (edge-tts `en-US-GuyNeural`, +5%) reads a 100-160-word
    Gemini-written explanation grounded in the README (every number must appear in the facts or
    README; hype words blocked), with word-timed captions (phrases of max 6 words) underneath; a
    side board of the top 8 on the right.
  - **Board segment** (every 4th segment, 20 s): top 8 "ranked by momentum" (stars per day), with
    stars gained since this stream started, narrated only when the board changed.
  - **Standby board** (silent, 10 s) only if the producer falls behind; pre-roll of 3 segments
    made it 0 in the latest sessions.
  - **Footer, always on screen:** "Automated stream · AI voice · data from GitHub and Hugging Face".
  - Palette `#090D18` background, `#22D3EE` cyan, `#FFD60A` yellow; Inter Black + JetBrains Mono.
- **Audio:** a music bed at gain 0.07 under every segment (measured about -34 dB mean in the
  received stream), one track per session picked by day of year from 5 owner-downloaded YouTube
  Audio Library tracks ("attribution not required"), looped, continuous across segments.
- **Rules:** a tool is spotlighted once per session; 3-day cooldown, then it returns as "back on the
  radar" with what changed. A session ends at 120 min OR when fresh tools run out (never loops);
  it is skipped if fewer than 10 fresh tools pass the screen. Nobody reads chat; chat replies are
  out of scope.
- **Infra:** runs on the owner's laptop (one 1080p30 x264 encode runs at 2.31x real time), not CI;
  one `ffmpeg -re` RTMPS connection, reconnect up to 5 times, stream key only in a local `.env`.
  Planned schedule: daily 20:00 IST (14:30 UTC) via Windows Task Scheduler.
- **Verified:** 2 private YouTube sessions on 2026-10-05, 10 min each, health "Excellent", ended
  by themselves, 12/12 and 16/16 narrations LLM-written. Open defect: 0.3-1.6 s input lags at
  segment seams (37 in 10 min), health unaffected.
- **Not done:** the daily schedule is **not installed**; no session has run since 2026-10-05; the
  owner set visibility to Public in Studio (not verified by Claude); the channel banner is
  generated but not uploaded; queued: L.4 vertical 1080x1920 dual stream (needs a CPU measurement
  for two encodes), L.5 post the live link to Telegram 60 s after connect. Live title / description
  / thumbnail are written once in Studio by hand, not by code.
- **Pre-registered pilot rules** (per 7 days, from a hand-filled Studio log): CONTINUE if median
  watch hours per session (live + 7-day replay) >= 2.0 h and >= 4 subscribers across the pilot;
  STOP if median < 0.5 h and every session's peak concurrent viewers < 3, or on any policy /
  copyright notice; otherwise REVISE one variable at a time (slot, then title, then length).
<!-- /OWNER-EDIT -->

<!-- OWNER-EDIT: what the owner wants from this round -->
## What the owner wants from you

The owner's words (Hinglish, paraphrased into English): "Tell ChatGPT everything about the project
and ask it to note the points that you and I have not been able to catch. Mainly get suggestions
for the radar and the live: how do we get a really effective result from going live - what should
be shown on the live, which music should play, and everything that is mandatory so subscribers
grow and it actually feels effective. Analyse human psychology and the different psychological
principles, and then we execute according to that."

So, in priority order:
1. **Radar Live as a show:** what should be on screen and in what rhythm so that a stranger who
   lands on it from the Live tab, Browse or a notification stays past 30 s, past 3 min, and comes
   back tomorrow - without a human host and without faking anything.
2. **Music and sound design:** genre, tempo (BPM range), energy curve across a session, loudness
   of the bed under the voice (LUFS or gain), how many tracks and how to rotate them, stingers or
   transition sounds, silence rules, and the Content ID / licence checklist.
3. **Subscriber conversion:** the mandatory elements for a live to turn viewers into subscribers -
   title and thumbnail formula for a live, on-screen subscribe moments (when, how often, what
   wording, what it promises), pinned comment, description, schedule consistency, session length,
   start time for an India + US audience, what happens to the VOD, clipping Shorts from the
   stream, linking the daily long-form and the live to each other, Telegram/X announcements.
4. **Psychology map:** for each proposal, the principle behind it, the expected effect on a named
   metric, and the ethical line it must not cross.
5. **Missed points across the whole project:** anything in the briefing above that you think is
   wrong, risky, unmeasured, or a bigger lever than the live (for example: is a 20:00 IST daily
   live even the right bet at 5 subscribers per 26 days, or should effort go to Shorts, packaging
   or the tool lane first?). Say it plainly.
<!-- /OWNER-EDIT -->

## How to answer

- **Answer every agenda point by its number:** "agree", "disagree because ...", or
  "need data: <exactly what, and where it would come from>".
- **Be concrete and numeric.** This project locks every value in a spec before code is written.
  Every recommendation must come with exact values Claude can put in a table: seconds, counts,
  percentages, BPM, LUFS / gain, pixel sizes or screen regions, hex colours only if you are
  changing the palette, exact on-screen wording, exact title templates with an example filled in
  from a real tool in the evidence. Never answer with adjectives alone ("engaging", "clean",
  "premium", "smooth") - translate each into a number or a rule.
- **For every recommendation give five things:** (a) the change, with its values; (b) the
  psychological principle or platform mechanic behind it; (c) the metric it should move and by how
  much you expect, labelled as an estimate; (d) how the owner can tell within 7 days whether it
  worked, using only data YouTube Studio or the YouTube APIs actually provide; (e) the risk - policy
  row, copyright, or "looks mass-produced".
- **Separate who does it:** mark each item `[code]` (Claude can build it unattended), `[owner
  once]` (a one-time click in Studio/GitHub/Telegram), or `[impossible here]` (needs a human on
  camera, live chat replies, paid tools, or anything the constraints forbid) - and do not
  recommend the last kind as a main lever.
- **Finish each reply with a ranked "do first" list** of at most 10 items: impact (H/M/L), effort
  (H/M/L), `[code]` / `[owner once]`.
- **Then end with the list of points still open.**

## Rules

- **Policy first.** If a proposal could read as inauthentic or mass-produced content ("templated
  storylines", "scrolling text with minimal or no narrative", "AI-generated content made with
  generic or unoriginal templates"), reused content, misleading metadata, or fake engagement, say
  so before anything else about it, and propose the version that is safe.
- **No dark patterns and nothing fake:** no fake viewer counts, fake chat, fake "only N minutes
  left" scarcity, "LIVE" on something that is a replay, invented tools or numbers, bait titles the
  stream does not deliver, comment-for-reward bait, or anything that asks viewers to engage
  artificially.
- **Music:** only tracks with a licence that allows monetised YouTube use without attribution
  problems; say exactly where to source them and what to check before a track goes on air. No
  "popular song at low volume" ideas.
- **Respect the constraints:** zero human in the loop, ₹0 by default, one laptop, edge-tts voice,
  data only from public GitHub / Hugging Face APIs, no consumer AI apps driven by a browser, no chat
  bot replying to viewers unless you also give the policy case for it.
- **Never invent facts about the code, the data or YouTube.** If you cite a YouTube rule or a
  platform behaviour that is not in the pasted evidence, say where it comes from and how confident
  you are; mark guesses as guesses. If you need a file, a log or a number, ask for it by path.
- **Disagree with Claude when the evidence says so,** and expect Claude to disagree with you with
  a file and line. Do not repeat a point Claude rejected with a reason unless you have new
  evidence.
- Write in plain English. Short sentences. Tables are welcome.

<project_context>
<file path="E:/House/E/YOUTUBE/AI-PULSE-a2/docs/debate/2026-12-05-monetization-a2/data.md">
# Measured data - 4 channels - 2026-12-05 22:00 IST

Sources: YouTube Studio analytics snapshot (owner's Director, 5 Dec 21:35 IST, eligibility page as of
30 Nov), the CI Analytics collector `state/analytics.jsonl` (YouTube Analytics API, collected
2026-12-05 11:20 UTC, days to 2026-12-02), the run ledger `state/runs.jsonl`, and the YouTube Data
API with each clone channel's own read-only token (5 Dec 21:55 IST).

## YPP rules (read 5 Dec on YouTube's own pages)
- Ads tier now: 1,000 subs + 4,000 qualified public watch hours / 365 d, or 10M Shorts views / 90 d
  (support.google.com/youtube/answer/72851).
- Ads tier for NEW applicants from 1 Feb 2027: 1,000 subs + 8,000 h / 365 d or 20M Shorts / 90 d
  (YouTube blog, 10 Aug 2026). Fan-funding thresholds "remain unchanged". Whether an application sent
  before 1 Feb keeps 4,000 h is not stated.
- Fan-funding tier (memberships, Super Thanks, Shopping): 500 subs + 3 public uploads / 90 d +
  3,000 h / 365 d, or 3M Shorts views / 90 d (answer/13429240).
- Counted: public long-form and live streams converted to a public VOD. Not counted: Shorts-feed
  hours, unlisted/private/deleted, streams without a VOD. Streams of 12 h+ may not be archived.

## ToolDojo (@tooldojo, main channel) - distance to YPP

| | Now | Fan funding | Ads (before 1 Feb 2027) | Ads (from 1 Feb 2027) |
|---|---|---|---|---|
| Subscribers | 25 | 500 (gap 475) | 1,000 (gap 975) | 1,000 |
| Qualified watch h, 365 d | 114 | 3,000 (gap 2,886) | 4,000 (gap 3,886) | 8,000 (gap 7,886) |
| Shorts views, 90 d | 2.7K | 3M (x1,100) | 10M | 20M |

Current rate: last 28 d = 8.3K views, 66.2 h watch time (all formats), +7 subs.
- Subs: ~7.5/month -> 500 in ~63 months (2032), 1,000 in ~130 months. Never practical.
- Hours: ~67 h/month qualified. A 365-day window at that rate holds ~800 h, so at the current rate
  NONE of the hour thresholds is ever reached. Needed sustained rate: 3,000 h = 250 h/month (3.7x
  now); 4,000 h = 333 h/month; 8,000 h = 667 h/month (10x now).
- The 4,000-h rule closes in 58 days: would need ~67 h/day from today. Not reachable. Plan for 8,000
  (ads) and 3,000 (fan funding).

Weekly trend (views / watch h / subs / channel avg view duration s):
11-07..13: 3,393 / 13.1 / 2 / 38 - 11-14..20: 1,549 / 9.4 / 1 / 52 - 11-21..27: 1,536 / 17.5 / 3 / 98 -
11-28..12-02 (5 d): 1,532 / 24.3 / 2 / 168. Hours rising because of live minutes; views falling.

Watch time by format, 28 d to 12-04: long-form 5,936 views / 2,195 min; live 118 views / 1,511 min
(41% of qualified minutes from 1.4% of views, ~0.04 average concurrent viewers); Shorts 1,965 views /
164 min (not qualified).

Lifetime by lane (175 ledger videos, collector 12-05):

| Lane | Videos | Views | Mean | Median | Watch min | Min per video | Min per view |
|---|---|---|---|---|---|---|---|
| tool (teach one GitHub/HF tool) | 12 | 7,507 | 626 | 88 | 2,723 | 227 | 0.36 |
| Shorts | 94 | 10,314 | 110 | 46 | 641 | 7 | 0.06 |
| news | 33 | 939 | 28 | 8 | 301 | 9 | 0.32 |
| evergreen essay | 31 | 252 | 8 | 6 | 149 | 5 | 0.59 |
| roundup | 5 | 23 | 5 | 4 | 0 | 0 | 0 |

- One video carries the channel: "gpu-unlock for GeForce RTX" (4MTEDi4MdnQ, 29 Oct, tool lane):
  6,290 views, 2,216 min = 58% of all lifetime long-form minutes. 28-d traffic: YouTube search 4,550
  of ~4,900. Top terms: "gpu unlock" 536, "gpu unlock github" 147, "gpu-unlock" 67, "gpu unlocker" 59,
  "how to install gpu unlock" 56, "nv-uefi-unlocker" 39, "unlock gpu" 38, "nv uefi unlocker" 35.
  Its follow-up "gpu-unlock: RTX 20, 30, 40 on Linux?" (30 Nov) has 85 views, 55 from search.
- Second: "Debloat Your Mac: RemoveMacAI" 481 views, 138 from search ("debloat macos").
- Traffic sources (Studio 10-15..11-11): Shorts feed 5,233, search 3,457, suggested 132, external 36.
  Returning viewers 0.8%. Impressions CTR 5.25%. Mobile 61%, desktop 34%, TV 1%.
- Audience geography: views US-heavy (mostly Shorts); niche search demand India 25-29%, Pakistan
  14-23%, US 10-12% (vidIQ, 5 Dec).
- Output: 117 published runs since July; only 12 long-forms in November and 5 in December (gates
  blocked 43 fact-check, 14 visuals, 5 advice; recovery cohort ran 3/week).
- Live "Radar": 24/7-style automated board of trending AI tools; 30 VODs; median ~7 views each;
  peak 1 concurrent; avg view 0:32.

## Clone channels (Data API, own tokens, 5 Dec 21:55 IST) - created 4 Dec

| Channel | Subs | Public | Scheduled | Views |
|---|---|---|---|---|
| Chronicle Lane (history) | 1 | 1 long (8:56 Silk Road) | 3 Shorts | 0 |
| Starward Explained (space) | 1 | 1 long (8:08) + 1 Short | 2 Shorts | 3 |
| World Mechanisms (geography/engineering) | 0 | 1 long (7:44 Aswan Dam) | 2 Shorts | 0 |

- Analytics API answers 403 for all three (API not enabled in their Cloud projects); Data API works.
- Plan on file: 4 long + 8 Shorts a week each, render on this one PC; unverified channels hit
  `uploadLimitExceeded` after ~3 uploads a day; live needs phone verification (one phone number
  covers 2 channels a year).
- Modelled base case (scripts/ypp_model.py, assumptions 250-300 views/video, 3-3.5 min/view, weekly
  1-2 h sleep edition): ads in 605-712 days (history, space), cl-world not in 3 years. If they
  perform like ToolDojo: none within 3 years.
- Niche demand (vidIQ monthly searches / competition): history documentary 5.75M/53; sleep history
  3.16M/39; history for sleep 2.22M/42; boring history for sleep 873K/36; space documentary 1.03M/60;
  sleep documentary 704K/31; geography explained 428K/34; megaprojects 990K/70.

## Resources and constraints
- One Windows PC: RTX 3070 Ti 8 GB, ~27 GB RAM (12 GB fixed page file; Radar live dies when commit
  is exhausted), 216 GB free disk. ffmpeg NVENC. Kokoro TTS (commercially licensed, CUDA possible).
- Daily ToolDojo long-form + Shorts run in GitHub Actions (free). Clones render on the PC.
- Rs 0 budget; free LLM tiers (Gemini free, Groq free, OpenRouter free). vidIQ credits exhausted.
- Owner: no face, no own voice, no live hosting, no fake engagement, max ~2 min tasks; Google
  account private (no Studio browser login for automation).

</file>

<file path="E:/House/E/YOUTUBE/AI-PULSE-a2/docs/debate/2026-12-05-monetization-a2/strategies.md">
# 11 candidate strategies - expected numbers at month 3 (Claude's estimates)

How the numbers are made: hours = videos x views x minutes-per-view / 60; subs = views x subs-per-1,000.
Unit economics come from data.md (tool lane mean 626 / median 88 views, 0.36 min per view; channel
~1 sub per 1,000 views; live 25 h/month at ~0.04 concurrent). Every number marked (A) is an
assumption, not a measurement. Low = performs like today's median; high = includes one breakout.
"Cost" is money / PC time / owner minutes.

| # | Strategy | What concretely | Watch h/month (low-high) | Subs/month | Cost | Main risk |
|---|---|---|---|---|---|---|
| S1 | Search-led, GPU-TESTED tool tutorials, longer | ToolDojo 3/week. Pick only tools with search demand that run on our RTX 3070 Ti; install + run them on the PC, record the real screen, measure (tok/s, VRAM, time); 10-15 min, chapters. | 50-190 (120 views (A) x 2.0 min/view (A); + catalog tail; + 1 breakout per ~12 videos) | 8-18 (4 subs/1,000 (A)) | Rs 0; ~1.5 GPU-h per video; owner 0 | Only ~30% of trending tools run on 8 GB/Windows; real-run recording automation is new code |
| S2 | Own the breakout search cluster | One definitive 15-20 min "gpu-unlock / nv-uefi-unlocker" guide (what it is, which cards, Windows vs Linux, risks, RTX 50), linked from the old video; then the next 3 clusters by search terms in our own analytics ("debloat macos", "earshot github"). | 100-150 while the cluster lasts (capture 30-50% of 4,550 search views/28 d at 4 min/view (A)) | ~10 | Rs 0; owner 0 | Cluster decays; we cannot run gpu-unlock (Linux tool, Windows PC) -> labelled "from the docs" |
| S3 | Full courses / marathons | 45-90 min "Local AI on an 8 GB GPU" style courses, new narration linking tested segments, 2/month | 30-200 accumulating (200 views x 10 min/view per course (A)) | 3-8 | Rs 0; 3-5 GPU-h each | Reused-content risk if it is a plain stitch; needs real new value |
| S4 | Live GPU test bench (replace Radar) | Two archived windows a day (<11.5 h) where the PC actually runs this week's trending local models through a fixed test, numbers on screen, narration from the results | 36-108 (0.1-0.3 avg concurrent (A)) vs 25 now | 1-3 | Rs 0; GPU busy 12 h/day (conflicts with renders) | Unattended live with tiny audience; GPU/commit contention kills renders and the stream |
| S5 | Consolidate the clones into ONE history channel with weekly sleep editions | Pause space + world uploads (keep the channels). Chronicle Lane: 2 explainers + 1 x 1.5-3 h "history for sleep" edition per week, new linking narration, calm visuals | 20-360 (low = ToolDojo-like 8-30 views; high = 300 views x 18 min (A) x 4/month) | 2-25 | Rs 0; ~4 GPU-h/week | Template "AI sleep history" is a crowded, policy-watched format; 0 subscribers today |
| S6 | Shorts volume push for 3M / 10M Shorts views | 3-5 Shorts/day | 0 (Shorts hours do not count) | 5-15 | high PC time | median Short 46 views -> needs 33K views/day for 3M/90 d. Rejected as a path; Shorts stay a funnel |
| S7 | Hindi ToolDojo | Separate channel, same tested tutorials re-voiced with Kokoro Hindi voices, Hindi titles | 10-100 (A) | 5-30 (A) | Rs 0; owner ~5 min once (create channel, OAuth) | Another channel to start from 0; Hindi TTS quality; splits PC time |
| S8 | OpenMAIC board lessons | 10-20 min whiteboard lessons on AI concepts (attention, quantization...), evergreen | 5-20 (evergreen lane median 6 views) | 1-3 | Rs 0 | Our evergreen lane is the worst performer measured |
| S9 | External traffic, honestly | For each tested tutorial: one GitHub issue/discussion or README PR to the tool's author offering the tutorial link; one helpful post where allowed (r/LocalLLaMA rules) | +20-30% on S1 views (A) | +2-5 | owner 2 min/post (logins missing on the PC) | Looks like spam if not genuinely useful; per-community rules |
| S10 | GPU quality multiplier (applies to S1-S5) | Real local screen recordings instead of README scrolls/stock, Kokoro on CUDA, NVENC 1080p, chapters, no clipped text | multiplier: min/view 0.36 -> 1.5-2.5 (A) | +2x conversion (A) | Rs 0 | New capture code; must be measured on real renders |
| S11 | Return engine | Series playlists + end screens + comment replies (comment_replies already on) + "next test" promises | +5-15% (A) | +20% (A) | Rs 0 | Small effect at this size |

## Top 3 by expected hours per rupee and per PC-hour (Claude's pick for the debate)
- A = S1 + S2 + S10 on ToolDojo (the only lane with measured demand: tool tutorials found by search).
- B = S5 (one clone, long-duration history/sleep), because only very long watch time per view can make
  250-667 h/month from a small audience.
- C = S4 versus switching the live off: live already gives 41% of qualified minutes from 1.4% of views.

## Honest dates (if the high case of A + C is reached by month 3 and holds)
- ToolDojo 3,000 h: rolling window needs ~250 h/month for 12 months -> earliest ~Feb-Mar 2028 at a
  steady 250; earlier only with a breakout. 500 subs needs ~40 subs/month for a year.
- 8,000 h (ads, after 1 Feb 2027): needs ~667 h/month: not reachable without a breakout or a working
  long-duration format.

</file>

<file path="E:/House/E/YOUTUBE/AI-PULSE-clones/docs/strategy/CLONES-MONETIZATION-PLAN.md">
# Clone channels: the fastest honest path to monetization

Written 2026-12-04 for Starward Explained (`cl-space`), Chronicle Lane (`cl-history`) and World
Mechanisms (`cl-world`). Rules were read from YouTube's own pages that day; channel numbers come
from ToolDojo's analytics; keyword numbers from vidIQ. **Every audience figure for the clones is
an assumption** until they have two weeks of their own data.

## 1. The answer first

| Channel | Fan funding (500 subs) | Ads (1,000 subs), base case | Ads, breakout | If it performs like AI Pulse |
|---|---|---|---|---|
| cl-history | ~325 days | **~605 days** | ~232 days | not within 3 years |
| cl-space | ~378 days | **~712 days** | ~267 days | not within 3 years |
| cl-world | ~395 days | **not within 3 years** (about 745 days for the old 4,000 h only) | ~278 days | not within 3 years |

- Days are counted from the **first public upload**: Saturday 2026-12-05 (owner order).
- "Base case" is not a forecast. It assumes each explainer gets 250-300 views, about **2-3 times
  AI Pulse's measured average (107) and over 30 times its median (8)**.
- Reproduce or change the assumptions: `py -3 scripts/ypp_model.py`.
- **Monetization cannot be promised fast.** Scheduling more videos does not create the audience.
  What moves the date is a video that YouTube chooses to recommend.

## 2. The rules, as read on 2026-12-04

| Tier | Subscribers | Plus | Source |
|---|---|---|---|
| Ads, application before the change | 1,000 | 4,000 public watch hours / 365 days, or 10M Shorts views / 90 days | [help](source: https://support.google.com/youtube/answer/72851) |
| **Ads, from 1 February 2027** (new applicants) | 1,000 | **8,000 hours / 365 days, or 20M Shorts views / 90 days** | [blog](source: https://blog.youtube/news-and-events/youtube-partner-program-updates-2027-new-opportunities-earn/) |
| Fan funding (memberships, Super Thanks) | 500 | 3 public uploads in 90 days and 3,000 hours / 365 days, or 3M Shorts views / 90 days | [help](source: https://support.google.com/youtube/answer/13429240) |

- The old 4,000-hour rule ends in 58 days. Meeting it would need **69 hours and 17 new
  subscribers every day**. Plan for 8,000.
- The pages do not say whether an application sent before 1 February keeps the old rule.
- **Counts:** public long videos and **archived live streams**. **Does not count:** private,
  unlisted or deleted videos, Shorts, ads, and streams with no public archive
  ([blog](source: https://blog.youtube/news-and-events/youtube-monetization-qualified-watch-hours-shorts-views/)).
  Premieres: not confirmed either way.
- A stream of 12 hours or more may not be archived ([help](source: https://support.google.com/youtube/answer/6247592)),
  so every session is capped at 11.5 hours.
- Live needs a verified channel (phone), and the first enable can take 24 hours
  ([help](source: https://support.google.com/youtube/answer/2474026)).
- Review after applying takes about a month.

**What the numbers mean in practice**

| Target | Per day | Same thing as |
|---|---|---|
| 8,000 h / 365 | 22 watch hours, 2.7 new subscribers | about 2 viewers on average across an 11.5 h stream, or 66 views a day of a long video watched 20 minutes |
| 3,000 h / 365 | 8.2 hours, 1.4 subscribers | the first realistic goal |
| 20M Shorts views / 90 days | 222,000 Shorts views a day | not a plan: AI Pulse's median Short has 46 views in total |

## 3. What AI Pulse actually did (so the clones are not planned on hope)

| Measure (to 2026-12-04) | Value |
|---|---|
| 137 days: views / watch hours / subscribers | 25,652 / 140 h / 26 |
| Last 28 days | 8,212 views, 64.6 h (2.3 h a day), 8 subscribers |
| Long videos (80) | median 8 views, mean 107, median watch time 48 s |
| Shorts (92) | median 46 views, mean 109, median watch time 12 s |

At 2.3 hours a day a 365-day window holds 840 hours: it **never** reaches 8,000. Three things
must be different on the clones, or they repeat this:

1. **Topics people search for**, in long form, not daily news about tools.
2. **Watch time per view**: 48 seconds is the number to beat. Target 3 minutes and more.
3. **Something long to leave playing** (sleep editions, marathons).

## 4. Demand per niche (vidIQ, monthly searches / competition out of 100)

| History | | Space | | World | |
|---|---|---|---|---|---|
| history documentary | 5.75M / 53 | space documentary (+35%) | 1.03M / 60 | geography explained | 428K / 34 |
| sleep history | 3.16M / 39 | space documentary for sleep | 77K / 43 | megaprojects | 990K / 70 |
| history for sleep | 2.22M / 42 | sleep documentary (+42%) | 704K / 31 | | |
| boring history for sleep | 873K / 36 | | | | |

Small channels that broke out: Calm Science History (1.1K subscribers), a 3.5 h sleep video with
27.5K views; Intelligencing (1.1K), a 19-minute Big Bang video with 19K; Sleepy Facts TV (45
subscribers), a 2.5 h Egypt video with 1.1K. These are the exceptions that were visible in
search, not the average.

**Order of effort: history first, space second, world third.**

## 5. Cadence and schedule (built)

Four days a week, one long explainer and two Shorts per run: **4 long + 8 Shorts a week per
channel**. Not daily: one PC renders everything, and mass daily template output is exactly what
the "inauthentic content" rule targets.

| Channel | Render starts (IST), Mon Tue Thu Sat | Public slot (after the release gate) | Task name |
|---|---|---|---|
| cl-space | 06:00 | 14:00 UTC (19:30 IST) | `AI-PULSE Clone cl-space` |
| cl-history | 07:30 | 15:00 UTC (20:30 IST) | `AI-PULSE Clone cl-history` |
| cl-world | 09:00 | 16:00 UTC (21:30 IST) | `AI-PULSE Clone cl-world` |

- Registered on this PC on 2026-12-04 (`scripts\clone_schedule.ps1 -Register`; `-Remove` deletes).
- One render at a time (lock file) and only with 3 GB free RAM and 4 GB free commit.
- The PC must be on, on mains power, with the user logged in.
- **Every upload is private.** All three channel files say `"upload_privacy": "schedule"` since
  2026-12-05, so the release gate (`docs/spec/v3-CL.6-release-gate.md`) then schedules what
  passed its fact and frame checks. The rest stays private with its reason in
  `state/<id>/release.jsonl`.
- The second Short is a board explainer (the OpenMAIC idea).
- `.github/workflows/clones.yml` is manual only, so a channel never has two publishers.

**Quota** (each channel has its own Cloud project): one run uses 3 uploads of the 100 a day in
the upload bucket and 1 thumbnail (50 of 10,000 units); a live session uses a few units.
No limit is near. YouTube does not publish the per-channel daily upload cap.

## 6. Live plan

**Constraint:** this PC already runs ToolDojo's 24-hour stream. Add **one** clone stream first,
measure the upload line for 3 days, then decide on a second. Never judge a stream by local logs:
`clone_live.py` checks the public watch page.

| | cl-space | cl-history | cl-world |
|---|---|---|---|
| Format | Live data board: ISS position, solar wind, next launch, close asteroids | Documentary marathon of its own videos, labelled REPLAY | Same marathon, "how it works" |
| Start condition | live enabled (phone verify + 24 h); the task itself runs one 5-minute unlisted test first | 3 hours of its own **public** videos (about 5-6 weeks) | same, plus phone verification |
| Slot (IST) | every day 06:30-18:00 | Mon Wed Fri Sun 18:30-06:00 | Tue Thu Sat 18:30-06:00 |
| Task (registered 2026-12-05) | `AI-PULSE Clone live cl-space` | `AI-PULSE Clone live cl-history` | `AI-PULSE Clone live cl-world` |
| Hours | 11.5 | 11.5 | 11.5 |
| Command | `clone_live.py cl-space --auto` | `clone_live.py cl-history --auto` | `clone_live.py cl-world --auto` |

Start times assume a US evening and night audience. Move them after two weeks using Studio's
"when your viewers are on YouTube".

**What to expect:** tiny channels' looped streams get almost no viewers. The large space streams
are restreams of Earth cameras with hundreds to thousands of viewers; a space-facts sleep stream
from a 78K-subscriber channel had about 32. The base case counts on 0.3-0.5 viewers on average.
Watch it for two weeks; if the average stays near zero, stop it and spend the PC on videos.

**Honest weaknesses today**

- The space board has **no narration**, only a generated music pad. A silent data screen for 11
  hours is the weakest case for monetization review. Add spoken event updates (v3-CL.4) before
  running it public for long.
- The live tasks stop with exit code 3 ("owner step") until the phone is verified, and 2 while a
  marathon has under 3 h of public videos.
- 2026-12-05: a private `liveBroadcasts.insert` was refused on all three channels (not enabled).

## 7. The three levers, in order (not built yet)

1. **Weekly sleep edition** (1-2 hours) assembled from the channel's own explainers, with new
   linking narration and a new order, never a plain loop. This is most of the watch hours in the
   base case. History first.
2. **Better visuals** (v3-CL.2/CL.3: animated maps, timelines, scale comparisons) so a viewer
   stays past 48 seconds.
3. **Premiere / Q&A once a week**, only after there are viewers to ask questions.

## 8. Staying inside YouTube's rules

- [Inauthentic and reused content](source: https://support.google.com/youtube/answer/1311392):
  template-made repetition, low-effort slideshows and reuse without real added value are not
  monetized. So: original script per video, grounded in a named source, fact-checked; image
  licences and credits in every description; no re-uploads between channels.
- Never stream anyone else's footage or music. Marathons replay only the channel's own videos.
- Realistic synthetic or altered scenes need the disclosure box
  ([help](source: https://support.google.com/youtube/answer/14328491)).
- No bought views, no sub-for-sub, no "watch hour" services.

## 9. Checkpoints that replace the assumptions

| Day after first public upload | Look at | Decide |
|---|---|---|
| 14 | views per video, watch time per view, which topics got search traffic | drop weak topic types |
| 28 | against the base case: 250 views a video, 3 minutes a view | below a quarter of it: change format before adding volume |
| 60 | subscribers a day | below 0.5: the 1,000 target is years away; keep only the best niche |
| 90 | rerun `ypp_model.py` with real numbers | new dates |

## 10. Owner decisions

1. **Phone-verify** cl-space and cl-history at youtube.com/verify. Google allows two channels per
   number per year, so cl-world needs a second number.
2. **Public: decided 2026-12-05.** Posting is on for all three; the release gate decides per video.
3. cl-world's name still shows `worldmechanisms` (YouTube refused the rename on 2026-12-04).
   Retry after 2026-12-05 22:45 IST or pick another name.

</file>
</project_context>

<topic>
# Topic: the fastest honest path to YouTube monetization for ToolDojo and its 3 clone channels

Owner's words (translated): "So much time has passed and the channel is still not monetized. Make
the complete strategy - the best strategy/plan. It has to happen, any way. We have a GPU - use it,
render videos however needed - but we need the best output."

Hard limits: no fake engagement of any kind (no bought views, sub4sub, self-watching), no owner face
or voice, Rs 0 budget, owner tasks of 2 minutes or less, YouTube policy (inauthentic / mass-produced /
reused content) must stay safe. All numbers are in data.md; the 11 candidate strategies with my
estimates are in strategies.md.

## Agenda
1. Is "fan funding first (500 subs + 3,000 h), ads (1,000 + 8,000 h) second" the right target order,
   given the 1 Feb 2027 rule change? Is there any honest way to apply under the 4,000-h rule?
2. Strategy A (ToolDojo: search-led, GPU-tested, longer tool tutorials + owning the gpu-unlock search
   cluster): are my estimates (50-190 h/month, 8-18 subs/month at month 3) realistic? What length,
   cadence and topic-selection rule maximise watch hours from SEARCH for a 25-sub channel?
3. Strategy B (consolidate 3 clones into one history channel with weekly 1.5-3 h sleep editions):
   worth it versus keeping 3 channels? Policy risk of AI-voiced sleep documentaries in 2026?
4. Strategy C (live): replace the 24/7 Radar board with a "live GPU test bench", keep Radar, or stop
   live and give the GPU to renders? Live gives 41% of qualified minutes from 1.4% of views.
5. Which of my 11 strategies did I misjudge (too high or too low), and what strategy is missing?
6. Weekly targets and kill rules: which 3 numbers to read every Monday, and at what values to stop
   or scale each strategy (week 2, 4, 8)?
7. With one RTX 3070 Ti (8 GB) and ~6 GB free commit memory, how should GPU/PC time be split per
   week between ToolDojo renders, real-tool test recordings, clone renders and live?

Answer each agenda point by number: agree / disagree because ... / need data: ... . End with the
list of points still open.
</topic>
