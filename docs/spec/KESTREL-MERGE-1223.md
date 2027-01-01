# KESTREL-MERGE-1223 - what Tool Dojo and its sister channels take from Kestrel, Katran and the alternatives

Written 21 Dec 2026 (order YTRES). This file is the contract for the build.
**Base the build on `origin/main`** (commit `26d4d73` or later), not on `growth-c6-1205`: main is ahead
(voice, pace, tool-gate work). Every path below is as it exists on `origin/main`.

## 0. Rules for the builder

1. No Claude Code, no paid service, no new login or secret. Only free public endpoints and the
   credentials CI already holds (`YT_TOKEN_B64`, `GH_TOKEN`, the free LLM keys).
2. Everything ships behind a config flag, fail-soft (returns `None` / leaves the old behaviour).
   Add each new flag to `tests/conftest.py` as OFF. Tests never touch the network.
3. Nothing here may BLOCK a video (project rule v3-R D8). These features only add candidates,
   reorder them or report.
4. A new tracked state file goes into BOTH `publish.yml`'s stash list and `factverse/state_merge.FILES`.
5. Nothing new may raise between `eng.yt_upload` and `record_run`.
6. Kestrel is MIT (Copyright (c) 2026 Harshil Rekhi). A file that copies its code carries that
   copyright line and the MIT permission notice. Katran is private: copy ideas only.
7. Numbers in section 6 (weights, windows, thresholds) are this spec's starting values, not measured
   optima. Change them only here.

## 1. What the pipeline has today

| Stage | What it does | Files |
|---|---|---|
| Idea finding | HN, AI blog RSS, arXiv, Reddit, GitHub search, HF trending, Product Hunt; pure-Python rank (source strength 0.35, relevance 0.30, recency 0.35), top **20 mixed** items | `factverse/intelligence/sources.py`, `signal_engine.py`; `ai_pipeline.run` |
| Topic choice | Lane by weekday; tool candidates = GitHub/HF only, first 3 tried; evergreen = LLM proposes 5 "searched" topics, first non-duplicate wins (no demand check) | `ai_pipeline._lane_mix_v2`, `build_script`, `pick_evergreen_topic` |
| Script | Gemini/Groq writer, rewrite passes, query-map title for evidenced tool videos | `factverse/llm.py`, `ai_pipeline.py`, `querymap.py` |
| Voice | Gemini TTS (callirrhoe), Kokoro fallback | `factverse/tts_gemini.py`, `tts_kokoro.py`, `voice.py`, `spoken.py` |
| Visuals | Page recording, storyboard Shorts, native Short, stat cards, captions, thumbnail | `screencap.py`, `storyboard.py`, `native_short.py`, `infographics.py`, `captions.py`, `thumbnail.py`, `scripts/factverse_engine.py` |
| Checks | Fact check, advice, overlap, opening, evidence, unsuitable-tool screen, render QA | `factverse/gates.py`, `evidence.py`, `opening.py`, `receipts.py` |
| Publishing | 3 crons/day, long at 16:45 UTC, 2 Shorts, IG/FB Reels, Telegram, static site, live | `.github/workflows/publish.yml`, `notify.yml`, `live_broadcast.yml`, `scheduling.py`, `shorts.py`, `reels.py`, `notify.py`, `site.py` |
| Learning | Nightly Analytics snapshot (retention, search terms, traffic, reach), hook-pattern drop, follow-ups from search terms, north star | `analytics.py`, `learn.py`, `memory.py`, `northstar.py`, `cohort.py`, `pilot.py`; `state/analytics.jsonl`, `state/runs.jsonl` |
| Clones | Same package on branch `feat/shorts-pace-098-clones` (worktree `AI-PULSE-clones`): `clone_lane: explainer`, Wikipedia grounding, release gate; Windows tasks on this PC | `channels/cl-*.json`, `factverse/clone_*.py`, `scripts/clone_run.py` |

Not there today: any look at other channels, any demand/supply number before choosing a topic.

### Latest numbers

- Channels on 20 Dec (`docs/STATUS-1220.md` on main): ToolDojo 35 subs / 34,954 views; Starward 5 / 3,761;
  Chronicle Lane 2 / 5,208; World Mechanisms 2 / 3,909. Total 47,832 (26,390 on 5 Dec, `docs/growth/KPI.md`).
- Clone Shorts 120-699 views each; clone longs 0-31 (`STATUS-1220.md`, RSS).
- Median lifetime views by format, ledger videos published since 1 Oct (`state/runs.jsonl` joined to
  `ledger_videos` in the 21 Dec snapshot of `state/analytics.jsonl`):

| Format | n | Median views | Best |
|---|---|---|---|
| tool | 13 | **115** | 7,608 (gpu-unlock), 2,525 (freefall), 550 |
| news | 14 | 8.5 | 359 |
| evergreen | 26 | 5 | 44 |
| roundup | 7 | 4 | 12 |

- Yet of the 21 videos published 21 Nov - 21 Dec: **11 evergreen, 5 news, 3 roundup, 2 tool** (same ledger).
- The two winners live on search for the tool's name. 23 Nov - 20 Dec, same snapshot: YouTube search gave
  2,495 of gpu-unlock's 2,732 views (91%) and 2,139 of freefall's 2,525 (85%) (`search28`); top terms
  "freefall github" 214, "freefall demo" 175, "gpu unlock" 188, "gpu unlock github" 70 (`search_terms`).
- Tool supply (`state/first_seen.json`, 5 Nov - 21 Dec): 125 tool signals first seen = **83 Product Hunt**
  (never eligible: only GitHub/HF can ground a tool video), 36 GitHub, 6 Hugging Face.
  `state/shadow_queue.jsonl` shows `candidates: 0` on 19, 20 and 21 Dec.

## 2. Kestrel (read, not run)

Source: `github.com/evogr1/kestrel`, commit `e32c92b`, v1.4.1, MIT, standard-library Python.

| Part | Method (file) | Plain Python or Claude |
|---|---|---|
| Outlier score | views / median of the channel's OTHER uploads that are >= 3 days old; needs >= 5 such uploads; default >= 2x, <= 90 days; off-topic titles dropped (`scout_core.Scout.outliers`). The watch job adds a floor of 0.1% of subscribers to the median (`scout_extras.watch`) | Python |
| Paid-boost flag | likes/views below 0.25x the creator's median ratio (>= 5 posts) = probably boosted; listed last (`scout_growth._scored_posts`). Instagram only in that path | Python |
| Watchlist | SQLite list; "new since last check" at >= 2x own usual (`scout_growth.whats_new`); cron alert at 5x YouTube / 10x Instagram (`scout_extras.watch`) | Python |
| Own-channel "same age" | stores view snapshots, compares a video with earlier uploads at the same hours-since-upload, needs >= 3 peers (`scout_growth.me_live`) | Python |
| Retention | Analytics `audienceWatchRatio` + `relativeRetentionPerformance`; drops >= 4% between points mapped to mm:ss (`scout_growth.me_retention`) | Python |
| Reach (CTR) | Reporting API `channel_reach_*` (we already collect this: `analytics.collect_reach`) | Python |
| Demand | YouTube autocomplete + median views/day of top 20 / log10(supply) (`keyword_demand`); "gaps" = high views, few fresh videos | Python |
| Change tracker | competitor title / thumbnail hash changes (`scan_changes`) | Python |
| Script writing, "why did it flop", breakdown card | Returns a brief; **the writing is done by the Claude (or ChatGPT) chat** through MCP | **Needs an LLM client** |
| Quota | per-key daily budget (default 8000), per-caller cap 30%, answers cached in SQLite, yt-dlp fallback | Python |

**Needs Claude Code: no** for the research code (REST server or direct import). Yes, or another chat
client, only for the prose it produces.

**Stale in Kestrel, do not copy:** it charges `search.list` 100 units. Google's table (updated 3 Dec 2026,
<https://developers.google.com/youtube/v3/determine_quota_cost>): `search.list` has its own bucket of
100 calls/day at 1 each; `videos.insert` its own 100/day; `videos.list`, `channels.list`,
`playlistItems.list` cost 1 from the 10,000 pool.

**Risk scan (grep and reading of the listed functions, not a full audit):** no `eval`, `exec`, `pickle`,
obfuscation or hidden host found. `subprocess` is used for yt-dlp (argument list, no shell). Optional
outbound paths that are off unless an env var is set: `SCOUT_JUDGE_URL` (sends candidate titles to your
URL), Trello, alert webhook, Algolia (reads `~/scout/.env`), proxy (`YT_PROXY`), Instagram cookies for
transcription (the README itself says Instagram's terms do not allow it: do not use). The server is
reached by a secret URL; do not deploy it for this work.

## 3. Harshil Rekhi's channel and Katran

**This part is incomplete.** On 21 Dec at about 22:01 IST, on the 9th per-video metadata request, YouTube
answered `Please sign in. This helps protect our community` (video `t67x5QoFxFM`). No further YouTube
request was made for this study. So there are **no frames, transcripts, hooks, words per second, cut
rates, sound or thumbnail findings for any of his videos**, and no Shorts view counts.
Raw notes: `F:\wt\tmp\1223\YTRES\channel.md`.

### What was read before the sign-in wall

Channel <https://www.youtube.com/@HarshilRekhi>, 10,500 subscribers, 10 long videos and 34 Shorts.

| Long video | Views | Length | Uploaded |
|---|---|---|---|
| Why this Camera is BETTER than a GOPRO | 217,850 | 8:28 | 2022-10-25 |
| Unveiling the First Made In India Drone | 134,886 | 9:14 | 2022-12-04 |
| Shift IZI Nano Drone Review | 47,612 | 9:34 | 2020-12-26 |
| How to control DJI Tello with Controller | 33K | 5:02 | not read |
| How To Setup WLED On Nodemcu | 12,212 | 9:55 | 2022-09-02 |
| Reviewing DJI Mavic Mini | 1.1K | 9:09 | not read |
| How to make a radar with arduino | 281 | 6:24 | 2020-11-28 |
| How to make a bluetooth SPY car | 230 | 7:01 | 2020-12-06 |
| How to make non-contact sanitizer dispenser | 218 | 2:54 | 2020-11-21 |
| How to make a mini 2500 mAh power bank | 182 | 2:28 | 2021-01-02 |

Median of the long videos about 6,656 (midpoint of a rounded 1.1K and 12,212); Shorts median not read.

- Inference (10 old gadget videos, a different niche from his current Shorts): the videos about a **named
  product or software people search for** did far better than generic "how to make X" builds. The Mavic
  Mini review (1.1K) is a counter-example. This matches our own gpu-unlock / freefall result.
- Shorts, **titles only** (34, grouped by reading them): 14 claim his own results ("My AI got 1.3 lakh views
  in 4 hours"), 13 offer a free tool, list or Claude tip ("13 Free Claude Skills..."), 4 are about his GTA 6
  clipping tool, 3 other. Which group performs is unknown. The view claims in titles are his, not checked.

### Katran (two SoloDac pages, both fetched 21 Dec)

- **Needs Claude Code: yes.** <https://katran.solodac.com/>: "Install Claude Code and sign in to it
  yourself" and "You need a paid AI plan, about $20 a month, paid to Anthropic".
- **Price: the two pages disagree.** <https://solodac.com/katran> says "Free to use"; the pilot site says
  "₹2,499 per 30 days, founding price" plus the Claude plan. Do not count on free.
- It is the channel owner's own product (page footer: SoloDac is a proprietorship of Harshil Rekhi), so his
  Katran videos are vendor marketing.
- "Made with Katran" examples: 12 posts claimed at 1.4M-40.9M views (the vendor's figures; the posts were
  not opened). Their 12 cover images, viewed: 9:16, dark background, a one-to-three line headline above the
  clip (10 of 12 with one phrase in red), the source clip as a band in the middle, small subtitles inside
  it. All reuse third-party footage (TV shows, ads, talks), which is a copyright and monetisation risk:
  do not copy that. Three 6 s silent preview clips show word-highlighted captions and a fixed top headline.
- **Takeaway for us:** a fixed top headline over the picture in Shorts is the one packaging idea worth a
  later A/B test with our own footage (not in tonight's list: no evidence it works for us).

## 4. Alternatives

Read over HTTP on 21 Dec 2026; nothing installed or run, so output quality is unverified. "CC" = needs
Claude Code. Licence / stars / last commit from the GitHub pages and API.

| Tool | Licence | Cost | Last commit / stars | CC | Does better / worth copying | Verdict |
|---|---|---|---|---|---|---|
| [Kestrel](https://github.com/evogr1/kestrel) | MIT | free YouTube key | 19 Nov 2026 / 8 | no (yes for plugin mode) | outlier rule, watch loop, demand terms | reference code |
| [youtube-niche-finder](https://github.com/pandich93/youtube-niche-finder) | MIT | free key, Docker, Postgres | 13 Nov 2026 / 70 | no | age-adjusted outlier score, "not enough data" state | idea |
| [Outlyr](https://github.com/aixisstudio/Outlyr) | MIT | free key, Node | 16 Dec 2026 / 6 | no | separate Shorts and long baselines, robust z-score | idea |
| [outlier-tracker](https://github.com/Forward-Future/outlier-tracker) | no LICENSE file | free key, Chrome extension | 3 Nov 2026 / 10 | no | same-format baseline, own hourly observations | ideas only |
| [AI-Youtube-Shorts-Generator](https://github.com/Anil-matcha/AI-Youtube-Shorts-Generator) | MIT | local mode: Gemini key | 18 Dec 2026 / 6,853 | no | highlight rubric for Shorts cut from longs | later |
| [OpenShorts](https://github.com/mutonby/openshorts) | MIT | Docker, Gemini or local LLM | 20 Dec 2026 / 10,745 | no | per-scene 9:16 reframing, hook overlay | later |
| [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) | MIT | LLM API, free stock keys | 21 Dec 2026 / 150,125 | no | subtitles from TTS timestamps, extra stock sources | skip |
| [ShortGPT](https://github.com/RayVentura/ShortGPT) | MIT | OpenAI (paid) | 10 Feb 2025 / 8,278 | no | timeline as data | skip (stale) |
| [MoneyPrinterV2](https://github.com/FujiwaraChoki/MoneyPrinterV2) | AGPL-3.0 | unverified | 15 Sep 2026 / 32,752 | no mention | nothing | skip (licence) |
| [short-video-maker](https://github.com/gyoridavid/short-video-maker) | MIT | free Pexels key | 1 Dec 2026, archived / 1,545 | no | same stack as ours | skip |
| [Remotion](https://github.com/remotion-dev/remotion) | own licence: free up to 3 employees | Node | 21 Dec 2026 / 80,709 | no | motion graphics as code | later |
| [Revideo](https://github.com/midrender/revideo) | MIT | Node | 15 Jul 2026 / 4,297 | no | as Remotion, no licence limit | later |
| [stable-ts](https://github.com/jianfch/stable-ts) | MIT | local | 30 May 2026, archived / 2,293 | no | aligns a known script to audio | not needed: `captions.correct_words` already does this |
| [whisperX](https://github.com/m-bain/whisperX) | BSD-2 | local | 21 Nov 2026 / 27,025 | no | forced-alignment word timings | not needed |
| [shrike](https://github.com/evogr1/shrike) | MIT | Linux VM, Workspace account | 27 Nov 2026 / 0 | no | Search Console archive; measures a fix against untouched control pages | not YouTube |
| [videotool](https://github.com/evogr1/videotool) | none | - | empty repository | no (nothing to run) | nothing | - |
| [willrun](https://github.com/evogr1/willrun) | none | - | 15 Jun 2025 / 0 | no | recruitment landing page, unrelated | - |
| [Katran](https://solodac.com/katran) | not stated, no source | "free", uses your Claude Code plan | unverified | **yes** | word-synced captions, approve-then-autopilot | fails the constraint: ideas only |

Paid, comparison only: [1of10](https://1of10.com/pricing) from $15/month, [vidIQ](https://vidiq.com/pricing)
Boost $199/year, [ViewStats](https://www.viewstats.com/plans) Business from $249/month.
All three are hosted web products: Claude Code **no**, but paid, so excluded.

**Policy risk (checked in the [Developer Policies](https://developers.google.com/youtube/terms/developer-policies)):**
statistics fetched without the channel owner's authorisation must not be stored over 30 days (III.E.4);
API data must not be used to create "new or derived data or metrics" (III.E.4.h); scraping YouTube or
Google applications is forbidden (Scraping section); one API project per client (III.D.1.c). A strict
reading covers every outlier tool, Kestrel included, and the project at risk is the one that uploads.
This spec therefore: stores no third-party statistics and no scores, reads competitor numbers from the
public RSS feed, computes in memory, uses one API project, adds no extra keys, never uses `yt-dlp` or
cookies in the pipeline, and ships the unofficial autocomplete endpoint **off**. The API search in
feature 2 still ranks in memory on API data: that residual risk is the owner's to accept, and each
feature has its own off switch.

## 5. Candidate features, ranked

Effect = expected effect on views (estimate, judged from section 1). Effort and risk: S / M / L.

| # | Feature | From | Effect | Effort | Risk | Why |
|---|---|---|---|---|---|---|
| 1 | Wider tool supply + its own candidate pool | gap analysis, Kestrel outliers | High | S | S | Tool median 115 vs 4-9; 66% of logged tool signals are ineligible; tools share 20 slots with news |
| 2 | Demand score before choosing a topic (tool, evergreen, clones) | Kestrel `keyword_demand` / `gaps` | High | M | S | Winners are search finds; evergreen (5 median) is chosen with no demand check |
| 3 | Competitor outlier scout over public RSS, with boost flag; repo links become candidates | Kestrel `outliers`, `watch` | Medium-high | M | M | We never look outside our own channel; a breakout elsewhere is proof of demand |
| 4 | Same-age winner detector and 48 h follow-up | Kestrel `me_live` | Medium | S | S | Today follow-ups wait on a 28-day search-terms window |
| 5 | Retention drop mapped to the script scene | Kestrel `me_retention` | Low-medium | M | S | Most videos have too few views for a curve |
| 6 | Shorts packaging: fixed top headline over the picture, A/B on our own footage | Katran covers, section 3 | Unknown | M | M | Seen only as still covers; needs owner taste and render work |
| 7 | CTR-based title swap from reach reports | Kestrel reach | Low-medium | M | M | Writes to live videos; impressions are small |
| 8 | Competitor title/thumbnail change tracker | Kestrel `scan_changes` | Low | S | S | Interesting, moves nothing by itself |
| 9 | Deploy Kestrel as is (MCP/REST server) | Kestrel | Low | S | M | Its output is a brief for a chat client; the pipeline cannot use it without one |

**Build tonight: 1, 2, 3, 4, in that order.** Each is independent; stop after any one and it still works.

## 6. Build tonight

Shared: branch from `origin/main`; new flags in `config.json` (true unless stated) and OFF in
`tests/conftest.py`; run the new test file plus `tests/test_pipeline_logic.py`,
`tests/test_b4_tool_supply.py`, `tests/test_b5_daily.py`, `tests/test_lane_share_1220.py` with `py -3`.
No new state file is added by any of the four, so `publish.yml`'s stash list and `state_merge` do not change.

### F1. Wider tool supply (`tool_supply_wide`)

- **Files:** `factverse/intelligence/sources.py` (`github_rising()`, `show_hn_repos()`),
  `factverse/intelligence/signal_engine.py` (`tool_pool(limit=30)`, URL dedupe),
  `factverse/ai_pipeline.py` (`run`: after `ranked = ...`, append pool items whose URL is not already
  in `ranked`), `config.json`, `tests/conftest.py`, new `tests/test_tool_supply_1223.py`,
  new `scripts/research_supply.py` (read-only printout).
- **Method:** (a) GitHub search `created:>{today-45d} stars:>300`, sort stars, 50 results, `niche=False`
  so the existing keyword gate applies (add nothing to `KEYWORDS`); (b) `topic:llm created:>{today-90d}
  stars:>200`, 50 results; (c) HN `search_by_date?tags=show_hn&numericFilters=points>20,created_at_i>{14 days}`,
  keep only URLs shaped `github.com/owner/repo`. Items are `kind="tool"`. Existing filters stay:
  `used_topics` / `used_urls`, `gates.tool_unsuitable`, `tool_source_eligible`. The news list is untouched.
- **Quota:** YouTube 0. GitHub search: 2 extra calls per run (limit 10/min without a token, read from
  `/rate_limit` on 21 Dec; send `GH_TOKEN` when present). HN Algolia 1 call.
- **Free fallback:** any source error returns `[]`; flag off = today's list exactly.
- **Tests:** fake `_get`; same repo from two sources appears once; a Product Hunt URL is never added;
  a non-tech repo with no keyword is dropped; HTTP 403 gives `[]`; flag off leaves `ranked` identical;
  `news_candidates` output is unchanged by the pool.
- **Done when:** `py -3 scripts/research_supply.py` (live) shows the eligible, unused tool count at least
  2x the old count, and the builder has read 10 of the new names and reports how many are real tools.

### F2. Demand and competition before choosing a topic (`demand_rank`; `demand_autocomplete` false)

- **Evidence:** section 1 (winners are search finds). A probe on 21 Dec of 12 past tool names against
  autocomplete: the two videos over 1,000 views had 10 of 10 suggestions naming the tool (gpu unlock,
  freefall); the other ten had 0-5 of their suggestions naming it (550, 144, 119, 115, 90, 89, 54, 31,
  23, 17 views). This is **weak evidence**: n=12, queried after publication (our own video may feed the
  suggestions), two names are generic words. Treat demand ranking as a hypothesis.
- **Files:** new `factverse/demand.py`; `factverse/ai_pipeline.py` (`build_script` tool branch, and
  `pick_evergreen_topic`); `config.json`; `tests/conftest.py`; new `tests/test_demand_1223.py`;
  new `scripts/demand_probe.py "<name>" ...`.
- **Method:** `measure(phrase)`: one `search.list` (`part=snippet,type=video,q=phrase,maxResults=10`) and one
  `videos.list` (`statistics,snippet`) with the CI OAuth client
  (`googleapiclient.discovery.build("youtube", "v3", credentials=analytics._creds())`; the token's scopes
  already include `youtube`, see `scripts/factverse_engine.py`). Names are compared lowercased with
  non-alphanumerics removed. R = results whose title contains the name; V = median of views/max(age_days,1)
  over R (0 if R is empty); F = how many of R are <= 30 days old. `score = log10(1 + V) / (1 + F / 5)`.
  - Tool lane: queue and follow-up items stay first; stable-sort the other eligible candidates by score,
    measure at most 8, then take the existing first 3.
  - Evergreen: add `"search_phrase"` (2-4 words) to the JSON the prompt asks for; keep every proposal that
    passes the existing duplicate and subject screens; return the highest score, ties in model order.
  - All failures or all zero scores = today's order. Never removes a candidate.
  - Known trade-off: a repo nobody has covered yet scores 0 and sorts behind covered ones. The printed
    table plus a week of results says whether that costs early wins; the flag turns it off.
  - Print one table (phrase, R, F, score, chosen) to the log and to `$GITHUB_STEP_SUMMARY`. Store nothing.
  - `demand_autocomplete` (default **false**): adds `n/10` to the score, where n = suggestions from
    `suggestqueries.google.com/complete/search?client=firefox&ds=yt` that contain the name. Unofficial
    endpoint (see the policy note); only the owner turns it on.
- **Quota:** at most 8 `search.list` calls in a publishing run (own bucket, 100/day) + 8 units.
- **Free fallback:** quota error, missing token or network error returns `None`; order unchanged.
- **Tests:** score on fixed inputs including empty R; stable order; follow-ups stay first; evergreen picks the
  highest; `None` keeps model order; a raising client never reaches the caller; flag off changes nothing;
  no request contains the token in its URL.
- **Done when:** tests pass, and `scripts/demand_probe.py` on 5 current candidates prints a table (locally it
  needs a token, which this PC does not have: then run it as the first CI log check and say so). Project
  rule: record what order it would have produced on real candidates before trusting it.
- **Clones (second step, only after ToolDojo works):** port `demand.py` to a new branch off
  `feat/shorts-pace-098-clones`; in its `pick_evergreen_topic` score before `sources.wiki_extract`, then
  try topics in score order. Flag in each `channels/cl-*.json`. Do not touch the untracked `channels/`,
  `state/` or `output/` folders, or the scheduled tasks.

### F3. Competitor outlier scout (`outlier_scout`)

- **Files:** new `factverse/outliers.py`; `factverse/ai_pipeline.py` (`run`, after the duplicate-day
  guard and before `decide_format`, time-boxed 90 s with `time.monotonic`); `config.json`
  (`outlier_queries`: `["new open source ai tool", "github ai project demo", "run ai locally free",
  "new ai model hugging face"]`; `outlier_channels`: `[]`, hand-added channel IDs only); new
  `tests/test_outliers_1223.py`; new `scripts/outlier_scan.py` (`--queries` for history/space/world, report only).
- **Method:** discovery = one `search.list` per query (`order=relevance`, `publishedAfter` 30 days,
  `type=video`), top 12 channels by hit count plus `outlier_channels`, own four channel IDs
  (`scripts/kpi_views.py`) excluded. Each channel: public RSS
  `https://www.youtube.com/feeds/videos.xml?channel_id=ID` (15 newest; title, published, description,
  views, likes; answered 200 from this PC on 21 Dec, **unverified from GitHub runners**), 1 s apart,
  1 MB cap. Shorts and long are separate baselines (the entry link contains `/shorts/` for a Short).
  Baseline = other same-type videos >= 3 days old, at least 5; `m = max(median, 50)`;
  `multiple = views / m`; outlier = multiple >= 3 and age <= 14 days. Boost flag (Kestrel's rule, applied
  here to YouTube, unvalidated): likes/views < 0.25 x that channel's median ratio with >= 5 videos; flagged
  items are listed last and never become candidates.
- **Output:** for each unflagged outlier, `github.com/owner/repo` or `huggingface.co/org/model` links in its
  description become tool candidates (`source="outlier/youtube"`, URL-deduped, then every F1 filter and
  the F2 sort). A report (title, channel, multiple, link) goes to the log and step summary. Nothing is
  stored; no title or script text is copied from another video.
- **Quota:** 4 `search.list` calls per publishing day (own bucket). RSS 0.
- **Free fallback:** RSS fails for a channel = skip it; all fail or no token = no candidates, run continues.
  Channels in `outlier_channels` work with no API at all.
- **Tests:** fixture RSS XML; fewer than 5 baseline videos = skipped; Shorts and long separated; boost flag;
  link extraction (trailing punctuation stripped, non-repo GitHub paths rejected); one broken feed does not
  stop the loop; time box stops the loop; flag off = no network call.
- **Done when:** `py -3 scripts/outlier_scan.py --channels <ids the builder lists with their source>`
  prints a report from live RSS, and the builder opened 3 reported outliers and confirms the arithmetic
  against the channel page.

### F4. Winner neighbours (`winner_followups`)

- **Why this and not Kestrel's same-age snapshots:** our daily snapshot already has per-video views
  (`ledger_videos`), so no new state file is needed. Same-age snapshots stay on the list for later.
- **Files:** new `factverse/winners.py`; `factverse/ai_pipeline.py` (`build_script` tool branch: these go
  after the existing follow-up items); `config.json`; `tests/conftest.py`; new `tests/test_winners_1223.py`.
- **Method:** winner = a `format="tool"` ledger video published <= 21 days ago with views >= 300
  (about 3x the tool median of 115): join `learn.ledger_videos(learn.read_runs())` to
  `learn.latest_metrics()` by video id (test ids must be 11 characters). For the newest
  winner: GitHub search `<repo name words> in:name,description stars:>50`, sort stars, keep at most 5
  repos that are not the winner and not in `used_urls`, `kind="tool"`, `source="winner/related"`.
  Every gate applies as usual. Log which video caused it.
- **Quota:** YouTube 0; 1 GitHub search call.
- **Free fallback:** no snapshot, no winner or API error = nothing added.
- **Tests:** threshold and age edges; winner itself and used repos excluded; missing analytics file;
  flag off.
- **Done when:** tests pass and a run against the current ledger prints the winner it picked
  (on 21 Dec data, `qWtdahDU7GA`, 2,525 views) and the related repos; the builder reads them and says whether
  they are relevant. If the search returns junk, ship the flag off and report it.

## 7. What the channels lack most

1. **Supply and choice of topics that people search for.** Tool videos get 13-29x the median views of the
   other formats and were 2 of the last 21.
2. **Any view of demand or competitors** before a topic is chosen (all four channels; clone longs at 0-31 views
   are the clearest case).
3. **Return viewers and suggested traffic** (0.8% returning, 132 suggested views in the 28 days to 11 Nov,
   `docs/growth/DIAGNOSIS-2026-12-05.md`): no feature here fixes this; series and end-screen work would be
   a separate spec.

Not proposed: more upload volume, more live hours, or a new generator. Owner decisions this spec does not
take: cutting evergreen longs, moving clones to Shorts-only (`docs/STATUS-1220.md`), turning on
`demand_autocomplete`.
