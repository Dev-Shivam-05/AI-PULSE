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
| Ads, application before the change | 1,000 | 4,000 public watch hours / 365 days, or 10M Shorts views / 90 days | [help](https://support.google.com/youtube/answer/72851) |
| **Ads, from 1 February 2027** (new applicants) | 1,000 | **8,000 hours / 365 days, or 20M Shorts views / 90 days** | [blog](https://blog.youtube/news-and-events/youtube-partner-program-updates-2027-new-opportunities-earn/) |
| Fan funding (memberships, Super Thanks) | 500 | 3 public uploads in 90 days and 3,000 hours / 365 days, or 3M Shorts views / 90 days | [help](https://support.google.com/youtube/answer/13429240) |

- The old 4,000-hour rule ends in 58 days. Meeting it would need **69 hours and 17 new
  subscribers every day**. Plan for 8,000.
- The pages do not say whether an application sent before 1 February keeps the old rule.
- **Counts:** public long videos and **archived live streams**. **Does not count:** private,
  unlisted or deleted videos, Shorts, ads, and streams with no public archive
  ([blog](https://blog.youtube/news-and-events/youtube-monetization-qualified-watch-hours-shorts-views/)).
  Premieres: not confirmed either way.
- A stream of 12 hours or more may not be archived ([help](https://support.google.com/youtube/answer/6247592)),
  so every session is capped at 11.5 hours.
- Live needs a verified channel (phone), and the first enable can take 24 hours
  ([help](https://support.google.com/youtube/answer/2474026)).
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

- [Inauthentic and reused content](https://support.google.com/youtube/answer/1311392):
  template-made repetition, low-effort slideshows and reuse without real added value are not
  monetized. So: original script per video, grounded in a named source, fact-checked; image
  licences and credits in every description; no re-uploads between channels.
- Never stream anyone else's footage or music. Marathons replay only the channel's own videos.
- Realistic synthetic or altered scenes need the disclosure box
  ([help](https://support.google.com/youtube/answer/14328491)).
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
