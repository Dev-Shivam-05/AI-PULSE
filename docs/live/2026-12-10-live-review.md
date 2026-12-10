# ToolDojo live streams: what they gave, what they cost (10 Dec 2026)

## Bottom line

- The live **added watch time**: 1,848 of 3,843 watch minutes (48%) in 12 Nov - 9 Dec.
- It **does not bring people**: 447 of 6,579 views (6.8%) in the same window; the median finished
  broadcast got **1 view**.
- Keep it, but turn it from "a 24x7 board nobody finds" into **short archived shows with a topic,
  plus clips**. As it runs today, most of its work disappears: the current broadcast is 86 h old,
  and YouTube does not archive a stream longer than 12 h.

## Sources and limits

| Data | Source |
|---|---|
| Daily views, minutes, subscribers gained, likes, comments | YouTube Analytics API, `state/analytics.jsonl` on `origin/main`, collected 10 Dec 05:19 UTC. Days are Pacific time. |
| Broadcasts, durations, per-video views | YouTube Data API (public fields), 10 Dec about 11:00 IST |
| Encoder, crashes, narration | `logs/radar_live.log`, `logs/radar_sessions.jsonl` (this PC, 3-10 Dec only) |
| PC cost | one 20-second sample, 10 Dec about 11:00 IST |

**Not available (not estimated):**

- Subscribers **lost**: the collector does not ask for it.
- **Impressions and CTR**: Studio only. ToolDojo Studio is not logged in on this PC and the
  OAuth token lives only in Actions secrets. Last read before the live period: 18,770
  impressions, CTR 5.25% (28 days to 11 Nov).
- **Peak concurrent viewers** and past **chat**: nothing recorded them. Now: 1 watching. The
  current chat returns 0 messages.
- **Traffic sources of the live videos**: the collector asks only for uploaded videos.
- **Policy / reused-content warnings**: visible only in Studio, so not verified either way. The
  channel is streaming and uploading today.

## Before and during, per day

Live started on 24 Nov IST (23 Nov Pacific). It did not stream every day (no broadcast on 28-29
Nov). "Longs/Shorts" are uploads of that day with their views to date. The current broadcast has
run since 6 Dec.

| Day | Views | Watch min | Avg view (s) | Subs + | Likes | Comments | Longs (views) | Shorts (views) | Broadcasts started (views) |
|---|---|---|---|---|---|---|---|---|---|
| 11-16 | 188 | 69 | 57 | 0 | 0 | 0 | 0 | 0 | - |
| 11-17 | 240 | 74 | 41 | 0 | 1 | 0 | 0 | 0 | - |
| 11-18 | 217 | 72 | 54 | 0 | 0 | 0 | 0 | 0 | - |
| 11-19 | 214 | 94 | 61 | 0 | 1 | 0 | 0 | 0 | - |
| 11-20 | 168 | 54 | 44 | 1 | 1 | 0 | 0 | 0 | - |
| 11-21 | 249 | 79 | 48 | 0 | 0 | 0 | 0 | 0 | - |
| 11-22 | 258 | 90 | 46 | 0 | 2 | 1 | 0 | 0 | - |
| **11-23** (live) | 222 | 259 | 150 | 1 | 2 | 0 | 0 | 0 | 1 (4) |
| 11-24 | 193 | 267 | 210 | 1 | 2 | 0 | 0 | 0 | 1 (2) |
| 11-25 | 189 | 101 | 74 | 1 | 9 | 0 | 0 | 0 | 6 (5) |
| 11-26 | 258 | 193 | 96 | 0 | 1 | 0 | 0 | 1 (17) | 9 (7) |
| 11-27 | 167 | 61 | 65 | 0 | 4 | 0 | 0 | 0 | 0 |
| 11-28 | 146 | 33 | 32 | 0 | 0 | 0 | 0 | 0 | 0 |
| 11-29 | 148 | 74 | 77 | 0 | 0 | 1 | 0 | 0 | 0 |
| 11-30 | 185 | 1,022 | 630 | 0 | 9 | 12 | 1 (133) | 1 (57) | 4 (35) |
| 12-01 | 503 | 98 | 29 | 1 | 7 | 0 | 1 (3) | 5 (592) | 8 (18) |
| 12-02 | 530 | 201 | 64 | 1 | 3 | 2 | 1 (6) | 2 (49) | 4 (54) |
| 12-03 | 146 | 56 | 54 | 0 | 3 | 1 | 1 (3) | 2 (17) | 4 (34) |
| 12-04 | 190 | 49 | 47 | 0 | 2 | 0 | 1 (1) | 2 (89) | 2 (28) |
| 12-05 | 218 | 54 | 42 | 0 | 10 | 1 | 1 (20) | 2 (49) | 2 (69) |
| 12-06 | 327 | 296 | 174 | 1 | 4 | 1 | 0 | 2 (190) | 1 (554) |
| 12-07 | 348 | 143 | 61 | 1 | 5 | 1 | 1 (7) | 4 (174) | 0 |

### Averages

| Period | Views/day | Watch min/day | Watch hours total | Subs/day | Likes/day | Uploads |
|---|---|---|---|---|---|---|
| Before, 16-22 Nov | 219 | 76 | 8.9 | 0.14 | 0.7 | none |
| Live week 1, 23-29 Nov | 189 | 141 | 16.5 | 0.43 | 2.6 | 1 Short |
| Live week 2+, 30 Nov - 7 Dec | 306 | 240 | 32.0 | 0.50 | 5.4 | 7 longs, 20 Shorts |

**Read week 1 against "before"**: neither had uploads, so it is the closest to "live only" (views
-14%, watch minutes +86%, subscribers 1 to 3). It is 7 days and tiny numbers, so it is a signal,
not proof. Week 2 mixes live with uploads coming back. 30 Nov alone is 1,022 minutes; without
that day the 14 other live days average 135 minutes.

### By content type, 12 Nov - 9 Dec

| Type | Views | Watch min | Watch hours | Avg per view |
|---|---|---|---|---|
| Live | 447 | 1,848 | 30.8 | 248 s |
| Long videos | 4,802 | 1,865 | 31.1 | 23 s |
| Shorts | 1,330 | 130 | 2.2 | 6 s |

Traffic for uploaded videos: YouTube search 4,235 of 4,754 views (89%).

## Advantages

| # | Advantage | Number that shows it |
|---|---|---|
| 1 | Large share of watch time | 1,848 of 3,843 min (48%) |
| 2 | Longest viewing per view | 248 s live, 23 s long video, 6 s Short |
| 3 | More watch time with no uploads at all | 76 to 141 min/day in week 1 |
| 4 | Likes and subscribers rose | likes 0.7 to 4.1/day, subs 0.14 to 0.47/day (15 live days) |
| 5 | The long-running broadcast collects views | `LlioKtGeUm4`: 554 views, 5 likes; the finished ones had a median of 1 |
| 6 | Cheap to run | one sample: 0.8% CPU, 1.1 GB, GPU encoder 0% (it encodes on CPU), whole-PC upload 1.1 Mbit/s |

Advantages 3 and 4 are correlations over a few days with single-digit counts.

## Disadvantages

| # | Disadvantage | Number that proves it |
|---|---|---|
| 1 | Almost nobody finds it | 810 views over 42 broadcasts and 164 h; median finished broadcast 1 view; 13 of 41 got none |
| 2 | No chat, no community | 0 chat messages now; 0 comments on all 42 broadcasts |
| 3 | The work is not archived | current broadcast 86 h old; over 12 h gets no replay, so no replay views, no search, no clips from Studio |
| 4 | It keeps dying | 19 session crashes in 7 days (ffmpeg timeout), 113 min dark, median 4.3 min each; 30 encoder reconnects |
| 5 | Sounds templated (repetitive-content risk) | 1,531 of 1,639 narrations (93%) were the fallback template |
| 6 | Visible layout bug | 3,384 "text did not fit ... shown clipped" log lines (long owner names) |
| 7 | Many throw-away replays on the channel | 10 broadcasts under 15 min; about 10 distinct titles across 42 |
| 8 | Stale title | still "Dec 6" on 10 Dec |
| 9 | Depends on a person or a flaky cron | no GitHub credential on this PC, so it cannot create a broadcast itself |
| 10 | Takes shared PC resources | free commit seen between 4.0 and 9.8 GB today; one earlier crash was `WinError 1455` (out of commit) |

## Implementation list

Effort: S = under 1 h, M = half a day, L = 1-2 days. "Effect" is a hypothesis to measure, not a promise.

| # | Fixes | Change | Turns it into | Effort | Status |
|---|---|---|---|---|---|
| 1 | D4 | A remux timeout skips one segment instead of ending the session | fewer dark gaps, longer unbroken viewing | S | **done today** |
| 2 | D8 | The broadcast keeper moves its own title to today's date | a running stream that looks new each day in search | S | **done; works after the PR is merged** |
| 3 | D10 | Starward's live board encodes on NVENC; "blocked from live" is reported as an owner step | a second channel live without CPU load | S | **done today** |
| 4 | D3, D1 | Replace 24x7 with two shows a day, each under 12 h, each with a topic ("5 free voice tools"), timed 18:00-23:30 IST and 05:30-11:30 IST | every show becomes a searchable replay with its own title | M | needs the GitHub sign-in (item 9) |
| 5 | D1 | Cut 3 Shorts a day from the board's best segments, each linking to the live and the long video | the live becomes a Shorts factory (the Shorts feed was the largest traffic source in the last Studio read, 5,233 views to 11 Nov) | M | next |
| 6 | D3 | Chapters in each replay's description from the segment log (tool name + time) | replays answer searches for single tools | S | after item 4 |
| 7 | D2 | On-screen card every 10 min: "Type a tool name in chat, we test it next"; the owner answers in chat at a fixed hour | chat Q&A that also gives video topics | M (card) + 15 min/day | next |
| 8 | D2, D1 | A scheduled upcoming page per show, shared in the owner's own communities and Community tab | real people with a reminder set | S/day | owner |
| 9 | D9 | Sign in to GitHub once on this PC (Git Credential Manager) | the live creates and renews its own broadcast | S | **owner** |
| 10 | D5 | Give the narration a working LLM key (today's free route is slow or empty) and vary the template openers | different commentary per tool | S key / M code | **owner** (key) |
| 11 | D6 | Fit long owner names with an ellipsis | clean frames, usable for Shorts thumbnails | S | next |
| 12 | D1 | End screens on long videos pointing to the next scheduled show | existing search traffic (89%) feeds the live | S per video | owner (Studio) |
| 13 | D7 | Set replays under 15 min to unlisted after each show | a clean Live tab | S | after item 9 |
| 14 | D4 | Move the live segment folder from the busy E: disk to the C: SSD | removes the cause of the stalls, not only the crash | S | next, at a restart |
| 15 | limits | Add subscribers lost, live traffic sources and peak viewers to the collector | the next review can judge items 4-8 | M | next |

No bought viewers, bots or sub-for-sub: only real audiences.

## Measure after 14 days

Views per show, average view duration, chat messages per show, subscribers per 1,000 views,
dark minutes per day. Compare with the numbers above.
