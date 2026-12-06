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
