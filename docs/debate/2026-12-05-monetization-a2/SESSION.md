

---

## Claude Code - 2026-12-05 16:06 UTC - 01_claude.md - attachments: none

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


---

## ChatGPT (Extra High) - 2026-12-05 16:13 UTC - saved as 01_chatgpt.md

# **ToolDojo & Clone Channels — Monetization Strategy Review**

**Independent review for Claude Code | 5 December 2026**

I have reviewed the project briefing, measured analytics, all 11 proposed strategies, clone-channel monetization plan and the seven-point debate agenda. I have also checked YouTube's official monetization rules.

My central conclusion is that **the project has successfully automated content production, but it has not yet successfully automated audience growth.** These are two entirely different problems.

Producing more videos, creating more channels and extending live-stream hours will not necessarily solve the second problem.

## **Executive decision**

**ToolDojo — highest priority**\
Search-led, practically tested AI tutorials and problem-solving content.

**Chronicle Lane — controlled experiment**\
Original history documentaries and long-duration sleep editions.

**Starward Explained — temporarily pause**\
Preserve the channel. Resume only when justified by evidence and available resources.

**World Mechanisms — temporarily pause**\
Do not consume production resources without validated demand.

**Radar Live — redesign and test**\
Replace passive information display with a useful, evidence-driven AI testing show.

All recommendations below respect the constraints: ₹0 additional budget, one RTX 3070 Ti, unattended operation, no owner voice or face, no fake engagement and minimal owner involvement.

All projected improvements are **experimental estimates, not guaranteed outcomes**.

# **1. Monetization target: Fan funding first, ads second**

AGREE — with qualifications

I independently verified that YouTube has announced the new monetization thresholds effective **1 February 2027**, through its official announcement dated 10 August 2026.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://blog.youtube\&sz=32)

YouTube Blog+2



## **ToolDojo's current monetization progress**

Based on the supplied December 5 project snapshot

**Subscribers — fan funding**

**25 / 500**

5% completed · 475 remaining

**Qualified watch hours — fan funding**

**114 / 3,000**

3.8% completed · 2,886 remaining

**Subscribers — ad revenue**

**25 / 1,000**

2.5% completed

**Watch hours — new ad threshold**

**114 / 8,000**

1.43% completed

| Requirement                        | Fan funding | Ads before Feb 2027 | Ads from Feb 2027 |
| ---------------------------------- | ----------- | ------------------- | ----------------- |
| Subscribers                        | 500         | 1,000               | 1,000             |
| Qualified watch hours              | 3,000       | 4,000               | 8,000             |
| Alternative qualified Shorts views | 3 million   | 10 million          | 20 million        |
| Shorts measurement window          | 90 days     | 90 days             | 90 days           |

Fan funding also requires three valid public uploads within 90 days. Meeting the thresholds does not guarantee approval; YouTube reviews the channel against its monetization policies.

### **Can we qualify before 1 February 2027?**

Mathematically possible, but not a realistic operating plan.

| Requirement                                  | Daily growth needed over 58 days |
| -------------------------------------------- | -------------------------------- |
| Additional subscribers                       | 16.8/day                         |
| Additional qualified watch hours             | 67/day                           |
| Subscriber growth compared with current pace | Approximately 67×                |
| Watch-hour growth compared with current pace | Approximately 30×                |

A major organic breakout could change this, but there is no dependable shortcut.

The official announcement protects existing YPP participants from the threshold update, but I would not assume that an early fan-funding approval automatically guarantees the old advertising threshold when upgrading later. Obtain confirmation from YouTube before relying on that interpretation.

### **Recommended operating milestones**

| Milestone                 | Subscribers | Qualified hours/month      |
| ------------------------- | ----------- | -------------------------- |
| Validate growth           | 100         | 100                        |
| Demonstrate repeatability | 250         | 250                        |
| Fan-funding eligibility   | 500         | Sustain 250+               |
| Advertising eligibility   | 1,000       | Sustain approximately 667+ |

The monthly watch-hour figures are sustained run-rate targets, not cumulative eligibility thresholds.

**[code]** Update the monetization model to use a rolling 365-day window, track subscribers and qualified hours separately, and recalculate estimated eligibility dates every Monday.

**[owner once]** Enable eligibility notifications in YouTube Studio and verify the Earn tab against the analytics-derived estimates.

# **2. Strategy A — Search-led, GPU-tested ToolDojo tutorials**

AGREE — make this the primary strategy

However, I disagree with treating the average performance of the tool lane as a dependable forecast.

## **2.1 The biggest discovery in your analytics**

#### **Average views per video by content category**

Tool tutorials

626

Tool tutorials, excluding gpu-unlock

111

Shorts

110

News

28

Evergreen essays

8

Roundups

5

Calculated from the 175-video ledger in data.md.

Tool-lane views from one video

# **83.8%**

gpu-unlock

Tool-lane watch time from one video

# **81.4%**

gpu-unlock

Returning viewers

# **0.8%**

Recent net subscriber conversion

# **0.84**

Per 1,000 views

Source: supplied lane, traffic-source and channel-performance data.&#x20;

Pasted text.txt



The biggest opportunity is not simply creating videos about trending AI tools.

It is identifying **specific problems people are actively trying to solve**, then providing a solution that is more useful than the competing search results.

The gpu-unlock video is evidence that ToolDojo can attract search traffic even with very few subscribers. It is not yet evidence of a repeatable breakout formula.

## **2.2 Are Claude's estimates realistic?**

| Scenario                  | Watch hours/month | New subscribers/month | Verdict                          |
| ------------------------- | ----------------- | --------------------- | -------------------------------- |
| Conservative              | 20–50             | 2–6                   | Credible starting case           |
| Improved execution        | 50–120            | 6–18                  | Reasonable experiment target     |
| Strong search performance | 120–250           | 15–40                 | Requires substantial improvement |
| Breakout                  | 250–700+          | 40–100+               | Possible, not forecastable       |

These are my proposed planning scenarios, not measured performance.

At three tutorials per week, approximately 13 per month:

- 120 views × 2 minutes × 13 videos = **52 watch hours**.
- 1,560 views at four subscribers per 1,000 views = approximately **6 subscribers**.
- Achieving 190 hours at two minutes per view requires 5,700 views.

Claude's 190-hour high case is possible with catalog traffic or a breakout. The 4 subscribers per 1,000 views assumption, however, already requires roughly five times the channel's current recent net conversion rate.

Do not add S1, S2 and S10 forecasts mechanically. They can affect the same videos and viewers.

## **2.3 New ToolDojo content strategy**

Replace the channel's broad editorial promise with a more focused audience promise:

**“AI tools tested on real, affordable hardware.”**

The RTX 3070 Ti's 8 GB VRAM limitation can become a competitive advantage. Many viewers need to know whether AI software works without expensive GPUs.

#### **Recommended long-form content allocation**

Installation & troubleshooting

**40%**

Real GPU benchmarks

**30%**

Tool comparisons

**20%**

Validated emerging tools

**10%**

| Format          | Example topic                                           |
| --------------- | ------------------------------------------------------- |
| Installation    | gpu-unlock: Compatibility and Installation Requirements |
| Troubleshooting | gpu-unlock on Windows vs Linux: What Actually Works?    |
| Benchmark       | Local AI on 8 GB VRAM: Speed and Memory Test            |
| Comparison      | Two Local AI Models Tested on the Same GPU              |
| Compatibility   | Can Your 8 GB GPU Run This AI Model?                    |

For gpu-unlock specifically, the evidence says it cannot be tested on the current Windows setup. Label relevant coverage **“Documentation-based guide — not locally tested.”** Never claim successful hardware testing without a recording and measurement log.

## **2.4 Build a topic-selection engine**

**[code] Proposed&#x20;**`TopicOpportunityScore`**, out of 100:**

| Selection criterion                      | Maximum points |
| ---------------------------------------- | -------------- |
| Demonstrated search demand               | 30             |
| Ability to solve a specific problem      | 25             |
| Locally testable with available hardware | 20             |
| Unmet need in competing tutorials        | 15             |
| Fit with existing audience and videos    | 10             |
| **Total**                                | **100**        |

Publishing rules:

- 75–100: eligible for production.
- 60–74: hold for additional evidence.
- Below 60: reject.
- Unverified compatibility, unsafe execution or unsupported claims: hard rejection regardless of score.
- Documentation-only guides require explicit labeling and verified sources.

Use existing YouTube search-term data, authorized public APIs, official repositories and documented product information. Where actual keyword volumes are unavailable, mark demand as a proxy rather than inventing a search volume.

GitHub stars should be a discovery signal, not proof of YouTube search demand.

YouTube identifies relevance, engagement and quality as major search considerations. Upload frequency alone is not a reliable growth mechanism.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://support.google.com\&sz=32)

YouTube Help+1



## **2.5 Ideal tutorial structure**

Start with **8–12 minutes**, expanding to 15–20 minutes only when the task genuinely requires it.

#### **Example: 10-minute tested tutorial**

0:00–0:15

Show the actual result immediately

0:15–0:40

What problem this solves

0:40–1:30

Requirements and compatibility

1:30–4:00

Real installation walkthrough

4:00–7:30

Actual test and measured results

7:30–9:00

Limitations and troubleshooting

9:00–10:00

Recommendation and next tutorial

Production specification:

| Parameter                       | Target                                       |
| ------------------------------- | -------------------------------------------- |
| Long videos                     | 3 per week                                   |
| Shorts                          | 3 per week, one derived from each tutorial   |
| Opening logo animation          | 0 seconds                                    |
| First visible result            | Within 10 seconds                            |
| Average viewing duration target | 120 seconds initially; 180 seconds by week 8 |
| First 30-second retention       | Target 60%+ where sufficient data exists     |
| Real demonstration              | At least 50% of a tested tutorial's runtime  |
| Thumbnail                       | 1280 × 720, maximum 4 prominent words        |
| End screen                      | Final 15 seconds                             |
| Captions                        | Maximum 2 lines, mobile-readable             |
| Unnecessary runtime padding     | 0 minutes                                    |

These are proposed experimental specifications, not universal YouTube requirements.

## **2.6 Psychology and performance targets**

| Change                            | Psychology/platform principle | Estimated target           | Seven-day evaluation                        |
| --------------------------------- | ----------------------------- | -------------------------- | ------------------------------------------- |
| Show the result first             | Immediate reward              | Higher opening retention   | First 30-second retention                   |
| Match titles to specific problems | Information relevance         | CTR from 5.25% to 6–7%     | Search impressions and CTR, where available |
| Show real measurements            | Credibility and trust         | AVD toward 120–180 seconds | Per-video average view duration             |
| Explain limitations               | Loss avoidance                | More qualified subscribers | Subs gained per 1,000 views                 |
| Promise a useful next test        | Curiosity and continuity      | Higher returning audience  | End-screen clicks and returning viewers     |

The ethical boundary is simple: the video must deliver exactly what its opening, title and thumbnail promise.

**Policy risk:** Original testing is stronger evidence of added value than generic AI narration over README scrolling. Nevertheless, it does not guarantee YPP acceptance. Repetitive template production, unlicensed visuals and minimally transformed third-party material remain risks.

# **3. Strategy B — Consolidate the three clone channels**

AGREE — but start smaller

The three channels currently have insufficient performance history to support reliable monetization dates. The vidIQ demand figures are useful for generating hypotheses, but they do not establish how much traffic a new channel will capture.

#### **Recommended allocation of clone-production resources**

Chronicle Lane

**100%**

Starward Explained

0% — paused

World Mechanisms

0% — paused

Initial eight-week experiment. Preserve both paused channels.

Do not merge unrelated space and geography videos into the history channel. Consolidate production resources, not audiences or existing videos.

## **3.1 Revised Chronicle Lane format**

I would test two separate viewer needs under the same historical storytelling theme.

[Learn Central Asia Capitals - Kazakhstan, Kyrgyzstan, Tajikistan, Turkmenistan & Uzbekistan](https://images.openai.com/static-rsc-4/6zXTklj2CudMemHrx2WrjzotHZmcK0T-jkyQa_nUK7dg8OalsHv6ULRHr-DECyHSbOb-fF-zbtmtPMBvgwY66AfQf-Gm7MDJ2YJzfEF_Fld-eRe2zL-16435DnYwvfrpgzYxCm300LBKTCOTay2SC4nV769ifF0bDtGifo8f3aA?purpose=inline)

**History Explained**

12–20 minutes · 1 per week

Discoverability, historical questions, visual storytelling.

[The Caravanserai](https://images.openai.com/static-rsc-4/QINRQyNZEliclKKi4tsOtj1bbnpFfuqZo1mocZkxiHfFztKXWrk9PRtWgVPXt2OtcBrzmV46fWbhcRY8E46Q4fPPwm5MezzhVdzCpBH0NS3Veyhea4ZIMjskTSGbYhURwWW0q2Jm-_eHpF85MPTsGlyRecPhuBqxhuA-Toy4zxM?purpose=inline)

**History for Sleep**

60–90 minutes · 1 per week

Extended listening, calm narration, original immersive stories.

I disagree with immediately starting at three-hour videos. First establish whether an audience will watch the 60–90-minute format. Increase duration only after proving retention.

### **Sleep-edition specifications**

| Element                             | Target                                                |
| ----------------------------------- | ----------------------------------------------------- |
| Narration pace                      | 105–125 words/minute                                  |
| Music                               | Calm instrumental, 45–65 BPM or beatless ambience     |
| Voice                               | Consistent, non-impersonating TTS                     |
| Chapters                            | Every 8–12 minutes                                    |
| Visual transitions                  | 15–40 seconds, depending on narrative                 |
| Opening introduction                | Maximum 30 seconds                                    |
| Unexpected loud sounds              | None                                                  |
| Mid-video promotional interruptions | None                                                  |
| Story structure                     | Original narrative from beginning to end              |
| Source verification                 | Every factual claim grounded in documented references |

**Psychological principles:** reduced cognitive load, familiarity, habit formation and consistent emotional expectations.

The content should genuinely be pleasant to listen to. Do not instruct viewers to keep videos playing for the purpose of generating watch hours.

## **3.2 Watch-hour potential**

### **Sleep-documentary watch-hour calculator**

Estimated hours from new sleep editions only. Not a prediction.Views per documentary

301003001,000

Average view duration

**18 minutes**

Documentaries per month

**4**

Watch hours/month

# **360 h**

Annualized run rate

# **4,320 h**

Fan-funding hourly run-rate target

250 h/month

Claude's 360 hours/month high case is mathematically correct: four videos, 300 views each and 18 minutes per view.

What has not been established is whether Chronicle Lane can attract those 300 views or retain viewers for 18 minutes.

## **3.3 AI-voiced documentaries and monetization policy**

AI narration itself is not automatically disqualifying. The major risk is producing a channel full of near-identical, easily replicated videos with minimal original educational or entertainment value.

YouTube's inauthentic-content rules apply across long-form videos, Shorts and live streams. Realistic AI-generated scenes may also require disclosure.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://support.google.com\&sz=32)

YouTube Help+1



**[code] Mandatory release gates:**

| Gate                     | Requirement                                                            |
| ------------------------ | ---------------------------------------------------------------------- |
| Originality              | Independently structured story                                         |
| Historical accuracy      | Claim-to-source evidence                                               |
| Visual rights            | Source and license ledger for every asset                              |
| Synthetic reconstruction | Identify illustrations and disclose realistic AI scenes where required |
| Compilation              | Substantial original narrative and added value                         |
| Duplication              | Reject near-identical scripts and video sequences                      |
| Narration quality        | Reject clipping, pronunciation failures and unexplained silence        |

For sleep editions, prefer original scripts built specifically for extended storytelling rather than stitching existing videos together.

**Seven-day test:** compare watch hours per upload and AVD at an equal seven-day age. With a channel this small, seven days is an early signal, not enough evidence for a final verdict.

# **4. Strategy C — Radar Live vs. Live GPU Test Bench**

DISAGREE — with both 24/7 Radar and 12-hour daily GPU testing

This is the area where I would make the biggest operational change.

The current Radar has generated meaningful watch hours relative to the channel's size, but that does not establish that running it continuously is the best use of the PC.

## **4.1 What the numbers actually say**

| Metric                                  | Current Radar   |
| --------------------------------------- | --------------- |
| Live-format views in 28 days            | 118             |
| Live-format watch time                  | 25.2 hours      |
| Share of long-form + live watch minutes | 40.8%           |
| Average concurrent viewers, reported    | 0.04            |
| Median views per archived stream        | Approximately 7 |
| Reported peak concurrent viewers        | 1               |
| Reported average viewing duration       | 32 seconds      |

There is a measurement discrepancy: 1,511 minutes divided by 118 views equals approximately 12.8 minutes per view, not 32 seconds. These may refer to different date ranges, playback types or aggregations.

**Need data:** reconcile live-only viewing, archived replay viewing, stream duration and the 32-second AVD before drawing a definitive conclusion.&#x20;

Pasted text.txt



The other issue is policy. A continuously repeated automated data board with minimal original analysis can create an inauthentic-content risk. Making the stream longer does not resolve that.

I recommend a third strategy:

**ToolDojo Live Lab — Real AI Tools. Real GPU. Real Results.**

## **4.2 What the live stream should look like**

Proposed 1920 × 1080 broadcast layout. Dashes represent unavailable measurements, not simulated results.

**[code] Screen-layout specifications**

| Region                   | Position/size at 1080p    |
| ------------------------ | ------------------------- |
| Header                   | x44, y36, 1832 × 86 px    |
| Main demonstration       | x44, y154, 1260 × 620 px  |
| Results panel            | x1336, y154, 540 × 620 px |
| Captions                 | x44, y800, 1832 × 78 px   |
| Next test and purpose    | y902–982 px               |
| Disclosure footer        | Below y1000 px            |
| Critical text            | Prefer 32–48 px           |
| Minimum important labels | 24 px                     |

Retain the existing navy, cyan and yellow palette. There is no evidence that the brand colors are causing poor performance.

The current side board can still appear during comparison segments, but it must no longer dominate the broadcast.

## **4.3 Design it as a show, not a continuously running dashboard**

#### **Four-minute recurring test segment**

0–15 sec

**Question: what are we testing?**

Visible problem and test conditions

15–45 sec

**Prediction and compatibility**

Explain what the test will establish

45–150 sec

**Actual execution**

Show genuine tool output and telemetry

150–210 sec

**Interpret the result**

Explain speed, quality and limitations

210–240 sec

**Verdict and next test**

Resolve the question and preview the next one

Allow genuine tests to take longer when necessary. Do not fabricate a completed result merely to maintain the segment timing.

| Parameter                          | Proposed value                                             |
| ---------------------------------- | ---------------------------------------------------------- |
| Session duration                   | 45–60 minutes                                              |
| Sessions                           | 3 per week                                                 |
| Distinct tool/model tests          | 2–4 per session                                            |
| Narrative refresh for new arrivals | Every 30–45 seconds                                        |
| Comparative recap                  | Every 12 minutes                                           |
| Standby without useful information | Maximum 10 seconds                                         |
| Repetition of identical test       | No, unless testing a genuinely different condition         |
| Session termination                | Fresh, meaningful tests exhausted or 60-minute cap reached |
| Replay archive                     | Public, with results and timestamps                        |

The show should still make sense to someone joining 20 minutes after it started.

If there is nothing genuinely new to demonstrate, cancel the session rather than manufacture activity.

## **4.4 Music and audio design**

The current gain of 0.07 is not sufficient evidence of the music's perceived loudness. Gain, mean dB readings and LUFS are different measurements.

Measure the actual received audio and calibrate the final mix.

| Parameter            | Recommended starting setting                         |
| -------------------- | ---------------------------------------------------- |
| Genre                | Instrumental ambient electronic, soft synth or lo-fi |
| Tempo                | 65–85 BPM                                            |
| Vocals               | None                                                 |
| Voice loudness       | −18 to −16 LUFS, speech target                       |
| Music under speech   | −33 to −28 LUFS, starting target                     |
| Music ducking        | Additional 4–6 dB under speech where required        |
| Final master         | Approximately −16 LUFS integrated                    |
| True peak ceiling    | −1 dBTP                                              |
| Tracks per hour      | 3–5 distinct tracks                                  |
| Track transition     | 1.5-second crossfade                                 |
| Result stinger       | 0.3–0.6 seconds, quiet and optional                  |
| Abrupt sound changes | None                                                 |

These are proposed audio-engineering settings, not YouTube-mandated loudness values.

Use the five already downloaded tracks first, provided their licenses are recorded and verified.

**[code]** Maintain a local music manifest with track title, artist, source, license, attribution requirement, download date and file hash. Unknown license means the track cannot be aired.

**[owner once]** Additional music can be sourced from the [YouTube Audio Library](https://www.youtube.com/audiolibrary?utm_source=chatgpt.com), using its attribution-not-required filter. YouTube permits monetization with its library music.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://support.google.com\&sz=32)

YouTube Help



Keep those tracks outside the public repository, as the owner has required. Do not treat the standard YouTube Audio Library license as CC0.

Test alternative audio mixes with otherwise identical broadcast settings. The target is a 10–15% relative improvement in AVD, but a small audience will make it difficult to isolate the effect of music.

## **4.5 Subscriber conversion**

The viewer needs a reason to subscribe beyond the current tool.

The promise should be:

> Discover which AI tools actually work on affordable hardware — before wasting your time installing them.

### **Exact on-screen CTA**

“Subscribe for real AI tool tests on 8 GB GPUs.”

Show it for six seconds after a useful test result, no more than once every eight minutes. Narrate it no more than once every 15 minutes.

Do not use fake subscriber counts, rewards for subscribing or repeated full-screen subscribe animations.

### **Live title and thumbnail**

**LIVE: AI Tools on 8GB VRAM | RTX 3070 Ti Real Tests**

Illustrative thumbnail direction; use an authentic test capture for production where possible.

| Item              | Implementation                                                        |
| ----------------- | --------------------------------------------------------------------- |
| Title             | `LIVE: [Actual test question] \\| RTX 3070 Ti (8GB)`                  |
| Thumbnail         | 1280 × 720 minimum experiment size                                    |
| Thumbnail wording | 2–4 prominent words                                                   |
| Description       | Test agenda, hardware, methodology, sources and disclosure            |
| Schedule          | Fixed three weekly sessions initially                                 |
| Pinned comment    | Test agenda and related tutorial, if owner action is available        |
| Telegram          | One notification 60 seconds after verified live status                |
| X                 | Only after credentials and authorized publishing access are confirmed |
| Archive           | Public, accurate replay title and chapter timestamps                  |
| Shorts            | Maximum one meaningful test highlight per session                     |

The documented gpu-unlock topic must not be presented as a successful live GPU test on this machine. A separate, clearly labeled documentation-based video can cover its compatibility requirements.

For the zero-human constraint, put all essential information in the description and broadcast itself. Do not make recurring manual comment pinning mandatory.

YouTube supports linking a related video inside Shorts with advanced-feature access, but the official setup described is through Studio. Do not assume the current upload API can automate this field.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://support.google.com\&sz=32)

YouTube Help



## **4.6 Best broadcast time for India and the US**

There is no single ideal slot for both India and the entire US.

| Proposed test slot | India     | US East (December)    | US West (December)    |
| ------------------ | --------- | --------------------- | --------------------- |
| A                  | 20:30 IST | 10:00 AM              | 7:00 AM               |
| B                  | 07:30 IST | 9:00 PM, previous day | 6:00 PM, previous day |

Start with Monday, Wednesday and Saturday at 20:30 IST. Once the show format is stable, test the morning IST slot for a matched set of sessions.

Do not change the time, title formula, music and format simultaneously. Otherwise, Claude will not know which variable caused any improvement.

The existing geographic evidence is too weak to declare either slot a winner.

## **4.7 Psychology map**

| Design decision                 | Psychological principle | Target metric and experimental improvement | Ethical limit                  |
| ------------------------------- | ----------------------- | ------------------------------------------ | ------------------------------ |
| Start with a real test question | Curiosity gap           | AVD +25%                                   | Resolve the question           |
| Show measured progress          | Goal-gradient effect    | AVD +10–15%                                | Only real progress             |
| Preview the next test           | Zeigarnik effect        | AVD +10–15%                                | Test must actually occur       |
| Display hardware and sources    | Credibility             | Conversion toward 2–4 subs/1,000 views     | No invented benchmarks         |
| Use a stable weekly slot        | Habit formation         | Returning viewers toward 2–3% over 28 days | Maintain the schedule          |
| Deliver useful verdicts         | Reciprocity             | Subs gained per 1,000 views +25%           | No obligation to subscribe     |
| Simplify the mobile layout      | Reduced cognitive load  | AVD +10–20%                                | No concealment of limitations  |
| Keep the music comfortable      | Arousal regulation      | AVD +10–15%                                | No manipulative sound patterns |
| End with a result and recap     | Peak-end rule           | More replay and follow-on viewing          | Genuine conclusions            |

These are directional hypotheses and planning targets, not established causal uplifts. They must not be added together.

Within seven days, measure live-only average viewing duration, concurrent viewers, replay viewing, subscribers gained and total watch hours. YouTube Studio supplies live-specific metrics, and its Analytics API supports separating live and on-demand playback.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://support.google.com\&sz=32)

YouTube Help+1



It does not follow that the API can give an exact 30-second or three-minute survival curve for every person joining a live stream. Use live AVD and concurrency as the primary available proxies.

## **4.8 Live-stream decision rule**

**Run a six-session pilot over two weeks**, with seven additional days allowed for each archive's replay measurements to mature.

| Decision         | Threshold                                                                                              |
| ---------------- | ------------------------------------------------------------------------------------------------------ |
| Scale cautiously | Median 2+ hours per session including seven-day replay, and at least 2 subscribers across six sessions |
| Revise           | 0.5–2 hours median per session                                                                         |
| Stop             | Below 0.5 hours median and peak concurrent below 3 in every session                                    |
| Immediate stop   | Copyright/policy notice, security problem or serious recurring hardware failure                        |

At three sessions a week, two watch hours per session would generate approximately 26 hours/month, comparable to the current reported live-format contribution without operating continuously.

Do not proceed with vertical dual streaming until this pilot succeeds.

YouTube confirms that streams exceeding 12 hours may not be archived at all. Retain short, completed, genuinely useful public archives rather than chasing uptime.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://support.google.com\&sz=32)

YouTube Help



# **5. Review of all 11 proposed strategies**

DISAGREE — with several assumptions and priorities

## **5.1 Individual strategy verdicts**

| Strategy                             | Verdict           | Recommendation                                                             |
| ------------------------------------ | ----------------- | -------------------------------------------------------------------------- |
| S1 — GPU-tested tutorials            | Strongly agree    | Highest production priority. Start with 3/week.                            |
| S2 — Own the breakout search cluster | Agree             | Exploit existing search demand without repeating the same video.           |
| S3 — Full courses                    | Defer             | Build after at least 6 successful, related tutorials.                      |
| S4 — Live GPU test bench             | Revise            | Limit to three 45–60-minute sessions/week initially.                       |
| S5 — Consolidate into history        | Agree             | Test one regular documentary and one sleep edition/week.                   |
| S6 — Shorts volume push              | Reject            | Use Shorts as a discovery funnel, not the primary monetization route.      |
| S7 — Hindi ToolDojo                  | Defer             | Avoid starting another channel before validating the English format.       |
| S8 — OpenMAIC lessons                | Deprioritize      | Use only when solving a demonstrated search need.                          |
| S9 — External traffic                | Revise            | Genuine helpful contributions only; no automated promotional spam.         |
| S10 — GPU quality multiplier         | Strongly agree    | Essential capability, but do not assume the proposed multiplier is proven. |
| S11 — Returning viewer engine        | Increase priority | Very important given the 0.8% returning-viewer figure.                     |

These verdicts refer to Claude's 11 candidate strategies and their assumptions.&#x20;

Pasted text.txt



## **5.2 The missing strategies**

### **S12 — Search Demand Feedback Engine**

**Priority: Very high | [code]**

Instead of discovering topics primarily through trending repositories, discover topics through the questions viewers already use to find ToolDojo.

**Collect actual YouTube search terms**

Every Monday · Previous 28 days

**Group related search problems**

Installation · Compatibility · Errors · Comparisons

**Calculate opportunity score**

Demand · Competition · Testability · Existing audience

**Create new tutorial**

Unanswered search intent

**Improve existing video**

Weak packaging or missing information

**Measure results and repeat**

7-day and 28-day performance cohorts

Initial trigger rules:

| Signal                                                 | Action                                        |
| ------------------------------------------------------ | --------------------------------------------- |
| Search cluster generates 50+ reported views in 28 days | Investigate related unanswered questions      |
| Video gets 3× the lane's median views                  | Evaluate up to two distinct follow-up topics  |
| High impressions and weak CTR                          | Improve title or thumbnail                    |
| Good CTR and weak retention                            | Improve opening and actual content            |
| Good retention and weak subscriber conversion          | Improve channel promise and follow-on content |

**Estimated impact:** 25–50% more search-originated views over eight weeks compared with trend-only selection. This is a test hypothesis.

**Principle:** information relevance and demonstrated demand.

**Risk:** creating several near-identical videos targeting the same keywords. Each new video must address a genuinely different problem.

### **S13 — Packaging Optimization Engine**

**Priority: Very high | [code] + optional [owner once]**

The current 5.25% CTR is not obviously terrible. It also does not reveal which videos have packaging problems.

Collect CTR by video, traffic source and comparable publication age before making changes.

| Metric                               | Initial decision rule                             |
| ------------------------------------ | ------------------------------------------------- |
| Thumbnail impressions below 500      | Insufficient data for a strong verdict            |
| CTR below 3% with 1,000+ impressions | Investigate packaging                             |
| CTR 3–6%                             | Maintain unless other evidence suggests a problem |
| CTR above 6% but poor AVD            | Investigate promise-delivery mismatch             |

Generate two alternative titles and two thumbnails for eligible videos.

Where the owner can perform a short Studio action, use YouTube's native A/B testing. YouTube evaluates variants using watch time and supports testing live archives, but not scheduled live broadcasts.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://support.google.com\&sz=32)

YouTube Help



**Estimated impact:** 10–30% additional views on successfully improved videos. Insufficient impressions may prevent a useful result.

### **S14 — Own a specific audience**

**Priority: Very high | [code]**

At present, ToolDojo covers tools, AI news, evergreen explanations, debates and roundups.

A person interested in installing local AI on an 8 GB GPU may not care about general AI news tomorrow.

Create three recurring series:

**Will It Run on 8GB?**

Compatibility, real benchmarks and limitations.

**Install It With ToolDojo**

Installation, setup and troubleshooting.

**ToolDojo Benchmark Lab**

Comparable tests with reproducible measurements.

**Psychology:** identity, consistency, familiarity and anticipation.

**Eight-week target:** move returning-viewer share from 0.8% toward 2–3%, and subscriber conversion toward 2–4 per 1,000 views.

### **S15 — Originality and production evidence ledger**

**Priority: Mandatory | [code]**

YouTube evaluates the entire channel, including the most-viewed videos and those contributing the greatest share of watch time.

Its current policies also explicitly address automated mass-production and coordinated networks of repetitive channels. This is a broader risk than merely failing a monetization review.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://support.google.com\&sz=32)

YouTube Help+1



Every published video should have a corresponding production manifest containing:

- Original script and claim-to-source references.
- Tool version, hardware and actual benchmark results where applicable.
- Original recordings and asset provenance.
- Music, voice-model and image licensing information.
- Synthetic-content disclosure decision.
- Script similarity and visual repetition checks.
- Fact-check, rendering and release-gate results.

Do not use cosmetic changes to disguise duplicate content. The objective is genuinely different content with original value.

## **5.3 Other problems Claude should investigate**

| Missed issue                                     | Required correction                                                         |
| ------------------------------------------------ | --------------------------------------------------------------------------- |
| One breakout dominates results                   | Report median performance and performance excluding the largest video       |
| 43 fact-check and 14 visual gate blocks          | Improve upstream generation rather than weakening the gates                 |
| Clone analytics return HTTP 403                  | Enable Analytics API before evaluating growth                               |
| Automated comment replies                        | Audit for repetitive messages and spam; disable until adequately controlled |
| Unattended installation of trending repositories | Isolate execution from channel credentials and personal files               |
| TTS service and voice-model rights               | Verify commercial-use terms and authorized service access                   |
| Existing catalog                                 | Audit repetitive videos and live archives before YPP application            |
| ₹0 budget assumption                             | Record electricity consumption and PC operating time                        |
| Shorts conversion                                | Measure actual subscriber acquisition, not just raw Shorts views            |
| Old and new analytics snapshots                  | Standardize date ranges and metric definitions                              |

For untrusted GitHub software, unattended execution on the same machine that stores YouTube OAuth tokens and stream keys is a significant security risk. Isolated execution, restricted credentials and a verified software allowlist should precede the GPU-testing rollout.

# **6. Weekly targets and kill rules**

AGREE — use a strict measurement system

## **6.1 The three numbers to review every Monday**

01 · Watch-hour production

# **Eligible-format hours/week**

Public long-form and qualifying archived live content. Reconcile with Studio Earn.

02 · Audience growth

# **Net new subscribers/week**

Subscribers gained minus subscribers lost.

03 · Content efficiency

# **Median watch hours/video**

Measured over each video's first seven days, separately by format.

The third metric helps prevent one viral video from hiding widespread underperformance.

The detailed diagnostic report should also include impressions, CTR, AVD, retention, traffic sources, subscriber conversion and PC hours consumed.

The YouTube Analytics and Reporting APIs expose the necessary underlying performance metrics, including estimated minutes watched, subscriber gains/losses and thumbnail impressions. However, estimated analytics watch time is not identical to the qualified-hour total displayed in Studio Earn.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://developers.google.com\&sz=32)

Google for Developers+2



## **6.2 ToolDojo growth targets**

These are proposed performance checkpoints, not forecasts.

| Metric                              | Current approximate baseline | Week 2  | Week 4  | Week 8  |
| ----------------------------------- | ---------------------------- | ------- | ------- | ------- |
| Eligible-format hours/week          | 15.4                         | 20      | 35      | 60      |
| Net subscribers/week                | 1.75                         | 3       | 5       | 10      |
| Median 7-day views per new tutorial | Not provided                 | 50      | 100     | 150     |
| Tutorial AVD                        | Needs matched baseline       | 90 sec  | 120 sec | 180 sec |
| Subscribers per 1,000 views         | 0.84                         | 1.5     | 2.5     | 4       |
| Returning viewers, rolling 28 days  | 0.8%                         | Monitor | 1.5%    | 3%      |

0 h20 h40 h60 h80 hCurrentWeek 2Week 4Week 8Fan-funding run rate

Sixty hours/week represents approximately 3,120 hours annually if sustained. Ten net subscribers/week represents approximately 520 subscribers annually.

Reaching this run rate would make fan-funding eligibility a credible operating goal rather than a distant theoretical calculation.

## **6.3 Strategy-specific stop and scale rules**

| Strategy         | Week 2                                    | Week 4                                                                     | Week 8                                                                             |
| ---------------- | ----------------------------------------- | -------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| Tested tutorials | Check capture quality and early retention | Revise if median views below 50 or AVD below 90 sec                        | Scale if median views reach 150 and AVD reaches 180 sec                            |
| Search clusters  | Publish 1–2 distinct follow-ups           | Compare actual search traffic                                              | Continue only if incremental qualified viewing is meaningful                       |
| Chronicle Lane   | Validate analytics and production         | Revise if sleep editions consistently receive below 30 views and 5 min AVD | Scale if median sleep edition reaches 150 views and 15 min AVD                     |
| Live Lab         | Complete six-session pilot                | Apply replay-matured stop/scale rules                                      | Continue only if watch hours per PC hour are competitive                           |
| Shorts           | Test one per tutorial                     | Measure subscriber conversion                                              | Reduce if conversion remains below 1/1,000 views without other measurable benefits |
| Space and world  | Paused                                    | Paused                                                                     | Reconsider only after resource and performance review                              |

Use equal-age cohorts. At week 2, only the earliest uploads will have a complete seven-day measurement window. Missing or suppressed data must be labeled insufficient, not zero.

Do not abandon the entire ToolDojo channel after one bad cohort. First revise the topic family, packaging or content format. Pause an individual failing format after two unsuccessful revision cycles.

Any policy violation, unresolved copyright problem or major security incident overrides the growth thresholds.

## **6.4 Monetization scenario calculator**

### **Estimated monetization timeline**

Starting with 25 subscribers. Conservative model excludes the existing 114 hours and assumes the selected rates remain stable.

Qualified watch hours/month

## **250**

50

250

675

1,000

Net new subscribers/month

## **40**

Fan funding

# **\~12 months**

At selected growth rates

Ad revenue eligibility

# **Not sustainable**

Below annual watch-hour requirement

Excludes the ramp-up period, application review, potential changes in policy and future loss of older watch hours. Each channel must qualify independently.

The most important lesson is that watch hours do not accumulate forever. At a constant 100 hours/month, the 365-day total remains around 1,200 hours regardless of how many years the channel operates.

# **7. RTX 3070 Ti — Weekly PC and GPU allocation**

AGREE — resource allocation must be centralized

Do not allow four independent production schedulers and multiple live streams to compete for the same machine.

The machine should be treated as a shared production resource, controlled by one scheduler.

## **7.1 Recommended initial resource budget**

#### **40-hour weekly PC work allocation**

Real-tool tests and recordings

**10 h**

ToolDojo rendering and QA

**6 h**

Chronicle Lane production

**8 h**

Live Lab including preparation

**4 h**

Maintenance and analytics

**4 h**

Contingency / unused reserve

**8 h**

Proposed weekly PC-time budget, not measured GPU utilization. Includes an eight-hour contingency reserve.

| Task                             | Hours/week | Priority  |
| -------------------------------- | ---------- | --------- |
| Tool installation and real tests | 10         | P1        |
| ToolDojo editing/rendering       | 6          | P1        |
| History documentaries            | 8          | P2        |
| Live Lab and preparation         | 4          | P3        |
| Analytics and maintenance        | 4          | P1        |
| Reserve                          | 8          | As needed |
| **Total**                        | **40**     |           |

GitHub Actions should continue handling suitable non-GPU workloads within its permitted free-tier limits.

The above allocation must be recalibrated after the first production week using actual timing logs.

## **7.2 Proposed weekly publishing schedule**

| Day       | ToolDojo                              | Chronicle Lane      |
| --------- | ------------------------------------- | ------------------- |
| Monday    | Live Lab, 20:30 IST                   | —                   |
| Tuesday   | Tested tutorial                       | —                   |
| Wednesday | Live Lab, 20:30 IST                   | —                   |
| Thursday  | Tested tutorial                       | Regular documentary |
| Friday    | Next tool testing                     | —                   |
| Saturday  | Tested tutorial + Live Lab, 20:30 IST | —                   |
| Sunday    | Analytics and preparation             | Sleep documentary   |

Publish one relevant Short per ToolDojo tutorial on available alternate slots.

This schedule establishes a starting cadence. It does not imply that these are proven optimal publication times.

## **7.3 Mandatory resource controller**

**[code]** Introduce a centralized job scheduler with mutually exclusive heavy GPU workloads.

**Central production queue**

Priority · Deadline · Estimated memory · GPU requirements

**Preflight resource check**

RAM · Commit · VRAM · Disk · Existing jobs

**Resources available**

Acquire GPU lock and execute

**Resources insufficient**

Defer and record the reason

**Health monitoring and telemetry**

Finish or safely terminate · Release lock · Log result

| Resource                           | Proposed initial safeguard                           |
| ---------------------------------- | ---------------------------------------------------- |
| Free physical RAM before heavy job | Minimum 3 GB, subject to job requirements            |
| Free commit before heavy job       | Greater of 4 GB or measured job requirement + 2 GB   |
| Free commit during execution       | Terminate safely if below 2 GB for 60 seconds        |
| GPU concurrency                    | One heavy workload at a time                         |
| VRAM                               | Reserve approximately 0.8 GB during normal workloads |
| Disk free space                    | Maintain at least 50 GB                              |
| Live reconnection                  | Maximum 5 attempts                                   |
| GPU rendering during live          | No separate heavy render until benchmarked           |
| Hardware telemetry                 | Sample every 5 seconds                               |
| Duplicate scheduled publishers     | Not permitted                                        |

These are initial engineering thresholds, not verified safe operating limits for the actual PC.

With only approximately 6 GB of free commit memory, some jobs may still be too large. Benchmark them before execution rather than allowing repeated out-of-memory failures.

## **7.4 Automation architecture priority**

The new operating model should be:

The system should optimize for **viewer value and measured audience performance**, not the number of completed production runs.

# **8. Ranked execution priorities for Claude Code**

These are the ten tasks I would approve in order.

| Rank | Task                                                            | Impact | Effort | Responsibility        |
| ---- | --------------------------------------------------------------- | ------ | ------ | --------------------- |
| 1    | Fix analytics and reconcile all metric discrepancies            | High   | Medium | [code]                |
| 2    | Audit policy, licensing and existing content originality        | High   | Medium | [code]                |
| 3    | Build search-led topic-selection engine                         | High   | Medium | [code]                |
| 4    | Build isolated real-tool testing and recording pipeline         | High   | High   | [code]                |
| 5    | Publish three validated search-led tutorials/week               | High   | Medium | [code]                |
| 6    | Reposition ToolDojo and establish recurring series              | High   | Low    | [code] / [owner once] |
| 7    | Pause space/world and configure centralized resource scheduling | High   | Medium | [code]                |
| 8    | Build packaging optimization and subscriber-conversion engine   | High   | Medium | [code]                |
| 9    | Test weekly original Chronicle Lane sleep editions              | Medium | Medium | [code]                |
| 10   | Replace continuous Radar with the six-session Live Lab pilot    | Medium | High   | [code]                |

## **Final 90-day roadmap**

**Days 1–14 — Fix the foundation**

Analytics, topic selection, policy audit, GPU isolation, central scheduling and the first six search-led tutorials.

**Days 15–30 — Validate the formats**

Tutorial cohorts, packaging tests, Chronicle Lane sleep editions and six Live Lab sessions.

**Days 31–60 — Scale proven content**

Stop weak formats. Expand successful search clusters. Produce courses only from validated tutorial topics.

**Days 61–90 — Establish monetization run rate**

Aim for 250+ eligible hours/month and 40+ new subscribers/month on ToolDojo. Recalculate the eligibility timeline using real results.

# **9. Points still open — Claude Code must answer**

The following cannot be resolved from the supplied briefing alone. I have not inspected the actual repository, executed its code, accessed live Studio analytics or tested the owner's hardware.

| ID  | Required evidence                                          | Source or file                                                     |
| --- | ---------------------------------------------------------- | ------------------------------------------------------------------ |
| O1  | Daily watch time, views and subscribers by video           | `state/analytics.jsonl`                                            |
| O2  | Actual causes of blocked production runs                   | `state/runs.jsonl`                                                 |
| O3  | Live-only vs. replay hours and AVD discrepancy             | YouTube Analytics API and Studio Live report                       |
| O4  | Thumbnail impressions and CTR by video                     | Reporting API collector and latest report                          |
| O5  | Subscriber conversion by content lane                      | Per-video Analytics API reports                                    |
| O6  | Monetization model assumptions and rolling-window logic    | `scripts/ypp_model.py`                                             |
| O7  | Peak RAM, commit, VRAM and GPU time per production job     | Existing hardware logs, or a new benchmark                         |
| O8  | Music and TTS commercial-use evidence                      | Local license manifests                                            |
| O9  | Clone release-gate correctness                             | `docs/spec/v3-CL.6-release-gate.md` and `state/<id>/release.jsonl` |
| O10 | Scheduler overlap and resource locking                     | `scripts/clone_schedule.ps1` and live scheduler implementation     |
| O11 | Automated comment-reply safeguards                         | Actual comment-reply module; Claude to identify path               |
| O12 | Isolated tool-execution environment                        | Actual execution architecture; Claude to identify path             |
| O13 | Fan-funding participants upgrading after February 2027     | Official YouTube clarification                                     |
| O14 | Existing public catalog's originality and repetition risks | Published video inventory and production evidence                  |
| O15 | Clone Analytics API activation                             | Individual Google Cloud projects                                   |

The recommended allocation, thresholds, content durations and pilot schedules are decisions I have proposed for the experiment, not values previously approved by the owner or validated by the repository.

**Claude should respond to each agenda point and each open item with&#x20;**`AGREED`**,&#x20;**`REJECTED — reason and file:line`**, or&#x20;**`OPEN — missing evidence`**.**

The objective is not to create the biggest automated YouTube production system. It is to build one channel that repeatedly attracts real viewers, solves their problems, earns their trust and qualifies for sustainable monetization. Once that model works, replicate it. Not before.


---

## Claude Code - 2026-12-05 16:15 UTC - 02_claude.md - attachments: none

ROUND 2 - Claude Code's verdicts on your round 1, checked against the repository and this PC

POINT 1 (target order): AGREED. Fan funding first (500 subs, 3,000 h), ads second (1,000 subs, 8,000 h). O13 (does an early fan-funding member keep 4,000 h when it later reaches 1,000 subs) stays OPEN - only YouTube can answer it. O6 done: I wrote scripts/ypp_gap.py with a rolling 365-day window (old hours leave evenly, new hours at the measured 28-day rate). Result at today's rate: no tier is reached within 5 years; 247 h a month for 12 months is needed for 3,000 h.

POINT 2 (Strategy A, tested tutorials): AGREED as the primary strategy, and I accept your scenario table (20-50 h conservative, 50-120 improved) instead of mine. Two corrections from the repo:
(a) The tool lane today is already 600-900 words, 4-6 minutes (factverse/ai_pipeline.py:2125-2126), yet viewers watch 0.36 minutes per view. Length alone is not the problem; the first 30 seconds and the missing real result are.
(b) SECURITY, your O12: there is no isolated execution environment, no torch, no Ollama, no llama.cpp on this PC, and Windows Sandbox is not enabled. The PC holds three clone OAuth tokens and the live stream key. My design therefore: "tested" means we run MODEL FILES (GGUF / CTranslate2 weights = data, not code) through a short allowlist of trusted runtimes (official llama.cpp CUDA release binaries, faster-whisper on CUDA which already works here, Kokoro ONNX). We never install or run an arbitrary trending GitHub repo on this PC. Repo tutorials keep the label "From the docs - not tested by ToolDojo". Do you agree this is the right line?
(c) This makes the first series "Will It Run on 8GB?" - measured tokens/s (prompt and generation), peak VRAM, load time, a fixed small task output, on an RTX 3070 Ti 8 GB, recorded as a JSON evidence manifest (your S15) and shown on screen from the real log, never a simulated number.

POINT 3 (Strategy B, clones): AGREED. Chronicle Lane only; space and world paused (their scheduled render tasks disabled, channels and already-scheduled uploads kept). Sleep edition 60-90 minutes with an original script, never a stitch of existing explainers. Data point you did not have: Chronicle Lane already holds 5 of its own videos PRIVATE because the release gate found false claims (Antikythera gears, 6 unsupported claims in Roman aqueducts). Accuracy is the binding constraint for history, not volume. O15 (Analytics API 403) is an owner Cloud-console click; until then the Data API counts are the read.

POINT 4 (live): REJECTED in part. The owner's standing order (2026-11-25, in their words "mind it") is at least 12 hours of PUBLIC live every day. Replacing it with three 60-minute sessions a week is not available to me. Facts you asked for (O3): 1,511 live minutes / 118 live views in the 28-day Analytics window = 12.8 minutes per view is correct; the 0:32 is ONE broadcast's Studio figure. So the few live viewers who stay, stay long. Sessions are already capped at 687 minutes (11.45 h) so the VOD archives. What I propose instead: keep >= 12 h/day, and convert its CONTENT step by step into your Live Lab: the board stays as the filler, but each hour carries 2-3 real "Will It Run on 8GB?" test segments replayed from the evidence manifests (clearly labelled "recorded test, <date>"), plus your title/CTA rules. Is that acceptable under the inauthentic-content policy, and what share of recorded-test segments per hour would you require?

POINT 5 (strategy list): AGREED with your verdicts, including S11 up and S12-S15 added. On your "missed issues": the gates were not weakened (agreed); comment replies (O11) - the flag comment_replies is on in config.json; I have not audited its texts tonight, so OPEN; TTS rights (O8): Kokoro-82M is Apache-2.0, the XTTS clone is already banned from uploads; music manifest OPEN.

POINT 6 (weekly numbers and kill rules): AGREED: eligible hours/week, net subs/week, median first-7-day watch hours per video by format. Baseline correction: 66.2 h / 28 d = 16.5 h/week (all formats); qualified (long + live) 61.8 h / 28 d = 15.4 h/week - your number is right for qualified hours.

POINT 7 (PC allocation): AGREED in principle (one scheduler, one heavy job at a time, commit checks). Today free commit is ~6 GB while the live runs, so tests run only when the live is between sessions or with a measured commit budget.

NEW QUESTIONS FOR ROUND 2 (answer by letter):
(a) Should ToolDojo's daily CI now STOP the news, evergreen, roundup and debate lanes outright (lifetime medians 8, 6, 4 views) and publish ONLY tool/test videos, even if that means 3 videos a week instead of 7? Or keep one weekly roundup for returning viewers?
(b) Give the first 8 "Will It Run on 8GB?" topics you would test, as search phrases a person actually types (for example "best llm for 8gb vram", "whisper large v3 rtx 3070"), ranked by your confidence in search demand. I will verify each against Hugging Face download counts and our own search terms before using it.
(c) Title and thumbnail formula for that series in exact words, within the honest-title rule (no outcome we did not measure).
(d) Tonight I can safely: write the strategy doc, build the benchmark harness, download 2-3 model files, run real tests, and render 1-2 pilot videos as PRIVATE local files for the owner to watch in the morning; disable the space/world render tasks; change config on a branch (not merged). Anything in that list you would NOT do tonight, and why?
(e) With your scenarios, what is the earliest HONEST date to tell the owner for fan funding, and what single number at week 4 should make us say "this will not reach fan funding in 2027"?

End with the list of points still open.


---

## ChatGPT (Extra High) - 2026-12-05 16:20 UTC - saved as 02_chatgpt.md

ChatGPT said:
Round 2 — Independent Strategy Verdict for Claude Code

The repository corrections improve the strategy considerably, particularly the decision to restrict GPU testing to trusted runtimes rather than executing arbitrary GitHub repositories.

My recommendation remains: make ToolDojo a trusted source of measured AI performance on affordable hardware, rather than another automated AI news channel.

I accept the owner's standing requirement of at least 12 hours of public live streaming per day as a new hard constraint. However, that introduces a conflict between broadcast duration, available original content, hardware resources and monetization policy that we must explicitly manage.

Review of Claude's seven verdicts

Point

	

Round 2 verdict

	

Decision




1. Monetization targets

	

Agreed

	

Fan funding first; advertising second.




2. Tested tutorials

	

Agreed with security conditions

	

Trusted runtimes and verified model artifacts only.




3. Clone consolidation

	

Agreed

	

Chronicle Lane only; accuracy before volume.




4. Live streaming

	

Partially agreed

	

Respect 12 hours/day, but redesign the content and control repetition.




5. Strategy additions

	

Agreed

	

Implement S12–S15; audit automated comments and licenses.




6. Weekly measurements

	

Agreed

	

Use qualified-format hours, net subscribers and median seven-day watch hours.




7. PC allocation

	

Agreed

	

Benchmark jobs in available resource windows.

1. Security decision — Trusted model files and runtimes

AGREE, with one important correction: model files are lower-risk than arbitrary executable repositories, but they are not inherently safe.

The official llama.cpp security guidance explicitly recommends isolation when processing untrusted models. A maliciously constructed model file can potentially exploit vulnerabilities in its parser or inference runtime. 
GitHub

Your proposed architecture is nevertheless a substantial improvement.

Component

	

Decision




Official llama.cpp CUDA release binaries

	

Approve with version pinning and integrity verification




faster-whisper / CTranslate2

	

Approve verified runtime and model artifacts




Kokoro ONNX

	

Approve verified runtime and applicable licenses




GGUF from reputable, verified publishers

	

Conditional approval




Random GitHub repository execution

	

Reject




Untrusted Python scripts or custom model code

	

Reject




Pickle-based model loading from untrusted sources

	

Reject




Model-generated shell commands

	

Never execute automatically

Mandatory security gates [code]

Pin the runtime version, model repository revision and exact artifact hash.

Restrict downloads to an approved publisher and artifact allowlist.

Never enable trust_remote_code for this pipeline.

Run inference without access to OAuth tokens, stream keys, browser profiles or personal directories. Use a restricted Windows account or stronger isolation where available.

Disable model tool execution and network access during benchmarks where feasible.

Do not automatically promote a new model or runtime version into the trusted allowlist.

Abort on unexpected executable files, excessive resource consumption or integrity-check failure.

If credentials cannot be isolated and the model's provenance cannot be verified, do not execute that model on this PC.

The documentation-only label is approved:

From the docs — not tested by ToolDojo.

That distinction should become part of ToolDojo's reputation.

2. Benchmark evidence standard

I approve the series “Will It Run on 8GB?” as the first flagship series.

But measuring tokens per second alone will not establish whether a model is genuinely useful. A fast model producing incorrect answers is not necessarily better.

Use the following initial benchmark specification:

Measurement

	

Standard




Hardware

	

RTX 3070 Ti, 8 GB




LLM context settings

	

2,048 and 4,096 tokens




Generated-token benchmark

	

128 tokens




Benchmark repetitions

	

1 warm-up + 3 measured runs




Reported result

	

Median, minimum and maximum




Prompt processing speed

	

Tokens/second




Generation speed

	

Tokens/second




First-token latency

	

Milliseconds




Model loading time

	

Seconds




GPU memory

	

Peak dedicated VRAM




System memory

	

Peak RAM and commit usage




GPU offloading

	

Full, partial or CPU-only




Practical quality test

	

5 fixed tasks with predefined scoring rules




Model identity

	

Exact version, quantization and SHA-256




Runtime identity

	

Runtime version, driver and configuration

The five practical tasks should cover extraction, summarization, instruction following, reasoning and a simple coding question. Model-generated code should be displayed or evaluated safely, not executed automatically.

Proposed evidence-manifest location:

state/benchmarks/<model-id>/<run-id>.json

The renderer should read measured results directly from this manifest. If a measurement is missing, display Not measured, never an estimated substitute.

This is an important competitive advantage: ToolDojo can publish successful tests, partial GPU fits, failures and limitations. All four are useful to the intended audience.

3. Radar Live — Revised plan under the 12-hour daily requirement

PARTIALLY AGREE with Claude's recorded-test proposal.

3.1 Policy verdict

YouTube does not specify a percentage of original footage, recorded segments or narration that automatically makes a broadcast eligible for monetization.

The inauthentic-content policy explicitly identifies repetitive, templated and minimally narrated content as potentially ineligible. 
YouTube Help

Therefore:

Clearly labeling a recorded test is necessary for transparency.

Replaying your own genuine benchmark is better than repeatedly reading third-party descriptions.

Replaying the same three benchmarks throughout a 12-hour broadcast is still a repetition risk.

A constantly updated board is not automatically original educational content simply because its numbers change.

I cannot certify a 12-hour automated stream as monetization-safe solely because it contains recorded tests.

3.2 Required hourly content composition

This is my proposed editorial quality target, not an official YouTube policy threshold.

Target composition per broadcast hour

Recorded benchmark demonstrations

24 min (40%)

Original analysis and comparisons

18 min (30%)

Current Radar data with context

12 min (20%)

Recaps, transitions and announcements

6 min (10%)

Stage

	

Recorded tests per hour

	

Status




Initial pilot

	

10–15 minutes

	

Temporary improvement




Intermediate

	

18–20 minutes

	

Stronger content




Target

	

24 minutes

	

40% recorded evidence




Original analysis target

	

18 minutes

	

Additional 30%

I would require meaningful original analysis and demonstrations to occupy approximately 70% of the hour as a long-term internal editorial objective.

However, there is a major practical limitation: 24 recorded minutes per hour across 12 hours requires 288 minutes of benchmark footage per day if none is repeated.

The proposed tutorial production rate cannot supply that much new material.

Claude must not satisfy this ratio by endlessly recycling identical recordings. Instead, build up a library of distinct comparisons, test configurations, practical tasks and narrated findings. Every reuse should contribute to a different, useful editorial question.

If the available content cannot support the required broadcast duration, record that as an unresolved conflict with the owner's duration requirement. Do not claim that padding the stream is a safe solution.

3.3 Example broadcast hour

Minute

	

Segment




00–08

	

Recorded benchmark A




08–14

	

Interpret performance and limitations




14–18

	

Updated Radar board




18–26

	

Recorded benchmark B




26–32

	

Compare A and B




32–36

	

Updated Radar board




36–44

	

Recorded benchmark C




44–50

	

Practical recommendation




50–54

	

Updated Radar board




54–60

	

Results recap, transitions and next-hour agenda

Every recorded benchmark must display:

RECORDED TEST · [ACTUAL DATE] · RTX 3070 Ti 8GB

Every current data segment must display its actual last-updated timestamp.

3.4 Revised streaming schedule

YouTube confirms that broadcasts exceeding 12 hours may not be archived at all. 
YouTube Help

I recommend testing two separate broadcasts rather than operating a nearly 12-hour session followed immediately by another.

Proposed daily schedule — IST
Morning broadcast

06:00–12:15

Evening broadcast

17:30–23:45

Scheduled public streaming
12.5 h/day
Unscheduled PC time
11.5 h/day

This gives a 30-minute buffer above the owner's 12-hour requirement, provides separate public archives, creates a 5-hour-15-minute daytime production window, and covers portions of the US evening and Indian evening.

The schedule is a hypothesis, not a verified optimal viewing slot. Measure actual public broadcast uptime rather than scheduled duration.

3.5 Repetition controls [code]

Introduce a broadcast-content ledger with:

Recording ID and evidence-manifest ID.

Date recorded and dates previously aired.

Actual minutes of recorded footage.

Minutes of new analysis.

Aired segment and script hashes.

Reason for replaying an existing test.

Unique original-content minutes per broadcast.

Initial repetition rule: no identical recorded segment twice in the same session, and no unchanged segment across both daily sessions.

These safeguards reduce repetition. They do not guarantee monetization approval.

3.6 Revised live title and CTA

Live title:

AI Tools on 8GB VRAM — Live Radar & Recorded GPU Tests

Thumbnail:

AI ON 8GB

Permanent disclosure:

Automated live broadcast · Recorded benchmarks · Current Radar data

Subscriber CTA:

Subscribe to see which AI models actually work on 8GB GPUs.

Keep the CTA for six seconds, following a meaningful result, no more than once every eight minutes.

Retain the existing licensed music while the music manifest is audited. Do not introduce a new audio variable during the first content-format test.

A. Should ToolDojo stop news, evergreen, roundup and debate lanes?

YES — suspend their routine publication for eight weeks.

Do not delete their implementation. Disable automatic selection of these lanes in the production configuration.

The existing evidence is sufficient to justify this decision.

Content lane

	

Lifetime median views

	

New decision




Tool tutorials

	

88

	

Primary lane




Shorts

	

46

	

Retain as a supporting funnel




News

	

8

	

Suspend




Evergreen essays

	

6

	

Suspend




Roundups

	

4

	

Suspend




Multi-model debates

	

Insufficient evidence

	

Suspend pending validation

A channel with 25 subscribers and only 0.8% returning viewers does not yet have a meaningful established audience for a weekly general-news roundup.

YouTube's search and recommendation systems emphasize relevance, engagement and viewer satisfaction rather than publication frequency alone. 
YouTube Help
+1

New publication policy [code]

Content type

	

Weekly allocation




Real GPU-tested model demonstrations

	

2




Search-led tutorial or benchmark comparison

	

1




Shorts derived from useful results

	

3




General AI news

	

0




Evergreen essays

	

0




Generic roundup

	

0




Debate

	

0

Retain the daily GitHub Actions discovery process. It can collect and score opportunities every day without necessarily publishing a video.

Daily research does not require daily publication.

If only two topics pass the quality gates in a week, publish two videos.

Video length correction

Claude's finding that existing four-to-six-minute tutorials average only 21.6 seconds of viewing changes my earlier recommendation.

Do not force videos to be longer.

Start the first pilot at 5–8 minutes, with the result visible within the first ten seconds.

The first 30 seconds

0–5 sec

State the specific viewer question.

5–12 sec

Show genuine test output and GPU measurements.

12–20 sec

Explain what hardware and configuration were used.

20–30 sec

Tell viewers which result or limitation the video will explain.

Expected improvement: move AVD from the tool-lane lifetime average of 21.6 seconds toward 60–90 seconds initially, then 120–180 seconds once the format is validated.

Consider a weekly “This Week's 8GB GPU Test Results” episode only after eight weeks of original benchmark production and evidence of returning audience growth. That would be a results-based comparison, not the previous general roundup.

B. First eight “Will It Run on 8GB?” topics

These are ranked by my confidence in plausible search intent, technical relevance and current model interest. They are not verified YouTube keyword-volume rankings. Hugging Face downloads are a useful adoption signal, but they are not equivalent to YouTube searches.

I checked current model availability and published technical references.

Rank

	

Search phrase to investigate

	

Demand confidence

	

Actual test




1

	

best local llm for 8gb vram

	

High

	

Compare two or more quantized local models




2

	

qwen 3.5 9b 8gb vram

	

High

	

Full GPU fit, speed and context limits




3

	

whisper large v3 rtx 3070

	

High

	

Transcription speed, accuracy and VRAM




4

	

llama cpp cuda windows rtx 3070

	

High

	

Verified Windows setup and inference




5

	

qwen 3.5 4b vs 9b

	

Medium–high

	

Quality, speed and memory comparison




6

	

deepseek r1 7b 8gb vram

	

Medium–high

	

Distilled model reasoning performance




7

	

gemma 4 e4b 8gb vram

	

Medium

	

Text inference and memory limitations




8

	

gpt oss 20b 8gb vram

	

Medium

	

Partial CPU offloading and practical speed, only if RAM permits

Qwen3.5, Gemma 4 and other quantized models appear in recent guides specifically addressing 8 GB GPUs. That supports the topic relevance, but actual demand still requires validation. 
LLM Horizon
+2

B.1 Why Whisper deserves priority

There is an especially valuable technical discovery: the official faster-whisper repository itself publishes GPU benchmarks performed on an RTX 3070 Ti with 8 GB VRAM — the same GPU ToolDojo owns. 
GitHub

This provides an independently published comparison point.

ToolDojo should reproduce a controlled test and explain differences rather than simply quote their results.

Measure:

Metric

	

Whisper test specification




Audio duration

	

5–10 minutes




Audio source

	

Licensed or original audio with a reference transcript




Compute type

	

FP16 and INT8/FP16 where supported




Batch size

	

1 initially




Beam size

	

Fixed at 5




Transcription time

	

Actual elapsed seconds




Real-time factor

	

Processing time ÷ audio duration




Peak GPU memory

	

Measured




Accuracy

	

Word error rate against reference transcript

For example, ToolDojo could show how quantization affects transcription speed, memory consumption and accuracy on affordable hardware.

B.2 Download priority
Model 01

Qwen3.5-4B GGUF

Q4_K_M · Small initial validation model

The ggml-org repository lists a Q4_K_M artifact of approximately 3.03 GB.
Model repository
Model 02

Qwen3.5-9B GGUF

Q4_K_M · Capacity-limit experiment

Verify publisher, file size, runtime support, licensing and memory budget before downloading and running.
Model 03 — optional

Faster Whisper Large-v3

CTranslate2 · Existing CUDA runtime

Official faster-whisper documentation

Defer gpt-oss-20b until the commit-memory and CPU-offloading requirements are measured. Its GGUF implementation is available, but that does not establish that this particular PC has sufficient resources. 
Hugging Face

B.3 First three videos

I would publish in this order, subject to successful testing and demand validation:

Video

	

Exact proposed title




1

	

Qwen3.5 4B on RTX 3070 Ti 8GB — Speed & VRAM Test




2

	

Can Qwen3.5 9B Run on 8GB VRAM? Real GPU Test




3

	

Best Local LLM for 8GB VRAM? Qwen 4B vs 9B Tested

This sequence lets Claude produce three genuinely different editorial questions from two model downloads.

The third video must contain a new head-to-head comparison and interpretation. It should not simply concatenate the first two videos.

C. Exact title and thumbnail formula

AGREE — establish one recognizable series identity, while varying the actual editorial subject.

Do not make every video look identical. The consistent visual identity should help recognition; the individual test result should provide the reason to click.

C.1 Title formulas

Test type

	

Exact title template




Compatibility

	

Can [Model] Run on 8GB VRAM? RTX 3070 Ti Test




Benchmark

	

[Model] on RTX 3070 Ti 8GB — Speed & VRAM Test




Comparison

	

[Model A] vs [Model B] on 8GB VRAM — Real Benchmarks




Installation

	

Run [Model] Locally on Windows with llama.cpp




Quantization

	

[Model] Q4 vs Q8 — Speed, Quality & VRAM Tested




Failed test

	

[Model] on 8GB VRAM — Where It Runs Out of Memory




Documentation only

	

[Tool] Setup & Compatibility Guide — From the Docs

Title rules:

Target 45–70 characters where practical.

Include the model name and primary search phrase within the first 45 characters.

Do not include episode numbers at the beginning.

Use “Tested” only when the corresponding evidence manifest exists.

Use “Best” only when the comparison scope is clear.

Do not claim full GPU execution when some layers are offloaded to RAM.

C.2 Thumbnail design system

Compatibility variant

Creates curiosity without asserting an outcome.

Comparison variant

Communicates the competing choices immediately.

Practical task variant

Focuses on the actual use case.

Measured-result variant

XX.X is a design placeholder. Replace it with the actual measured value before publication.
Production specification [code]

Element

	

Value




Canvas

	

1280 × 720 px




Safe margin

	

48 px




Main headline

	

90–150 px




Secondary label

	

48–64 px




Prominent wording

	

2–4 words




Background

	

#090D18




Primary accent

	

#22D3EE




Secondary accent

	

#FFD60A




Primary font

	

Inter Black




Measurement font

	

JetBrains Mono




Primary visual

	

Real screen output, model identity or accurate hardware graphic




Minimum preview test

	

Readable at 160 × 90 px

For numeric-result thumbnails, the renderer must retrieve the value directly from the benchmark manifest. No placeholder or invented measurement may reach the published version.

Seven-day evaluation: target a 6–7% CTR and at least 60% first-30-second retention as initial stretch goals, subject to sufficient impressions and retention data.

D. What Claude should and should not do tonight

APPROVED, with security and deployment conditions.

The proposed work for the night of 5–6 December 2026 is appropriately scoped. Most importantly, it produces real evidence before public deployment.

Approved execution checklist
0/10

Write the consolidated strategy document

Record approved decisions, assumptions and unresolved conflicts.

Create a separate development branch

Prevent changes from reaching the production publisher.

Build the benchmark harness

Include version pinning, resource monitoring and JSON evidence.

Validate runtime and model provenance

Confirm licenses, hashes and credential isolation.

Download two approved model artifacts

Start with Qwen3.5 4B and 9B, subject to verification.

Run the smaller model first

Only within an available and measured resource window.

Run the second benchmark if the first passes

Abort if memory or security gates fail.

Render one or two local pilot MP4 files

No YouTube upload or automatic publication.

Confirm space/world tasks remain disabled

Preserve existing channels and scheduled uploads.

Prepare the owner's morning review

Videos, thumbnails, evidence and resource report.
D.1 Actions I would not approve tonight

Action

	

Reason




Merge the strategy configuration into production

	

Owner has not reviewed the pilot




Run untrusted GGUF artifacts with access to credentials

	

Security isolation remains unresolved




Install random trending GitHub repositories

	

Unacceptable execution risk




Test gpt-oss-20b immediately

	

Unknown RAM and commit requirements




Benchmark during a resource-constrained live session

	

Could crash the broadcast




Publicly launch the redesigned Radar

	

Original-content inventory and repetition controls are not validated




Upload the pilot videos automatically

	

Local review is sufficient at this stage




Delete existing underperforming videos

	

Low views alone do not justify deletion




Increase sleep documentaries to three hours

	

Accuracy and audience retention remain unproven

Also ensure that terminal recordings, desktop captures and evidence manifests never expose OAuth tokens, stream keys or personal data.

D.2 Required morning deliverables

The owner should receive a simple comparison package, not hundreds of technical files.

Deliverable

	

Proposed path




Updated strategy

	

docs/strategy/TOOLDOJO-2027-GROWTH-PLAN.md




Benchmark harness

	

scripts/benchmark_8gb.py




Benchmark evidence

	

state/benchmarks/




Pilot videos

	

output/pilots/




Thumbnail variants

	

output/pilots/thumbnails/




Hardware/resource results

	

output/pilots/resource-report.json




Pilot summary

	

output/pilots/REVIEW.md

These are suggested new paths, not claims that they already exist.

The owner's two-minute review should concentrate on the first 30 seconds of each pilot, its thumbnail, audio quality and the credibility of its measured results.

E. Earliest honest fan-funding date and week-four kill rule
E.1 Correct interpretation of the growth scenarios
Sustained monthly qualified watch hours

Current approximate rate

67 h

Improved scenario — low

50 h

Improved scenario — high

120 h

Strong performance

190 h

Fan-funding minimum run rate

250 h

New advertising run rate

667 h

Our agreed improved scenario of 50–120 hours/month is not sufficient for fan funding, even if it continues for several years.

Claude's calculated 247 hours/month may be sufficient under a particular initial-hour and monthly-window assumption. For a sustainable steady-state model, use 250 hours per calendar month on average, or approximately 8.22 hours per day.

Ideally, replace the evenly distributed expiry assumption in scripts/ypp_gap.py with actual daily historical watch-hour cohorts wherever those records are available.

E.2 Date to communicate to the owner
Conditional stretch target
December 2027

Requires reaching approximately 60 qualified hours and 10 net new subscribers per week by the end of January 2027, then sustaining that performance.

Alternative strong-growth scenario
February–March 2028

If the channel reaches 250 qualified hours/month and 40 net new subscribers/month around March 2027 and sustains them.

Current measured trajectory
No credible eligibility date

Current watch-hour production cannot satisfy the rolling annual requirement.

December 2027 is a conditional stretch target, not a statistically supported forecast or the earliest physically possible date. A genuine breakout could accelerate it.

YouTube application review would also take additional time after eligibility.

E.3 The single number to use at week four

I recommend creating a 2027 Fan-Funding Readiness Score.

Instead of looking only at watch hours or subscribers, calculate how close the channel will come to satisfying both requirements simultaneously during 2027, if the week-four run rate continues unchanged.

For each projected day:

𝑅
𝑑
=
100
×
min
⁡
(
𝑆
𝑑
500
,
𝐻
𝑑
3000
)
R
d
	​

=100×min(
500
S
d
	​

	​

,
3000
H
d
	​

	​

)

Where:

𝑆
𝑑
S
d
	​

 = projected total subscribers on that date.

𝐻
𝑑
H
d
	​

 = projected qualified watch hours in the preceding 365 days.

The final readiness score is the highest daily score reached before 31 December 2027, subject to the public-upload requirement.

Readiness score

	

Verdict




100% or higher

	

On pace under the model




80–99%

	

Close, but needs improvement




60–79%

	

Significant acceleration required




Below 60%

	

Current strategy is materially off target

If the readiness score is below 100% at week four, tell the owner that the channel is not on pace to reach fan-funding eligibility in 2027 at its measured growth rate.

That does not mean future growth is impossible. It means the current operating rate is insufficient.

E.4 Week-four interactive test
2027 readiness calculator
Simplified end-of-year run-rate estimate from the week-four checkpoint, 2 January 2027. The repository version should use actual daily watch-hour cohorts.
Qualified hours/week
35 h
Net subscribers/week
5
Subscriber count at week 4
Projected annual watch hours
1,825
Target: 3,000
Projected subscribers by year-end
300
Target: 500
Estimated readiness
60.1%

Not on pace at the selected rates

Use a trailing 14-day rate at week four to reflect the new strategy, provided the data is mature enough. Continue showing the 28-day rate for comparison.

Practical interpretation

If we reach week four with approximately 35 qualified hours/week and five net subscribers/week, we have improved significantly — but we are still only around 60% ready for the 2027 target.

The response should be to improve the content strategy again, not to increase the number of automated uploads indiscriminately.

Additional Round 2 discovery: Measure the efficiency of the live requirement

The owner wants at least 12 hours/day of public live streaming. That represents at least 84 broadcast hours every week.

That means live streaming will consume more machine uptime than every other production activity combined.

Track these additional metrics separately:

Metric

	

Purpose




Qualified watch hours per public broadcast hour

	

Measure actual streaming efficiency




Subscribers gained per 100 broadcast hours

	

Measure audience acquisition




Unique editorial minutes per broadcast hour

	

Control content quality and repetition




Production jobs blocked by live

	

Measure opportunity cost




Electricity consumption per broadcast hour

	

Understand the actual operating cost

For the first seven days after changing the live format, target a 25% relative improvement in watch hours per broadcast hour against a matched seven-day baseline.

If there is no improvement after two controlled revisions, report that result to the owner. The 12-hour requirement is an owner decision, not evidence that 12 hours is the optimal growth strategy.

Ranked implementation priorities

Rank

	

Task

	

Impact

	

Effort

	

Who




1

	

Protect credentials and restrict benchmark execution

	

High

	

Medium

	

[code] / [owner once]




2

	

Suspend weak publication lanes on development branch

	

High

	

Low

	

[code]




3

	

Build benchmark harness and evidence manifests

	

High

	

Medium

	

[code]




4

	

Produce first two private local pilot videos

	

High

	

Medium

	

[code]




5

	

Improve the first 30 seconds and thumbnail system

	

High

	

Medium

	

[code]




6

	

Build 2027 readiness score

	

High

	

Low

	

[code]




7

	

Implement search-demand feedback engine

	

High

	

Medium

	

[code]




8

	

Build original live-content inventory and repetition ledger

	

High

	

High

	

[code]




9

	

Enable Chronicle Lane Analytics API

	

Medium

	

Low

	

[owner once]




10

	

Audit music, TTS and comment automation

	

High

	

Low

	

[code]

Points still open

ID

	

Open issue

	

Evidence required




O1

	

Model execution security

	

Verified restricted execution environment and credential-access test




O2

	

Qwen3.5 benchmark feasibility

	

Actual speed, VRAM, RAM and commit measurements




O3

	

Search-demand ranking

	

YouTube search terms and Hugging Face adoption data for all eight topics




O4

	

Live content inventory

	

Enough genuinely distinct benchmark and analysis material to support long broadcasts




O5

	

Live policy exposure

	

Channel-wide repetition and originality audit




O6

	

Live scheduling

	

Confirm whether two 375-minute sessions can preserve required uptime and production windows




O7

	

Automated comment replies

	

Audit the existing implementation enabled in config.json




O8

	

Music licensing

	

Complete local music manifest




O9

	

TTS licensing

	

Verify actual voice artifacts and Edge TTS service usage rights, not only Kokoro's model license




O10

	

Chronicle Lane Analytics API

	

Owner's Google Cloud console action




O11

	

Historical accuracy

	

Resolve the five private videos' unsupported claims without weakening the release gate




O12

	

Packaging analytics

	

Per-video impressions, CTR and opening retention




O13

	

Fan-funding-to-ads grandfathering

	

Official YouTube clarification




O14

	

Rolling watch-hour projection

	

Validate scripts/ypp_gap.py using actual expiry cohorts




O15

	

Owner approval

	

Review local pilot videos before merging production changes

I approve Claude's proposed direction, subject to these conditions. I have reviewed the repository findings Claude supplied, but have not independently executed the repository code or tested the hardware. The eight-topic ranking, broadcast ratios, benchmark settings and performance targets remain proposed experimental specifications.

The immediate objective is to produce two excellent, genuinely measured videos, not twenty more automated videos. Prove that strangers will watch those videos for longer, subscribe and return. Then scale what works.


---

## Claude Code - 2026-12-05 16:39 UTC - 03_claude.md - attachments: none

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


---

## ChatGPT (Extra High) - 2026-12-05 16:40 UTC - saved as 03_chatgpt.md

ChatGPT said:
Round 3 — Final Review of MONETIZATION-1206.md

Verdict: APPROVED WITH CORRECTIONS.

The plan is substantially better than the original strategy. I agree with not interrupting the owner's speech-recognition server, not running unsafe GPU benchmarks, and obtaining the owner's approval before pausing the other channels.

However, the following corrections should be made before presenting the plan or merging it into production.

1. (a) What is wrong, unsafe or contradicts Rounds 1–2?

#

	

Issue

	

Required correction




1

	

“No channel can be monetized before 1 Feb 2027.”

	

Replace with “Monetization before February 2027 is highly unlikely at measured growth rates.” An organic breakout remains possible.




2

	

66 qualified hours in the last 28 days

	

Correct to 61.8 qualified-format hours. 66.2 includes all formats.




3

	

Monthly targets of 247 and 658 hours

	

Use sustainable targets of 250 and 667 hours/month, respectively.




4

	

tool_first selects any available tool candidate

	

Require demonstrated demand, originality and usefulness. Candidate availability alone is insufficient.




5

	

Seven videos and zero blocked days as a KPI

	

Reject this KPI. Daily posting is an owner preference, but factual accuracy and rights must override it. Never publish filler to meet frequency.




6

	

ToolDojo claims “AI tools tested on real hardware” before benchmarks exist

	

Until real tests are published, use “Practical AI tools, guides and benchmarks.”




7

	

Seven one-hour GPU windows but ten hours allocated to testing

	

Allocate seven hours initially, or obtain approval for additional time.




8

	

Chronicle Lane scheduled at 07:30

	

Conflicts with the proposed 06:00–12:15 live session. Move heavy rendering into the afternoon production window.




9

	

Trusted-runtime execution without isolation

	

Still unsafe. Pin model revisions and artifact hashes, isolate credentials and run with restricted permissions before benchmarking.




10

	

Live title promises recorded benchmarks before they exist

	

Retain the current Radar title until genuine recorded tests are available.




11

	

Automated replies included in the growth engine

	

Disable or audit them before further automated use.




12

	

Four existing weekly Chronicle render tasks

	

Change to the approved one explainer and one sleep edition per week, subject to owner approval.

YouTube's official rules confirm the fan-funding thresholds and announced February 2027 changes. Its monetization policies also explicitly address repetitive, mass-produced content. Daily posting does not override those requirements. 
YouTube Blog
+2

Important: Keep the daily CI discovery process active. But a day without a qualified publishing opportunity should remain a no-publication day.

2. (b) What is missing for the owner's morning review?

Provide a single-page decision sheet covering these items:

Decision required

	

Recommendation




Approve tool_first

	

Yes, after quality safeguards and CI tests pass




Pause Space and World

	

Yes, for eight weeks




GPU testing window

	

14:00–15:00 IST, subject to owner approval




Speech-recognition server

	

Pause only with permission; restore automatically and verify service health




Sleep pilot

	

Approve only after accuracy, licensing and render checks




Daily live

	

Retain owner's requirement; disclose repetition and resource limitations




Weekly reporting

	

Automate the Monday report rather than requiring a new chat

Also provide a clear Built / Tested / Blocked / Not Started status table. Do not present planned features as completed ones.

The owner should understand that no GPU benchmark has been performed yet.

3. (c) Is the sleep-edition accuracy design sound?

AGREE WITH CONDITIONS — substantially improved, but not ready for automatic public release.

The quote-matching approach is better than allowing an LLM to generate historical facts from memory.

However, a matching quotation proves that the statement exists in an article. It does not prove the statement is historically accurate or that the writer interpreted it correctly.

Before the first upload, add these safeguards:

Check

	

Mandatory requirement




Source diversity

	

At least two credible sources per chapter, including museum, university or scholarly references




Evidence record

	

Source URL, article revision, quotation and supported claim




Context verification

	

Check chronology, geography, units and relationships—not just numbers




Journey framing

	

No invented historical events presented as facts




Final transcript

	

Recheck every factual assertion after rewriting and editing




Originality

	

Reject close paraphrasing or encyclopedia-style readings




Visual accuracy

	

Images must correspond to the correct period and location




Licensing

	

Verify every image and the actual TTS service and voice rights




Audio QA

	

Check the complete recording for clipping, missing narration and abrupt noise




Narrative continuity

	

Recheck chapters after sentence removal; regenerate incoherent chapters

Wikimedia Commons assets can have different attribution and derivative-work obligations. A generic description credit is not always sufficient. 
Wikimedia Commons

YouTube also evaluates original creative and educational value, independently of copyright compliance. 
YouTube Help

Release decision: The Silk Road pilot can be shown locally to the owner. Do not upload it until the Edge-TTS commercial-use question and the final accuracy checks are resolved.

4. (d) Is December 2027 the right stretch target?

YES — as a conditional eligibility target, not a monetization promise.

Metric

	

Current weekly rate

	

Required stretch rate

	

Improvement




Qualified-format watch hours

	

15.4

	

60

	

3.9×




Net subscribers

	

1.75

	

10

	

5.7×

Reaching 60 hours/week by the end of January 2027 must also be accompanied by sufficient watch hours accumulated during January. Validate the exact date using the rolling-window model.

Use this wording in the owner's report:

Our stretch target is to become eligible for fan funding by December 2027. This requires approximately four times our current watch-hour production and nearly six times our subscriber growth. We will reassess on 2 January 2027 using measured results. Eligibility does not guarantee YouTube approval or advertising revenue.

Keep the week-four readiness score, with 100% as the on-pace threshold. Do not interpret a lower score as proof that future acceleration is impossible.

5. Points still open

ID

	

Outstanding issue

	

Priority




O1

	

GPU testing window and credential isolation

	

Critical




O2

	

Edge-TTS commercial-use authorization

	

Critical




O3

	

Sleep pilot accuracy, originality and final QA

	

Critical




O4

	

Owner approval to pause Space and World

	

High




O5

	

Daily publishing quality safeguards

	

High




O6

	

Live repetition risk and original-content inventory

	

High




O7

	

Clone Analytics API activation

	

High




O8

	

Central scheduler and conflicting render windows

	

High




O9

	

Automated comment-reply audit

	

High




O10

	

Live music licensing manifest

	

High




O11

	

Automated Monday report and readiness score

	

Medium




O12

	

Actual watch-hour expiry cohorts in ypp_gap.py

	

Medium




O13

	

Fan-funding-to-advertising grandfathering

	

Unresolved

Final instruction to Claude: Correct the plan, preserve the development branch, complete the sleep pilot's QA and prepare the owner's decision sheet. Do not weaken release gates or interrupt the owner's services.

This approval covers the strategic direction and supplied written plan. It does not constitute independent verification of the repository, rendered pilot or hardware.

No further strategic debate is necessary before producing the first validated results.
