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
